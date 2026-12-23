from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from api.models import BodyMetric, CardioActivity, DailyBiometric, NutritionEntry, Workout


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
            s_load = w.duration_minutes * _clamp(w.avg_rpe, 0.0, 10.0) if w.avg_rpe is not None else 0.0
            loads[d]["strength_load"] += round(s_load, 1)
            loads[d]["volume_kg"] += w.total_volume_kg
            loads[d]["total_load"] += round(s_load, 1)

    cardios = db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").all()
    for c in cardios:
        d = c.started_at.date()
        if start_day <= d <= end_day:
            c_load = c.duration_minutes
            loads[d]["cardio_load"] += round(c_load, 1)
            loads[d]["cardio_km"] += c.distance_km
            loads[d]["total_load"] += round(c_load, 1)

    return loads


def _training_acwr(loads: dict[date, dict[str, float]], reference_day: date) -> float | None:
    ratios = []
    for key in ("strength_load", "cardio_load"):
        acute = sum(loads[reference_day - timedelta(days=i)][key] for i in range(7)) / 7.0
        chronic = sum(loads[reference_day - timedelta(days=i)][key] for i in range(28)) / 28.0
        if chronic > 0:
            ratios.append(acute / chronic)
    return round(max(ratios), 2) if ratios else None


def _compute_day_score(
    bio: DailyBiometric | None,
    rhr_baseline: float | None,
    hrv_baseline: float | None,
    acwr: float | None,
) -> dict[str, Any]:
    sleep_comp = (
        round(_clamp(bio.sleep_hours / 8.0 * 100.0, 0.0, 100.0), 1)
        if bio and bio.sleep_hours is not None
        else None
    )

    cardiovascular_scores: list[float] = []
    if bio and bio.resting_hr is not None and rhr_baseline is not None and rhr_baseline > 0:
        cardiovascular_scores.append(_clamp(100.0 - (bio.resting_hr - rhr_baseline) * 5.0, 0.0, 100.0))
    if bio and bio.hrv_ms is not None and hrv_baseline is not None and hrv_baseline > 0:
        cardiovascular_scores.append(_clamp(bio.hrv_ms / hrv_baseline * 100.0, 0.0, 100.0))
    rhr_comp = round(sum(cardiovascular_scores) / len(cardiovascular_scores), 1) if cardiovascular_scores else None

    load_comp = round(_clamp(100.0 - max(0.0, acwr - 1.3) * 50.0, 0.0, 100.0), 1) if acwr is not None else None

    weighted_components = [
        (sleep_comp, 0.4),
        (rhr_comp, 0.3),
        (load_comp, 0.3),
    ]
    available_components = [(value, weight) for value, weight in weighted_components if value is not None]
    score_coverage = round(sum(weight for _, weight in available_components) * 100)
    if len(available_components) >= 1:
        total_weight = sum(weight for _, weight in available_components)
        total_score = int(round(sum(value * weight for value, weight in available_components) / total_weight))
        # Ensure score is at least 1 if we have any components (avoid 0 when data exists)
        if total_score == 0 and len(available_components) > 0:
            total_score = max(1, int(round(min(value for value, _ in available_components))))
    else:
        total_score = None

    if total_score is None:
        status = "unknown"
        headline = "Not enough data yet"
        advice = "At least one signal group is needed. Sync sleep, recovery biometrics, and/or build training history."
    elif total_score >= 80:
        status = "optimal"
        headline = "Good Readiness"
        advice = "Your available recovery signals look favorable. Use your normal training plan and adjust effort to how you feel."
    elif total_score >= 60:
        status = "moderate"
        headline = "Moderate Readiness"
        advice = "Some available signals suggest caution. Consider keeping intensity controlled and reassess how you feel during warm-up."
    else:
        status = "low"
        headline = "Prioritize Recovery"
        advice = "Your available signals are below their reference levels. Consider an easier session and prioritize sleep and recovery."

    return {
        "score": total_score,
        "status": status,
        "headline": headline,
        "readiness_advice": advice,
        "sleep_component": sleep_comp,
        "rhr_component": rhr_comp,
        "load_component": load_comp,
        "acwr": acwr,
        "score_coverage": score_coverage,
        "score_method": (
            "Estimate formula: sleep = clamp(hours/8 × 100); RHR = clamp(100 − 5 × (today − personal baseline in bpm)); "
            "HRV = clamp(100 × today/personal baseline). Cardiovascular is the mean of available RHR/HRV scores. "
            "Load = clamp(100 − 50 × max(0, ACWR − 1.3)); ACWR is the larger available strength/cardio ratio "
            "(7-day mean daily load / 28-day mean daily load). Strength load is session duration × RPE; cardio load "
            "is duration. These components are weighted 40/30/30, reweighted when missing, and require at least "
            "one signal group. Personal baselines require 3 readings in the prior 14 days. ACWR thresholds are "
            "debated; this is a training estimate, not a clinically validated or diagnostic score."
        ),
    }


def build_recovery_timeseries(db: Session, days: int = 30) -> list[dict[str, Any]]:
    bios = db.query(DailyBiometric).order_by(DailyBiometric.day.asc()).all()
    if not bios:
        return []

    end_day = bios[-1].day
    earliest_needed = end_day - timedelta(days=days + 28)
    loads = _daily_training_loads(db, earliest_needed, end_day)

    bio_by_day = {b.day: b for b in bios}
    series: list[dict[str, Any]] = []
    start_day = end_day - timedelta(days=days - 1)
    cur = start_day
    while cur <= end_day:
        # Personal cardiovascular baselines use at least three readings from the prior 14 days.
        prev_rhr = [
            bio_by_day[cur - timedelta(days=i)].resting_hr
            for i in range(1, 15)
            if (cur - timedelta(days=i)) in bio_by_day and bio_by_day[cur - timedelta(days=i)].resting_hr is not None
        ]
        prev_hrv = [
            bio_by_day[cur - timedelta(days=i)].hrv_ms
            for i in range(1, 15)
            if (cur - timedelta(days=i)) in bio_by_day and bio_by_day[cur - timedelta(days=i)].hrv_ms is not None
        ]
        r_base = sum(prev_rhr) / len(prev_rhr) if len(prev_rhr) >= 3 else None
        h_base = sum(prev_hrv) / len(prev_hrv) if len(prev_hrv) >= 3 else None

        acwr = _training_acwr(loads, cur)
        bio = bio_by_day.get(cur)
        res = _compute_day_score(bio, r_base, h_base, acwr)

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

    recent_bios_7 = [b for b in bios if today_ref - timedelta(days=6) <= b.day <= today_ref]
    prior_bios_14 = [b for b in bios if today_ref - timedelta(days=14) <= b.day < today_ref]
    sleep_vals = [b.sleep_hours for b in prior_bios_14 if b.sleep_hours is not None]
    rhr_vals = [b.resting_hr for b in prior_bios_14 if b.resting_hr is not None]
    hrv_vals = [b.hrv_ms for b in prior_bios_14 if b.hrv_ms is not None]
    step_vals = [b.steps for b in recent_bios_7 if b.steps is not None]

    sleep_base = round(sum(sleep_vals) / len(sleep_vals), 2) if len(sleep_vals) >= 3 else None
    rhr_base = round(sum(rhr_vals) / len(rhr_vals), 1) if len(rhr_vals) >= 3 else None
    hrv_base = round(sum(hrv_vals) / len(hrv_vals), 1) if len(hrv_vals) >= 3 else None
    steps_avg_7d = int(round(sum(step_vals) / len(step_vals))) if step_vals else None

    score_info = _compute_day_score(latest_bio, rhr_base, hrv_base, _training_acwr(loads, today_ref))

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
        "hrv_baseline": hrv_base,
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
