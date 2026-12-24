from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from api.config import settings
from api.connectors.hevy import import_hevy_csv, sync_hevy_workouts
from api.connectors.hevy_shared import backfill_hevy_links
from api.connectors.huawei_health import (
    HUAWEI_SCOPES,
    build_huawei_auth_url,
    exchange_huawei_code,
    import_huawei_export,
    sync_huawei_cloud,
)
from api.connectors.myfitnesspal import import_myfitnesspal_csv
from api.connectors.weight_tracker import import_weight_file
from api.database import get_db
from api.models import ConnectorConfig, SyncLog
from api.schemas import ConnectorUpdate
from api.seed import clear_demo_data, ensure_connectors, seed_demo_data

router = APIRouter(prefix="/api/v1/connectors", tags=["connectors"])

SECRET_KEYS = {"api_key", "client_secret", "access_token", "refresh_token", "gemini_api_key", "openai_api_key", "anthropic_api_key"}


def _mask_config(cfg: dict) -> dict:
    masked = {}
    for k, v in cfg.items():
        if k in SECRET_KEYS and isinstance(v, str) and v:
            masked[k] = f"••••{v[-4:]}" if len(v) > 4 else "••••"
            masked[f"{k}_set"] = True
        else:
            masked[k] = v
    return masked


def _get_or_create(db: Session, key: str) -> ConnectorConfig:
    ensure_connectors(db)
    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == key).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"Unknown connector: {key}")
    return row


def _log(db: Session, source: str, action: str, status: str, count: int, msg: str) -> None:
    db.add(
        SyncLog(
            source=source,
            action=action,
            status=status,
            records_processed=count,
            message=msg,
        )
    )
    db.commit()


@router.get("")
def list_connectors(db: Session = Depends(get_db)):
    ensure_connectors(db)
    rows = db.query(ConnectorConfig).order_by(ConnectorConfig.id.asc()).all()
    logs = (
        db.query(SyncLog)
        .filter(SyncLog.source != "strava")
        .order_by(SyncLog.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "connectors": [
            {
                "key": r.key,
                "display_name": r.display_name,
                "status": r.status,
                "config": _mask_config(json.loads(r.config_json or "{}")),
                "last_synced_at": r.last_synced_at.isoformat() if r.last_synced_at else None,
                "last_message": r.last_message,
            }
            for r in rows
        ],
        "logs": [
            {
                "id": l.id,
                "source": l.source,
                "action": l.action,
                "status": l.status,
                "records_processed": l.records_processed,
                "message": l.message,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


@router.put("/{key}")
def update_connector(key: str, payload: ConnectorUpdate, db: Session = Depends(get_db)):
    row = _get_or_create(db, key)
    current = json.loads(row.config_json or "{}")
    for k, v in payload.config.items():
        # Skip masked placeholders
        if isinstance(v, str) and v.startswith("••••"):
            continue
        current[k] = v
    row.config_json = json.dumps(current)
    if key == "hevy" and current.get("api_key"):
        row.status = "configured"
        row.last_message = "API key saved — click Sync Now to pull workouts."
    elif key == "huawei_health" and (current.get("client_id") or settings.huawei_client_id):
        if current.get("access_token") or current.get("refresh_token"):
            row.status = "connected"
            row.last_message = "Huawei Health Kit connected — ready to sync."
        else:
            row.status = "configured"
            row.last_message = "Huawei credentials saved — click Connect Huawei ID to authorize."
    elif key == "ai_provider":
        row.status = "connected"
        row.last_message = f"Active provider: {current.get('provider', 'builtin')}"
    db.commit()
    return {"ok": True, "key": key, "status": row.status, "config": _mask_config(current)}


@router.post("/hevy/sync")
async def trigger_hevy_sync(force: bool = False, db: Session = Depends(get_db)):
    """
    Sync workouts from Hevy API.
    
    Args:
        force: If True, deletes all existing Hevy workouts and re-imports from scratch.
               Useful for fixing timezone issues or data corruption.
    """
    row = _get_or_create(db, "hevy")
    cfg = json.loads(row.config_json or "{}")
    api_key = cfg.get("api_key") or settings.hevy_api_key
    
    if force:
        # Delete all existing Hevy workouts before re-syncing
        from api.models import Workout, WorkoutSet
        hevy_workouts = db.query(Workout).filter(Workout.source == "hevy").all()
        deleted_count = len(hevy_workouts)
        for w in hevy_workouts:
            # Delete sets first
            for s in w.sets:
                db.delete(s)
            db.delete(w)
        db.commit()
        _log(db, "hevy", "force_resync", "info", deleted_count, f"Deleted {deleted_count} old Hevy workouts before re-sync")
    
    try:
        res = await sync_hevy_workouts(db, api_key)
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "hevy", "api_sync" if not force else "force_api_sync", "success", res["processed"], res["message"])
        return {**res, "force_resync": force, "deleted_old": deleted_count if force else 0}
    except Exception as exc:
        _log(db, "hevy", "api_sync", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/hevy/import")
async def upload_hevy_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        res = import_hevy_csv(db, content)
        row = _get_or_create(db, "hevy")
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "hevy", "csv_import", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "hevy", "csv_import", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/weight/import")
async def upload_weight_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        res = import_weight_file(db, file.filename or "weights.csv", content)
        row = _get_or_create(db, "simple_weight_tracker")
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "simple_weight_tracker", "file_import", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "simple_weight_tracker", "file_import", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/huawei/auth-url")
def get_huawei_auth_url(request: Request, db: Session = Depends(get_db)):
    row = _get_or_create(db, "huawei_health")
    cfg = json.loads(row.config_json or "{}")
    client_id = (cfg.get("client_id") or settings.huawei_client_id or "").strip()
    if not client_id:
        raise HTTPException(
            status_code=400,
            detail="Save your Huawei Health Kit Client ID (App ID) first.",
        )
    base = str(request.base_url).rstrip("/")
    redirect_uri = (cfg.get("redirect_uri") or settings.huawei_redirect_uri or f"{base}/api/v1/connectors/huawei/callback").strip()
    auth_url = build_huawei_auth_url(client_id=client_id, redirect_uri=redirect_uri)
    return {
        "auth_url": auth_url,
        "redirect_uri": redirect_uri,
        "scopes": HUAWEI_SCOPES,
    }


@router.get("/huawei/callback")
async def huawei_oauth_callback(
    request: Request,
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    if error or not code:
        reason = error_description or error or "Missing authorization code from Huawei."
        _log(db, "huawei_health", "oauth_callback", "error", 0, reason)
        return RedirectResponse(url=f"/?huawei=error&msg={quote(reason)}")

    row = _get_or_create(db, "huawei_health")
    cfg = json.loads(row.config_json or "{}")
    client_id = (cfg.get("client_id") or settings.huawei_client_id or "").strip()
    client_secret = (cfg.get("client_secret") or settings.huawei_client_secret or "").strip()
    if not client_id or not client_secret:
        reason = "Huawei Client ID or Client Secret is missing."
        _log(db, "huawei_health", "oauth_callback", "error", 0, reason)
        return RedirectResponse(url=f"/?huawei=error&msg={quote(reason)}")

    base = str(request.base_url).rstrip("/")
    redirect_uri = (cfg.get("redirect_uri") or settings.huawei_redirect_uri or f"{base}/api/v1/connectors/huawei/callback").strip()
    try:
        tokens = await exchange_huawei_code(client_id, client_secret, code, redirect_uri)
        cfg.update(tokens)
        cfg["client_id"] = client_id
        cfg["client_secret"] = client_secret
        cfg["redirect_uri"] = redirect_uri
        row.config_json = json.dumps(cfg)
        row.status = "connected"
        row.last_message = "Huawei ID authorized! Click Sync Now to pull data."
        db.commit()
        _log(db, "huawei_health", "oauth_connect", "success", 1, "Connected Huawei Health Kit via OAuth 2.0.")
        return RedirectResponse(url="/?huawei=connected")
    except Exception as exc:
        _log(db, "huawei_health", "oauth_callback", "error", 0, str(exc))
        return RedirectResponse(url=f"/?huawei=error&msg={quote(str(exc)[:200])}")


@router.post("/huawei/sync")
async def trigger_huawei_sync(
    days: int = Query(default=90, ge=1, le=365),
    db: Session = Depends(get_db),
):
    row = _get_or_create(db, "huawei_health")
    cfg = json.loads(row.config_json or "{}")
    if not cfg.get("client_id") and settings.huawei_client_id:
        cfg["client_id"] = settings.huawei_client_id
    if not cfg.get("client_secret") and settings.huawei_client_secret:
        cfg["client_secret"] = settings.huawei_client_secret
    if not cfg.get("region") and settings.huawei_region:
        cfg["region"] = settings.huawei_region

    try:
        res = await sync_huawei_cloud(db, cfg, days=days)
        if res.get("updated_tokens"):
            cfg.update(res["updated_tokens"])
            row.config_json = json.dumps(cfg)
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "huawei_health", "cloud_sync", "success", res["processed"], res["message"])
        return {k: v for k, v in res.items() if k != "updated_tokens"}
    except Exception as exc:
        _log(db, "huawei_health", "cloud_sync", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/huawei/disconnect")
def disconnect_huawei(db: Session = Depends(get_db)):
    row = _get_or_create(db, "huawei_health")
    cfg = json.loads(row.config_json or "{}")
    for key in ("access_token", "refresh_token", "token_expires_at", "scope"):
        cfg.pop(key, None)
    row.config_json = json.dumps(cfg)
    row.status = "configured" if cfg.get("client_id") else "ready"
    row.last_message = "Disconnected Huawei ID OAuth tokens. Existing synced records were kept."
    db.commit()
    _log(db, "huawei_health", "oauth_disconnect", "info", 0, "Disconnected Huawei Health Kit OAuth tokens.")
    return {"ok": True, "message": row.last_message}


@router.post("/huawei/import")
async def upload_huawei_export(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        res = import_huawei_export(db, file.filename or "huawei_health.json", content)
        row = _get_or_create(db, "huawei_health")
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "huawei_health", "export_import", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "huawei_health", "export_import", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/myfitnesspal/import")
async def upload_myfitnesspal_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        res = import_myfitnesspal_csv(db, content)
        row = _get_or_create(db, "myfitnesspal")
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "myfitnesspal", "csv_import", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "myfitnesspal", "csv_import", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/demo/load")
def load_demo(db: Session = Depends(get_db)):
    count = seed_demo_data(db, force=True)
    return {"ok": True, "records_added": count, "message": f"Loaded {count} demo records across all 4 sources."}


@router.post("/demo/clear")
def remove_demo(db: Session = Depends(get_db)):
    stats = clear_demo_data(db)
    _log(db, "demo", "clear", "info", sum(stats.values()), "Cleared demo dataset.")
    return {"ok": True, "deleted": stats, "message": "Demo data cleared."}


@router.post("/admin/fix-workout-volumes")
def fix_workout_volumes(db: Session = Depends(get_db)):
    """
    Backfills shared Hevy workout links and recalculates total_volume_kg for all workouts from their sets.
    Useful for fixing workouts that show 0kg volume.
    """
    from api.models import Workout

    link_stats = backfill_hevy_links(db)
    fixed_count = link_stats["updated"]
    total_checked = 0
    details = []
    
    # Get all workouts
    workouts = db.query(Workout).all()
    
    for workout in workouts:
        total_checked += 1
        if not workout.sets:
            continue
        
        # Recalculate volume from sets
        actual_volume = 0.0
        for workout_set in workout.sets:
            # Skip warmup sets (same logic as hevy.py)
            set_type = (workout_set.set_type or "").lower().replace("_", "").replace("-", "")
            if set_type == "warmup":
                continue
            
            # Calculate set volume
            weight = workout_set.weight_kg or 0
            reps = workout_set.reps or 0
            actual_volume += weight * reps
        
        # Check if recalculation is needed
        stored_volume = workout.total_volume_kg or 0
        volume_diff = abs(actual_volume - stored_volume)
        
        # Update if significantly different (more than 0.1kg difference)
        if volume_diff > 0.1:
            old_volume = workout.total_volume_kg
            workout.total_volume_kg = actual_volume
            fixed_count += 1
            
            details.append({
                "workout_id": workout.id,
                "date": workout.started_at.isoformat() if workout.started_at else None,
                "title": workout.title,
                "old_volume": round(old_volume, 1) if old_volume else 0,
                "new_volume": round(actual_volume, 1),
                "sets_count": len(workout.sets)
            })
    
    if fixed_count > 0:
        db.commit()
        _log(db, "admin", "fix_volumes", "success", fixed_count, f"Fixed {fixed_count}/{total_checked} workouts")
    
    return {
        "ok": True,
        "checked": total_checked,
        "fixed": fixed_count,
        "links_updated": link_stats["updated"],
        "details": details[:20],
        "message": f"Checked {total_checked} workouts: updated {link_stats['updated']} from shared links and fixed {fixed_count} total.",
    }
