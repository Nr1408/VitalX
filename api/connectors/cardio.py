from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from api.models import CardioActivity


def _as_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _alt_external_id(external_id: str) -> str | None:
    if external_id.startswith("hc-ex:"):
        return "hc-" + external_id[len("hc-ex:"):]
    if external_id.startswith("hc-"):
        return "hc-ex:" + external_id[len("hc-"):]
    return None


def _find_matching_cardio(
    db: Session,
    external_id: str,
    started_at: datetime | None,
    activity_type: str | None,
) -> CardioActivity | None:
    candidates = [external_id]
    alt = _alt_external_id(external_id)
    if alt:
        candidates.append(alt)

    existing = (
        db.query(CardioActivity)
        .filter(CardioActivity.external_id.in_(candidates))
        .order_by(CardioActivity.id.asc())
        .first()
    )
    if existing:
        return existing

    if started_at is not None and activity_type:
        target_ts = _as_utc(started_at)
        rows = (
            db.query(CardioActivity)
            .filter(
                CardioActivity.source != "hevy_legacy",
                CardioActivity.is_demo.is_(False),
            )
            .all()
        )
        act_lower = activity_type.strip().lower()
        for row in rows:
            if (row.activity_type or "").strip().lower() != act_lower:
                continue
            if abs((_as_utc(row.started_at) - target_ts).total_seconds()) <= 120:
                return row
    return None


def upsert_cardio_activity(db: Session, external_id: str, data: dict[str, Any]) -> bool:
    existing = _find_matching_cardio(
        db,
        external_id=external_id,
        started_at=data.get("started_at"),
        activity_type=data.get("activity_type"),
    )
    if existing:
        incoming_name = str(data.get("name") or "").strip()
        existing_name = str(existing.name or "").strip()
        for key, value in data.items():
            if (
                key == "name"
                and incoming_name == "Health Connect Activity"
                and existing_name
                and existing_name != "Health Connect Activity"
            ):
                continue
            if value is None and getattr(existing, key, None) is not None and key in ("avg_hr", "max_hr", "calories"):
                continue
            setattr(existing, key, value)
        existing.is_demo = False
        return False
    db.add(CardioActivity(external_id=external_id, is_demo=False, **data))
    return True


def deduplicate_cardio_activities(db: Session) -> int:
    """Merge/remove duplicate cardio rows recorded at the same timestamp."""
    rows = (
        db.query(CardioActivity)
        .filter(CardioActivity.source != "hevy_legacy")
        .order_by(CardioActivity.started_at.desc(), CardioActivity.id.asc())
        .all()
    )
    kept: list[CardioActivity] = []
    deleted = 0

    # Prefer named/realistic rows (not "Health Connect Activity") first
    def _rank(r: CardioActivity) -> tuple[int, int, float, int]:
        is_generic = 1 if (r.name or "").strip() == "Health Connect Activity" else 0
        is_legacy_hc = 0 if (r.external_id or "").startswith("hc-ex:") else 1
        # If both generic or both named, prefer realistic (non-inflated) distance
        return (is_generic, is_legacy_hc, r.distance_km or 0.0, r.id)

    for row in sorted(rows, key=_rank):
        row_ts = _as_utc(row.started_at)
        row_type = (row.activity_type or "").strip().lower()
        match = None
        for k in kept:
            if (k.activity_type or "").strip().lower() == row_type and abs((_as_utc(k.started_at) - row_ts).total_seconds()) <= 120:
                match = k
                break
        if match:
            if match.avg_hr is None and row.avg_hr is not None:
                match.avg_hr = row.avg_hr
            if match.calories is None and row.calories is not None:
                match.calories = row.calories
            db.delete(row)
            deleted += 1
        else:
            kept.append(row)

    if deleted:
        db.commit()
    return deleted
