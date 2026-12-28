import asyncio
import httpx
from urllib.parse import urlparse
from ..core.config import get_settings

class OllamaError(RuntimeError): pass

class OllamaClient:
    def __init__(self):
        self.settings = get_settings()
        self.warm_models = set()
        host = urlparse(self.settings.ollama_url)
        if host.scheme != "http" or host.hostname not in {"127.0.0.1", "::1", "localhost"}:
            raise OllamaError("AI Judge requires a loopback Ollama endpoint for local-only inference.")
    async def models(self):
        try:
            async with httpx.AsyncClient(timeout=5, trust_env=False) as c:
                result = await c.get(f"{self.settings.ollama_url}/api/tags")
                result.raise_for_status()
                return result.json().get("models", [])
        except (httpx.HTTPError, ValueError) as e:
            raise OllamaError(f"Ollama is unavailable at {self.settings.ollama_url}. Start it with `ollama serve`. ({e.__class__.__name__})")

    async def completion_models(self):
        """Filter local catalog via Ollama's explicit model capabilities.

        Older Ollama versions do not return capabilities; retain legacy candidates
        except known embedding families, and never use cloud manifests.
        """
        rows=[item for item in await self.models() if is_local_model(item)]
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            semaphore=asyncio.Semaphore(4)
            async def check(item):
                async with semaphore:
                    try:
                        r=await client.post(f"{self.settings.ollama_url}/api/show",json={"model":item["name"]})
                        r.raise_for_status()
                        info=r.json()
                        caps=info.get("capabilities") if isinstance(info,dict) else None
                        if isinstance(caps,list): return item if "completion" in caps else None
                    except (httpx.HTTPError, ValueError):
                        pass
                    name=item["name"].lower()
                    return None if any(f in name for f in ("embed","minilm","bge-","e5-","rerank")) else item
            results=await asyncio.gather(*(check(item) for item in rows))
        return [item for item in results if item is not None]

    async def local_model_names(self) -> set[str]:
        return {item["name"] for item in await self.completion_models()}
    async def generate(self, model: str, prompt: str, *, temperature: float = .2, max_tokens: int = 1200, json_schema: dict | None = None, system: str | None = None, seed: int = 42, context_tokens: int = 8192, keep_alive: str = "0", think: bool | None = None):
        # Use a conservative UTF-8 byte budget, reserving space for model template/output.
        # Different tokenizer families vary; reject oversized requests instead of clipping silently.
        if len(prompt.encode("utf-8")) + len((system or "").encode("utf-8")) + max_tokens + 256 > context_tokens:
            raise OllamaError(f"Prompt exceeds the conservative {context_tokens}-token context budget. Increase context or reduce candidates/output size.")
        if model not in await self.local_model_names():
            raise OllamaError(f"{model}: no longer available locally")
        payload = {"model": model, "prompt": prompt, "stream": False, "keep_alive": keep_alive, "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": context_tokens, "seed": seed}}
        if system: payload["system"] = system
        if json_schema: payload["format"] = json_schema
        # Thinking-capable local models may spend an entire short output budget
        # on hidden reasoning before emitting an answer. Disable it for structured,
        # fast or objective calls; preserve the model default in open-ended balanced/deep mode.
        if model.lower().startswith(("qwen3","deepseek-r1")) and (json_schema or think is False):
            payload["think"]=False
        if keep_alive != "0": self.warm_models.add(model)
        try:
            async with httpx.AsyncClient(timeout=self.settings.request_timeout, trust_env=False) as c:
                response = await c.post(f"{self.settings.ollama_url}/api/generate", json=payload)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data.get("response"), str) or not data["response"].strip():
                    raise OllamaError(f"{model}: empty response. Try a higher token budget or a smaller model.")
                return data
        except (httpx.HTTPError, ValueError) as e:
            raise OllamaError(f"{model}: {e}")

    async def unload(self):
        for model in list(self.warm_models):
            try:
                async with httpx.AsyncClient(timeout=4, trust_env=False) as c:
                    await c.post(f"{self.settings.ollama_url}/api/generate", json={"model":model,"keep_alive":0})
            except httpx.HTTPError:
                pass
            self.warm_models.discard(model)

def is_local_model(item: dict) -> bool:
    """Ollama Cloud manifests are tiny and conventionally use a `-cloud` tag."""
    name = (item.get("name") or "").lower()
    return bool(name) and not item.get("remote_host") and not item.get("remote_model") and "cloud" not in name.split(":")[-1] and not name.endswith("-cloud") and (item.get("size") or 0) > 1_000_000
