from __future__ import annotations
import os,json,secrets,time,logging,gzip
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime,timezone,timedelta
from fastapi import FastAPI, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from .contracts import SearchRequest,ActionRequest,EventRequest
from .retrieval import HybridIndex
from .decision import make_decision
from .store import Ledger,Conflict,Missing
from .ontology import POLICY_VERSION
ROOT=Path(__file__).resolve().parent.parent
log=logging.getLogger("commercegraph")
def read_artifact(path: Path):
    """Read generated JSON or the repository's bundled, compressed research artifact."""
    if path.suffix == ".gz":
        with gzip.open(path,"rt",encoding="utf-8") as fh:return json.load(fh)
    return json.loads(path.read_text(encoding="utf-8"))
def build_app(catalog_path=None,db_path=None, mode=None, keys=None):
    mode=mode or os.getenv("CG_MODE","demo")
    keys=keys if keys is not None else json.loads(os.getenv("CG_TENANT_KEYS","{}"))
    if mode not in {"demo","production"}: raise RuntimeError("CG_MODE must be demo or production")
    if mode=="production" and (not keys or not all(isinstance(k,str) and len(k)>=32 and isinstance(v,str) and v for k,v in keys.items())): raise RuntimeError("Production requires tenant API keys of at least 32 characters")
    configured=catalog_path or os.getenv("CG_CATALOG")
    generated=ROOT/"data/artifacts/catalog.json"
    catalog_path=Path(configured) if configured else (generated if generated.exists() else ROOT/"data/demo/catalog.json.gz")
    db_path=db_path or os.getenv("CG_DB",str(ROOT/"data/runtime/ledger.sqlite3"))
    @asynccontextmanager
    async def lifespan(app):
        data=read_artifact(catalog_path) if catalog_path.exists() else {"products":[],"manifest":{"status":"missing","message":"Run the UCI data pipeline."}}
        app.state.index=HybridIndex(data["products"]);app.state.manifest=data["manifest"];app.state.ledger=Ledger(db_path)
        app.state.products={p["id"]:p for p in data["products"]}
        rec_path=catalog_path.parent/("recommendations.json.gz" if catalog_path.suffix==".gz" else "recommendations.json")
        app.state.rec=read_artifact(rec_path) if rec_path.exists() else {"neighbors":{},"popularity":[],"manifest":{}}
        yield
    app=FastAPI(title="CommerceGraph AI",version="0.1.0",lifespan=lifespan,docs_url="/docs" if mode=="demo" else None,redoc_url=None)
    def tenant(authorization:str|None=Header(None)):
        if mode=="demo":return "local-demo"
        if not authorization or not authorization.startswith("Bearer "):raise HTTPException(401,"Invalid credentials")
        given=authorization.removeprefix("Bearer ")
        for key,value in keys.items():
            if secrets.compare_digest(given,key):return value
        raise HTTPException(401,"Invalid credentials")
    @app.middleware("http")
    async def headers(request:Request,call_next):
        start=time.perf_counter()
        if request.method in {"POST","PUT","PATCH"}:
            length=request.headers.get("content-length")
            if length and (not length.isdigit() or int(length)>32768):return JSONResponse({"detail":"Request too large"},413)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff";response.headers["Referrer-Policy"]="no-referrer";response.headers["X-Frame-Options"]="DENY"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        response.headers["X-Response-Time-Ms"]=f"{(time.perf_counter()-start)*1000:.2f}"
        return response
    @app.exception_handler(Conflict)
    async def conflict(req,exc):return JSONResponse({"detail":str(exc)},409)
    @app.exception_handler(Missing)
    async def missing(req,exc):return JSONResponse({"detail":str(exc)},404)
    @app.get("/health")
    def health():return {"status":"ok","mode":mode}
    @app.get("/ready")
    def ready():
        return JSONResponse({"ready":bool(app.state.index.products)},200 if app.state.index.products else 503)
    @app.get("/api/v1/manifest")
    def manifest(t=Depends(tenant)):return {**app.state.manifest,"mode":mode,"product_count":len(app.state.index.products)}
    @app.post("/api/v1/search")
    def search(req:SearchRequest,t=Depends(tenant)):
        if not app.state.index.products:raise HTTPException(503,"Catalog not prepared")
        return app.state.ledger.save_decision(t,make_decision(app.state.index,req))
    @app.get("/api/v1/decisions")
    def decisions(limit:int=Query(20,ge=1,le=100),t=Depends(tenant)):return app.state.ledger.list(t,limit)
    @app.get("/api/v1/decisions/{id}")
    def decision(id:str,t=Depends(tenant)):return app.state.ledger.read(t,id)
    @app.get("/api/v1/recommendations/{product_id}")
    def recommend(product_id:str,limit:int=Query(5,ge=1,le=20),t=Depends(tenant)):
        if product_id not in app.state.products:raise HTTPException(404,"Unknown product")
        if not app.state.rec["manifest"]:raise HTTPException(503,"Recommendation artifact not prepared")
        results=[]
        for item in app.state.rec["neighbors"].get(product_id,[]):
            p=app.state.products.get(item["product_id"])
            if p:results.append({"product":p,"score":item["score"],"joint_baskets":item["joint_baskets"],"evidence":"training-period basket co-occurrence"})
            if len(results)==limit:break
        return {"product_id":product_id,"results":results,"manifest":app.state.rec["manifest"],"note":"Historical complementary-item suggestions, not a verified compatibility or stock claim."}
    @app.get("/api/v1/metrics")
    def metrics(t=Depends(tenant)):return app.state.ledger.metrics(t)
    @app.post("/api/v1/actions")
    def action(req:ActionRequest,t=Depends(tenant)):
        d=app.state.ledger.read(t,req.decision_id)
        p=next((x for x in d["results"] if x["product"]["id"]==req.product_id),None)
        def make():
            reason="No live merchant connector or authorization; no external side effect."
            allowed=req.action=="explain" and p is not None
            return {"state":"explained" if allowed else "blocked","reason":p["ranking_reason"] if allowed else reason,"policy_version":POLICY_VERSION,"external_effect":False,"action":req.action}
        return app.state.ledger.once("actions",t,req.idempotency_key,req.model_dump(mode="json"),make)
    @app.post("/api/v1/events")
    def event(req:EventRequest,t=Depends(tenant)):
        # Demo is not an authenticated merchant source. Never mix demo feedback into training.
        d=app.state.ledger.read(t,req.decision_id)
        if not any(x["product"]["id"]==req.product_id for x in d["results"]):raise HTTPException(422,"Product was not in the recorded decision")
        created=datetime.fromisoformat(d["created_at"])
        if req.occurred_at<created or req.occurred_at>datetime.now(timezone.utc)+timedelta(minutes=2):raise HTTPException(422,"Invalid event time")
        return app.state.ledger.once("events",t,req.event_id,req.model_dump(mode="json"),lambda:{"status":"recorded_unverified","event_id":req.event_id,"eligible_for_training":False})
    app.mount("/assets",StaticFiles(directory=ROOT/"web"),name="assets")
    @app.get("/",include_in_schema=False)
    def home():return FileResponse(ROOT/"web/index.html")
    return app
app=build_app()
