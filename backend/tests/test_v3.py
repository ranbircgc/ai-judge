import asyncio, json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.database import Base, get_db
from app.models import Evaluation, EvaluationAudit
from app.schemas import EvaluationCreate
from app.services import pipeline
from app.services.benchmarks import BY_ID, strict_match
from app.services.ollama import OllamaClient, OllamaError
from app import main

@pytest.fixture
def factory(tmp_path):
    engine=create_engine(f"sqlite:///{tmp_path/'v3.db'}",connect_args={"check_same_thread":False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)

def make_case(factory,profile="deep",reviewer="r",benchmark=False):
    probe=BY_ID["arithmetic-1"]
    with factory() as db:
        e=Evaluation(id="v3",question=probe.question if benchmark else "What is seventeen times nineteen?",generator_models=["a","b"],judge_model="j")
        e.audit=EvaluationAudit(config={"profile":profile,"reviewer_model":reviewer,"seed":42,"context_tokens":8192,"max_tokens":256,"temperature":0.1,"reference":"Reference-only secret","benchmark_id":probe.id if benchmark else None},events=[],telemetry={},comparisons=[])
        db.add(e);db.commit()

class Fake:
    calls=[]
    unstable=False
    async def generate(self,model,prompt,**kw):
        self.calls.append((model,prompt,kw))
        if model in ["a","b"]:return {"response":"323" if model=="a" else "324","eval_count":3,"eval_duration":1_000_000_000,"done_reason":"stop"}
        props=kw["json_schema"]["properties"]
        if "accuracy" in props:
            out={"accuracy":35 if '"323"' in prompt else 1,"reasoning":25,"relevance":15,"completeness":15,"clarity":10}
        elif "winner" in props:
            inputs=json.loads(prompt.split("\nChoose")[0])
            out={"winner":"FIRST" if self.unstable or inputs["first_answer"]=="323" else "SECOND","reason":"Arithmetic checked"}
        elif "supported" in props:
            out={"supported":True,"corrected_answer":"323","confidence":"HIGH","concerns":[]}
        else:out={"final_answer":"323","rationale":"Correct multiplication.","confidence":"HIGH"}
        return {"response":json.dumps(out),"eval_count":20,"load_duration":2_000_000}
    async def unload(self):pass

def test_deep_review_reference_and_objective(monkeypatch,factory):
    Fake.calls=[]
    make_case(factory,benchmark=True)
    monkeypatch.setattr(pipeline,"OllamaClient",Fake)
    asyncio.run(pipeline.run_evaluation(factory,"v3"))
    with factory() as db:
        e=db.get(Evaluation,"v3");a=e.audit
        assert e.status=="complete" and e.best_model=="a"
        assert len(a.comparisons)==1 and a.comparisons[0]["status"]=="consistent"
        assert a.review["model"]=="r" and a.review["independent"]
        assert a.objective["generators"]["a"]["status"]=="pass"
        assert a.objective["generators"]["b"]["status"]=="fail"
        assert a.objective["final"]["status"]=="pass"
        assert len(a.telemetry["calls"])==8
        assert a.events[-1]["message"]=="Final verdict"
    assert all("Reference-only secret" not in p and "Known benchmark target" not in p for m,p,k in Fake.calls if m in ["a","b"])
    assert any(m=="r" and "Reference-only secret" in p for m,p,k in Fake.calls)

def test_unstable_pair_abstains(monkeypatch,factory):
    class Unstable(Fake):unstable=True
    make_case(factory)
    monkeypatch.setattr(pipeline,"OllamaClient",Unstable)
    asyncio.run(pipeline.run_evaluation(factory,"v3"))
    with factory() as db:
        e=db.get(Evaluation,"v3")
        assert e.status=="complete" and e.best_model is None
        assert e.confidence=="MEDIUM"
        assert e.audit.comparisons[0]["status"]=="unstable"

def test_fast_mode_no_review(monkeypatch,factory):
    Fake.calls=[]
    make_case(factory,"fast",None)
    monkeypatch.setattr(pipeline,"OllamaClient",Fake)
    asyncio.run(pipeline.run_evaluation(factory,"v3"))
    with factory() as db:
        e=db.get(Evaluation,"v3")
        assert e.status=="complete" and e.audit.review is None and e.confidence=="MEDIUM"
        assert len(e.audit.telemetry["calls"])==5
    assert all(k.get("think") is False for m,p,k in Fake.calls if m in ["a","b"])

def test_objective_check_exact_not_contains():
    probe=BY_ID["arithmetic-1"]
    assert strict_match("323",probe)["status"]=="pass"
    assert strict_match("323.0",probe)["status"]=="pass"
    assert strict_match("The answer is 323",probe)["status"]=="fail"
    assert strict_match("NaN",probe)["status"]=="fail"
    assert strict_match("323 + 1",probe)["status"]=="fail"
    assert strict_match("3_23",probe)["status"]=="fail"
    assert strict_match(None,probe)["status"]=="unscored"
    assert strict_match("no",BY_ID["logic-1"])["status"]=="pass"

def test_pairwise_no_false_winner():
    assert pipeline.pairwise_champion(["A","B","C"],[
        {"a":"A","b":"B","status":"consistent","winner":"A"},
        {"a":"A","b":"C","status":"consistent","winner":"C"},
        {"a":"B","b":"C","status":"consistent","winner":"B"}]) is None
    assert pipeline.pairwise_champion(["A","B"],[]) is None

def test_advanced_config_validation():
    base=dict(question="Hello",generator_models=["a","b"],judge_model="j")
    for changes in [{"profile":"deep","generator_models":["a"]},{"profile":"deep","generator_models":["a","b","c","d","e"]},{"reviewer_model":"j"},{"profile":"fast","reviewer_model":"r"},{"context_tokens":4096,"max_tokens":4096}]:
        with pytest.raises(ValidationError):EvaluationCreate(**(base|changes))

def test_context_rejection_before_network():
    c=OllamaClient()
    with pytest.raises(OllamaError,match="context budget"):
        asyncio.run(c.generate("dummy","x"*5000,max_tokens=256,context_tokens=4096))

def test_api_cancel_preserves_case_and_catalog(monkeypatch,factory):
    engine=factory.kw["bind"]
    monkeypatch.setattr(main,"engine",engine);monkeypatch.setattr(main,"SessionLocal",factory)
    def db_override():
        with factory() as db:yield db
    main.app.dependency_overrides[get_db]=db_override
    class Local:
        async def local_model_names(self):return {"a","b","j","r"}
    async def slow(*args):await asyncio.sleep(60)
    monkeypatch.setattr(main,"OllamaClient",Local);monkeypatch.setattr(main,"run_evaluation",slow)
    try:
        with TestClient(main.app,base_url="http://127.0.0.1:8000") as c:
            assert len(c.get("/api/v1/benchmarks/catalog").json())==8
            payload={"question":"Test question","generator_models":["a","b"],"judge_model":"j","profile":"deep","reviewer_model":"r"}
            bad=c.post("/api/v1/evaluations",json=payload|{"benchmark_id":"arithmetic-1"});assert bad.status_code==422
            result=c.post("/api/v1/evaluations",json=payload);assert result.status_code==202,result.text
            eid=result.json()["id"]
            result=c.post(f"/api/v1/evaluations/{eid}/cancel");assert result.status_code==200,result.text
            assert result.json()["status"]=="cancelled"
            assert c.get(f"/api/v1/evaluations/{eid}").json()["audit"]["events"][-1]["message"]=="Cancelled by user"
    finally:main.app.dependency_overrides.clear()

def test_exact_schema_rejects_markdown_and_retries(monkeypatch,factory):
    class Formatting(Fake):
        attempts=0
        async def generate(self,model,prompt,**kw):
            if model=="a" or model=="b":return await super().generate(model,prompt,**kw)
            if "final_answer" in kw["json_schema"]["properties"]:
                Formatting.attempts+=1
                return {"response":json.dumps({"final_answer":"_323_" if Formatting.attempts==1 else "323","rationale":"Checked","confidence":"HIGH"})}
            return await super().generate(model,prompt,**kw)
    make_case(factory,"fast",None,benchmark=True)
    monkeypatch.setattr(pipeline,"OllamaClient",Formatting)
    asyncio.run(pipeline.run_evaluation(factory,"v3"))
    with factory() as db:
        e=db.get(Evaluation,"v3")
        assert Formatting.attempts==2
        assert e.status=="complete" and e.final_answer=="323"
        assert e.audit.objective["final"]["status"]=="pass"
        attempts=[c for c in e.audit.telemetry["calls"] if c["role"]=="synthesis"]
        assert [a["status"] for a in attempts]==["error","valid"]
        assert [a["seed"] for a in attempts]==[42,43]


def test_out_of_range_rubric_retried_and_usage_retained(monkeypatch,factory):
    class BadRubric(Fake):
        attempts=0
        async def generate(self,model,prompt,**kw):
            if model=="j" and "accuracy" in kw["json_schema"]["properties"] and self.attempts==0:
                self.attempts+=1
                return {"response":json.dumps({"accuracy":999,"reasoning":25,"relevance":15,"completeness":15,"clarity":10}),"prompt_eval_count":20,"eval_count":10}
            return await super().generate(model,prompt,**kw)
    make_case(factory,"fast",None,benchmark=True)
    monkeypatch.setattr(pipeline,"OllamaClient",BadRubric)
    asyncio.run(pipeline.run_evaluation(factory,"v3"))
    with factory() as db:
        e=db.get(Evaluation,"v3");assert e.status=="complete"
        telemetry=e.audit.telemetry
        calls=[c for c in telemetry["calls"] if c["role"]=="rubric"]
        assert calls[0]["status"]=="error" and calls[0]["eval_count"]==10
        assert calls[1]["status"]=="valid"
        assert telemetry["adjudication"]["winner"]=="a"
        assert telemetry["usage"]["reported_output_tokens"]>=10
