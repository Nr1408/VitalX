from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from api.config import settings
from api.connectors.cardio import deduplicate_cardio_activities
from api.connectors.hevy_shared import backfill_hevy_links
from api.connectors.myfitnesspal import deduplicate_nutrition_entries
from api.database import Base, SessionLocal, engine
from api.models import CardioActivity, DailyBiometric
from api.routers import ai, connectors, dashboard, mobile_sync
from api.seed import ensure_connectors, seed_demo_data
from api.services.sync_scheduler import scheduler_loop


def _ensure_schema_migrations() -> None:
    with engine.begin() as conn:
        if settings.database_url.startswith("sqlite"):
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(daily_biometrics)")).fetchall()}
            if "nap_minutes" not in cols:
                conn.execute(text("ALTER TABLE daily_biometrics ADD COLUMN nap_minutes FLOAT"))
        else:
            conn.execute(text("ALTER TABLE daily_biometrics ADD COLUMN IF NOT EXISTS nap_minutes DOUBLE PRECISION"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_schema_migrations()
    db = SessionLocal()
    try:
        ensure_connectors(db)
        deduplicate_nutrition_entries(db)
        # Remove broken legacy rows created under generic "Health Connect Activity" before origin-scoped aggregation
        stale_cardio = (
            db.query(CardioActivity)
            .filter(
                CardioActivity.name == "Health Connect Activity",
                CardioActivity.external_id.like("hc-%"),
            )
            .all()
        )
        if stale_cardio:
            for row in stale_cardio:
                db.delete(row)
            db.commit()
        deduplicate_cardio_activities(db)
        # Clear awake-only estimated resting HR on incomplete pre-sleep stub rows
        stub_rows = (
            db.query(DailyBiometric)
            .filter(
                DailyBiometric.sleep_hours.is_(None),
                DailyBiometric.hrv_ms.is_(None),
                DailyBiometric.sleep_score.is_(None),
                DailyBiometric.resting_hr.isnot(None),
            )
            .all()
        )
        if stub_rows:
            for row in stub_rows:
                row.resting_hr = None
            db.commit()
        try:
            backfill_hevy_links(db)
        except Exception:
            pass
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
    base = Path(__file__).resolve()
    
    # Primary: check if web files are in the same directory as the API (copied by build.sh)
    candidates = [
        base.parent / "web",  # apps/api/app/web (sibling to main.py)
        base.parent.parent / "web",  # apps/api/web
        base.parent.parent.parent / "web" / "dist",  # apps/web/dist
        Path.cwd() / "apps" / "web" / "dist",
        Path("/vercel/path0/apps/web/dist"),
    ]
    
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir() and (candidate / "index.html").exists():
            web_dir = str(candidate)
            print(f"[VitalX] ✅ Found web UI at: {web_dir}")
            break
    
    if not web_dir:
        print(f"[VitalX] ⚠️  Could not find web UI. Checked:")
        print(f"  CWD: {Path.cwd()}")
        for candidate in candidates:
            print(f"  - {candidate} (exists: {candidate.exists()})")

if web_dir and Path(web_dir).is_dir():
    app.mount("/", StaticFiles(directory=web_dir, html=True), name="dashboard")
    print(f"[VitalX] 🚀 Serving web dashboard")
else:
    print(f"[VitalX] ⚠️  API-only mode")
