from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from api.models import DailyBiometric


def _to_day(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, (int, float)):
        ts = val / 1000.0 if val > 1e12 else float(val)
        return datetime.fromtimestamp(ts, tz=timezone.utc).date()
    s = str(val).strip()
    if len(s) == 8 and s.isdigit():
        return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    for candidate in (s, s.replace("Z", "+00:00")):
        try:
            return datetime.fromisoformat(candidate).date()
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def upsert_daily_biometrics(
    db: Session, records: list[dict[str, Any]], source: str = "huawei_health"
) -> dict[str, int]:
    processed = 0
    created = 0
    for rec in records:
        d = _to_day(rec.get("day") or rec.get("date"))
        if not d:
            continue
        existing = db.query(DailyBiometric).filter(DailyBiometric.day == d).first()
        if not existing:
            existing = DailyBiometric(day=d, source=source, is_demo=False)
            db.add(existing)
            created += 1
        else:
            existing.source = source
            existing.is_demo = False

        for field in (
            "sleep_hours",
            "nap_minutes",
            "deep_sleep_min",
            "rem_sleep_min",
            "light_sleep_min",
            "awake_min",
            "sleep_score",
            "resting_hr",
            "avg_hr",
            "max_hr",
            "hrv_ms",
            "steps",
            "active_calories",
        ):
            val = rec.get(field)
            if val is not None:
                setattr(existing, field, int(val) if field == "steps" else round(float(val), 2))
        processed += 1

    db.commit()
    return {"processed": processed, "created": created}


def _extract_from_huawei_json(payload: Any, agg: dict[date, dict[str, Any]]) -> None:
    if isinstance(payload, dict):
        # Normalized VitalX / Health Sync JSON object
        for key in ("biometrics", "days", "records", "data"):
            if isinstance(payload.get(key), list):
                _extract_from_huawei_json(payload[key], agg)
                return
        return

    if not isinstance(payload, list):
        return

    hr_buckets: dict[date, list[float]] = defaultdict(list)

    for item in payload:
        if not isinstance(item, dict):
            continue

        # Normalized daily format
        if item.get("day") and any(
            k in item for k in ("sleep_hours", "resting_hr", "steps", "avg_hr")
        ):
            d = _to_day(item["day"])
            if d:
                agg[d].update({k: v for k, v in item.items() if v is not None})
            continue

        # Huawei Privacy Center format (startTime / samplePoints)
        d = _to_day(item.get("startTime") or item.get("date") or item.get("day") or item.get("time"))
        if not d:
            continue

        sample_points = item.get("samplePoints")
        if isinstance(sample_points, list):
            for sp in sample_points:
                if not isinstance(sp, dict):
                    continue
                key = str(sp.get("key") or "")
                raw_val = sp.get("value")
                try:
                    if isinstance(raw_val, str) and raw_val.startswith("{"):
                        val_obj = json.loads(raw_val)
                    elif isinstance(raw_val, dict):
                        val_obj = raw_val
                    else:
                        val_obj = None
                except json.JSONDecodeError:
                    val_obj = None

                if "STEP" in key.upper() and raw_val is not None and not val_obj:
                    try:
                        agg[d]["steps"] = int(agg[d].get("steps") or 0) + int(float(raw_val))
                    except ValueError:
                        pass
                elif "HEART_RATE" in key.upper() or key in ("DATA_POINT_DYNAMIC_HEARTRATE", "DATA_POINT_REST_HEARTRATE"):
                    try:
                        hr_val = float(val_obj.get("avg") or val_obj.get("hr") or 0) if val_obj else float(raw_val)
                        if 30 <= hr_val <= 220:
                            if "REST" in key.upper():
                                agg[d]["resting_hr"] = hr_val
                            else:
                                hr_buckets[d].append(hr_val)
                    except (ValueError, TypeError):
                        pass
                elif "SLEEP" in key.upper() and isinstance(val_obj, dict):
                    total_min = float(val_obj.get("allSleepTime") or val_obj.get("totalTime") or 0)
                    if total_min > 0:
                        agg[d]["sleep_hours"] = round(total_min / 60.0, 2)
                    if val_obj.get("deepSleepTime") is not None:
                        agg[d]["deep_sleep_min"] = float(val_obj["deepSleepTime"])
                    if val_obj.get("dreamSleepTime") is not None:
                        agg[d]["rem_sleep_min"] = float(val_obj["dreamSleepTime"])
                    if val_obj.get("lightSleepTime") is not None:
                        agg[d]["light_sleep_min"] = float(val_obj["lightSleepTime"])
                    if val_obj.get("awakeTime") is not None:
                        agg[d]["awake_min"] = float(val_obj["awakeTime"])
                    if val_obj.get("sleepScore") is not None:
                        agg[d]["sleep_score"] = float(val_obj["sleepScore"])
                elif "CALORIE" in key.upper() and raw_val is not None and not val_obj:
                    try:
                        agg[d]["active_calories"] = float(agg[d].get("active_calories") or 0) + float(raw_val)
                    except ValueError:
                        pass

    for d, hrs in hr_buckets.items():
        if hrs:
            agg[d]["avg_hr"] = round(sum(hrs) / len(hrs), 1)
            agg[d]["max_hr"] = round(max(hrs), 1)
            if "resting_hr" not in agg[d]:
                # Approximate resting HR from lowest 5% of daily samples
                sorted_hrs = sorted(hrs)
                slice_n = max(1, len(sorted_hrs) // 20)
                agg[d]["resting_hr"] = round(sum(sorted_hrs[:slice_n]) / slice_n, 1)


def import_huawei_export(db: Session, filename: str, content_bytes: bytes) -> dict[str, Any]:
    lower = filename.lower()
    agg: dict[date, dict[str, Any]] = defaultdict(dict)

    if lower.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
            json_names = [n for n in zf.namelist() if n.lower().endswith(".json")]
            if not json_names:
                raise ValueError("ZIP archive contains no JSON files.")
            for name in json_names:
                if any(k in name.lower() for k in ("health", "sleep", "heart", "step", "motion", "vital")):
                    try:
                        raw = json.loads(zf.read(name).decode("utf-8-sig", errors="replace"))
                        _extract_from_huawei_json(raw, agg)
                    except Exception:
                        continue
            # Fallback: try all JSON files if targeted scan found nothing
            if not agg:
                for name in json_names[:25]:
                    try:
                        raw = json.loads(zf.read(name).decode("utf-8-sig", errors="replace"))
                        _extract_from_huawei_json(raw, agg)
                    except Exception:
                        continue
    elif lower.endswith(".json"):
        raw = json.loads(content_bytes.decode("utf-8-sig", errors="replace"))
        _extract_from_huawei_json(raw, agg)
    elif lower.endswith(".csv"):
        text = content_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            d = _to_day(norm.get("day") or norm.get("date"))
            if not d:
                continue
            for col, target in [
                ("sleep_hours", "sleep_hours"),
                ("deep_sleep_min", "deep_sleep_min"),
                ("rem_sleep_min", "rem_sleep_min"),
                ("light_sleep_min", "light_sleep_min"),
                ("sleep_score", "sleep_score"),
                ("resting_hr", "resting_hr"),
                ("avg_hr", "avg_hr"),
                ("hrv_ms", "hrv_ms"),
                ("steps", "steps"),
                ("active_calories", "active_calories"),
            ]:
                if norm.get(col):
                    agg[d][target] = float(norm[col])
    else:
        raise ValueError("Unsupported file format. Upload a Huawei Health .zip, .json, or .csv export.")

    if not agg:
        raise ValueError(
            "No recognizable sleep, heart rate, or step records were found in that file."
        )

    records = [{"day": d, **vals} for d, vals in sorted(agg.items())]
    stats = upsert_daily_biometrics(db, records, source="huawei_health")
    return {
        **stats,
        "message": f"Imported {stats['processed']} daily biometric records from Huawei Health ({stats['created']} new).",
    }
