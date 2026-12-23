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


def _daily_nutrition_totals(db: Session) -> dict[date, dict[str, float]]:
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
    return nut_by_day


def _training_acwr(loads: dict[date, dict[str, float]], reference_day: date) -> float | None:
    # Require at least 14 days of active training span before computing ACWR so sparse/newly-synced
    # modalities don't inflate acute:chronic ratios (e.g. 7 days divided by 28 = 4.0).
    active_days = [
        d for d, vals in loads.items()
        if d <= reference_day and vals["total_load"] > 0
    ]
    if not active_days:
        return None
    earliest_active = min(active_days)
    span_days = (reference_day - earliest_active).days + 1
    if span_days < 14:
        return None

    chronic_window = min(28, span_days)
    acute = sum(loads[reference_day - timedelta(days=i)]["total_load"] for i in range(7)) / 7.0
    chronic = sum(loads[reference_day - timedelta(days=i)]["total_load"] for i in range(chronic_window)) / float(chronic_window)
    if chronic <= 0:
        return None
    return round(acute / chronic, 2)


def _yesterday_strain_score(
    loads: dict[date, dict[str, float]],
    bio_by_day: dict[date, DailyBiometric],
    reference_day: date,
) -> float | None:
    """Evaluate recovery demand from yesterday's workout, cardio, and step load vs 14-day norm."""
    yday = reference_day - timedelta(days=1)
    y_load = loads[yday]["total_load"]
    prior_loads = [loads[reference_day - timedelta(days=i)]["total_load"] for i in range(1, 15)]
    active_prior = [x for x in prior_loads if x > 0]

    sub_scores: list[float] = []
    if len(active_prior) >= 3:
        avg_load = sum(active_prior) / len(active_prior)
        if avg_load > 0:
            ratio = y_load / avg_load
            if ratio <= 0.6:
                sub_scores.append(96.0)
            elif ratio <= 1.2:
                sub_scores.append(96.0 - ((ratio - 0.6) / 0.6) * 14.0)
            elif ratio <= 1.8:
                sub_scores.append(82.0 - ((ratio - 1.2) / 0.6) * 22.0)
            else:
                sub_scores.append(max(40.0, 60.0 - (ratio - 1.8) * 20.0))

    y_bio = bio_by_day.get(yday)
    if y_bio and y_bio.steps is not None:
        prior_steps = [
            bio_by_day[reference_day - timedelta(days=i)].steps
            for i in range(1, 15)
            if (reference_day - timedelta(days=i)) in bio_by_day
            and bio_by_day[reference_day - timedelta(days=i)].steps is not None
        ]
        if len(prior_steps) >= 3:
            avg_steps = sum(prior_steps) / len(prior_steps)
            if avg_steps > 0:
                s_ratio = y_bio.steps / avg_steps
                if s_ratio <= 1.15:
                    sub_scores.append(92.0)
                elif s_ratio <= 1.6:
                    sub_scores.append(92.0 - ((s_ratio - 1.15) / 0.45) * 18.0)
                else:
                    sub_scores.append(max(55.0, 74.0 - (s_ratio - 1.6) * 20.0))

    return round(sum(sub_scores) / len(sub_scores), 1) if sub_scores else None


def _yesterday_nutrition_score(
    nut_by_day: dict[date, dict[str, float]],
    reference_day: date,
    weight_kg: float | None,
) -> float | None:
    """Evaluate yesterday's nutrition fueling (protein per kg & calorie adequacy vs 14d avg)."""
    yday = reference_day - timedelta(days=1)
    y_nut = nut_by_day.get(yday)
    if not y_nut or y_nut["calories"] <= 0:
        return None

    parts: list[float] = []
    if weight_kg and weight_kg > 0 and y_nut["protein_g"] > 0:
        g_per_kg = y_nut["protein_g"] / weight_kg
        if g_per_kg >= 1.6:
            parts.append(98.0)
        elif g_per_kg >= 1.2:
            parts.append(80.0 + ((g_per_kg - 1.2) / 0.4) * 18.0)
        else:
            parts.append(max(50.0, (g_per_kg / 1.2) * 80.0))

    prior_cals = [
        nut_by_day[reference_day - timedelta(days=i)]["calories"]
        for i in range(2, 16)
        if (reference_day - timedelta(days=i)) in nut_by_day
        and nut_by_day[reference_day - timedelta(days=i)]["calories"] > 0
    ]
    if len(prior_cals) >= 3:
        avg_cal = sum(prior_cals) / len(prior_cals)
        if avg_cal > 0:
            c_ratio = y_nut["calories"] / avg_cal
            if 0.85 <= c_ratio <= 1.2:
                parts.append(95.0)
            elif c_ratio < 0.85:
                parts.append(max(55.0, 95.0 - (0.85 - c_ratio) * 100.0))
            else:
                parts.append(max(75.0, 95.0 - (c_ratio - 1.2) * 40.0))

    return round(sum(parts) / len(parts), 1) if parts else None


def _compute_day_score(
    bio: DailyBiometric | None,
    rhr_baseline: float | None,
    hrv_baseline: float | None,
    acwr: float | None,
    strain_score: float | None = None,
    nutrition_score: float | None = None,
) -> dict[str, Any]:
    """
    Calculate daily readiness score combining morning recovery signals (sleep duration & stages,
    HRV, resting HR vs personal 14-day baseline) with training load balance (ACWR), yesterday's
    acute workout/step strain, and previous day's nutrition fueling.
    """

    # 1. Sleep component (35% weight): duration + restorative stage quality modifier
    sleep_comp = None
    if bio and bio.sleep_hours is not None:
        hours = bio.sleep_hours
        if hours >= 8.0:
            sleep_comp = 100.0
        elif hours >= 7.0:
            sleep_comp = 85.0 + ((hours - 7.0) / 1.0) * 15.0
        elif hours >= 6.0:
            sleep_comp = 60.0 + ((hours - 6.0) / 1.0) * 25.0
        else:
            sleep_comp = max(10.0, hours / 6.0 * 60.0)

        if bio.deep_sleep_min is not None and bio.rem_sleep_min is not None and hours > 0:
            restorative_ratio = (bio.deep_sleep_min + bio.rem_sleep_min) / (hours * 60.0)
            if restorative_ratio >= 0.35:
                sleep_comp += min(4.0, (restorative_ratio - 0.35) * 30.0)
            elif restorative_ratio < 0.22:
                sleep_comp -= min(6.0, (0.22 - restorative_ratio) * 45.0)

        sleep_comp = round(_clamp(sleep_comp, 10.0, 100.0), 1)

    # 2. Cardiovascular component (40% weight): HRV + RHR vs 14-day personal baseline
    hrv_score = None
    rhr_score = None

    if bio and bio.hrv_ms is not None and hrv_baseline is not None and hrv_baseline > 0:
        hrv_deviation_pct = ((bio.hrv_ms - hrv_baseline) / hrv_baseline) * 100
        if hrv_deviation_pct >= 15:
            hrv_score = 100.0
        elif hrv_deviation_pct >= 5:
            hrv_score = 85.0 + ((hrv_deviation_pct - 5) / 10) * 15.0
        elif hrv_deviation_pct >= -5:
            hrv_score = 70.0 + ((hrv_deviation_pct + 5) / 10) * 15.0
        elif hrv_deviation_pct >= -15:
            hrv_score = 50.0 + ((hrv_deviation_pct + 15) / 10) * 20.0
        else:
            hrv_score = max(10.0, 50.0 + (hrv_deviation_pct + 15) * 2)
        hrv_score = round(hrv_score, 1)

    if bio and bio.resting_hr is not None and rhr_baseline is not None and rhr_baseline > 0:
        rhr_diff = bio.resting_hr - rhr_baseline
        if rhr_diff <= -5:
            rhr_score = 100.0
        elif rhr_diff <= -2:
            rhr_score = 85.0 + ((rhr_diff + 5) / 3) * 15.0
        elif rhr_diff <= 2:
            rhr_score = 70.0 + ((2 - abs(rhr_diff)) / 2) * 15.0
        elif rhr_diff <= 5:
            rhr_score = 50.0 + ((5 - rhr_diff) / 3) * 20.0
        else:
            rhr_score = max(10.0, 50.0 - (rhr_diff - 5) * 5)
        rhr_score = round(rhr_score, 1)

    cardio_scores = []
    if hrv_score is not None:
        cardio_scores.append((hrv_score, 0.55))
    if rhr_score is not None:
        cardio_scores.append((rhr_score, 0.45))

    rhr_component = (
        round(sum(score * weight for score, weight in cardio_scores) / sum(weight for _, weight in cardio_scores), 1)
        if cardio_scores
        else None
    )

    # 3. Training Load, Yesterday's Strain & Nutrition Balance (25% weight)
    acwr_score = None
    if acwr is not None:
        if 0.8 <= acwr <= 1.3:
            if acwr <= 1.0:
                acwr_score = 85.0 + ((acwr - 0.8) / 0.2) * 10.0
            elif acwr <= 1.1:
                acwr_score = 95.0 + ((acwr - 1.0) / 0.1) * 5.0
            else:
                acwr_score = 100.0 - ((acwr - 1.1) / 0.2) * 5.0
        elif acwr < 0.8:
            acwr_score = max(60.0, 85.0 - ((0.8 - acwr) / 0.3) * 25.0)
        elif acwr <= 1.5:
            acwr_score = 85.0 - ((acwr - 1.3) / 0.2) * 25.0
        else:
            acwr_score = max(20.0, 60.0 - ((acwr - 1.5) / 0.5) * 40.0)
        acwr_score = round(acwr_score, 1)

    load_parts = []
    if acwr_score is not None:
        load_parts.append((acwr_score, 0.55))
    if strain_score is not None:
        load_parts.append((strain_score, 0.25))
    if nutrition_score is not None:
        load_parts.append((nutrition_score, 0.20))

    load_comp = (
        round(sum(s * w for s, w in load_parts) / sum(w for _, w in load_parts), 1)
        if load_parts
        else None
    )

    # Require at least one physiological recovery signal (Sleep, RHR, or HRV)
    has_physio = (sleep_comp is not None) or (rhr_component is not None)
    weighted_components = []
    if sleep_comp is not None:
        weighted_components.append((sleep_comp, 0.35))
    if rhr_component is not None:
        weighted_components.append((rhr_component, 0.40))
    if load_comp is not None:
        weighted_components.append((load_comp, 0.25))

    score_coverage = round(sum(weight for _, weight in weighted_components) * 100)

    if has_physio and weighted_components:
        total_weight = sum(weight for _, weight in weighted_components)
        total_score = int(round(sum(value * weight for value, weight in weighted_components) / total_weight))
        total_score = max(1, min(100, total_score))
    else:
        total_score = None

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
        "rhr_component": rhr_component,
        "load_component": load_comp,
        "acwr": acwr,
        "score_coverage": score_coverage,
        "score_method": (
            "Daily readiness calculated upon wake-up from: "
            "Cardiovascular Recovery (HRV & RHR vs 14-day personal baseline, 40%), "
            "Sleep Duration & Deep/REM Quality (35%), and "
            "Training Load & Fueling Balance (25%: 7d:28d ACWR + yesterday's gym/cardio/step strain + yesterday's protein/calorie fueling). "
            "Personal baselines require ≥3 readings in the prior 14 days."
        ),
    }


def build_recovery_timeseries(db: Session, days: int = 30) -> list[dict[str, Any]]:
    bios = db.query(DailyBiometric).order_by(DailyBiometric.day.asc()).all()
    if not bios:
        return []

    sleep_bios = [b for b in bios if b.sleep_hours is not None]
    end_day = sleep_bios[-1].day if sleep_bios else bios[-1].day
    earliest_needed = end_day - timedelta(days=days + 28)
    loads = _daily_training_loads(db, earliest_needed, end_day)
    nut_by_day = _daily_nutrition_totals(db)
    weights = db.query(BodyMetric).order_by(BodyMetric.measured_at.asc()).all()
    latest_weight = weights[-1].weight_kg if weights else None

    bio_by_day = {b.day: b for b in bios}
    series: list[dict[str, Any]] = []
    start_day = end_day - timedelta(days=days - 1)
    cur = start_day
    while cur <= end_day:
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
        strain = _yesterday_strain_score(loads, bio_by_day, cur)
        nut_score = _yesterday_nutrition_score(nut_by_day, cur, latest_weight)
        bio = bio_by_day.get(cur)
        res = _compute_day_score(bio, r_base, h_base, acwr, strain_score=strain, nutrition_score=nut_score)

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
                "nap_minutes": bio.nap_minutes if bio else None,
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
    sleep_bios = [b for b in bios if b.sleep_hours is not None]
    recovery_bio = sleep_bios[-1] if sleep_bios else (
        next((b for b in reversed(bios) if b.hrv_ms is not None or b.resting_hr is not None), latest_bio)
    )
    today_ref = recovery_bio.day if recovery_bio else (latest_bio.day if latest_bio else date.today())

    bio_by_day = {b.day: b for b in bios}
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

    weights = db.query(BodyMetric).order_by(BodyMetric.measured_at.asc()).all()
    latest_weight = weights[-1].weight_kg if weights else None
    weight_delta_14d = None
    if len(weights) >= 2:
        ref_idx = max(0, len(weights) - 14)
        weight_delta_14d = round(weights[-1].weight_kg - weights[ref_idx].weight_kg, 2)

    nut_by_day = _daily_nutrition_totals(db)
    score_info = _compute_day_score(
        recovery_bio,
        rhr_base,
        hrv_base,
        _training_acwr(loads, today_ref),
        strain_score=_yesterday_strain_score(loads, bio_by_day, today_ref),
        nutrition_score=_yesterday_nutrition_score(nut_by_day, today_ref, latest_weight),
    )

    recent_workouts = db.query(Workout).order_by(Workout.started_at.desc()).limit(5).all()
    recent_cardio = db.query(CardioActivity).filter(CardioActivity.source != "hevy_legacy").order_by(CardioActivity.started_at.desc()).limit(5).all()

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
        "nap_minutes_latest": recovery_bio.nap_minutes if recovery_bio else None,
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
