import asyncio, json, uuid, re
from contextlib import asynccontextmanager
from datetime import datetime, UTC
from fastapi import Depends, FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, inspect, text
from sqlalchemy.orm import Session, selectinload
from .core.config import get_settings
from .database import Base, SessionLocal, engine, get_db
from .models import Evaluation, EvaluationAudit, ModelResponse, AppPreferences
from .schemas import EvaluationCreate, EvaluationOut, SettingsIn, CloudConnect
from .services.cloud import CloudClient, CloudError, InferenceRouter, is_cloud, public_providers
from .services.ollama import OllamaClient, OllamaError, is_local_model
from .services.pipeline import run_evaluation, log
from .services.benchmarks import BY_ID, public_catalog

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # Additive migration: existing case histories retain their original methodology.
    if "methodology_version" not in {col["name"] for col in inspect(engine).get_columns("evaluations")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE evaluations ADD COLUMN methodology_version INTEGER NOT NULL DEFAULT 1"))
    with SessionLocal() as db:
        for ev in db.query(Evaluation).filter(Evaluation.status.in_(["queued","running"])):
            ev.status, ev.stage, ev.error, ev.completed_at = "partial", "Interrupted", "Server restarted before this evaluation finished.", datetime.now(UTC).replace(tzinfo=None)
            if ev.audit: log(ev.audit,"stage","Server restarted before evaluation finished")
            for row in ev.responses:
                if row.status in {"pending","running"}: row.status, row.error = "failed", "Interrupted"
        db.commit()
    yield
    tasks = list(background_tasks.values())
    for task in tasks: task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
background_tasks: dict[str, asyncio.Task] = {}
app = FastAPI(title="AI JUDGE", version="3.2.0", lifespan=lifespan)
@app.exception_handler(RequestValidationError)
async def safe_validation_error(request, exc):
    # Pydantic's default response may echo invalid user inputs; do not return them.
    return JSONResponse(status_code=422,content={"detail":[{"loc":list(e["loc"]),"msg":e["msg"],"type":e["type"]} for e in exc.errors()]})
# The loopback API contains saved prompts and accepts provider keys. CORS alone
# does not block unsolicited requests, nor same-origin DNS rebinding.
def loopback_host(value: str) -> bool:
    match=re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?",value,re.IGNORECASE)
    return bool(match and (match.group(1) is None or 0 < int(match.group(1)) <= 65535))

def configured_origins() -> list[str]:
    origins={"http://127.0.0.1:5173","http://localhost:5173"}
    for origin in get_settings().cors_origins.split(","):
        origin=origin.strip()
        if origin.startswith("http://") and loopback_host(origin.removeprefix("http://")):
            origins.add(origin)
    return sorted(origins)

app.add_middleware(CORSMiddleware, allow_origins=configured_origins(), allow_methods=["GET","POST","PUT","DELETE","OPTIONS"], allow_headers=["Content-Type","X-AI-Judge-Key"])

@app.middleware("http")
async def local_request_guard(request, call_next):
    host=request.headers.get("host","")
    if not loopback_host(host):
        return JSONResponse(status_code=403,content={"detail":"Local loopback Host required."})
    if request.url.path.startswith("/api/"):
        origin=request.headers.get("origin")
        fetch_site=request.headers.get("sec-fetch-site","")
        allowed=origin in {*configured_origins(),"http://"+host}
        if (origin is not None and not allowed) or (fetch_site in {"cross-site","same-site"} and not allowed):
            return JSONResponse(status_code=403,content={"detail":"Untrusted browser request."},headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    return response

@app.get("/")
def root():
    return {"name": "AI JUDGE API", "ui": "http://127.0.0.1:5173/", "health": "/api/v1/health", "docs": "/docs"}

def fetch(db, eid):
    item = db.query(Evaluation).options(selectinload(Evaluation.responses),selectinload(Evaluation.audit)).filter(Evaluation.id == eid).first()
    if not item: raise HTTPException(404, "Evaluation not found")
    return item

@app.get("/api/v1/health")
async def health():
    try: models = await OllamaClient().local_model_names(); return {"status":"ok", "ollama":"connected", "models":len(models)}
    except OllamaError as e: return {"status":"degraded", "ollama":"unavailable", "detail":str(e)}

@app.get("/api/v1/models")
async def models():
    try: result = await OllamaClient().completion_models()
    except OllamaError as e: raise HTTPException(503, str(e)) from e
    # Exclude Ollama Cloud-only tags: local evaluation must never silently use remote inference.
    return [{"name":x.get("name"), "size":x.get("size"), "modified_at":x.get("modified_at"), "details":x.get("details",{})} for x in result if is_local_model(x)]
@app.post("/api/v1/models/refresh")
async def refresh_models(): return await models()
@app.get("/api/v1/models/status")
async def model_status():
    try: return {"connected":True, "models":len(await OllamaClient().local_model_names())}
    except OllamaError as e: return {"connected":False, "detail":str(e), "models":0}

@app.get("/api/v1/cloud/providers")
def cloud_providers(): return public_providers()

@app.post("/api/v1/cloud/models")
async def cloud_models(payload: CloudConnect, api_key: str | None = Header(default=None, alias="X-AI-Judge-Key")):
    client=None
    try:
        client=CloudClient(payload.provider,api_key or "")
        return await client.models()
    except CloudError as exc:
        raise HTTPException(400,str(exc)) from None
    finally:
        if client:client.clear()

@app.post("/api/v1/evaluations", response_model=EvaluationOut, status_code=202)
async def create_evaluation(payload: EvaluationCreate, db: Session = Depends(get_db), api_key: str | None = Header(default=None,alias="X-AI-Judge-Key")):
    if db.query(Evaluation).filter(Evaluation.status.in_(["queued","running"])).count() >= 32:
        raise HTTPException(429,"Queue is full. Wait for or cancel existing evaluations.")
    requested=set(payload.generator_models)|{payload.judge_model}
    if payload.reviewer_model:requested.add(payload.reviewer_model)
    cloud_requested={m for m in requested if is_cloud(m)}
    local_requested=requested-cloud_requested
    runtime=None
    if cloud_requested and not api_key:raise HTTPException(400,"Connect a cloud provider with your API key before starting the run.")
    if not cloud_requested and api_key:raise HTTPException(400,"Do not send a cloud credential for a local-only evaluation.")
    if local_requested:
        try:local_models=await OllamaClient().local_model_names()
        except OllamaError as exc:raise HTTPException(503,str(exc)) from None
        unavailable=sorted(local_requested-local_models)
        if unavailable:raise HTTPException(422,f"Local models unavailable: {', '.join(unavailable)}")
    if payload.benchmark_id:
        probe=BY_ID.get(payload.benchmark_id)
        if not probe or payload.question != probe.question:
            raise HTTPException(422,"Objective benchmark question must match the catalog exactly.")
    pref=db.get(AppPreferences,1)
    data=payload.model_dump()
    if pref:
        for k in ("temperature","max_tokens"):
            if k not in payload.model_fields_set:data[k]=getattr(pref,k)
    if data["max_tokens"] >= data["context_tokens"]-512:
        raise HTTPException(422,"Output limit must leave room for the prompt in context.")
    if len(payload.question.encode())+len(payload.reference.encode())+data["max_tokens"]+650>data["context_tokens"]:
        raise HTTPException(422,"Question/reference exceeds the conservative context budget. Increase context or reduce output length.")
    if cloud_requested:
        cloud_client=None
        try:
            cloud_client=CloudClient(payload.cloud_provider,api_key or "")
            await cloud_client.models()
            unavailable=cloud_requested-(cloud_client.catalog or set())
            if unavailable:raise CloudError("Selected cloud model unavailable: "+", ".join(sorted(unavailable)))
            runtime=InferenceRouter(cloud_client)
        except CloudError as exc:
            if cloud_client:cloud_client.clear()
            raise HTTPException(400,str(exc)) from None
    ev=Evaluation(methodology_version=4,id=f"AIJ-{uuid.uuid4().hex[:8].upper()}",question=payload.question,
                  category="Benchmark" if payload.benchmark_id else payload.category,mode=payload.mode,
                  generator_models=payload.generator_models,judge_model=payload.judge_model)
    config={k:data[k] for k in ("temperature","max_tokens","profile","reviewer_model","reference","seed","context_tokens","benchmark_id","cloud_provider")}
    ev.audit=EvaluationAudit(config=config,events=[],telemetry={},comparisons=[])
    log(ev.audit,"stage","Queued")
    db.add(ev);db.commit();db.refresh(ev)
    task=asyncio.create_task(run_evaluation(SessionLocal,ev.id,runtime=runtime) if runtime else run_evaluation(SessionLocal,ev.id))
    key=ev.id
    background_tasks[key]=task
    def completed(_):
        background_tasks.pop(key,None)
        if runtime:runtime.close()
    task.add_done_callback(completed)
    return ev

@app.post("/api/v1/evaluations/{eid}/cancel",response_model=EvaluationOut)
async def cancel_evaluation(eid: str, db: Session=Depends(get_db)):
    ev=fetch(db,eid)
    if ev.status not in {"queued","running"}:
        raise HTTPException(409,"Evaluation is no longer queued or running.")
    ev.status,ev.stage,ev.error,ev.completed_at="cancelled","Cancelled","Cancelled by user. Existing results retained.",datetime.now(UTC).replace(tzinfo=None)
    for row in ev.responses:
        if row.status in {"pending","running"}:row.status,row.error="failed","Cancelled"
    if ev.audit:log(ev.audit,"stage","Cancelled by user")
    db.commit()
    task=background_tasks.get(eid)
    if task:task.cancel()
    db.refresh(ev)
    return ev

@app.get("/api/v1/evaluations", response_model=list[EvaluationOut])
def evaluations(db: Session = Depends(get_db)):
    return db.query(Evaluation).options(selectinload(Evaluation.responses),selectinload(Evaluation.audit)).order_by(Evaluation.created_at.desc()).all()
@app.get("/api/v1/evaluations/{eid}", response_model=EvaluationOut)
def evaluation(eid: str, db: Session = Depends(get_db)): return fetch(db,eid)
@app.delete("/api/v1/evaluations/{eid}", status_code=204)
def delete_evaluation(eid: str, db: Session = Depends(get_db)):
    item = fetch(db,eid)
    if item.status in {"queued", "running"}: raise HTTPException(409,"Wait for the evaluation to finish before deleting it.")
    db.delete(item); db.commit()
@app.get("/api/v1/evaluations/{eid}/stream")
async def stream(eid: str):
    async def events():
        last = None
        while True:
            db=SessionLocal(); ev=fetch(db,eid); value={"status":ev.status,"stage":ev.stage,"error":ev.error}; db.close()
            if value != last: yield f"data: {json.dumps(value)}\n\n"; last=value
            if value["status"] in {"complete","failed","partial","cancelled"}: break
            await asyncio.sleep(1)
    return StreamingResponse(events(), media_type="text/event-stream")
@app.get("/api/v1/dashboard/stats")
def stats(db: Session = Depends(get_db)):
    total=db.query(func.count(Evaluation.id)).scalar() or 0; complete=db.query(func.count(Evaluation.id)).filter(Evaluation.status=="complete").scalar() or 0
    answers=db.query(func.count(ModelResponse.id)).filter(ModelResponse.status=="complete").scalar() or 0
    avg=db.query(func.avg(ModelResponse.duration_ms)).filter(ModelResponse.duration_ms.is_not(None)).scalar()
    return {"total_evaluations":total,"completed":complete,"completion_rate": round(complete/total*100,1) if total else None,"model_responses":answers,"average_response_ms":round(avg) if avg else None}
@app.get("/api/v1/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    items=db.query(ModelResponse).filter(ModelResponse.scores.is_not(None)).all(); groups={}
    for r in items: groups.setdefault(r.model_name,[]).append(r.scores.get("total",0))
    return sorted([{"model":m,"average_score":round(sum(v)/len(v),1),"evaluated_answers":len(v)} for m,v in groups.items()],key=lambda x:x["average_score"],reverse=True)
@app.get("/api/v1/settings")
def settings(db: Session = Depends(get_db)):
    pref = db.get(AppPreferences, 1)
    return {"temperature":pref.temperature if pref else .2,"max_tokens":pref.max_tokens if pref else 1200,"timeout":get_settings().request_timeout,"execution_mode":"sequential","ollama_url":get_settings().ollama_url}
@app.put("/api/v1/settings")
def update_settings(payload: SettingsIn, db: Session = Depends(get_db)):
    pref = db.get(AppPreferences, 1) or AppPreferences(id=1)
    pref.temperature, pref.max_tokens = payload.temperature, payload.max_tokens
    db.add(pref); db.commit()
    return payload
@app.get("/api/v1/benchmarks/catalog")
def benchmark_catalog(): return public_catalog()

@app.get("/api/v1/benchmarks")
def benchmarks(db: Session = Depends(get_db)):
    items = db.query(Evaluation).filter(Evaluation.category=="Benchmark").order_by(Evaluation.created_at.desc()).all()
    return {"items":[EvaluationOut.model_validate(item).model_dump(mode="json") for item in items], "message":"Results reflect saved local test runs."}
