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
            rpe = _clamp(w.avg_rpe, 0.0, 10.0) if w.avg_rpe is not None else 7.0
            s_load = w.duration_minutes * rpe if w.duration_minutes and w.duration_minutes > 0 else 0.0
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
    """
    Calculate readiness score using research-backed formulas from WHOOP, Oura, and sports science literature.
    
    Weighting based on industry standards:
    - HRV: 40% (most important - autonomic nervous system readiness)
    - RHR: 35% (cardiovascular recovery)  
    - Sleep: 25% (restorative quality)
    
    HRV Scoring (deviation from baseline):
    - >15% above baseline: 100 points
    - 5-15% above: 85-100 points
    - ±5% (normal): 70-85 points
    - 5-15% below: 50-70 points
    - >15% below: <50 points
    
    RHR Scoring (inverse relationship - lower is better):
    - 5+ bpm below baseline: 100 points
    - 2-5 bpm below: 85-100 points
    - ±2 bpm: 70-85 points
    - 2-5 bpm above: 50-70 points
    - >5 bpm above: <50 points
    
    Sleep Scoring:
    - ≥8 hours: 100 points
    - 7-8 hours: 85-100 points
    - 6-7 hours: 60-85 points
    - <6 hours: <60 points
    
    ACWR Load Scoring (Gabbett 2016, Blanch & Gabbett 2016):
    - 0.8-1.3 (sweet spot): 85-100 points
    - <0.8 or 1.3-1.5: 60-85 points
    - >1.5 (high injury risk): <60 points
    """
    
    # Sleep component (25% weight)
    sleep_comp = None
    if bio and bio.sleep_hours is not None:
        hours = bio.sleep_hours
        if hours >= 8.0:
            sleep_comp = 100.0
        elif hours >= 7.0:
            # Linear scale 85-100 for 7-8h
            sleep_comp = 85.0 + ((hours - 7.0) / 1.0) * 15.0
        elif hours >= 6.0:
            # Linear scale 60-85 for 6-7h
            sleep_comp = 60.0 + ((hours - 6.0) / 1.0) * 25.0
        else:
            # <6h: scale down from 60
            sleep_comp = max(10.0, hours / 6.0 * 60.0)
        sleep_comp = round(sleep_comp, 1)
    
    # Cardiovascular component combining HRV + RHR (75% total weight)
    hrv_score = None
    rhr_score = None
    
    # HRV scoring (40% weight) - deviation from baseline
    if bio and bio.hrv_ms is not None and hrv_baseline is not None and hrv_baseline > 0:
        hrv_deviation_pct = ((bio.hrv_ms - hrv_baseline) / hrv_baseline) * 100
        
        if hrv_deviation_pct >= 15:
            hrv_score = 100.0
        elif hrv_deviation_pct >= 5:
            # Linear 85-100 for 5-15% above
            hrv_score = 85.0 + ((hrv_deviation_pct - 5) / 10) * 15.0
        elif hrv_deviation_pct >= -5:
            # Linear 70-85 for ±5% (normal)
            hrv_score = 70.0 + ((hrv_deviation_pct + 5) / 10) * 15.0
        elif hrv_deviation_pct >= -15:
            # Linear 50-70 for 5-15% below
            hrv_score = 50.0 + ((hrv_deviation_pct + 15) / 10) * 20.0
        else:
            # >15% below baseline - poor recovery
            hrv_score = max(10.0, 50.0 + (hrv_deviation_pct + 15) * 2)
        hrv_score = round(hrv_score, 1)
    
    # RHR scoring (35% weight) - inverse relationship
    if bio and bio.resting_hr is not None and rhr_baseline is not None and rhr_baseline > 0:
        rhr_diff = bio.resting_hr - rhr_baseline
        
        if rhr_diff <= -5:
            # 5+ bpm below baseline - excellent
            rhr_score = 100.0
        elif rhr_diff <= -2:
            # 2-5 bpm below - very good
            rhr_score = 85.0 + ((rhr_diff + 5) / 3) * 15.0
        elif rhr_diff <= 2:
            # ±2 bpm - normal
            rhr_score = 70.0 + ((2 - abs(rhr_diff)) / 2) * 15.0
        elif rhr_diff <= 5:
            # 2-5 bpm above - moderate stress
            rhr_score = 50.0 + ((5 - rhr_diff) / 3) * 20.0
        else:
            # >5 bpm above baseline - high stress
            rhr_score = max(10.0, 50.0 - (rhr_diff - 5) * 5)
        rhr_score = round(rhr_score, 1)
    
    # Combine HRV + RHR into single cardiovascular component
    cardio_scores = []
    if hrv_score is not None:
        cardio_scores.append((hrv_score, 0.40))  # HRV gets 40% of total
    if rhr_score is not None:
        cardio_scores.append((rhr_score, 0.35))  # RHR gets 35% of total
    
    rhr_component = round(sum(score * weight for score, weight in cardio_scores) / sum(weight for _, weight in cardio_scores), 1) if cardio_scores else None
    
    # Training load component based on ACWR (using load_component slot)
    # Research-backed ranges (Gabbett 2016, Blanch & Gabbett 2016):
    # 0.8-1.3 = sweet spot (optimal adaptation, low injury risk)
    # <0.8 = under-training (insufficient stimulus)
    # 1.3-1.5 = elevated risk
    # >1.5 = high injury risk (2-3x higher per research)
    load_comp = None
    if acwr is not None:
        if 0.8 <= acwr <= 1.3:
            # Sweet spot - scale 85-100 based on position in range
            # Peak at 1.0-1.1
            if acwr <= 1.0:
                load_comp = 85.0 + ((acwr - 0.8) / 0.2) * 10.0
            elif acwr <= 1.1:
                load_comp = 95.0 + ((acwr - 1.0) / 0.1) * 5.0
            else:
                load_comp = 100.0 - ((acwr - 1.1) / 0.2) * 5.0
        elif acwr < 0.8:
            # Under-training zone
            load_comp = max(60.0, 85.0 - ((0.8 - acwr) / 0.3) * 25.0)
        elif acwr <= 1.5:
            # Elevated zone (1.3-1.5)
            load_comp = 85.0 - ((acwr - 1.3) / 0.2) * 25.0
        else:
            # High risk zone (>1.5)
            load_comp = max(20.0, 60.0 - ((acwr - 1.5) / 0.5) * 40.0)
        load_comp = round(load_comp, 1)

    # Calculate weighted score with available components.
    # Require at least one physiological recovery signal (Sleep, RHR, or HRV) so
    # training load (ACWR) alone cannot produce an inflated readiness score.
    has_physio = (sleep_comp is not None) or (rhr_component is not None)
    weighted_components = []
    if sleep_comp is not None:
        weighted_components.append((sleep_comp, 0.35))
    if rhr_component is not None:
        weighted_components.append((rhr_component, 0.45))
    if load_comp is not None:
        weighted_components.append((load_comp, 0.20))

    score_coverage = round(sum(weight for _, weight in weighted_components) * 100)

    if has_physio and weighted_components:
        total_weight = sum(weight for _, weight in weighted_components)
        total_score = int(round(sum(value * weight for value, weight in weighted_components) / total_weight))
        total_score = max(1, min(100, total_score))
    else:
        total_score = None

    # Status and advice based on research-backed ranges
    if total_score is None:
        status = "unknown"
        headline = "Need More Data"
        advice = "At least one physiological recovery signal (sleep, resting HR, or HRV) is needed for readiness."
    elif total_score >= 80:
        status = "optimal"
        headline = "High Readiness"
        advice = "Your recovery signals are strong. This is a good day for high-intensity training or competition."
    elif total_score >= 60:
        status = "moderate"
        headline = "Moderate Readiness"
        advice = "Recovery signals suggest moderate readiness. Consider controlled intensity and monitor how you feel during warm-up."
    else:
        status = "low"
        headline = "Low Readiness"
        advice = "Recovery signals are below baseline. Prioritize rest, light movement, and sleep quality today."

    return {
        "score": total_score,
        "status": status,
        "headline": headline,
        "readiness_advice": advice,
        "sleep_component": sleep_comp,
        "rhr_component": rhr_component,  # Combined HRV+RHR score
        "load_component": load_comp,
        "acwr": acwr,
        "score_coverage": score_coverage,
        "score_method": (
            "Research-backed readiness formula based on WHOOP, Oura, and sports science literature. "
            "Weights: Cardiovascular Recovery (HRV & RHR) 45%, Sleep Duration 35%, Training Load Balance (ACWR) 20%. "
            "Requires at least one physiological signal (sleep, RHR, or HRV). "
            "HRV scored by deviation from personal baseline (>15% above = excellent, ±5% = normal, >15% below = poor). "
            "RHR scored inversely (lower = better recovery). Sleep scored by hours (8h+ = optimal, 6-7h = moderate, <6h = insufficient). "
            "Training load uses Acute:Chronic Workload Ratio (ACWR): 0.8-1.3 = sweet spot per Gabbett 2016, "
            ">1.5 = elevated injury risk per Blanch & Gabbett 2016. Personal baselines require ≥3 readings in prior 14 days. "
            "This is a training optimization tool, not a medical diagnostic."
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
    recovery_bios = [
        b for b in bios
        if b.sleep_hours is not None or b.resting_hr is not None or b.hrv_ms is not None
    ]
    recovery_bio = recovery_bios[-1] if recovery_bios else latest_bio
    today_ref = recovery_bio.day if recovery_bio else (latest_bio.day if latest_bio else date.today())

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

    score_info = _compute_day_score(recovery_bio, rhr_base, hrv_base, _training_acwr(loads, today_ref))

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
        "sleep_hours_latest": recovery_bio.sleep_hours if recovery_bio else None,
        "sleep_score_latest": recovery_bio.sleep_score if recovery_bio else None,
        "sleep_baseline": sleep_base,
        "rhr_latest": recovery_bio.resting_hr if recovery_bio else None,
        "rhr_baseline": rhr_base,
        "hrv_latest": recovery_bio.hrv_ms if recovery_bio else None,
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
