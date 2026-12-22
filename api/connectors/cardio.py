from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from api.models import CardioActivity


def upsert_cardio_activity(db: Session, external_id: str, data: dict[str, Any]) -> bool:
    existing = db.query(CardioActivity).filter(CardioActivity.external_id == external_id).first()
    if existing:
        for key, value in data.items():
            setattr(existing, key, value)
        existing.is_demo = False
        return False
    db.add(CardioActivity(external_id=external_id, is_demo=False, **data))
    return True
