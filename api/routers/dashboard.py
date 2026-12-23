from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from api.database import get_db
from api.connectors.hevy import extract_hevy_workout_url
from api.connectors.myfitnesspal import upsert_nutrition_entry
from api.models import BodyMetric, CardioActivity, ConnectorConfig, DailyBiometric, NutritionEntry, RecoveryAnalysis, Workout
from api.schemas import (
    BodyMetricCreate,
    BodyMetricOut,
    CardioOut,
    DailyBiometricOut,
    NutritionEntryCreate,
    NutritionEntryOut,
    WorkoutOut,
    WorkoutSetOut,
)
from api.services.ai_coach import generate_recovery_insight
from api.services.recovery_engine import build_recovery_timeseries, build_snapshot

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


def _serialize_workout(w: Workout) -> WorkoutOut:
    return WorkoutOut(
        id=w.id,
        source=w.source,
        title=w.title,
        started_at=w.started_at,
        duration_minutes=w.duration_minutes,
        total_volume_kg=w.total_volume_kg,
        total_sets=w.total_sets,
        avg_rpe=w.avg_rpe,
        muscle_groups=json.loads(w.muscle_groups_json or "[]"),
        notes=w.notes,
        workout_url=extract_hevy_workout_url(w.notes),
        is_demo=w.is_demo,
        sets=[WorkoutSetOut.model_validate(s) for s in sorted(w.sets, key=lambda x: (x.id))],
    )


@router.get("/dashboard/overview")
async def get_dashboard_overview(db: Session = Depends(get_db)):
    snap = build_snapshot(db)
    series = build_recovery_timeseries(db, days=3650)

    latest_analysis = db.query(RecoveryAnalysis).order_by(RecoveryAnalysis.created_at.desc()).first()
    if latest_analysis:
        insight = {
            "provider": latest_analysis.provider,
            "summary": latest_analysis.summary,
            "recommendations": json.loads(latest_analysis.recommendations_json or "[]"),
            "risks": json.loads(latest_analysis.risks_json or "[]"),
            "wins": json.loads(latest_analysis.wins_json or "[]"),
            "generated_at": latest_analysis.created_at.isoformat(),
        }
    else:
        insight = await generate_recovery_insight(db, snap)
        insight["generated_at"] = datetime.now(timezone.utc).isoformat()

    # Unified recent timeline
    timeline = []
    for w in db.query(Workout).order_by(Workout.started_at.desc()).limit(6).all():
        timeline.append(
            {
                "id": f"w-{w.id}",
                "kind": "workout",
                "source": "Hevy",
                "title": w.title,
                "subtitle": f"{w.total_volume_kg:,.0f} kg • {w.total_sets} sets • {w.duration_minutes:.0f} min",
                "timestamp": w.started_at.isoformat(),
            }
        )
    for c in db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").order_by(CardioActivity.started_at.desc()).limit(6).all():
        timeline.append(
            {
                "id": f"c-{c.id}",
                "kind": "cardio",
                "source": "Cardio",
                "title": c.name,
                "subtitle": f"{c.distance_km:.1f} km • {c.duration_minutes:.0f} min" + (f" • {c.avg_hr:.0f} bpm" if c.avg_hr else ""),
                "timestamp": c.started_at.isoformat(),
            }
        )
    for m in db.query(BodyMetric).order_by(BodyMetric.measured_at.desc()).limit(4).all():
        timeline.append(
            {
                "id": f"m-{m.id}",
                "kind": "weight",
                "source": "Weight Tracker" if m.source == "simple_weight_tracker" else m.source.replace("_", " ").title(),
                "title": f"{m.weight_kg:.1f} kg weigh-in",
                "subtitle": f"{m.body_fat_pct:.1f}% body fat" if m.body_fat_pct else (m.notes or "Logged"),
                "timestamp": m.measured_at.isoformat(),
            }
        )
    timeline.sort(key=lambda x: x["timestamp"], reverse=True)

    has_demo = (
        db.query(Workout).filter(Workout.is_demo.is_(True)).count()
        + db.query(DailyBiometric).filter(DailyBiometric.is_demo.is_(True)).count()
    ) > 0
    companion = db.query(ConnectorConfig).filter(ConnectorConfig.key == "mobile_companion").first()
    last_mobile_sync = companion.last_synced_at if companion else None
    if last_mobile_sync and last_mobile_sync.tzinfo is None:
        last_mobile_sync = last_mobile_sync.replace(tzinfo=timezone.utc)

    return {
        "snapshot": snap,
        "insight": insight,
        "recovery_series": series,
        "recent_timeline": timeline[:10],
        "has_demo_data": has_demo,
        "last_mobile_sync_at": last_mobile_sync.isoformat() if last_mobile_sync else None,
        "counts": {
            "workouts": db.query(Workout).count(),
            "cardio": db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").count(),
            "weights": db.query(BodyMetric).count(),
            "biometrics": db.query(DailyBiometric).count(),
            "nutrition": db.query(NutritionEntry).count(),
        },
    }


@router.get("/workouts", response_model=list[WorkoutOut])
def list_workouts(limit: int = Query(default=500, le=2000), db: Session = Depends(get_db)):
    rows = (
        db.query(Workout)
        .options(joinedload(Workout.sets))
        .order_by(Workout.started_at.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_workout(w) for w in rows]


@router.get("/workouts/summary")
def workouts_summary(db: Session = Depends(get_db)):
    rows = (
        db.query(Workout)
        .options(joinedload(Workout.sets))
        .order_by(Workout.started_at.asc())
        .all()
    )
    muscle_volume: dict[str, float] = defaultdict(float)
    volume_trend = []
    exercise_best: dict[str, dict] = {}

    for w in rows:
        volume_trend.append(
            {
                "date": w.started_at.date().isoformat(),
                "title": w.title,
                "volume_kg": w.total_volume_kg,
                "duration_min": w.duration_minutes,
                "avg_rpe": w.avg_rpe,
            }
        )
        for s in w.sets:
            if s.set_type != "warmup":
                muscle_volume[s.muscle_group] += s.weight_kg * s.reps
                est_1rm = round(s.weight_kg * (1.0 + s.reps / 30.0), 1)
                prev = exercise_best.get(s.exercise_name)
                if not prev or est_1rm > prev["est_1rm"]:
                    exercise_best[s.exercise_name] = {
                        "exercise": s.exercise_name,
                        "muscle_group": s.muscle_group,
                        "weight_kg": s.weight_kg,
                        "reps": s.reps,
                        "est_1rm": est_1rm,
                        "date": w.started_at.date().isoformat(),
                    }

    return {
        "total_workouts": len(rows),
        "total_volume_kg": round(sum(w.total_volume_kg for w in rows), 1),
        "volume_trend": volume_trend,
        "muscle_breakdown": [
            {"muscle": k, "volume_kg": round(v, 1)}
            for k, v in sorted(muscle_volume.items(), key=lambda x: x[1], reverse=True)
        ],
        "personal_records": sorted(exercise_best.values(), key=lambda x: x["est_1rm"], reverse=True)[:10],
    }


@router.delete("/workouts/{workout_id}")
def delete_workout(workout_id: int, db: Session = Depends(get_db)):
    """Delete a workout and its sets (useful for fixing bad imports)"""
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=404, detail="Workout not found")
    
    title = workout.title
    db.delete(workout)
    db.commit()
    return {"message": f"Deleted workout: {title}", "id": workout_id}


@router.get("/cardio", response_model=list[CardioOut])
def list_cardio(limit: int = Query(default=500, le=2000), db: Session = Depends(get_db)):
    rows = (
        db.query(CardioActivity)
        .filter(CardioActivity.source != "hevy_legacy")
        .order_by(CardioActivity.started_at.desc())
        .limit(limit)
        .all()
    )
    return [CardioOut.model_validate(row).model_copy(update={"source": "cardio"}) for row in rows]


@router.get("/cardio/summary")
def cardio_summary(db: Session = Depends(get_db)):
    rows = db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").order_by(CardioActivity.started_at.asc()).all()
    by_type: dict[str, dict] = defaultdict(lambda: {"count": 0, "distance_km": 0.0, "minutes": 0.0})
    trend = []
    for c in rows:
        t = by_type[c.activity_type]
        t["count"] += 1
        t["distance_km"] += c.distance_km
        t["minutes"] += c.duration_minutes
        trend.append(
            {
                "date": c.started_at.date().isoformat(),
                "name": c.name,
                "type": c.activity_type,
                "distance_km": c.distance_km,
                "duration_min": c.duration_minutes,
                "avg_hr": c.avg_hr,
                "pace": c.avg_pace_min_km,
                "suffer_score": c.suffer_score,
            }
        )
    return {
        "total_activities": len(rows),
        "total_distance_km": round(sum(c.distance_km for c in rows), 1),
        "total_minutes": round(sum(c.duration_minutes for c in rows), 1),
        "total_elevation_m": round(sum(c.elevation_m for c in rows), 1),
        "by_type": [{"type": k, **{kk: round(vv, 1) for kk, vv in v.items()}} for k, v in by_type.items()],
        "trend": trend,
    }


@router.get("/body-metrics", response_model=list[BodyMetricOut])
def list_body_metrics(limit: int = Query(default=1000, le=5000), db: Session = Depends(get_db)):
    rows = db.query(BodyMetric).order_by(BodyMetric.measured_at.asc()).all()
    result: list[BodyMetricOut] = []
    weights_window: list[float] = []
    for m in rows:
        weights_window.append(m.weight_kg)
        if len(weights_window) > 7:
            weights_window.pop(0)
        ma7 = round(sum(weights_window) / len(weights_window), 2)
        result.append(
            BodyMetricOut(
                id=m.id,
                measured_at=m.measured_at,
                source=m.source,
                weight_kg=m.weight_kg,
                body_fat_pct=m.body_fat_pct,
                bmi=m.bmi,
                notes=m.notes,
                moving_avg_7d=ma7,
                is_demo=m.is_demo,
            )
        )
    return result[-limit:]


@router.post("/body-metrics", response_model=BodyMetricOut)
def log_body_metric(payload: BodyMetricCreate, db: Session = Depends(get_db)):
    measured_at = payload.measured_at or datetime.now(timezone.utc)
    if measured_at.tzinfo is None:
        measured_at = measured_at.replace(tzinfo=timezone.utc)
    row = BodyMetric(
        measured_at=measured_at,
        source=payload.source or "manual",
        weight_kg=round(payload.weight_kg, 2),
        body_fat_pct=round(payload.body_fat_pct, 2) if payload.body_fat_pct is not None else None,
        notes=payload.notes,
        external_key=f"manual:{measured_at.isoformat()}:{round(payload.weight_kg, 2)}",
        is_demo=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return BodyMetricOut(
        id=row.id,
        measured_at=row.measured_at,
        source=row.source,
        weight_kg=row.weight_kg,
        body_fat_pct=row.body_fat_pct,
        bmi=row.bmi,
        notes=row.notes,
        moving_avg_7d=row.weight_kg,
        is_demo=False,
    )


@router.get("/biometrics", response_model=list[DailyBiometricOut])
def list_biometrics(limit: int = Query(default=1000, le=5000), db: Session = Depends(get_db)):
    rows = db.query(DailyBiometric).order_by(DailyBiometric.day.desc()).limit(limit).all()
    return list(reversed(rows))


@router.get("/nutrition", response_model=list[NutritionEntryOut])
def list_nutrition(limit: int = Query(default=1000, le=5000), db: Session = Depends(get_db)):
    return (
        db.query(NutritionEntry)
        .order_by(NutritionEntry.day.desc(), NutritionEntry.id.asc())
        .limit(limit)
        .all()
    )


@router.get("/nutrition/summary")
def nutrition_summary(db: Session = Depends(get_db)):
    rows = db.query(NutritionEntry).order_by(NutritionEntry.day.asc()).all()
    cfg_row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "myfitnesspal").first()
    cfg = json.loads(cfg_row.config_json) if cfg_row and cfg_row.config_json else {}
    cal_target = float(cfg.get("calorie_target") or 2350)
    prot_target = float(cfg.get("protein_target_g") or 165)

    by_day: dict[str, dict] = defaultdict(
        lambda: {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0, "water_ml": 0.0, "meals": 0}
    )
    for r in rows:
        d = by_day[r.day.isoformat()]
        d["calories"] += r.calories
        d["protein_g"] += r.protein_g
        d["carbs_g"] += r.carbs_g
        d["fat_g"] += r.fat_g
        d["fiber_g"] += r.fiber_g or 0.0
        d["water_ml"] += r.water_ml or 0.0
        d["meals"] += 1

    daily_trend = [
        {"day": k, **{kk: round(vv, 1) if isinstance(vv, float) else vv for kk, vv in v.items()}}
        for k, v in sorted(by_day.items())
    ]
    recent7 = daily_trend[-7:]
    latest_day = daily_trend[-1] if daily_trend else None
    avg7 = {
        "calories": round(sum(x["calories"] for x in recent7) / len(recent7), 0) if recent7 else 0,
        "protein_g": round(sum(x["protein_g"] for x in recent7) / len(recent7), 1) if recent7 else 0,
        "carbs_g": round(sum(x["carbs_g"] for x in recent7) / len(recent7), 1) if recent7 else 0,
        "fat_g": round(sum(x["fat_g"] for x in recent7) / len(recent7), 1) if recent7 else 0,
        "water_ml": round(sum(x["water_ml"] for x in recent7) / len(recent7), 0) if recent7 else 0,
    }
    return {
        "calorie_target": cal_target,
        "protein_target_g": prot_target,
        "latest_day": latest_day,
        "avg_7d": avg7,
        "daily_trend": daily_trend[-3650:],
    }


@router.post("/nutrition", response_model=NutritionEntryOut)
def log_nutrition(payload: NutritionEntryCreate, db: Session = Depends(get_db)):
    target_day = payload.day or datetime.now(timezone.utc).date()
    ext_key = f"manual-mfp:{target_day.isoformat()}:{payload.meal_name.strip().lower()}:{int(datetime.now(timezone.utc).timestamp())}"
    upsert_nutrition_entry(
        db=db,
        day=target_day,
        meal_name=payload.meal_name,
        calories=payload.calories,
        protein_g=payload.protein_g,
        carbs_g=payload.carbs_g,
        fat_g=payload.fat_g,
        fiber_g=payload.fiber_g,
        sugar_g=payload.sugar_g,
        sodium_mg=payload.sodium_mg,
        water_ml=payload.water_ml,
        notes=payload.notes,
        source=payload.source or "myfitnesspal",
        external_key=ext_key,
    )
    db.commit()
    row = db.query(NutritionEntry).filter(NutritionEntry.external_key == ext_key).first()
    return row
