"""API and dashboard: uvicorn backend.main:app  ->  http://localhost:8000"""
import os, json, pathlib
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select, func
from backend import db; from pipeline.run import run as run_all, PROGRESS
import threading, datetime as dt
def refresh(): m=run_all(); db.sync(); return m
def start():
    if not PROGRESS['running']: threading.Thread(target=refresh,daemon=True).start()
ROOT=pathlib.Path(__file__).resolve().parents[1]
@asynccontextmanager
async def life(app):
    db.init(); s=None
    if os.getenv("ENABLE_SCHEDULER")=="1":
        from apscheduler.schedulers.background import BackgroundScheduler
        s=BackgroundScheduler(); s.add_job(refresh,"cron",hour=int(os.getenv("REFRESH_HOUR","6")),minute=17); s.start()
    full=json.loads((ROOT/"data/meta.json").read_text()).get("last_full_run")
    stale=not full or dt.datetime.fromisoformat(full.replace("Z","+00:00")).astimezone().date()<dt.date.today()
    if os.getenv("AUTO_RUN")=="1" and stale: start()
    yield
    if s: s.shutdown(wait=False)
app=FastAPI(title="US transportation careers",lifespan=life)
@app.get("/")
def home(): return FileResponse(ROOT/"web/index.html")
@app.get("/data/{name}.json")
def data(name:str):
    if name in("jobs","employers","states","leads","meta"): return FileResponse(ROOT/"data"/f"{name}.json")
    raise HTTPException(404)
@app.get("/api/health")
def health():
    r=json.loads((ROOT/"data/meta.json").read_text())
    with db.engine.connect() as cx:
        by=dict(cx.execute(select(db.employers.c.search_status,func.count()).group_by(db.employers.c.search_status)).all())
    return dict(ok=True,progress=PROGRESS,scheduler=os.getenv("ENABLE_SCHEDULER")=="1",last_refresh={k:r.get(k) for k in('last_run','checked','failed','new','closed')},employers=by)
@app.post("/api/refresh")
def refresh_now(request:Request):
    if request.client.host not in("127.0.0.1","::1","testclient") and os.getenv("ALLOW_REMOTE_REFRESH")!="1": raise HTTPException(403,"Refresh is limited to this computer")
    start(); return dict(started=True)
