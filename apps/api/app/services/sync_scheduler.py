from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.hevy import sync_hevy_workouts
from app.connectors.strava import sync_strava_activities
from app.database import SessionLocal
from app.models import ConnectorConfig, RecoveryAnalysis, SyncLog
from app.services.ai_coach import generate_recovery_insight
from app.services.recovery_engine import build_snapshot

DEFAULT_SLOTS = ["07:30", "12:30", "18:00", "22:30"]


def get_schedule_config(db: Session) -> dict[str, Any]:
    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "sync_schedule").first()
    if not row:
        row = ConnectorConfig(
            key="sync_schedule",
            display_name="Auto Sync Schedule",
            status="connected",
            config_json=json.dumps(
                {
                    "enabled": True,
                    "slots": DEFAULT_SLOTS,
                    "auto_analyze_after_sync": True,
                    "last_triggered_slot": "",
                }
            ),
            last_message="Scheduled 4× daily (07:30, 12:30, 18:00, 22:30)",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    cfg = json.loads(row.config_json or "{}")
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "slots": list(cfg.get("slots") or DEFAULT_SLOTS),
        "auto_analyze_after_sync": bool(cfg.get("auto_analyze_after_sync", True)),
        "last_triggered_slot": cfg.get("last_triggered_slot", ""),
        "last_synced_at": row.last_synced_at.isoformat() if row.last_synced_at else None,
        "last_message": row.last_message,
    }


def save_schedule_config(db: Session, enabled: bool, slots: list[str], auto_analyze: bool) -> dict[str, Any]:
    clean_slots = sorted({s.strip() for s in slots if len(s.strip()) == 5 and ":" in s})
    if not clean_slots:
        clean_slots = DEFAULT_SLOTS
    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "sync_schedule").first()
    if not row:
        get_schedule_config(db)
        row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "sync_schedule").first()
    cfg = json.loads(row.config_json or "{}")
    cfg.update(
        {
            "enabled": enabled,
            "slots": clean_slots,
            "auto_analyze_after_sync": auto_analyze,
        }
    )
    row.config_json = json.dumps(cfg)
    row.status = "connected" if enabled else "paused"
    row.last_message = f"{'Scheduled' if enabled else 'Paused'}: {', '.join(clean_slots)}"
    db.commit()
    return get_schedule_config(db)


async def run_full_cloud_sync(db: Session, trigger_label: str = "manual", auto_analyze: bool = True) -> dict[str, Any]:
    """
    Runs all configured cloud API syncs (Hevy, Strava) and optionally refreshes
    the full-context AI recovery analysis after new data arrives.
    """
    results: dict[str, Any] = {}

    # Hevy
    hevy_row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "hevy").first()
    hevy_cfg = json.loads(hevy_row.config_json or "{}") if hevy_row else {}
    hevy_key = hevy_cfg.get("api_key") or settings.hevy_api_key
    if hevy_key:
        try:
            res = await sync_hevy_workouts(db, hevy_key)
            results["hevy"] = {"ok": True, "message": res["message"]}
            if hevy_row:
                hevy_row.status = "connected"
                hevy_row.last_synced_at = datetime.now(timezone.utc)
                hevy_row.last_message = res["message"]
            db.add(SyncLog(source="hevy", action=f"auto_sync:{trigger_label}", status="success", records_processed=res["processed"], message=res["message"]))
        except Exception as exc:
            results["hevy"] = {"ok": False, "message": str(exc)}
            db.add(SyncLog(source="hevy", action=f"auto_sync:{trigger_label}", status="error", records_processed=0, message=str(exc)))
    else:
        results["hevy"] = {"ok": False, "skipped": True, "message": "Hevy API key not configured (using CSV or demo)."}

    # Strava
    strava_row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "strava").first()
    strava_cfg = json.loads(strava_row.config_json or "{}") if strava_row else {}
    if strava_cfg.get("access_token") or strava_cfg.get("refresh_token"):
        strava_cfg.setdefault("client_id", settings.strava_client_id)
        strava_cfg.setdefault("client_secret", settings.strava_client_secret)
        try:
            res, updated_cfg = await sync_strava_activities(db, strava_cfg)
            results["strava"] = {"ok": True, "message": res["message"]}
            if strava_row:
                strava_row.config_json = json.dumps(updated_cfg)
                strava_row.status = "connected"
                strava_row.last_synced_at = datetime.now(timezone.utc)
                strava_row.last_message = res["message"]
            db.add(SyncLog(source="strava", action=f"auto_sync:{trigger_label}", status="success", records_processed=res["processed"], message=res["message"]))
        except Exception as exc:
            results["strava"] = {"ok": False, "message": str(exc)}
            db.add(SyncLog(source="strava", action=f"auto_sync:{trigger_label}", status="error", records_processed=0, message=str(exc)))
    else:
        results["strava"] = {"ok": False, "skipped": True, "message": "Strava OAuth not connected yet (using CSV or demo)."}

    # Optionally refresh AI Recovery Analysis with all 5 sources
    if auto_analyze:
        try:
            snap = build_snapshot(db)
            insight = await generate_recovery_insight(db, snap)
            db.add(
                RecoveryAnalysis(
                    day=datetime.fromisoformat(snap["reference_day"]).date(),
                    score=snap["score"],
                    status=snap["status"],
                    sleep_component=snap["sleep_component"],
                    rhr_component=snap["rhr_component"],
                    load_component=snap["load_component"],
                    acwr=snap["acwr"],
                    provider=insight["provider"],
                    summary=insight["summary"],
                    recommendations_json=json.dumps(insight["recommendations"]),
                    risks_json=json.dumps(insight["risks"]),
                    wins_json=json.dumps(insight["wins"]),
                )
            )
            results["ai_analysis"] = {"ok": True, "provider": insight["provider"], "score": snap["score"]}
        except Exception as exc:
            results["ai_analysis"] = {"ok": False, "message": str(exc)}

    sched_row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "sync_schedule").first()
    if sched_row:
        sched_row.last_synced_at = datetime.now(timezone.utc)
        sched_row.last_message = f"Last unified sync ({trigger_label}) at {datetime.now().strftime('%H:%M')}"

    db.commit()
    return {"trigger": trigger_label, "results": results, "timestamp": datetime.now(timezone.utc).isoformat()}


async def scheduler_loop() -> None:
    """Checks every 60s if local wall-clock time matches one of the configured daily sync slots."""
    while True:
        try:
            now_local = datetime.now()
            hhmm = now_local.strftime("%H:%M")
            slot_key = f"{now_local.date().isoformat()}@{hhmm}"
            db = SessionLocal()
            try:
                sched = get_schedule_config(db)
                if sched["enabled"] and hhmm in sched["slots"] and sched["last_triggered_slot"] != slot_key:
                    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "sync_schedule").first()
                    if row:
                        cfg = json.loads(row.config_json or "{}")
                        cfg["last_triggered_slot"] = slot_key
                        row.config_json = json.dumps(cfg)
                        db.commit()
                    await run_full_cloud_sync(
                        db,
                        trigger_label=f"scheduled:{hhmm}",
                        auto_analyze=sched["auto_analyze_after_sync"],
                    )
            finally:
                db.close()
        except Exception:
            pass
        await asyncio.sleep(45)
