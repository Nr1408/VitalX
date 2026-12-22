from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models import BodyMetric, CardioActivity, DailyBiometric, NutritionEntry, Workout


def _clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def _daily_training_loads(db: Session, start_day: date, end_day: date) -> dict[date, dict[str, float]]:
    loads: dict[date, dict[str, float]] = defaultdict(
        lambda: {"strength_load": 0.0, "cardio_load": 0.0, "total_load": 0.0, "volume_kg": 0.0, "cardio_km": 0.0}
    )

    workouts = db.query(Workout).all()
    for w in workouts:
        d = w.started_at.date()
        if start_day <= d <= end_day:
            # Normalize strength load: volume + duration + RPE weighting
            rpe_factor = (w.avg_rpe or 7.5) / 7.5
            s_load = (w.duration_minutes * 0.8 + (w.total_volume_kg / 220.0)) * rpe_factor
            loads[d]["strength_load"] += round(s_load, 1)
            loads[d]["volume_kg"] += w.total_volume_kg
            loads[d]["total_load"] += round(s_load, 1)

    cardios = db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").all()
    for c in cardios:
        d = c.started_at.date()
        if start_day <= d <= end_day:
            if c.suffer_score and c.suffer_score > 0:
                c_load = c.suffer_score * 1.1
            else:
                hr_mult = ((c.avg_hr or 140.0) - 100.0) / 55.0
                hr_mult = _clamp(hr_mult, 0.5, 1.8)
                c_load = c.duration_minutes * hr_mult
            loads[d]["cardio_load"] += round(c_load, 1)
            loads[d]["cardio_km"] += c.distance_km
            loads[d]["total_load"] += round(c_load, 1)

    return loads


def _compute_day_score(
    bio: DailyBiometric | None,
    sleep_baseline: float,
    rhr_baseline: float,
    acute_load: float,
    chronic_load: float,
) -> dict[str, Any]:
    # 1. Sleep Component (0 - 100, weight 40%)
    if bio and bio.sleep_hours is not None:
        duration_score = _clamp((bio.sleep_hours / 8.0) * 100.0, 25.0, 105.0)
        restorative_min = (bio.deep_sleep_min or 0.0) + (bio.rem_sleep_min or 0.0)
        if restorative_min > 0:
            # Target ~3.0h (180 min) of combined deep + REM
            quality_score = _clamp((restorative_min / 180.0) * 100.0, 35.0, 105.0)
        elif bio.sleep_score is not None:
            quality_score = _clamp(bio.sleep_score, 30.0, 100.0)
        else:
            quality_score = duration_score
        sleep_comp = _clamp(duration_score * 0.6 + quality_score * 0.4, 20.0, 100.0)
    else:
        sleep_comp = 72.0

    # 2. Resting HR Component (0 - 100, weight 30%)
    if bio and bio.resting_hr is not None and rhr_baseline > 0:
        rhr_delta = bio.resting_hr - rhr_baseline
        # Lower RHR than baseline boosts recovery; elevated RHR signals fatigue/stress
        rhr_comp = _clamp(84.0 - rhr_delta * 6.5, 25.0, 100.0)
        if bio.hrv_ms is not None:
            # Slight bonus/penalty if HRV present (simple midpoint ~55ms)
            hrv_adj = _clamp((bio.hrv_ms - 55.0) * 0.35, -8.0, 8.0)
            rhr_comp = _clamp(rhr_comp + hrv_adj, 25.0, 100.0)
    else:
        rhr_comp = 75.0

    # 3. Training Load Balance / ACWR Component (0 - 100, weight 30%)
    acwr = round(acute_load / chronic_load, 2) if chronic_load > 1.0 else (1.0 if acute_load > 0 else 0.75)
    if 0.8 <= acwr <= 1.25:
        load_comp = 92.0 - abs(acwr - 1.02) * 35.0
    elif acwr < 0.8:
        # Fresh / slightly undertrained
        load_comp = _clamp(84.0 - (0.8 - acwr) * 18.0, 62.0, 90.0)
    else:
        # Elevated fatigue / overreaching zone
        load_comp = _clamp(82.0 - (acwr - 1.25) * 85.0, 22.0, 82.0)

    total_score = int(round(_clamp(sleep_comp * 0.40 + rhr_comp * 0.30 + load_comp * 0.30, 15, 99)))
    if total_score >= 76:
        status = "optimal"
        headline = "Primed to Push"
        advice = "Biometrics and training load are well balanced. Great day for heavy compounds, progressive overload, or a threshold run."
    elif total_score >= 55:
        status = "moderate"
        headline = "Moderate Readiness"
        advice = "Recovery is solid but slightly taxed. Stick to your planned session with controlled RPE (7–8) or moderate Zone 2 cardio."
    else:
        status = "low"
        headline = "Prioritize Recovery"
        advice = "Fatigue markers are elevated. Swap high-intensity work for mobility, an easy walk, and aim for 8+ hours of sleep tonight."

    return {
        "score": total_score,
        "status": status,
        "headline": headline,
        "readiness_advice": advice,
        "sleep_component": round(sleep_comp, 1),
        "rhr_component": round(rhr_comp, 1),
        "load_component": round(load_comp, 1),
        "acwr": acwr,
    }


def build_recovery_timeseries(db: Session, days: int = 30) -> list[dict[str, Any]]:
    bios = db.query(DailyBiometric).order_by(DailyBiometric.day.asc()).all()
    if not bios:
        return []

    end_day = bios[-1].day
    earliest_needed = end_day - timedelta(days=days + 28)
    loads = _daily_training_loads(db, earliest_needed, end_day)

    bio_by_day = {b.day: b for b in bios}
    sleep_vals = [b.sleep_hours for b in bios if b.sleep_hours is not None]
    rhr_vals = [b.resting_hr for b in bios if b.resting_hr is not None]
    default_sleep_base = sum(sleep_vals) / len(sleep_vals) if sleep_vals else 7.3
    default_rhr_base = sum(rhr_vals) / len(rhr_vals) if rhr_vals else 56.0

    series: list[dict[str, Any]] = []
    start_day = end_day - timedelta(days=days - 1)
    cur = start_day
    while cur <= end_day:
        # 14-day rolling baseline up to day-1
        prev_sleep = [
            bio_by_day[cur - timedelta(days=i)].sleep_hours
            for i in range(1, 15)
            if (cur - timedelta(days=i)) in bio_by_day and bio_by_day[cur - timedelta(days=i)].sleep_hours is not None
        ]
        prev_rhr = [
            bio_by_day[cur - timedelta(days=i)].resting_hr
            for i in range(1, 15)
            if (cur - timedelta(days=i)) in bio_by_day and bio_by_day[cur - timedelta(days=i)].resting_hr is not None
        ]
        s_base = sum(prev_sleep) / len(prev_sleep) if prev_sleep else default_sleep_base
        r_base = sum(prev_rhr) / len(prev_rhr) if prev_rhr else default_rhr_base

        acute = sum(loads[cur - timedelta(days=i)]["total_load"] for i in range(0, 7)) / 7.0
        chronic = sum(loads[cur - timedelta(days=i)]["total_load"] for i in range(0, 28)) / 28.0
        bio = bio_by_day.get(cur)
        res = _compute_day_score(bio, s_base, r_base, acute, chronic)

        series.append(
            {
                "day": cur.isoformat(),
                "score": res["score"],
                "status": res["status"],
                "acwr": res["acwr"],
                "strength_load": round(loads[cur]["strength_load"], 1),
                "cardio_load": round(loads[cur]["cardio_load"], 1),
                "total_load": round(loads[cur]["total_load"], 1),
                "sleep_hours": bio.sleep_hours if bio else None,
                "resting_hr": bio.resting_hr if bio else None,
                "steps": bio.steps if bio else None,
                "hrv_ms": bio.hrv_ms if bio else None,
            }
        )
        cur += timedelta(days=1)

    return series


def build_snapshot(db: Session) -> dict[str, Any]:
    bios = db.query(DailyBiometric).order_by(DailyBiometric.day.asc()).all()
    latest_bio = bios[-1] if bios else None
    today_ref = latest_bio.day if latest_bio else date.today()

    loads = _daily_training_loads(db, today_ref - timedelta(days=35), today_ref)
    acute = round(sum(loads[today_ref - timedelta(days=i)]["total_load"] for i in range(0, 7)) / 7.0, 1)
    chronic = round(sum(loads[today_ref - timedelta(days=i)]["total_load"] for i in range(0, 28)) / 28.0, 1)
    week_strength_load = round(sum(loads[today_ref - timedelta(days=i)]["strength_load"] for i in range(0, 7)), 1)
    week_cardio_load = round(sum(loads[today_ref - timedelta(days=i)]["cardio_load"] for i in range(0, 7)), 1)
    week_cardio_km = round(sum(loads[today_ref - timedelta(days=i)]["cardio_km"] for i in range(0, 7)), 1)
    week_volume_kg = round(sum(loads[today_ref - timedelta(days=i)]["volume_kg"] for i in range(0, 7)), 1)

    recent_bios_14 = bios[-14:] if bios else []
    sleep_vals = [b.sleep_hours for b in recent_bios_14 if b.sleep_hours is not None]
    rhr_vals = [b.resting_hr for b in recent_bios_14 if b.resting_hr is not None]
    step_vals = [b.steps for b in recent_bios_14[-7:] if b.steps is not None]

    sleep_base = round(sum(sleep_vals) / len(sleep_vals), 2) if sleep_vals else None
    rhr_base = round(sum(rhr_vals) / len(rhr_vals), 1) if rhr_vals else None
    steps_avg_7d = int(round(sum(step_vals) / len(step_vals))) if step_vals else None

    score_info = _compute_day_score(
        latest_bio,
        sleep_base or 7.3,
        rhr_base or 56.0,
        acute,
        chronic,
    )

    weights = db.query(BodyMetric).order_by(BodyMetric.measured_at.asc()).all()
    latest_weight = weights[-1].weight_kg if weights else None
    weight_delta_14d = None
    if len(weights) >= 2:
        ref_idx = max(0, len(weights) - 14)
        weight_delta_14d = round(weights[-1].weight_kg - weights[ref_idx].weight_kg, 2)

    recent_workouts = db.query(Workout).order_by(Workout.started_at.desc()).limit(5).all()
    recent_cardio = db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").order_by(CardioActivity.started_at.desc()).limit(5).all()

    # MyFitnessPal nutrition aggregation (latest day + 7-day daily averages)
    nut_rows = db.query(NutritionEntry).order_by(NutritionEntry.day.asc()).all()
    nut_by_day: dict[date, dict[str, float]] = defaultdict(
        lambda: {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0, "water_ml": 0.0}
    )
    for n in nut_rows:
        b = nut_by_day[n.day]
        b["calories"] += n.calories
        b["protein_g"] += n.protein_g
        b["carbs_g"] += n.carbs_g
        b["fat_g"] += n.fat_g
        b["fiber_g"] += n.fiber_g or 0.0
        b["water_ml"] += n.water_ml or 0.0

    sorted_nut_days = sorted(nut_by_day.keys())
    latest_nut = nut_by_day[sorted_nut_days[-1]] if sorted_nut_days else None
    last7_nut_days = sorted_nut_days[-7:]
    calories_avg_7d = round(sum(nut_by_day[d]["calories"] for d in last7_nut_days) / len(last7_nut_days), 0) if last7_nut_days else None
    protein_avg_7d = round(sum(nut_by_day[d]["protein_g"] for d in last7_nut_days) / len(last7_nut_days), 1) if last7_nut_days else None
    carbs_avg_7d = round(sum(nut_by_day[d]["carbs_g"] for d in last7_nut_days) / len(last7_nut_days), 1) if last7_nut_days else None
    fat_avg_7d = round(sum(nut_by_day[d]["fat_g"] for d in last7_nut_days) / len(last7_nut_days), 1) if last7_nut_days else None
    protein_per_kg = round(protein_avg_7d / latest_weight, 2) if protein_avg_7d and latest_weight else None

    return {
        "reference_day": today_ref.isoformat(),
        **score_info,
        "sleep_hours_latest": latest_bio.sleep_hours if latest_bio else None,
        "sleep_score_latest": latest_bio.sleep_score if latest_bio else None,
        "sleep_baseline": sleep_base,
        "rhr_latest": latest_bio.resting_hr if latest_bio else None,
        "rhr_baseline": rhr_base,
        "hrv_latest": latest_bio.hrv_ms if latest_bio else None,
        "steps_latest": latest_bio.steps if latest_bio else None,
        "steps_avg_7d": steps_avg_7d,
        "acute_load": acute,
        "chronic_load": chronic,
        "week_strength_load": week_strength_load,
        "week_cardio_load": week_cardio_load,
        "week_cardio_km": week_cardio_km,
        "week_volume_kg": week_volume_kg,
        "latest_weight_kg": latest_weight,
        "weight_delta_14d": weight_delta_14d,
        "calories_latest": round(latest_nut["calories"], 0) if latest_nut else None,
        "protein_latest_g": round(latest_nut["protein_g"], 1) if latest_nut else None,
        "carbs_latest_g": round(latest_nut["carbs_g"], 1) if latest_nut else None,
        "fat_latest_g": round(latest_nut["fat_g"], 1) if latest_nut else None,
        "water_latest_ml": round(latest_nut["water_ml"], 0) if latest_nut else None,
        "calories_avg_7d": calories_avg_7d,
        "protein_avg_7d": protein_avg_7d,
        "carbs_avg_7d": carbs_avg_7d,
        "fat_avg_7d": fat_avg_7d,
        "protein_g_per_kg": protein_per_kg,
        "recent_workouts": [
            {
                "title": w.title,
                "date": w.started_at.date().isoformat(),
                "volume_kg": w.total_volume_kg,
                "duration_min": w.duration_minutes,
                "avg_rpe": w.avg_rpe,
            }
            for w in recent_workouts
        ],
        "recent_cardio": [
            {
                "name": c.name,
                "type": c.activity_type,
                "date": c.started_at.date().isoformat(),
                "distance_km": c.distance_km,
                "duration_min": c.duration_minutes,
                "avg_hr": c.avg_hr,
            }
            for c in recent_cardio
        ],
    }
