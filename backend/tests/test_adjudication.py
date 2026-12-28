"""Research-derived regression fixtures: evidence beats subjective preference."""
import asyncio, json
from types import SimpleNamespace
import httpx
from app.services.adjudication import adjudicate, usage_summary
from app.services.ollama import OllamaClient


def row(name, score, ident):
    return SimpleNamespace(model_name=name, scores={"total":score}, answer_id=ident)


def decision(ranked, **overrides):
    defaults=dict(expected_count=2,profile="balanced",judge="j",reviewer="r",pairs=[],objective=None,calls=[])
    return adjudicate(ranked, **(defaults|overrides))


def test_exact_target_overrides_a_wrong_subjective_winner():
    # Simulates a verbose or instruction-injected wrong response being rewarded by a weak judge.
    ranked=[row("wrong",98,"A"),row("correct",52,"B")]
    result=decision(ranked,objective={"generators":{"wrong":{"status":"fail"},"correct":{"status":"pass"}}})
    assert result["winner"]=="correct" and result["rubric_winner"]=="wrong"
    assert result["judge_preference_check"]=="fail" and result["basis"]=="exact_benchmark"
    assert any("failed" in flag for flag in result["flags"])


def test_multiple_passes_or_no_passes_never_claim_exact_winner():
    for status in ("pass","fail"):
        result=decision([row("a",95,"A"),row("b",50,"B")],objective={"generators":{"a":{"status":status},"b":{"status":status}}})
        assert result["winner"] is None
    result=decision([row("a",95,"A"),row("b",50,"B")],objective={"generators":{"a":{"status":"pass"},"b":{"status":"unscored"}}})
    assert result["winner"] is None


def test_close_rubric_margin_and_missing_or_truncated_response_abstain():
    assert decision([row("a",95,"A"),row("b",92,"B")])["winner"] is None
    assert decision([row("a",95,"A"),row("b",91.99,"B")])["winner"]=="a"
    assert decision([row("a",95,"A"),row("b",50,"B")],expected_count=3)["winner"] is None
    assert decision([row("a",95,"A"),row("b",50,"B")],calls=[{"role":"generation","truncated":True}])["winner"] is None


def test_rubric_pair_disagreement_and_self_preference_flagged():
    result=decision([row("j",95,"A"),row("b",70,"B")],profile="deep",reviewer="b",pairs=[{"a":"A","b":"B","status":"consistent","winner":"B"}])
    assert result["winner"] is None and result["pairwise_winner"]=="b"
    assert len(result["flags"])==3


def test_usage_missing_and_zero_distinct():
    s=usage_summary([{"status":"valid","prompt_eval_count":12,"eval_count":0,"wall_ms":20},{"status":"error","eval_count":5,"wall_ms":100},{"status":"error"}])
    assert s=={"calls":3,"valid_calls":1,"reported_input_tokens":12,"reported_output_tokens":5,"input_missing":2,"output_missing":1,"wall_ms":120}


def test_model_registry_filters_embedding_and_cloud_using_actual_capabilities(monkeypatch):
    rows=[{"name":n,"size":1_000_001} for n in ("normal","vector-model","remote-cloud","all-minilm:22m","legacy-chat")]
    caps={"normal":["completion","tools"],"vector-model":["embedding"],"all-minilm:22m":None,"legacy-chat":None}
    seen=[]
    def handler(request):
        if request.url.path=="/api/tags":return httpx.Response(200,json={"models":rows})
        name=json.loads(request.content)["model"];seen.append(name)
        return httpx.Response(200,json={"capabilities":caps[name]})
    original=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda *a,**kw:original(*a,transport=httpx.MockTransport(handler),**kw))
    assert asyncio.run(OllamaClient().local_model_names())=={"normal","legacy-chat"}
    assert "remote-cloud" not in seen
