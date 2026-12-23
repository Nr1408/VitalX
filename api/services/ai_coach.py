from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from typing import Any

import httpx
from sqlalchemy.orm import Session

from api.config import settings
from api.models import BodyMetric, CardioActivity, ConnectorConfig, DailyBiometric, NutritionEntry, Workout, WorkoutSet

logger = logging.getLogger(__name__)


def _get_ai_config(db: Session) -> dict[str, Any]:
    row = db.query(ConnectorConfig).filter(ConnectorConfig.key == "ai_provider").first()
    cfg = json.loads(row.config_json) if row and row.config_json else {}
    return {
        "provider": (cfg.get("provider") or settings.ai_provider or "builtin").lower(),
        "gemini_api_key": cfg.get("gemini_api_key") or settings.gemini_api_key,
        "gemini_model": cfg.get("gemini_model") or settings.gemini_model,
        "openai_api_key": cfg.get("openai_api_key") or settings.openai_api_key,
        "openai_model": cfg.get("openai_model") or settings.openai_model,
        "anthropic_api_key": cfg.get("anthropic_api_key") or settings.anthropic_api_key,
        "anthropic_model": cfg.get("anthropic_model") or settings.anthropic_model,
        "ollama_base_url": cfg.get("ollama_base_url") or settings.ollama_base_url,
        "ollama_model": cfg.get("ollama_model") or settings.ollama_model,
    }


def build_coach_context(db: Session, snap: dict[str, Any]) -> dict[str, Any]:
    reference_day = date.fromisoformat(snap["reference_day"])
    start_28d = reference_day - timedelta(days=27)
    start_7d = reference_day - timedelta(days=6)
    start_30d = reference_day - timedelta(days=29)

    all_biometrics = [
        row
        for row in db.query(DailyBiometric).order_by(DailyBiometric.day.asc()).all()
        if row.day <= reference_day
    ]
    biometrics = [row for row in all_biometrics if start_28d <= row.day <= reference_day]
    recent_biometrics = [row for row in biometrics if row.day >= start_7d]
    latest_bio = all_biometrics[-1] if all_biometrics else None

    all_workouts = [
        row
        for row in db.query(Workout).order_by(Workout.started_at.desc()).all()
        if row.started_at.date() <= reference_day
    ]
    workouts = [row for row in all_workouts if start_28d <= row.started_at.date() <= reference_day]
    workouts_7d = [row for row in workouts if row.started_at.date() >= start_7d]
    recent_workouts = all_workouts[:8]
    all_cardio = (
        db.query(CardioActivity)
        .filter(CardioActivity.source != "hevy_legacy")
        .order_by(CardioActivity.started_at.desc())
        .all()
    )
    all_cardio = [row for row in all_cardio if row.started_at.date() <= reference_day]
    cardio = [
        row
        for row in all_cardio
        if start_28d <= row.started_at.date() <= reference_day
    ]
    cardio_7d = [row for row in cardio if row.started_at.date() >= start_7d]
    recent_cardio = all_cardio[:6]

    all_nutrition_rows = [
        row
        for row in db.query(NutritionEntry).order_by(NutritionEntry.day.asc()).all()
        if row.day <= reference_day
    ]
    all_nutrition_by_day: dict[date, dict[str, float]] = {}
    nutrition_by_day: dict[date, dict[str, float]] = {}
    for row in all_nutrition_rows:
        summaries = [all_nutrition_by_day]
        if start_28d <= row.day <= reference_day:
            summaries.append(nutrition_by_day)
        for nutrition_summary in summaries:
            daily = nutrition_summary.setdefault(
                row.day,
                {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "water_ml": 0.0},
            )
            daily["calories"] += row.calories
            daily["protein_g"] += row.protein_g
            daily["carbs_g"] += row.carbs_g
            daily["fat_g"] += row.fat_g
            daily["water_ml"] += row.water_ml or 0.0
    recent_nutrition_days = sorted(nutrition_by_day)[-7:]

    all_weights = [
        row
        for row in db.query(BodyMetric).order_by(BodyMetric.measured_at.asc()).all()
        if row.measured_at.date() <= reference_day
    ]
    weights = [row for row in all_weights if start_30d <= row.measured_at.date() <= reference_day]
    latest_weight = weights[-1] if weights else None

    def avg(rows: list[Any], field: str) -> float | None:
        values = [getattr(row, field) for row in rows if getattr(row, field) is not None]
        return round(sum(values) / len(values), 1) if values else None

    def avg_nutrition(field: str) -> float | None:
        if not recent_nutrition_days:
            return None
        value = sum(nutrition_by_day[day][field] for day in recent_nutrition_days) / len(recent_nutrition_days)
        return round(value, 1)

    recent_sets = []
    muscle_volume_7d: dict[str, float] = {}
    for workout in recent_workouts:
        is_7d = workout.started_at.date() >= start_7d
        for workout_set in workout.sets:
            if is_7d and workout_set.set_type != "warmup":
                muscle_volume_7d[workout_set.muscle_group] = round(
                    muscle_volume_7d.get(workout_set.muscle_group, 0.0) + (workout_set.weight_kg * workout_set.reps),
                    1,
                )
            recent_sets.append(
                {
                    "date": workout.started_at.date().isoformat(),
                    "workout": workout.title,
                    "exercise": workout_set.exercise_name,
                    "muscle_group": workout_set.muscle_group,
                    "weight_kg": workout_set.weight_kg,
                    "reps": workout_set.reps,
                    "sets": 1,
                }
            )
    recent_sets = recent_sets[:30]

    sleep_rhr_pairs = [
        {"day": row.day.isoformat(), "sleep_hours": row.sleep_hours, "nap_minutes": row.nap_minutes, "resting_hr": row.resting_hr, "hrv_ms": row.hrv_ms}
        for row in biometrics[-14:]
        if row.sleep_hours is not None or row.resting_hr is not None
    ]

    return {
        "window": {"from": start_28d.isoformat(), "to": reference_day.isoformat()},
        "biometrics": {
            "days_logged_28d": len(biometrics),
            "nap_days_28d": sum(1 for row in biometrics if (row.nap_minutes or 0) > 0),
            "latest": (
                {
                    "day": latest_bio.day.isoformat(),
                    "sleep_hours": latest_bio.sleep_hours,
                    "nap_minutes": latest_bio.nap_minutes,
                    "resting_hr_bpm": latest_bio.resting_hr,
                    "hrv_ms": latest_bio.hrv_ms,
                    "steps": latest_bio.steps,
                }
                if latest_bio
                else None
            ),
            "avg_sleep_hours_7d": avg(recent_biometrics, "sleep_hours"),
            "avg_resting_hr_bpm_7d": avg(recent_biometrics, "resting_hr"),
            "avg_hrv_ms_7d": avg(recent_biometrics, "hrv_ms"),
            "avg_steps_7d": avg(recent_biometrics, "steps"),
            "recent_sleep_rhr_14d": sleep_rhr_pairs,
        },
        "training": {
            "strength_sessions_7d": len(workouts_7d),
            "strength_sessions_28d": len(workouts),
            "strength_volume_7d_kg": round(sum(row.total_volume_kg for row in workouts_7d), 1),
            "muscle_volume_7d_kg": dict(sorted(muscle_volume_7d.items(), key=lambda x: x[1], reverse=True)),
            "recent_workouts": [
                {
                    "date": row.started_at.date().isoformat(),
                    "title": row.title,
                    "duration_min": row.duration_minutes,
                    "volume_kg": row.total_volume_kg,
                    "avg_rpe": row.avg_rpe,
                }
                for row in recent_workouts
            ],
            "recent_sets": recent_sets,
            "cardio_sessions_7d": len(cardio_7d),
            "cardio_sessions_28d": len(cardio),
            "cardio_distance_7d_km": round(sum(row.distance_km for row in cardio_7d), 1),
            "cardio_minutes_7d": round(sum(row.duration_minutes for row in cardio_7d), 1),
            "recent_cardio": [
                {
                    "date": row.started_at.date().isoformat(),
                    "name": row.name,
                    "type": row.activity_type,
                    "duration_min": row.duration_minutes,
                    "distance_km": row.distance_km,
                    "avg_hr": row.avg_hr,
                    "pace_min_km": row.avg_pace_min_km,
                }
                for row in recent_cardio
            ],
        },
        "nutrition": {
            "days_logged_28d": len(nutrition_by_day),
            "average_per_logged_day_7d": {
                field: avg_nutrition(field) for field in ("calories", "protein_g", "carbs_g", "fat_g", "water_ml")
            },
            "latest_day": (
                {"day": max(nutrition_by_day).isoformat(), **nutrition_by_day[max(nutrition_by_day)]}
                if nutrition_by_day
                else None
            ),
        },
        "body_metrics": {
            "weigh_ins_30d": len(weights),
            "latest_weight_kg": all_weights[-1].weight_kg if all_weights else None,
            "latest_weigh_in_day": all_weights[-1].measured_at.date().isoformat() if all_weights else None,
            "latest_body_fat_pct": all_weights[-1].body_fat_pct if all_weights else None,
            "change_30d_kg": round(weights[-1].weight_kg - weights[0].weight_kg, 2) if len(weights) > 1 else None,
        },
        "all_time": {
            "biometric_days": len(all_biometrics),
            "strength_sessions": len(all_workouts),
            "strength_volume_kg": round(sum(row.total_volume_kg for row in all_workouts), 1),
            "cardio_sessions": len(all_cardio),
            "cardio_distance_km": round(sum(row.distance_km for row in all_cardio), 1),
            "nutrition_days": len(all_nutrition_by_day),
            "weigh_ins": len(all_weights),
        },
    }


def _builtin_analysis(snap: dict[str, Any]) -> dict[str, Any]:
    score = snap["score"]
    acwr = snap["acwr"]
    sleep_latest = snap.get("sleep_hours_latest")
    sleep_base = snap.get("sleep_baseline")
    rhr_latest = snap.get("rhr_latest")
    rhr_base = snap.get("rhr_baseline")
    w_delta = snap.get("weight_delta_14d")

    recommendations: list[str] = []
    risks: list[str] = []
    wins: list[str] = []

    if score is None:
        return {
            "provider": "builtin",
            "summary": "There is not enough comparable sleep, recovery, or training-history data to calculate a readiness estimate yet.",
            "recommendations": [
                "Sync recent sleep and biometrics, or build at least 28 days of training history for the load-ratio estimate."
            ],
            "risks": ["A readiness score is withheld rather than filling missing signals with assumed values."],
            "wins": [],
        }

    if sleep_latest is not None and sleep_base is not None:
        if sleep_latest >= sleep_base + 0.25:
            wins.append(f"Sleep rebounded to {sleep_latest:.1f}h (+{sleep_latest - sleep_base:.1f}h vs your 14-day baseline).")
        elif sleep_latest < 6.7:
            risks.append(f"Sleep dipped to {sleep_latest:.1f}h last night — below the 7h recovery threshold.")
            recommendations.append("Aim for an extra 45–60 min of sleep tonight to restore glycogen and neural readiness.")

    if rhr_latest is not None and rhr_base is not None:
        diff = rhr_latest - rhr_base
        if diff <= -0.8:
            wins.append(f"Resting HR is {rhr_latest:.0f} bpm ({diff:+.1f} vs baseline), showing strong parasympathetic rebound.")
        elif diff >= 2.0:
            risks.append(f"Resting HR is elevated at {rhr_latest:.0f} bpm ({diff:+.1f} vs baseline), signaling residual fatigue or stress.")
            recommendations.append("Hydrate aggressively and keep cardio below Zone 3 today.")

    if acwr is not None:
        if acwr > 1.3:
            risks.append(f"ACWR is {acwr:.2f}; recent load is elevated relative to the 28-day average.")
            recommendations.append("Keep the next hard session controlled and monitor how you feel during warm-up.")
        else:
            wins.append(f"ACWR is {acwr:.2f}; recent training load is not elevated against your 28-day average.")

    if w_delta is not None:
        if -0.9 <= w_delta <= -0.15:
            wins.append(f"Body weight is trending smoothly ({w_delta:+.2f} kg over 14d), ideal for preserving lean mass.")
        elif w_delta < -1.1:
            risks.append(f"Weight dropped rapidly ({w_delta:+.2f} kg over 14d) — could amplify recovery fatigue.")
            recommendations.append("Consider adding ~200 kcal of carbs around your lifting window to protect recovery.")

    p_per_kg = snap.get("protein_g_per_kg")
    kcal_7d = snap.get("calories_avg_7d")
    if p_per_kg is not None:
        if p_per_kg >= 1.6:
            wins.append(f"MyFitnessPal protein averages {snap.get('protein_avg_7d', 0):.0f}g/day ({p_per_kg:.2f} g/kg) — optimal for muscle retention & repair.")
        else:
            risks.append(f"Protein intake is averaging {p_per_kg:.2f} g/kg — below the 1.6 g/kg target for lifting recovery.")
            recommendations.append("Add +25–35g protein (whey, Greek yogurt, eggs, or chicken) to support recovery.")
    if kcal_7d is not None and acwr is not None and acwr > 1.3 and w_delta is not None and w_delta < -0.7:
        risks.append(f"Elevated training load (ACWR {acwr:.2f}) and falling body weight coincide with {kcal_7d:.0f} kcal/day average.")

    if not recommendations:
        recommendations.append("Stay consistent with your planned split, keep protein high (1.6–2.0 g/kg), and maintain 8k+ daily steps.")
    if not wins:
        wins.append(f"The estimate uses {snap['score_coverage']}% of its weighted signals; unavailable inputs were not filled with assumed values.")
    if not risks:
        risks.append(
            "Training-load comparison is unavailable."
            if acwr is None
            else "No elevated acute-to-chronic load ratio is present in the recorded training data."
        )

    nut_clause = (
        f", and MyFitnessPal nutrition ({kcal_7d:.0f} kcal/day, {snap.get('protein_avg_7d', 0):.0f}g protein)"
        if kcal_7d is not None
        else ""
    )
    sleep_text = f"{sleep_latest:.1f}h sleep" if sleep_latest is not None else "sleep not logged"
    rhr_text = f"{rhr_latest:.0f} bpm RHR" if rhr_latest is not None else "RHR not logged"
    acwr_text = f"ACWR {acwr:.2f}" if acwr is not None else "ACWR unavailable (no chronic load baseline)"
    summary = (
        f"Your estimated readiness is {score}/100 ({snap['headline']}). "
        f"Available signals include {sleep_text}, {rhr_text}, {snap['week_volume_kg']:,.0f} kg lifting volume, "
        f"{snap['week_cardio_km']:.1f} km cardio{nut_clause}, and {acwr_text}. "
        f"{snap['readiness_advice']}"
    )

    return {
        "provider": "builtin",
        "summary": summary,
        "recommendations": recommendations[:4],
        "risks": risks[:3],
        "wins": wins[:3],
    }


async def _call_llm(cfg: dict[str, Any], system_prompt: str, user_prompt: str) -> tuple[str, str] | None:
    provider = cfg["provider"]
    async with httpx.AsyncClient(timeout=30.0) as client:
        if provider == "gemini" and cfg["gemini_api_key"]:
            model = cfg["gemini_model"]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = await client.post(
                url,
                params={"key": cfg["gemini_api_key"]},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return ("gemini", text)

        elif provider == "openai" and cfg["openai_api_key"]:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {cfg['openai_api_key']}"},
                json={
                    "model": cfg["openai_model"],
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            return ("openai", text)

        elif provider == "anthropic" and cfg["anthropic_api_key"]:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": cfg["anthropic_api_key"],
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": cfg["anthropic_model"],
                    "max_tokens": 700,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            resp.raise_for_status()
            text = resp.json()["content"][0]["text"]
            return ("anthropic", text)

        elif provider == "ollama":
            resp = await client.post(
                f"{cfg['ollama_base_url'].rstrip('/')}/api/chat",
                json={
                    "model": cfg["ollama_model"],
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            text = resp.json()["message"]["content"]
            return ("ollama", text)

    return None


async def generate_recovery_insight(db: Session, snap: dict[str, Any]) -> dict[str, Any]:
    cfg = _get_ai_config(db)
    fallback = _builtin_analysis(snap)
    if cfg["provider"] == "builtin":
        return fallback

    system_prompt = (
        "You are VitalX AI, a cautious sports recovery coach. Treat the readiness score as an estimate, not a "
        "clinically validated or diagnostic measure. Do not infer missing metrics. "
        "Respond strictly with valid JSON containing keys: "
        '"summary" (string, 2-3 sentences), "recommendations" (array of 3 concise strings), '
        '"risks" (array of 1-3 concise strings), "wins" (array of 1-3 concise strings).'
    )
    user_prompt = f"Analyze this athlete snapshot from Hevy, cardio, Simple Weight Tracker, MyFitnessPal, and Gadgetbridge (Health Connect):\n{json.dumps(snap)}"

    try:
        res = await _call_llm(cfg, system_prompt, user_prompt)
        if not res:
            return fallback
        provider_name, raw = res
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(cleaned)
        return {
            "provider": provider_name,
            "summary": str(parsed.get("summary") or fallback["summary"]),
            "recommendations": list(parsed.get("recommendations") or fallback["recommendations"]),
            "risks": list(parsed.get("risks") or fallback["risks"]),
            "wins": list(parsed.get("wins") or fallback["wins"]),
        }
    except Exception:
        logger.exception("Configured AI provider failed; using the built-in recovery brief.")
        return fallback


async def answer_coach_question(db: Session, question: str, snap: dict[str, Any]) -> dict[str, Any]:
    cfg = _get_ai_config(db)
    health_context = build_coach_context(db, snap)
    response_context = {**snap, "health_context": health_context}
    system_prompt = (
        "You are VitalX AI Coach. Answer the athlete's question concisely using the exact metrics from their "
        "Hevy workouts, cardio activity, Simple Weight Tracker logs, MyFitnessPal daily food/macros, and Gadgetbridge watch biometrics. "
        "Use only the supplied health context, and say when the requested data is not available rather than guessing."
    )
    user_prompt = f"Athlete health context:\n{json.dumps(response_context, default=str)}\n\nQuestion: {question}"

    def metric(value: Any, unit: str, digits: int = 1) -> str:
        return f"{value:.{digits}f} {unit}" if value is not None else "not logged"

    if cfg["provider"] != "builtin":
        try:
            res = await _call_llm(cfg, system_prompt, user_prompt)
            if res:
                provider_name, text = res
                return {
                    "provider": provider_name,
                    "answer": text.strip(),
                    "highlights": [
                        f"Readiness estimate: {snap['score']}/100" if snap["score"] is not None else "Readiness estimate unavailable",
                        f"ACWR: {snap['acwr']:.2f}" if snap["acwr"] is not None else "ACWR: unavailable",
                        f"Latest sleep: {metric(snap.get('sleep_hours_latest'), 'h')}",
                    ],
                    "context_snapshot": response_context,
                }
        except Exception:
            logger.exception("Configured AI provider failed to answer the coach question; using built-in coach.")
        else:
            logger.warning("Configured AI provider %s returned no response; using built-in coach.", cfg["provider"])

    q = question.lower()
    builtin = _builtin_analysis(snap)
    bio = health_context["biometrics"]
    training = health_context["training"]
    nutrition = health_context["nutrition"]
    body = health_context["body_metrics"]
    latest_bio = bio["latest"] or {}
    recent_sleep = metric(latest_bio.get("sleep_hours"), "h")
    recent_rhr = metric(latest_bio.get("resting_hr_bpm"), "bpm", 0)
    all_time = health_context["all_time"]
    question_terms = set(re.findall(r"[a-z0-9]+", q))
    exercise_names = [row[0] for row in db.query(WorkoutSet.exercise_name).distinct().all()]
    exercise_matches = [
        (len(set(re.findall(r"[a-z0-9]+", name.lower())) & question_terms), name)
        for name in exercise_names
    ]
    best_match_count = max((count for count, _ in exercise_matches), default=0)
    matching_exercise_names = [name for count, name in exercise_matches if count == best_match_count and count > 0]
    latest_exercise_set = (
        db.query(WorkoutSet, Workout)
        .join(Workout, WorkoutSet.workout_id == Workout.id)
        .filter(WorkoutSet.exercise_name.in_(matching_exercise_names))
        .order_by(Workout.started_at.desc())
        .first()
        if matching_exercise_names
        else None
    )
    asked_for_exercise = any(
        term in q for term in ("bench", "squat", "deadlift", "press", "row", "curl", "pulldown", "pull up", "push up", "lunge")
    )

    is_greeting = bool(re.fullmatch(r"(hi|hello|hey|yo|hola|good\s*(morning|afternoon|evening)|howdy)[\s!?.]*", q.strip()))
    is_training_decision = (
        ("lift" in q and ("cardio" in q or "zone 2" in q))
        or any(p in q for p in ("should i ", "what should i do", "lift heavy", "today's workout", "train today"))
    )
    is_sleep_rhr_link = ("sleep" in q) and any(k in q for k in ("resting heart rate", "rhr", "heart rate", "hrv", "affect"))
    is_nutrition_load_link = any(k in q for k in ("calorie", "protein", "macro", "nutrition", "mfp", "fitnesspal", "diet", "food", "eat"))

    if is_greeting:
        recent = training["recent_workouts"]
        last_w = f"{recent[0]['title']} ({recent[0]['date']})" if recent else "none logged recently"
        score_label = f"{snap['score']}/100 ({snap['headline']})" if snap["score"] is not None else "awaiting recovery signals"
        answer = (
            f"Hey! Your readiness for {snap['reference_day']} is {score_label}. "
            f"Sleep: {recent_sleep}, RHR: {recent_rhr}, 7-day lifting: {training['strength_sessions_7d']} sessions ({training['strength_volume_7d_kg']:,.0f} kg), last workout: {last_w}. "
            f"{snap['readiness_advice']} Ask me anything about today's training, sleep/naps, RHR, cardio, or nutrition."
        )
    elif any(term in q for term in ("all time", "overall", "all my data", "everything")):
        answer = (
            f"Across all saved history, VitalX has {all_time['biometric_days']} biometric days, "
            f"{all_time['strength_sessions']} strength sessions ({all_time['strength_volume_kg']:,.0f} kg recorded volume), "
            f"{all_time['cardio_sessions']} cardio activities ({all_time['cardio_distance_km']:.1f} km), "
            f"{all_time['nutrition_days']} nutrition days, and {all_time['weigh_ins']} weigh-ins. "
            f"In the recent 7-day window: {training['strength_sessions_7d']} strength sessions, "
            f"{training['cardio_sessions_7d']} cardio sessions, and {nutrition['days_logged_28d']} nutrition days "
            f"within the 28-day context window. {builtin['summary']}"
        )
    elif is_training_decision:
        score = snap.get("score")
        acwr = snap.get("acwr")
        recent_w = training["recent_workouts"]
        last_title = recent_w[0]["title"] if recent_w else "your last workout"
        last_date = recent_w[0]["date"] if recent_w else "recently"
        muscles_7d = training.get("muscle_volume_7d_kg") or {}
        top_muscles = ", ".join(f"{m} ({v:,.0f} kg)" for m, v in list(muscles_7d.items())[:3])
        if score is not None and score >= 75 and (acwr is None or acwr <= 1.3):
            rec = (
                f"You're green-lit to lift heavy today (Readiness {score}/100, sleep {recent_sleep}, RHR {recent_rhr}"
                + (f", ACWR {acwr:.2f}" if acwr is not None else "")
                + "). "
            )
            if recent_w:
                rec += f"Since your most recent session was {last_title} on {last_date}, target fresh muscle groups"
                if top_muscles:
                    rec += f" (7d highest tonnage so far: {top_muscles})."
                else:
                    rec += "."
        elif score is not None and score >= 55:
            rec = (
                f"Moderate readiness ({score}/100, sleep {recent_sleep}, RHR {recent_rhr}"
                + (f", ACWR {acwr:.2f}" if acwr is not None else "")
                + "). Opt for controlled hypertrophy/technique work (RPE 7–8) or 30–45 min Zone 2 cardio instead of max-effort singles."
            )
        else:
            rec = (
                f"Readiness is conservative ({score}/100, sleep {recent_sleep}, RHR {recent_rhr}). "
                f"Prioritize Zone 2 cardio, mobility, and sleep recovery today rather than heavy lifting."
            )
        answer = rec
    elif is_sleep_rhr_link:
        pairs = bio.get("recent_sleep_rhr_14d") or []
        well_slept = [p["resting_hr"] for p in pairs if p.get("sleep_hours") is not None and p["sleep_hours"] >= 7.2 and p.get("resting_hr") is not None]
        short_slept = [p["resting_hr"] for p in pairs if p.get("sleep_hours") is not None and p["sleep_hours"] < 7.0 and p.get("resting_hr") is not None]
        if well_slept and short_slept:
            w_avg = sum(well_slept) / len(well_slept)
            s_avg = sum(short_slept) / len(short_slept)
            diff = s_avg - w_avg
            trend_note = (
                f"Your RHR averages {abs(diff):.1f} bpm {'higher' if diff > 0 else 'lower'} after <7h sleep ({s_avg:.1f} bpm) vs ≥7.2h sleep ({w_avg:.1f} bpm)."
            )
        else:
            trend_note = (
                f"Your 7-day average sleep is {metric(bio['avg_sleep_hours_7d'], 'h')} and 7-day RHR is {metric(bio['avg_resting_hr_bpm_7d'], 'bpm', 0)}."
            )
        nap_note = f" You also logged naps on {bio['nap_days_28d']} day(s) in the last 28 days." if bio.get("nap_days_28d") else ""
        answer = (
            f"Latest sleep was {recent_sleep} with RHR at {recent_rhr} (14d baseline {metric(snap.get('rhr_baseline'), 'bpm', 1)}). "
            f"{trend_note}{nap_note} Consistent 7.5h+ sleep keeps parasympathetic tone high and RHR low."
        )
    elif is_nutrition_load_link:
        averages = nutrition["average_per_logged_day_7d"]
        if nutrition["days_logged_28d"]:
            p_per_kg = snap.get("protein_g_per_kg")
            p_note = (
                f" ({p_per_kg:.2f} g/kg at {body['latest_weight_kg']:.1f} kg — "
                + ("right in the optimal 1.6–2.2 g/kg muscle recovery range)" if p_per_kg >= 1.6 else "slightly below the 1.6 g/kg target for lifting recovery)")
                if p_per_kg is not None and body.get("latest_weight_kg")
                else ""
            )
            w_delta = snap.get("weight_delta_14d")
            cal_note = (
                f" With 14d weight change at {w_delta:+.2f} kg alongside {training['strength_volume_7d_kg']:,.0f} kg weekly lifting volume, "
                + ("intake is supporting lean mass well." if w_delta >= -0.8 else "watch for fatigue if the deficit deepens.")
                if w_delta is not None
                else f" alongside {training['strength_volume_7d_kg']:,.0f} kg weekly lifting volume."
            )
            answer = (
                f"Over your recent 7 logged days, MyFitnessPal averages {metric(averages['calories'], 'kcal', 0)}/day, "
                f"{metric(averages['protein_g'], 'g protein')}{p_note}, {metric(averages['carbs_g'], 'g carbs')}, and "
                f"{metric(averages['fat_g'], 'g fat')}.{cal_note}"
            )
        else:
            answer = "I don't have nutrition entries in the last 28 days. Log or sync meals to compare intake against your training load."
    else:
        answer = ""

    if answer:
        pass
    elif latest_exercise_set:
        workout_set, workout = latest_exercise_set
        answer = (
            f"Your latest logged {workout_set.exercise_name} was on {workout.started_at.date().isoformat()} "
            f"during {workout.title}: {workout_set.weight_kg:g} kg for {workout_set.reps} reps."
        )
    elif asked_for_exercise:
        answer = (
            "I couldn't find set-level records for that exercise in your saved workouts, so I can't give you "
            "a reliable weight or rep count. Workout summaries are available, but some sessions may not have "
            "synced their individual sets."
        )
    elif any(k in q for k in ("sleep", "nap", "tired", "fatigue", "rest")):
        if latest_bio:
            nap_txt = f" (including {latest_bio['nap_minutes']:.0f} min nap)" if latest_bio.get("nap_minutes") else ""
            answer = (
                f"Most recent logged sleep: {recent_sleep}{nap_txt}; your 7-day average is "
                f"{metric(bio['avg_sleep_hours_7d'], 'h')}. Resting HR was {recent_rhr} "
                f"(7-day average {metric(bio['avg_resting_hr_bpm_7d'], 'bpm', 0)}) and HRV "
                f"averaged {metric(bio['avg_hrv_ms_7d'], 'ms')}. "
                f"{bio['days_logged_28d']} biometric days are available in the recent window "
                f"({all_time['biometric_days']} total). "
                f"{builtin['recommendations'][0]}"
            )
        else:
            answer = "I don't have sleep or biometric records in the last 28 days yet. Sync your watch data and ask again."
    elif "step" in q or "heart rate" in q or "hrv" in q or "biometric" in q:
        if latest_bio:
            answer = (
                f"Your latest biometric record ({latest_bio['day']}) has {metric(latest_bio.get('steps'), 'steps', 0)} steps, "
                f"{recent_rhr} resting HR, and {metric(latest_bio.get('hrv_ms'), 'ms')} HRV. "
                f"Across the last 7 logged days, averages were {metric(bio['avg_steps_7d'], 'steps', 0)} steps, "
                f"{metric(bio['avg_resting_hr_bpm_7d'], 'bpm', 0)} resting HR, and {metric(bio['avg_hrv_ms_7d'], 'ms')} HRV."
            )
        else:
            answer = "No biometric records were logged in the last 28 days. Connect and sync your health-data source to see these metrics."
    elif any(k in q for k in ("weight", "weigh", "body fat", "cut", "bulk", "recomp")):
        if body["latest_weight_kg"] is not None:
            change = metric(body["change_30d_kg"], "kg")
            body_fat_text = (
                f" ({body['latest_body_fat_pct']:.1f}% body fat)"
                if body["latest_body_fat_pct"] is not None
                else ""
            )
            answer = (
                f"Your latest weigh-in is {body['latest_weight_kg']:.2f} kg on {body['latest_weigh_in_day']}"
                f"{body_fat_text}. "
                f"You have {body['weigh_ins_30d']} weigh-ins in the last 30 days ({all_time['weigh_ins']} total); "
                f"the recent first-to-latest change is {change}. "
                f"Your 14-day change is {metric(snap.get('weight_delta_14d'), 'kg')}."
            )
        else:
            answer = "No weigh-ins were logged in the last 30 days. Sync or add a body-weight entry to review your trend."
    elif any(k in q for k in ("run", "cardio", "pace", "cycle", "bike")):
        latest_cardio = training["recent_cardio"][0] if training["recent_cardio"] else None
        latest_text = (
            f" Most recent: {latest_cardio['name']} on {latest_cardio['date']} "
            f"({latest_cardio['distance_km']:.1f} km in {latest_cardio['duration_min']:.0f} min)."
            if latest_cardio
            else ""
        )
        answer = (
            f"In the last 7 days you logged {training['cardio_sessions_7d']} cardio sessions, "
            f"{training['cardio_distance_7d_km']:.1f} km, and {training['cardio_minutes_7d']:.0f} minutes. "
            f"Your 7-day strength volume was {training['strength_volume_7d_kg']:,.0f} kg. "
            f"{all_time['cardio_sessions']} cardio activities ({all_time['cardio_distance_km']:.1f} km) are in saved history. "
            f"{latest_text} {snap['readiness_advice']}"
        )
    elif any(k in q for k in ("train", "lift", "workout", "push", "pull", "leg", "today", "hevy", "exercise")):
        recent = training["recent_workouts"]
        last_session = (
            f"Your latest strength session was {recent[0]['title']} on {recent[0]['date']} "
            f"({recent[0]['volume_kg']:,.0f} kg volume, {recent[0]['duration_min']:.0f} min). "
            if recent
            else "No strength sessions were logged in the last 28 days. "
        )
        score_text = f"Readiness estimate {snap['score']}/100. " if snap["score"] is not None else "Readiness estimate unavailable due to missing signals. "
        answer = (
            f"{last_session}{training['strength_sessions_7d']} strength sessions were logged in the last 7 days, "
            f"with {training['strength_volume_7d_kg']:,.0f} kg total volume. All-time: "
            f"{all_time['strength_sessions']} sessions and {all_time['strength_volume_kg']:,.0f} kg. {score_text}"
            f"{snap['readiness_advice']}"
        )
    elif any(k in q for k in ("readiness", "score", "acwr", "recovery")):
        answer = builtin["summary"]
    else:
        answer = (
            f"{builtin['summary']} Last 7 days: {training['strength_sessions_7d']} strength sessions, "
            f"{training['cardio_sessions_7d']} cardio sessions; nutrition averages are available for "
            f"{nutrition['days_logged_28d']} logged days in the last 28 days. "
            f"Ask me about sleep, biometrics, workouts, cardio, nutrition, or weight for a focused breakdown."
        )

    return {
        "provider": "builtin",
        "answer": answer,
        "highlights": [
            f"Readiness estimate: {snap['score']}/100" if snap["score"] is not None else "Readiness estimate unavailable",
            f"Sleep: {metric(snap.get('sleep_hours_latest'), 'h')} • Steps: {metric(bio['avg_steps_7d'], 'steps', 0)} avg",
            f"Training: {training['strength_sessions_7d']} strength / {training['cardio_sessions_7d']} cardio this week",
        ],
        "context_snapshot": response_context,
    }
