from __future__ import annotations

import json
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RecoveryAnalysis
from app.schemas import AIChatRequest, AIChatResponse
from app.services.ai_coach import answer_coach_question, generate_recovery_insight
from app.services.recovery_engine import build_snapshot

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.post("/analyze")
async def run_recovery_analysis(db: Session = Depends(get_db)):
    snap = build_snapshot(db)
    insight = await generate_recovery_insight(db, snap)
    ref_day = date.fromisoformat(snap["reference_day"])

    can_persist = (
        snap["score"] is not None
        and snap["acwr"] is not None
        and all(snap[key] is not None for key in ("sleep_component", "rhr_component", "load_component"))
    )
    if can_persist:
        record = RecoveryAnalysis(
            day=ref_day,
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
        db.add(record)
        db.commit()
        db.refresh(record)
        generated_at = record.created_at.isoformat()
    else:
        generated_at = datetime.now(timezone.utc).isoformat()

    return {
        "snapshot": snap,
        "insight": {
            **insight,
            "generated_at": generated_at,
        },
        "persisted": can_persist,
    }


@router.post("/chat", response_model=AIChatResponse)
async def chat_with_coach(payload: AIChatRequest, db: Session = Depends(get_db)):
    snap = build_snapshot(db)
    result = await answer_coach_question(db, payload.question, snap)
    return AIChatResponse(**result)
