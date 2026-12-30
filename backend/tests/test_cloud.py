"""Cloud integration tests use HTTP mocks only; no provider keys or billable calls."""
import asyncio
import json
import time
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from pydantic import ValidationError
from app import main
from app.database import Base,get_db
from app.schemas import EvaluationCreate
from app.services import cloud
from app.services.cloud import CloudClient, CloudError, InferenceRouter, cloud_name, parse_cloud
from app.services.ollama import OllamaError

KEY="test-only-cloud-key"
A=cloud_name("groq","mock-generator")
J=cloud_name("groq","mock-judge")
R=cloud_name("groq","mock-reviewer")

def payload(**changes):
    return {"question":"What is seven times eight?","generator_models":[A],"judge_model":J,"mode":"cloud","cloud_provider":"groq","cloud_consent":True,"profile":"balanced","reviewer_model":R,"max_tokens":256,**changes}

def install_transport(monkeypatch, handler):
    original=httpx.AsyncClient
    monkeypatch.setattr(cloud.httpx,"AsyncClient",lambda *a,**k:original(*a,transport=httpx.MockTransport(handler),**k))

def catalog():
    return {"data":[{"id":"mock-generator"},{"id":"mock-judge"},{"id":"mock-reviewer"},{"id":"whisper-audio"}]}

def reply(request):
    b=json.loads(request.content)
    instruction=b["messages"][0]["content"]
    if "JSON schema: " not in instruction:
        content="56"
    else:
        schema=json.loads(instruction.split("JSON schema: ",1)[1])
        props=schema["properties"]
        if "accuracy" in props:out={"accuracy":35,"reasoning":25,"relevance":15,"completeness":15,"clarity":10}
        elif "winner" in props:out={"winner":"TIE","reason":"Both correct"}
        elif "supported" in props:out={"supported":True,"corrected_answer":"56","confidence":"HIGH","concerns":[]}
        else:out={"final_answer":"56","rationale":"Correct multiplication","confidence":"HIGH"}
        content=json.dumps(out)
    return {"choices":[{"message":{"content":content},"finish_reason":"stop"}],"usage":{"prompt_tokens":16,"completion_tokens":8}}

def test_mode_consent_provider_and_model_validation():
    for changes in [{"cloud_consent":False},{"mode":"offline"},{"cloud_provider":"openai"},{"mode":"hybrid"},{"generator_models":["cloud:evil:bad"]}]:
        with pytest.raises(ValidationError):EvaluationCreate(**payload(**changes))
    with pytest.raises(ValidationError):EvaluationCreate(question="Hello",generator_models=["local"],judge_model="local",mode="cloud",cloud_consent=True,cloud_provider="groq")
    assert EvaluationCreate(**payload()).mode=="cloud"
    assert EvaluationCreate(**payload(generator_models=["local",A],mode="hybrid")).mode=="hybrid"
    assert parse_cloud("cloud:openrouter:vendor/model:free")==("openrouter","vendor/model:free")
    with pytest.raises(CloudError):parse_cloud("cloud:groq:https://evil.example")

@pytest.mark.parametrize("provider",["groq","openrouter","gemini","openai"])
def test_provider_catalog_generation_endpoints(monkeypatch,provider):
    seen=[]
    def handler(req):
        seen.append(req)
        assert req.url.scheme=="https"
        if req.url.host=="generativelanguage.googleapis.com" and req.url.path=="/v1beta/models":
            assert req.headers["x-goog-api-key"]==KEY
            return httpx.Response(200,json={"models":[{"name":"models/mock-generator","displayName":"Mock","supportedGenerationMethods":["generateContent"]},{"name":"models/embed-model","supportedGenerationMethods":["embedContent"]}]})
        assert req.headers["authorization"]=="Bearer "+KEY
        if req.url.path.endswith("/key"):return httpx.Response(200,json={"data":{}})
        if req.method=="GET":return httpx.Response(200,json=catalog())
        return httpx.Response(200,json=reply(req))
    install_transport(monkeypatch,handler)
    async def run():
        client=CloudClient(provider,KEY)
        models=await client.models()
        assert cloud_name(provider,"mock-generator") in {m["name"] for m in models}
        assert all("whisper" not in m["name"] and "embed-model" not in m["name"] for m in models)
        result=await client.generate(cloud_name(provider,"mock-generator"),"Calculate 7*8",max_tokens=128)
        assert result["response"]=="56" and result["provider"]==provider
        assert seen[-1].url.path.endswith("/chat/completions")
        body=json.loads(seen[-1].content)
        assert body["max_completion_tokens" if provider in {"groq","openai"} else "max_tokens"]==128
        client.clear()
        with pytest.raises(CloudError): await client.generate(cloud_name(provider,"mock-generator"),"Hi")
    asyncio.run(run())

def test_format_fallback_and_no_auth_retry(monkeypatch):
    calls=[]
    def handler(req):
        calls.append(json.loads(req.content))
        if len(calls)==1:return httpx.Response(400,json={"error":{"message":"response_format json_object unsupported"}})
        return httpx.Response(200,json=reply(req))
    install_transport(monkeypatch,handler)
    client=CloudClient("groq",KEY)
    result=asyncio.run(client.generate(J,"Judge",json_schema={"properties":{"accuracy":{}}}))
    assert result["response"] and len(calls)==2 and "response_format" not in calls[-1]
    # Validate error sanitization without touching any real endpoint.
    # The mock intentionally echoes the fake credential.
    err=client._status_error(401)
    assert KEY not in str(err) and err.non_retryable

@pytest.fixture
def api(monkeypatch,tmp_path):
    engine=create_engine(f"sqlite:///{tmp_path/'cloud.db'}",connect_args={"check_same_thread":False})
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine)
    monkeypatch.setattr(main,"engine",engine);monkeypatch.setattr(main,"SessionLocal",factory)
    def override():
        with factory() as db:yield db
    main.app.dependency_overrides[get_db]=override
    try:
        with TestClient(main.app,base_url="http://127.0.0.1:8000") as client:yield client,tmp_path
    finally:main.app.dependency_overrides.clear()

def wait_case(client,eid):
    end=time.monotonic()+4
    while time.monotonic()<end:
        result=client.get(f"/api/v1/evaluations/{eid}").json()
        if result["status"] not in {"queued","running"}:return result
        time.sleep(.04)
    raise AssertionError("Mock evaluation did not finish")

def test_cloud_only_without_ollama_full_run_and_no_key_persistence(monkeypatch,api):
    seen=[]
    def handler(req):
        seen.append(req)
        assert req.headers["authorization"]=="Bearer "+KEY
        if req.method=="GET":return httpx.Response(200,json=catalog())
        return httpx.Response(200,json=reply(req))
    install_transport(monkeypatch,handler)
    class ForbiddenLocal:
        def __init__(self):raise AssertionError("Cloud-only must not use Ollama")
    monkeypatch.setattr(main,"OllamaClient",ForbiddenLocal);monkeypatch.setattr(cloud,"OllamaClient",ForbiddenLocal)
    client,tmp_path=api
    headers={"X-AI-Judge-Key":KEY}
    result=client.post("/api/v1/cloud/models",json={"provider":"groq"},headers=headers)
    assert result.status_code==200 and len(result.json())==3
    rejected=client.post("/api/v1/evaluations",json=payload(cloud_consent=False),headers=headers)
    assert rejected.status_code==422 and KEY not in rejected.text
    rejected=client.post("/api/v1/evaluations",json=payload())
    assert rejected.status_code==400
    result=client.post("/api/v1/evaluations",json=payload(),headers=headers)
    assert result.status_code==202,result.text
    e=wait_case(client,result.json()["id"])
    assert e["status"]=="complete",e
    assert e["final_answer"]=="56" and e["mode"]=="cloud"
    assert e["audit"]["config"]["cloud_provider"]=="groq"
    assert e["audit"]["review"]["model"]==R
    assert all(x["provider"]=="groq" for x in e["audit"]["telemetry"]["calls"])
    assert KEY not in json.dumps(e)
    assert KEY.encode() not in (tmp_path/"cloud.db").read_bytes()
    assert all(KEY not in str(req.url) and KEY.encode() not in req.content for req in seen)

def test_hybrid_local_and_cloud_model_routes(monkeypatch,api):
    prompts=[]
    def handler(req):
        if req.method=="GET":return httpx.Response(200,json=catalog())
        prompts.append(json.loads(req.content))
        return httpx.Response(200,json=reply(req))
    install_transport(monkeypatch,handler)
    calls=[]
    class Local:
        async def local_model_names(self):return {"local"}
        async def generate(self,name,prompt,**kw):
            calls.append((name,prompt))
            return {"response":"56","eval_count":2}
        async def unload(self):pass
    monkeypatch.setattr(main,"OllamaClient",Local);monkeypatch.setattr(cloud,"OllamaClient",Local)
    client,_=api
    result=client.post("/api/v1/evaluations",json=payload(generator_models=["local",A],mode="hybrid",profile="deep",reference="reference only for judge"),headers={"X-AI-Judge-Key":KEY})
    assert result.status_code==202,result.text
    e=wait_case(client,result.json()["id"])
    assert e["status"]=="complete" and e["mode"]=="hybrid",e
    assert len(e["audit"]["comparisons"])==1
    assert e["audit"]["comparisons"][0]["status"]=="tie"
    assert calls==[("local","What is seven times eight?")]
    raw_generator=next(x for x in prompts if x["model"]=="mock-generator")
    assert "reference only" not in json.dumps(raw_generator)
    assert e["audit"]["config"]["reference"]=="reference only for judge"

def test_bad_provider_error_no_key_echo(monkeypatch,api):
    calls=[]
    def handler(req):
        calls.append(req)
        return httpx.Response(401,json={"error":{"message":"Rejected "+KEY}})
    install_transport(monkeypatch,handler)
    client,_=api
    result=client.post("/api/v1/cloud/models",json={"provider":"groq"},headers={"X-AI-Judge-Key":KEY})
    assert result.status_code==400 and "key rejected" in result.text
    assert KEY not in result.text
    assert len(calls)==1
    rejected=client.post("/api/v1/evaluations",json=payload(cloud_consent=False,accidentally_included_key=KEY),headers={"X-AI-Judge-Key":KEY})
    assert rejected.status_code==422 and KEY not in rejected.text
    assert len(calls)==1

@pytest.mark.parametrize("status",[401,402,429])
def test_cloud_request_rejects_without_retry_and_redacts_details(monkeypatch,status):
    seen=[]
    def handler(req):
        seen.append(req)
        return httpx.Response(status,json={"error":{"message":KEY+" response_format"}})
    install_transport(monkeypatch,handler)
    client=CloudClient("groq",KEY)
    with pytest.raises(CloudError) as error:
        asyncio.run(client.generate(J,"Judge",json_schema={"type":"object"}))
    assert len(seen)==1 and KEY not in str(error.value)
    assert error.value.status_code==status and error.value.non_retryable

def test_http_redirect_is_not_followed(monkeypatch):
    seen=[]
    def handler(req):
        seen.append(req)
        return httpx.Response(302,headers={"location":"https://example.invalid/steal"})
    install_transport(monkeypatch,handler)
    with pytest.raises(CloudError):
        asyncio.run(CloudClient("groq",KEY).models())
    assert len(seen)==1 and seen[0].url.host=="api.groq.com"

def test_loopback_api_rejects_dns_rebinding_and_untrusted_browser_origin(api):
    client,_=api
    route="/api/v1/evaluations"
    for headers in [
        {"Host":"attacker.invalid:8000"},
        {"Host":"localhost.attacker.invalid"},
        {"Origin":"https://attacker.invalid"},
        {"Origin":"null"},
        {"Origin":"http://127.0.0.1:9999"},
        {"Sec-Fetch-Site":"cross-site"},
        {"Sec-Fetch-Site":"same-site"},
    ]:
        assert client.get(route,headers=headers).status_code==403,headers
        assert client.post(route,json=payload(),headers=headers).status_code==403,headers
    for headers in ({},{"Host":"localhost:5173","Origin":"http://localhost:5173"},
                    {"Origin":"http://127.0.0.1:5173","Sec-Fetch-Site":"same-site"},
                    {"Sec-Fetch-Site":"same-origin"}):
        result=client.get(route,headers=headers)
        assert result.status_code==200,headers
        assert result.json()==[]
        assert result.headers["cache-control"]=="no-store"
        assert result.headers["x-content-type-options"]=="nosniff"
    preflight=client.options(route,headers={"Origin":"http://127.0.0.1:5173","Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type,x-ai-judge-key"})
    assert preflight.status_code==200 and preflight.headers["access-control-allow-origin"]=="http://127.0.0.1:5173"
