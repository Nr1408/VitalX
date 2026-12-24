from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from api.config import settings
from api.connectors.hevy import sync_hevy_workouts
from api.connectors.hevy_shared import backfill_hevy_links
from api.connectors.huawei_health import sync_huawei_cloud
from api.database import SessionLocal
from api.models import ConnectorConfig, RecoveryAnalysis, SyncLog
from api.services.ai_coach import generate_recovery_insight
from api.services.recovery_engine import build_snapshot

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
    Runs all configured cloud API syncs (Hevy) and optionally refreshes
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
        link_stats = backfill_hevy_links(db)
        if link_stats["updated"] > 0:
            results["hevy"] = {"ok": True, "message": f"Backfilled {link_stats['updated']} Hevy shared workout(s)."}
        else:
            results["hevy"] = {"ok": False, "skipped": True, "message": "Hevy API key not configured (using Health Connect links / CSV)."}

    # Huawei Health Kit Cloud API
    huawei_row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "huawei_health").first()
    huawei_cfg = json.loads(huawei_row.config_json or "{}") if huawei_row else {}
    if not huawei_cfg.get("client_id") and settings.huawei_client_id:
        huawei_cfg["client_id"] = settings.huawei_client_id
    if not huawei_cfg.get("client_secret") and settings.huawei_client_secret:
        huawei_cfg["client_secret"] = settings.huawei_client_secret
    if huawei_cfg.get("client_id") and (huawei_cfg.get("access_token") or huawei_cfg.get("refresh_token")):
        try:
            hw_res = await sync_huawei_cloud(db, huawei_cfg, days=30)
            if hw_res.get("updated_tokens") and huawei_row:
                huawei_cfg.update(hw_res["updated_tokens"])
                huawei_row.config_json = json.dumps(huawei_cfg)
            results["huawei_health"] = {"ok": True, "message": hw_res["message"]}
            if huawei_row:
                huawei_row.status = "connected"
                huawei_row.last_synced_at = datetime.now(timezone.utc)
                huawei_row.last_message = hw_res["message"]
            db.add(SyncLog(source="huawei_health", action=f"cloud_sync:{trigger_label}", status="success", records_processed=hw_res["processed"], message=hw_res["message"]))
        except Exception as exc:
            results["huawei_health"] = {"ok": False, "message": str(exc)}
            db.add(SyncLog(source="huawei_health", action=f"cloud_sync:{trigger_label}", status="error", records_processed=0, message=str(exc)))

    # Optionally refresh AI Recovery Analysis with all 5 sources
    if auto_analyze:
        try:
            snap = build_snapshot(db)
            insight = await generate_recovery_insight(db, snap)
            can_persist = (
                snap["score"] is not None
                and snap["acwr"] is not None
                and all(snap[key] is not None for key in ("sleep_component", "rhr_component", "load_component"))
            )
            if can_persist:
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
            results["ai_analysis"] = {
                "ok": True,
                "provider": insight["provider"],
                "score": snap["score"],
                "persisted": can_persist,
            }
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
