from __future__ import annotations

import json
import hashlib
import socket
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from api.config import settings
from api.connectors.cardio import deduplicate_cardio_activities, upsert_cardio_activity
from api.connectors.hevy_shared import import_pending_hevy_links, ingest_hevy_sessions
from api.connectors.huawei_health import upsert_daily_biometrics
from api.connectors.myfitnesspal import canonical_meal_name, deduplicate_nutrition_entries, upsert_nutrition_entry
from api.connectors.weight_tracker import _upsert_weight
from api.database import get_db
from api.models import ConnectorConfig, SyncLog
from api.schemas import MobileSyncPayload, SyncScheduleUpdate
from api.services.sync_scheduler import get_schedule_config, run_full_cloud_sync, save_schedule_config


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


router = APIRouter(prefix="/api/v1/sync/mobile", tags=["mobile_sync"])


def _expected_token(db: Session) -> str:
    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "mobile_companion").first()
    if row and row.config_json:
        cfg = json.loads(row.config_json)
        if cfg.get("sync_token"):
            return str(cfg["sync_token"])
    return settings.mobile_sync_token


@router.get("/info")
def mobile_pairing_info(db: Session = Depends(get_db)):
    lan_ip = _detect_lan_ip()
    token = _expected_token(db)
    sched = get_schedule_config(db)
    return {
        "api_url": f"http://{lan_ip}:8000",
        "sync_endpoint": f"http://{lan_ip}:8000/api/v1/sync/mobile",
        "sync_token": token,
        "schedule": sched,
        "instructions": [
            "1. Gadgetbridge → Google Health Connect: already writes sleep, steps, heart rate & watch workouts automatically.",
            "2. MyFitnessPal → Google Health Connect: already connected — VitalX Mobile reads daily calories & macros automatically.",
            "3. Hevy and cardio sessions are read when their apps write them to Health Connect. Hevy links can supply set details.",
            "4. Open VitalX Mobile, enter the API URL and sync token, then grant Health Connect access in Sync.",
        ],
    }


@router.get("/schedule")
def read_sync_schedule(db: Session = Depends(get_db)):
    return get_schedule_config(db)


@router.put("/schedule")
def update_sync_schedule(payload: SyncScheduleUpdate, db: Session = Depends(get_db)):
    return save_schedule_config(db, payload.enabled, payload.slots, payload.auto_analyze_after_sync)


@router.post("/all")
async def trigger_all_sources_sync(db: Session = Depends(get_db)):
    return await run_full_cloud_sync(db, trigger_label="manual_all", auto_analyze=True)


@router.post("/debug")
async def debug_mobile_sync(
    payload: MobileSyncPayload,
    x_vitalx_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    """Debug endpoint to see what the mobile app is sending without processing it."""
    expected = _expected_token(db)
    if expected and x_vitalx_token != expected:
        raise HTTPException(status_code=401, detail="Invalid X-VitalX-Token header.")
    
    return {
        "received": {
            "device_name": payload.device_name,
            "source": payload.source,
            "biometrics_count": len(payload.biometrics) if payload.biometrics else 0,
            "weights_count": len(payload.weights),
            "nutrition_count": len(payload.nutrition),
            "cardio_count": len(payload.cardio),
            "hevy_sessions_count": len(payload.hevy_sessions),
            "hevy_sessions": [
                {
                    "title": s.title,
                    "started_at": s.started_at.isoformat(),
                    "ended_at": s.ended_at.isoformat(),
                    "workout_url": s.workout_url,
                    "record_id": s.record_id,
                }
                for s in payload.hevy_sessions
            ] if payload.hevy_sessions else [],
            "origins": payload.origins,
        }
    }


@router.post("")
async def receive_mobile_sync(
    payload: MobileSyncPayload,
    background_tasks: BackgroundTasks,
    x_vitalx_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    expected = _expected_token(db)
    if expected and x_vitalx_token != expected:
        raise HTTPException(status_code=401, detail="Invalid X-VitalX-Token header.")

    hevy_stats, pending_links = ingest_hevy_sessions(db, payload.hevy_sessions)
    if pending_links and not settings.serverless:
        background_tasks.add_task(import_pending_hevy_links, pending_links)

    bio_stats = {"processed": 0, "created": 0}
    if payload.biometrics:
        bio_stats = upsert_daily_biometrics(
            db,
            [item.model_dump() for item in payload.biometrics],
            source=payload.source or "health_connect",
        )

    w_processed = 0
    w_created = 0
    for w in payload.weights:
        measured = w.measured_at if w.measured_at.tzinfo else w.measured_at.replace(tzinfo=timezone.utc)
        is_new = _upsert_weight(
            db,
            measured_at=measured,
            weight_kg=w.weight_kg,
            body_fat_pct=w.body_fat_pct,
            notes=w.notes,
            source=w.source or payload.source or "health_connect",
            external_key=f"hc-weight:{w.external_id}" if w.external_id else None,
        )
        w_processed += 1
        if is_new:
            w_created += 1

    n_processed = 0
    n_created = 0
    for n in payload.nutrition:
        canon_meal = canonical_meal_name(n.meal_name)
        meal_key = hashlib.sha256(canon_meal.lower().encode()).hexdigest()[:24]
        external_key = (
            f"hc-mfp:{n.day.isoformat()}:{canon_meal.lower()}"
            if n.source == "myfitnesspal" and len(canon_meal) <= 120
            else f"hc:{n.source[:48]}:{n.day.isoformat()}:{meal_key}"
        )
        is_new = upsert_nutrition_entry(
            db=db,
            day=n.day,
            meal_name=canon_meal,
            calories=n.calories,
            protein_g=n.protein_g,
            carbs_g=n.carbs_g,
            fat_g=n.fat_g,
            fiber_g=n.fiber_g,
            sugar_g=n.sugar_g,
            sodium_mg=n.sodium_mg,
            water_ml=n.water_ml,
            source=n.source or "myfitnesspal",
            external_key=external_key,
        )
        n_processed += 1
        if is_new:
            n_created += 1
    db.commit()
    deduplicate_nutrition_entries(db)

    c_processed = 0
    c_created = 0
    for c in payload.cardio:
        started = c.started_at if c.started_at.tzinfo else c.started_at.replace(tzinfo=timezone.utc)
        ext_id = c.external_id or f"hc-cardio:{started.isoformat()}:{c.activity_type.lower()}"
        pace = round(c.duration_minutes / c.distance_km, 2) if c.distance_km > 0.2 else None
        is_new = upsert_cardio_activity(
            db,
            external_id=ext_id,
            data={
                "source": c.source or "gadgetbridge",
                "name": c.name,
                "activity_type": c.activity_type,
                "started_at": started,
                "duration_minutes": round(c.duration_minutes, 1),
                "distance_km": round(c.distance_km, 2),
                "elevation_m": 0.0,
                "avg_hr": c.avg_hr,
                "max_hr": None,
                "avg_pace_min_km": pace,
                "calories": c.calories,
                "suffer_score": None,
            },
        )
        c_processed += 1
        if is_new:
            c_created += 1
    db.commit()
    deduplicate_cardio_activities(db)

    if pending_links and settings.serverless:
        # Finish the import during the invocation. A serverless instance can
        # stop after sending its response.
        await run_in_threadpool(import_pending_hevy_links, pending_links)

    cloud_result = None
    if payload.trigger_cloud_sync:
        cloud_result = await run_full_cloud_sync(
            db,
            trigger_label=f"mobile:{payload.sync_slot or 'auto'}",
            auto_analyze=True,
        )

    total = bio_stats["processed"] + w_processed + n_processed + c_processed + hevy_stats["processed"]
    slot_tag = f" [{payload.sync_slot}]" if payload.sync_slot else ""
    msg = (
        f"Mobile sync{slot_tag} from {payload.device_name}: "
        f"{bio_stats['processed']} biometric day(s), {c_processed} cardio session(s), "
        f"{hevy_stats['processed']} Hevy session(s), "
        f"{w_processed} weigh-in(s), {n_processed} nutrition record(s)."
    )

    now_utc = datetime.now(timezone.utc)
    source_keys = {
        "gadgetbridge": "huawei_health", "openscale": "simple_weight_tracker",
        "myfitnesspal": "myfitnesspal", "hevy": "hevy",
    }
    observed = set(payload.origins)
    observed.update(w.source for w in payload.weights)
    observed.update(n.source for n in payload.nutrition)
    observed.update(c.source for c in payload.cardio)
    if payload.hevy_sessions:
        observed.add("hevy")
    for source in observed:
        key = source_keys.get(source)
        if not key:
            continue
        row = db.query(ConnectorConfig).filter(ConnectorConfig.key == key).first()
        if row:
            row.status = "connected"
            row.last_synced_at = now_utc
            row.last_message = f"Received {source} records from Health Connect."

    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "mobile_companion").first()
    if row:
        row.status = "connected"
        row.last_synced_at = now_utc
        row.last_message = msg

    if payload.sync_slot != "foreground":
        db.add(
            SyncLog(
                source="mobile_companion",
                action=f"health_connect_sync{slot_tag}",
                status="success",
                records_processed=total,
                message=msg,
            )
        )
    db.commit()

    return {
        "ok": True,
        "biometrics": bio_stats,
        "cardio": {"processed": c_processed, "created": c_created},
        "weights": {"processed": w_processed, "created": w_created},
        "nutrition": {"processed": n_processed, "created": n_created},
        "hevy": hevy_stats,
        "hevy_links_queued": len(pending_links),
        "cloud_sync": cloud_result,
        "message": msg,
    }
