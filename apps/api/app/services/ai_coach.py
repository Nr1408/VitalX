from __future__ import annotations

import json
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ConnectorConfig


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

    if 0.8 <= acwr <= 1.25:
        wins.append(f"Acute-to-Chronic Workload Ratio is {acwr:.2f} — right in the productive sweet spot (0.8–1.25).")
    elif acwr > 1.25:
        risks.append(f"ACWR climbed to {acwr:.2f} from combined lifting ({snap['week_strength_load']:.0f}) and cardio ({snap['week_cardio_load']:.0f}) load.")
        recommendations.append("Trim 1–2 working sets per compound lift or swap tomorrow's tempo run for easy Zone 2.")
    else:
        recommendations.append("You have training headroom (ACWR below 0.8) — safe to progress load or add an extra cardio session.")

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
    if kcal_7d is not None and snap.get("acwr", 1.0) > 1.2 and w_delta is not None and w_delta < -0.7:
        risks.append(f"High training load (ACWR {snap['acwr']:.2f}) paired with {kcal_7d:.0f} kcal/day average increases under-recovery risk.")

    if not recommendations:
        recommendations.append("Stay consistent with your planned split, keep protein high (1.6–2.0 g/kg), and maintain 8k+ daily steps.")
    if not wins:
        wins.append(f"Logged {snap['week_volume_kg']:,.0f} kg of lifting volume and {snap['week_cardio_km']:.1f} km of cardio in the last 7 days.")
    if not risks:
        risks.append("No acute overtraining flags detected right now — keep monitoring morning resting HR.")

    nut_clause = (
        f", and MyFitnessPal nutrition ({kcal_7d:.0f} kcal/day, {snap.get('protein_avg_7d', 0):.0f}g protein)"
        if kcal_7d is not None
        else ""
    )
    summary = (
        f"Your VitalX Recovery Score is {score}/100 ({snap['headline']}). "
        f"Combining your Gadgetbridge watch biometrics ({sleep_latest or 0:.1f}h sleep, {rhr_latest or 0:.0f} bpm RHR), "
        f"Hevy lifting volume ({snap['week_volume_kg']:,.0f} kg this week), "
        f"Strava / watch cardio ({snap['week_cardio_km']:.1f} km this week){nut_clause}, your ACWR sits at {acwr:.2f}. "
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
            if resp.status_code == 200:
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
            if resp.status_code == 200:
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
            if resp.status_code == 200:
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
            if resp.status_code == 200:
                text = resp.json()["message"]["content"]
                return ("ollama", text)

    return None


async def generate_recovery_insight(db: Session, snap: dict[str, Any]) -> dict[str, Any]:
    cfg = _get_ai_config(db)
    fallback = _builtin_analysis(snap)
    if cfg["provider"] == "builtin":
        return fallback

    system_prompt = (
        "You are VitalX AI, an evidence-based sports scientist and recovery coach. "
        "Respond strictly with valid JSON containing keys: "
        '"summary" (string, 2-3 sentences), "recommendations" (array of 3 concise strings), '
        '"risks" (array of 1-3 concise strings), "wins" (array of 1-3 concise strings).'
    )
    user_prompt = f"Analyze this athlete snapshot from Hevy, Strava, Simple Weight Tracker, MyFitnessPal, and Gadgetbridge (Health Connect):\n{json.dumps(snap)}"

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
        return fallback


async def answer_coach_question(db: Session, question: str, snap: dict[str, Any]) -> dict[str, Any]:
    cfg = _get_ai_config(db)
    system_prompt = (
        "You are VitalX AI Coach. Answer the athlete's question concisely using the exact metrics from their "
        "Hevy workouts, Strava/watch cardio, Simple Weight Tracker logs, MyFitnessPal daily food/macros, and Gadgetbridge watch biometrics."
    )
    user_prompt = f"Athlete snapshot:\n{json.dumps(snap)}\n\nQuestion: {question}"

    if cfg["provider"] != "builtin":
        try:
            res = await _call_llm(cfg, system_prompt, user_prompt)
            if res:
                provider_name, text = res
                return {
                    "provider": provider_name,
                    "answer": text.strip(),
                    "highlights": [
                        f"Recovery: {snap['score']}/100 ({snap['headline']})",
                        f"ACWR: {snap['acwr']:.2f}",
                        f"Latest Sleep: {snap.get('sleep_hours_latest') or '—'}h",
                    ],
                    "context_snapshot": snap,
                }
        except Exception:
            pass

    q = question.lower()
    builtin = _builtin_analysis(snap)
    if any(k in q for k in ("sleep", "tired", "fatigue", "rest")):
        answer = (
            f"Your last logged sleep was {snap.get('sleep_hours_latest') or 0:.1f}h "
            f"(14-day baseline: {snap.get('sleep_baseline') or 0:.1f}h) with a resting HR of "
            f"{snap.get('rhr_latest') or 0:.0f} bpm (baseline: {snap.get('rhr_baseline') or 0:.1f} bpm). "
            f"{builtin['recommendations'][0]}"
        )
    elif any(k in q for k in ("run", "cardio", "strava", "pace")):
        answer = (
            f"Over the last 7 days you logged {snap['week_cardio_km']:.1f} km across Strava "
            f"(cardio load {snap['week_cardio_load']:.0f}) alongside {snap['week_strength_load']:.0f} strength load, "
            f"putting your ACWR at {snap['acwr']:.2f}. "
            + ("You are primed for a quality run today." if snap["score"] >= 76 else "Favor an easy Zone 2 pace today to protect recovery.")
        )
    elif any(k in q for k in ("food", "macro", "calorie", "protein", "carb", "fat", "eat", "diet", "nutrition", "mfp", "fitnesspal")):
        answer = (
            f"From MyFitnessPal, your 7-day average is {snap.get('calories_avg_7d') or 0:.0f} kcal/day: "
            f"{snap.get('protein_avg_7d') or 0:.0f}g protein ({snap.get('protein_g_per_kg') or 0:.2f} g/kg), "
            f"{snap.get('carbs_avg_7d') or 0:.0f}g carbs, and {snap.get('fat_avg_7d') or 0:.0f}g fat. "
            f"Latest day logged: {snap.get('calories_latest') or 0:.0f} kcal "
            f"({snap.get('protein_latest_g') or 0:.0f}P / {snap.get('carbs_latest_g') or 0:.0f}C / {snap.get('fat_latest_g') or 0:.0f}F). "
            + ("Protein is dialed in for your training load." if (snap.get('protein_g_per_kg') or 0) >= 1.6 else "Aim to bring protein closer to 1.6–2.0 g/kg for optimal recovery.")
        )
    elif any(k in q for k in ("weight", "cut", "bulk", "recomp")):
        answer = (
            f"Your latest weight is {snap.get('latest_weight_kg') or 0:.1f} kg "
            f"(14-day change: {snap.get('weight_delta_14d') or 0:+.2f} kg). "
            "Pair that trend with your lifting volume "
            f"({snap['week_volume_kg']:,.0f} kg this week) to confirm you're holding strength while adjusting body mass."
        )
    elif any(k in q for k in ("train", "lift", "workout", "push", "pull", "leg", "today", "hevy")):
        answer = (
            f"With a Recovery Score of {snap['score']}/100 ({snap['headline']}) and ACWR of {snap['acwr']:.2f}: "
            f"{snap['readiness_advice']} "
            f"Recent lifting volume this week is {snap['week_volume_kg']:,.0f} kg."
        )
    else:
        answer = builtin["summary"]

    return {
        "provider": "builtin",
        "answer": answer,
        "highlights": [
            f"Recovery: {snap['score']}/100 ({snap['headline']})",
            f"Sleep: {snap.get('sleep_hours_latest') or '—'}h vs {snap.get('sleep_baseline') or '—'}h avg",
            f"RHR: {snap.get('rhr_latest') or '—'} bpm • ACWR: {snap['acwr']:.2f}",
        ],
        "context_snapshot": snap,
    }
