from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.hevy import import_hevy_csv, sync_hevy_workouts
from app.connectors.huawei_health import import_huawei_export
from app.connectors.myfitnesspal import import_myfitnesspal_csv
from app.connectors.strava import (
    build_strava_auth_url,
    exchange_strava_code,
    import_strava_csv,
    sync_strava_activities,
)
from app.connectors.weight_tracker import import_weight_file
from app.database import get_db
from app.models import ConnectorConfig, SyncLog
from app.schemas import ConnectorUpdate
from app.seed import clear_demo_data, ensure_connectors, seed_demo_data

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
    logs = db.query(SyncLog).order_by(SyncLog.created_at.desc()).limit(20).all()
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
    elif key == "strava" and current.get("client_id") and current.get("client_secret"):
        if not current.get("access_token"):
            row.status = "configured"
            row.last_message = "Credentials saved — click Connect Strava OAuth."
    elif key == "ai_provider":
        row.status = "connected"
        row.last_message = f"Active provider: {current.get('provider', 'builtin')}"
    db.commit()
    return {"ok": True, "key": key, "status": row.status, "config": _mask_config(current)}


@router.post("/hevy/sync")
async def trigger_hevy_sync(db: Session = Depends(get_db)):
    row = _get_or_create(db, "hevy")
    cfg = json.loads(row.config_json or "{}")
    api_key = cfg.get("api_key") or settings.hevy_api_key
    try:
        res = await sync_hevy_workouts(db, api_key)
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "hevy", "api_sync", "success", res["processed"], res["message"])
        return res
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


@router.get("/strava/auth-url")
def get_strava_auth_url(db: Session = Depends(get_db)):
    row = _get_or_create(db, "strava")
    cfg = json.loads(row.config_json or "{}")
    client_id = cfg.get("client_id") or settings.strava_client_id
    if not client_id:
        raise HTTPException(status_code=400, detail="Save your Strava Client ID and Client Secret first.")
    redirect_uri = cfg.get("redirect_uri") or settings.strava_redirect_uri
    return {"url": build_strava_auth_url(client_id, redirect_uri)}


@router.get("/strava/callback", response_class=HTMLResponse)
async def strava_callback(code: str = Query(...), db: Session = Depends(get_db)):
    row = _get_or_create(db, "strava")
    cfg = json.loads(row.config_json or "{}")
    client_id = cfg.get("client_id") or settings.strava_client_id
    client_secret = cfg.get("client_secret") or settings.strava_client_secret
    try:
        token_data = await exchange_strava_code(client_id, client_secret, code)
        cfg.update(
            {
                "access_token": token_data.get("access_token"),
                "refresh_token": token_data.get("refresh_token"),
                "expires_at": token_data.get("expires_at"),
                "athlete_name": (token_data.get("athlete") or {}).get("firstname", ""),
            }
        )
        row.config_json = json.dumps(cfg)
        row.status = "connected"
        row.last_message = f"Connected Strava athlete {cfg.get('athlete_name') or ''}".strip()
        db.commit()
        _log(db, "strava", "oauth", "success", 1, row.last_message)
        return HTMLResponse(
            "<html><body style='background:#090d16;color:#e5f9ef;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<div style='text-align:center'><h2>Strava Connected!</h2><p>You can close this tab and click Sync Now in VitalX.</p></div></body></html>"
        )
    except Exception as exc:
        _log(db, "strava", "oauth", "error", 0, str(exc))
        return HTMLResponse(f"<h3>Strava OAuth Failed</h3><p>{exc}</p>", status_code=400)


@router.post("/strava/sync")
async def trigger_strava_sync(db: Session = Depends(get_db)):
    row = _get_or_create(db, "strava")
    cfg = json.loads(row.config_json or "{}")
    cfg.setdefault("client_id", settings.strava_client_id)
    cfg.setdefault("client_secret", settings.strava_client_secret)
    try:
        res, updated_cfg = await sync_strava_activities(db, cfg)
        row.config_json = json.dumps(updated_cfg)
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "strava", "api_sync", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "strava", "api_sync", "error", 0, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/strava/import")
async def upload_strava_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        res = import_strava_csv(db, content)
        row = _get_or_create(db, "strava")
        row.status = "connected"
        row.last_synced_at = datetime.now(timezone.utc)
        row.last_message = res["message"]
        db.commit()
        _log(db, "strava", "csv_import", "success", res["processed"], res["message"])
        return res
    except Exception as exc:
        _log(db, "strava", "csv_import", "error", 0, str(exc))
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
