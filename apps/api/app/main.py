from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import ai, connectors, dashboard, mobile_sync
from app.seed import ensure_connectors, seed_demo_data
from app.services.sync_scheduler import scheduler_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_connectors(db)
        if not settings.serverless and os.getenv("VITALX_SEED_DEMO", "1") == "1":
            seed_demo_data(db, force=False)
    finally:
        db.close()
    task = None if settings.serverless else asyncio.create_task(scheduler_loop())
    try:
        yield
    finally:
        if task:
            task.cancel()


app = FastAPI(
    title="VitalX API",
    description="Unified fitness analytics & AI recovery backend integrating Hevy, Strava, Simple Weight Tracker, and Huawei Health.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(connectors.router)
app.include_router(ai.router)
app.include_router(mobile_sync.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "vitalx-api"}


web_dir = os.getenv("VITALX_WEB_DIR")
if web_dir and Path(web_dir).is_dir():
    app.mount("/", StaticFiles(directory=web_dir, html=True), name="dashboard")
