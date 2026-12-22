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
    description="Unified fitness analytics & AI recovery backend integrating Hevy, cardio, Simple Weight Tracker, and Huawei Health.",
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


# Try multiple locations for web files
web_dir = os.getenv("VITALX_WEB_DIR")
if not web_dir:
    # On Vercel, files are structured differently
    # The function runs from the api directory, but web files are at root level
    base = Path(__file__).resolve()
    
    # Try various paths
    candidates = [
        Path("/vercel/path0/apps/web/dist"),  # Vercel structure
        Path("/var/task/apps/web/dist"),  # Alternative serverless structure
        base.parent.parent.parent / "apps" / "web" / "dist",  # Monorepo from api/app/main.py
        base.parent.parent.parent.parent / "apps" / "web" / "dist",  # One more level up
        Path.cwd() / "apps" / "web" / "dist",  # From current working directory
    ]
    
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir() and (candidate / "index.html").exists():
            web_dir = str(candidate)
            print(f"[VitalX] ✅ Found web UI at: {web_dir}")
            break
    
    if not web_dir:
        print(f"[VitalX] ⚠️  Could not find web UI. Checked paths:")
        print(f"  - CWD: {Path.cwd()}")
        print(f"  - __file__: {base}")
        for candidate in candidates:
            print(f"  - {candidate} (exists: {candidate.exists()})")

if web_dir and Path(web_dir).is_dir():
    app.mount("/", StaticFiles(directory=web_dir, html=True), name="dashboard")
    print(f"[VitalX] 🚀 Serving web dashboard from: {web_dir}")
else:
    print(f"[VitalX] ⚠️  Running in API-only mode (no web UI)")
