from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import BodyMetric


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, (int, float)):
        ts = value / 1000.0 if value > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if not value:
        return datetime.now(timezone.utc)
    cleaned = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y",
    ):
        try:
            return datetime.strptime(str(value).strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _pick(row: dict[str, Any], candidates: list[str]) -> Any:
    lower_map = {str(k).strip().lower(): v for k, v in row.items()}
    for c in candidates:
        if c in lower_map and lower_map[c] not in (None, ""):
            return lower_map[c]
    for k, v in lower_map.items():
        if any(c in k for c in candidates) and v not in (None, ""):
            return v
    return None


def _upsert_weight(
    db: Session,
    measured_at: datetime,
    weight_kg: float,
    body_fat_pct: float | None = None,
    bmi: float | None = None,
    notes: str | None = None,
    source: str = "simple_weight_tracker",
    external_key: str | None = None,
) -> bool:
    if weight_kg < 20 or weight_kg > 350:
        return False
    ext_key = external_key or f"{source}:{measured_at.date().isoformat()}:{round(weight_kg, 2)}"
    existing = db.query(BodyMetric).filter(BodyMetric.external_key == ext_key).first()
    if not existing and external_key:
        # Reuse an earlier Health Connect import of the same measurement.
        existing = db.query(BodyMetric).filter(
            BodyMetric.measured_at == measured_at,
            BodyMetric.weight_kg == round(weight_kg, 2),
            BodyMetric.source.in_([source, "health_connect"]),
            BodyMetric.is_demo.is_(False),
        ).first()
        if existing:
            existing.external_key = ext_key
            existing.source = source
    if existing:
        existing.weight_kg = round(weight_kg, 2)
        if body_fat_pct is not None:
            existing.body_fat_pct = round(body_fat_pct, 2)
        if bmi is not None:
            existing.bmi = round(bmi, 2)
        if notes:
            existing.notes = notes
        existing.is_demo = False
        return False

    db.add(
        BodyMetric(
            measured_at=measured_at,
            source=source,
            weight_kg=round(weight_kg, 2),
            body_fat_pct=round(body_fat_pct, 2) if body_fat_pct is not None else None,
            bmi=round(bmi, 2) if bmi is not None else None,
            notes=notes,
            external_key=ext_key,
            is_demo=False,
        )
    )
    return True


def import_weight_file(db: Session, filename: str, content_bytes: bytes) -> dict[str, Any]:
    lower_name = filename.lower()
    rows: list[dict[str, Any]] = []

    if lower_name.endswith(".json"):
        data = json.loads(content_bytes.decode("utf-8-sig", errors="replace"))
        if isinstance(data, list):
            rows = [r for r in data if isinstance(r, dict)]
        elif isinstance(data, dict):
            for key in ("entries", "weights", "records", "data", "body_metrics"):
                if isinstance(data.get(key), list):
                    rows = [r for r in data[key] if isinstance(r, dict)]
                    break
    else:
        text = content_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = [dict(r) for r in reader if r]

    if not rows:
        raise ValueError("No weight entries found. Expected CSV or JSON with date and weight columns.")

    processed = 0
    created = 0
    for row in rows:
        raw_date = _pick(row, ["measured_at", "timestamp", "datetime", "date", "time", "day"])
        raw_weight_kg = _pick(row, ["weight_kg", "weight (kg)", "kg", "weight"])
        raw_weight_lbs = _pick(row, ["weight_lbs", "weight (lbs)", "lbs", "pounds"])
        weight_kg: float | None = None
        if raw_weight_kg is not None:
            weight_kg = float(str(raw_weight_kg).replace(",", "").split()[0])
            unit = str(_pick(row, ["unit"]) or "").lower()
            if "lb" in unit:
                weight_kg *= 0.453592
        elif raw_weight_lbs is not None:
            weight_kg = float(str(raw_weight_lbs).replace(",", "").split()[0]) * 0.453592

        if weight_kg is None:
            continue

        raw_fat = _pick(row, ["body_fat_pct", "body_fat", "body fat", "fat_pct", "fat"])
        raw_bmi = _pick(row, ["bmi"])
        notes = _pick(row, ["notes", "note", "comment"])
        measured_at = _parse_dt(raw_date)
        body_fat = float(str(raw_fat).replace("%", "").strip()) if raw_fat is not None else None
        bmi = float(str(raw_bmi).strip()) if raw_bmi is not None else None

        is_new = _upsert_weight(
            db,
            measured_at=measured_at,
            weight_kg=weight_kg,
            body_fat_pct=body_fat,
            bmi=bmi,
            notes=str(notes) if notes else None,
            source="simple_weight_tracker",
        )
        processed += 1
        if is_new:
            created += 1

    db.commit()
    return {
        "processed": processed,
        "created": created,
        "message": f"Imported {processed} weigh-ins from Simple Weight Tracker ({created} new).",
    }
