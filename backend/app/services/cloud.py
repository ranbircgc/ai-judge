"""Explicit, user-authorized BYOK cloud inference. Keys are never persisted."""
import json
import re
from typing import Literal
import httpx
from pydantic import SecretStr
from .ollama import OllamaClient, OllamaError

Provider = Literal["groq", "openrouter", "gemini", "openai"]
BASES = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openai": "https://api.openai.com/v1",
}
LABELS = {"groq":"Groq", "openrouter":"OpenRouter", "gemini":"Gemini", "openai":"OpenAI"}
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./:+-]{0,159}$")
NON_CHAT = re.compile(r"(?:embed|whisper|tts|moderation|prompt.guard|transcri|realtime|image-generation|gpt-image|image-preview|dall-e|rerank|orpheus|audio|sora)", re.I)

class CloudError(OllamaError):
    def __init__(self, message, *, status_code=None, non_retryable=True, format_rejected=False):
        super().__init__(message)
        self.status_code=status_code
        self.non_retryable=non_retryable
        self.format_rejected=format_rejected

def is_cloud(name: str) -> bool:
    return name.startswith("cloud:")

def cloud_name(provider: str, model: str) -> str:
    return f"cloud:{provider}:{model}"

def valid_model_id(model):
    return isinstance(model,str) and MODEL_RE.fullmatch(model) is not None and "//" not in model and all(part not in {".",".."} for part in model.split("/"))

def parse_cloud(name: str) -> tuple[str,str]:
    parts=name.split(":",2)
    if len(parts)!=3 or parts[0]!="cloud" or parts[1] not in BASES or not valid_model_id(parts[2]):
        raise CloudError("Invalid cloud model identifier")
    return parts[1],parts[2]

def public_providers():
    return [{"id":p,"name":LABELS[p]} for p in BASES]

class CloudClient:
    def __init__(self, provider: Provider, api_key: str):
        if provider not in BASES:raise CloudError("Unknown cloud provider")
        if not api_key or len(api_key)>8192 or any(c.isspace() for c in api_key):
            raise CloudError("Enter a valid API key with no whitespace.")
        self.provider=provider; self.base=BASES[provider]; self._key=SecretStr(api_key)
        self.catalog: set[str] | None=None

    def clear(self):
        self._key=SecretStr("")

    def _headers(self, native_gemini=False):
        key=self._key.get_secret_value()
        if not key:raise CloudError("Cloud key was cleared; reconnect and retry.")
        return {"x-goog-api-key":key} if native_gemini else {"Authorization":"Bearer "+key}

    def _status_error(self,status,format_rejected=False):
        label=LABELS[self.provider]
        detail={400:"request or model options rejected",401:"API key rejected",403:"key lacks access",404:"model or endpoint unavailable",402:"account credits or billing required",429:"rate limit or quota exceeded"}.get(status,"provider request failed")
        # Do not attach provider response bodies, request headers or raw exceptions.
        return CloudError(f"{label}: {detail} (HTTP {status}).",status_code=status,format_rejected=format_rejected)

    async def _request(self, method, url, *, headers=None, body=None, params=None):
        try:
            async with httpx.AsyncClient(timeout=90 if method=="POST" else 15,trust_env=False,follow_redirects=False) as client:
                resp=await client.request(method,url,headers=headers or self._headers(),json=body,params=params)
                if not resp.is_success:
                    # Inspect only whether the provider explicitly rejected the output format.
                    # Never expose its body or echo credentials in telemetry/error output.
                    rejected=resp.status_code in (400,422) and bool(re.search(r"response_format|json_object|json.schema",resp.text[:3000],re.I))
                    raise self._status_error(resp.status_code,rejected)
                result=resp.json()
                if not isinstance(result,dict):raise CloudError("Unexpected cloud response.")
                return result
        except CloudError:raise
        except (httpx.HTTPError,ValueError):
            raise CloudError(f"{LABELS[self.provider]}: connection failed or invalid response. Check your internet connection and provider.") from None

    async def models(self):
        results=[]
        if self.provider=="gemini":
            token=None
            for _ in range(10):
                params={"pageSize":100}
                if token:params["pageToken"]=token
                data=await self._request("GET","https://generativelanguage.googleapis.com/v1beta/models",headers=self._headers(True),params=params)
                for row in data.get("models",[]) if isinstance(data.get("models"),list) else []:
                    if not isinstance(row,dict):continue
                    if "generateContent" not in row.get("supportedGenerationMethods",[]):continue
                    mid=(row.get("name") or "")
                    if not isinstance(mid,str):continue
                    mid=mid.removeprefix("models/")
                    if valid_model_id(mid) and not NON_CHAT.search(mid):
                        results.append({"name":cloud_name(self.provider,mid),"display_name":row.get("displayName") or mid,"size":0,"source":"cloud","details":{"family":LABELS[self.provider],"context_length":row.get("inputTokenLimit")}})
                token=data.get("nextPageToken")
                if not token:break
        else:
            if self.provider=="openrouter":
                # Its public model catalog need not authenticate, whereas /key validates the key.
                await self._request("GET",self.base+"/key")
            data=await self._request("GET",self.base+"/models")
            for row in data.get("data",[]) if isinstance(data.get("data"),list) else []:
                if not isinstance(row,dict):continue
                mid=row.get("id") or ""
                if not valid_model_id(mid) or NON_CHAT.search(mid):continue
                architecture=row.get("architecture") or {}
                if not isinstance(architecture,dict):architecture={}
                if architecture.get("output_modalities") and "text" not in architecture["output_modalities"]:continue
                pricing=row.get("pricing")
                results.append({"name":cloud_name(self.provider,mid),"display_name":row.get("name") or mid,"size":0,"source":"cloud","details":{"family":LABELS[self.provider],"context_length":row.get("context_length") or row.get("context_window")},"pricing":{k:pricing.get(k) for k in ("prompt","completion")} if isinstance(pricing,dict) else None})
        # Catalog membership does not guarantee quota, billing or chat-model access.
        unique={x["name"]:x for x in results}
        self.catalog=set(unique)
        return sorted(unique.values(),key=lambda x:x["name"].lower())

    async def generate(self, name, prompt, *, temperature=.2,max_tokens=1200,json_schema=None,system=None,seed=42,context_tokens=8192,keep_alive="0",think=None):
        provider,model=parse_cloud(name)
        if provider!=self.provider or (self.catalog is not None and name not in self.catalog):
            raise CloudError("Cloud model is not available from the connected provider.")
        instruction=system or "Answer the user's question."
        if json_schema:
            instruction+="\nReturn ONLY a valid JSON object matching this JSON schema: "+json.dumps(json_schema,ensure_ascii=False)
        if len(prompt.encode())+len(instruction.encode())+max_tokens+256>context_tokens:
            raise CloudError(f"Cloud request exceeds the conservative {context_tokens}-token context budget.")
        body={"model":model,"messages":[{"role":"system","content":instruction},{"role":"user","content":prompt}],"stream":False}
        body["max_completion_tokens" if self.provider in {"openai","groq"} else "max_tokens"]=max_tokens
        if not (self.provider=="openai" and model.startswith(("o1","o3","o4","gpt-5"))):
            body["temperature"]=temperature
        # The seed is not supported consistently across cloud APIs; recorded config is requested, not a guarantee.
        if json_schema:body["response_format"]={"type":"json_object"}
        try:
            data=await self._request("POST",self.base+"/chat/completions",body=body)
        except CloudError as exc:
            # Only retry a rejected format option, never auth, quota or transport errors.
            if json_schema and exc.format_rejected:
                body.pop("response_format",None)
                data=await self._request("POST",self.base+"/chat/completions",body=body)
            else:raise
        try:
            choice=data["choices"][0]; content=choice["message"]["content"]
            if not isinstance(content,str) or not content.strip():raise ValueError()
        except (KeyError,IndexError,TypeError,ValueError):
            raise CloudError(f"{LABELS[self.provider]}: empty or malformed model response.",non_retryable=False) from None
        usage=data.get("usage") or {}
        if not isinstance(usage,dict):usage={}
        def count(key):
            v=usage.get(key)
            return v if isinstance(v,int) and 0<=v<=100000000 else None
        return {"response":content,"eval_count":count("completion_tokens"),"prompt_eval_count":count("prompt_tokens"),"done_reason":"length" if choice.get("finish_reason")=="length" else choice.get("finish_reason"),"provider":self.provider}

class InferenceRouter:
    """Cloud credentials exist only within one in-memory evaluation task."""
    def __init__(self, cloud: CloudClient):
        self.cloud=cloud
        self.local=None
    async def generate(self,name,prompt,**kwargs):
        if is_cloud(name):
            return await self.cloud.generate(name,prompt,**kwargs)
        if self.local is None:self.local=OllamaClient()
        return await self.local.generate(name,prompt,**kwargs)
    async def unload(self):
        if self.local is not None:await self.local.unload()
    def close(self):
        self.cloud.clear()
