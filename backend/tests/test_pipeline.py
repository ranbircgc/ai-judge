import asyncio, json
from types import SimpleNamespace
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from pydantic import ValidationError
from app.database import Base
from app.models import Evaluation
from app.schemas import EvaluationCreate
from app.services import pipeline
from app.services.ollama import is_local_model, OllamaError

@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path/'test.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)

def prepare(factory):
    with factory() as db:
        db.add(Evaluation(id="test",question="What is 7 times 8?",generator_models=["a","b"],judge_model="j"))
        db.commit()

class Fake:
    async def generate(self, model,prompt,**kw):
        if model=="a": return {"response":"56","eval_count":2}
        if model=="b": return {"response":"54","eval_count":2}
        schema=kw["json_schema"]
        if "accuracy" in schema["properties"]:
            data=dict(accuracy=35 if '"56"' in prompt else 0,reasoning=20,relevance=15,completeness=15,clarity=10,strengths=["Direct"],weaknesses=[])
        elif "supported" in schema["properties"]:
            data=dict(supported=True,corrected_answer="56",concerns=[],confidence="HIGH")
        else: data=dict(final_answer="56",rationale="Correct multiplication",confidence="HIGH")
        return {"response":json.dumps(data)}

def test_success_uses_real_scores_and_persists_blind_mapping(monkeypatch,session_factory):
    prepare(session_factory)
    monkeypatch.setattr(pipeline,"OllamaClient",Fake)
    asyncio.run(pipeline.run_evaluation(session_factory,"test",.2,256))
    with session_factory() as db:
        ev=db.get(Evaluation,"test")
        assert ev.status=="complete"
        assert ev.final_answer=="56" and ev.best_model=="a"
        assert {r.answer_id for r in ev.responses}=={"A","B"}
        assert {r.model_name:r.scores["total"] for r in ev.responses}=={"a":95,"b":60}

class MissingScore(Fake):
    async def generate(self,model,prompt,**kw):
        if model=="j" and "accuracy" in kw["json_schema"]["properties"]: return {"response":"{}"}
        return await super().generate(model,prompt,**kw)

def test_missing_scores_never_create_fake_winner(monkeypatch,session_factory):
    prepare(session_factory);monkeypatch.setattr(pipeline,"OllamaClient",MissingScore)
    asyncio.run(pipeline.run_evaluation(session_factory,"test",.2,256))
    with session_factory() as db:
        ev=db.get(Evaluation,"test")
        assert ev.status=="partial" and ev.best_model is None and ev.final_answer is None
        assert all(r.content and r.scores is None for r in ev.responses)

class FailedGenerator(Fake):
    async def generate(self,model,prompt,**kw):
        if model=="b": raise OllamaError("Unavailable")
        return await super().generate(model,prompt,**kw)

def test_generator_failure_preserves_valid_partial(monkeypatch,session_factory):
    prepare(session_factory);monkeypatch.setattr(pipeline,"OllamaClient",FailedGenerator)
    asyncio.run(pipeline.run_evaluation(session_factory,"test",.2,256))
    with session_factory() as db:
        ev=db.get(Evaluation,"test")
        assert ev.status=="partial" and ev.final_answer=="56" and ev.best_model is None
        assert any(r.status=="failed" for r in ev.responses)

def test_input_rejects_unsupported_modes_and_duplicate_models():
    for payload in [dict(question="   ",generator_models=["a"],judge_model="j"),dict(question="Hello",generator_models=["a","a"],judge_model="j"),dict(question="Hello",generator_models=["a"],judge_model="j",mode="online")]:
        with pytest.raises(ValidationError): EvaluationCreate(**payload)

def test_nonfinite_scores_rejected_and_caps_clamped():
    with pytest.raises(ValueError): pipeline.Rubric(accuracy=float("inf"),reasoning=1,relevance=1,completeness=1,clarity=1).scores()
    score=pipeline.Rubric(accuracy=100,reasoning=-2,relevance=15,completeness=15,clarity=10).scores()
    assert score["accuracy"]==35 and score["reasoning"]==0 and score["total"]==75

def test_cloud_models_excluded():
    assert is_local_model({"name":"qwen3:1.7b","size":1000000000})
    assert not is_local_model({"name":"qwen:cloud","size":1000000000})
    assert not is_local_model({"name":"qwen","size":0})
