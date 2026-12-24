from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from api.connectors.cardio import deduplicate_cardio_activities, upsert_cardio_activity
from api.models import DailyBiometric

HUAWEI_OAUTH_AUTHORIZE_URL = "https://oauth-login.cloud.huawei.com/oauth2/v3/authorize"
HUAWEI_OAUTH_TOKEN_URL = "https://oauth-login.cloud.huawei.com/oauth2/v3/token"

HUAWEI_REGION_BASE_URLS: dict[str, str] = {
    "global": "https://health-api.cloud.huawei.com",
    "asia": "https://health-api.cloud.huawei.com",
    "eu": "https://health-api.cloud.huawei.eu",
    "cn": "https://health-api.cloud.huawei.com.cn",
}

HUAWEI_SCOPES: list[str] = [
    "openid",
    "https://www.huawei.com/healthkit/step.read",
    "https://www.huawei.com/healthkit/heartrate.read",
    "https://www.huawei.com/healthkit/sleep.read",
    "https://www.huawei.com/healthkit/activity.read",
    "https://www.huawei.com/healthkit/calories.read",
    "https://www.huawei.com/healthkit/distance.read",
]

# Huawei Health Kit activityType mapping (common outdoor/indoor cardio codes)
_HUAWEI_ACTIVITY_TYPES: dict[int, str] = {
    1: "Run",
    2: "Ride",
    3: "Walk",
    4: "Ride",
    5: "Swim",
    6: "Swim",
    7: "Swim",
    8: "Walk",
    9: "Workout",
    10: "Rowing",
    11: "Elliptical",
    12: "Hike",
    14: "Ride",
    15: "Run",
    16: "Run",
    57: "Walk",
    58: "Run",
    59: "Ride",
    60: "Swim",
    67: "Hike",
    71: "Walk",
    84: "Run",
    86: "Ride",
    96: "Rowing",
    98: "Elliptical",
}

# Skip strength/resistance training codes so Hevy stays the source of truth
_HUAWEI_STRENGTH_TYPES = {66, 77, 134, 135, 136}


def get_huawei_base_url(region: str | None) -> str:
    key = (region or "global").strip().lower()
    return HUAWEI_REGION_BASE_URLS.get(key, HUAWEI_REGION_BASE_URLS["global"])


def build_huawei_auth_url(client_id: str, redirect_uri: str, state: str = "vitalx") -> str:
    params = {
        "response_type": "code",
        "client_id": client_id.strip(),
        "redirect_uri": redirect_uri.strip(),
        "scope": " ".join(HUAWEI_SCOPES),
        "access_type": "offline",
        "state": state,
    }
    return f"{HUAWEI_OAUTH_AUTHORIZE_URL}?{urlencode(params)}"


async def exchange_huawei_code(
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            HUAWEI_OAUTH_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code.strip(),
                "client_id": client_id.strip(),
                "client_secret": client_secret.strip(),
                "redirect_uri": redirect_uri.strip(),
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code != 200 or "access_token" not in data:
            detail = data.get("error_description") or data.get("error") or resp.text[:300]
            raise ValueError(f"Huawei token exchange failed (HTTP {resp.status_code}): {detail}")
        expires_in = int(data.get("expires_in") or 3600)
        return {
            "access_token": data["access_token"],
            "refresh_token": data.get("refresh_token", ""),
            "scope": data.get("scope", ""),
            "token_expires_at": (datetime.now(timezone.utc) + timedelta(seconds=expires_in - 60)).isoformat(),
        }


async def refresh_huawei_token(
    client_id: str,
    client_secret: str,
    refresh_token: str,
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            HUAWEI_OAUTH_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token.strip(),
                "client_id": client_id.strip(),
                "client_secret": client_secret.strip(),
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        if resp.status_code != 200 or "access_token" not in data:
            detail = data.get("error_description") or data.get("error") or resp.text[:300]
            raise ValueError(f"Huawei token refresh failed (HTTP {resp.status_code}): {detail}")
        expires_in = int(data.get("expires_in") or 3600)
        return {
            "access_token": data["access_token"],
            "refresh_token": data.get("refresh_token") or refresh_token,
            "token_expires_at": (datetime.now(timezone.utc) + timedelta(seconds=expires_in - 60)).isoformat(),
        }


def _to_datetime_any(val: Any) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.astimezone(timezone.utc) if val.tzinfo else val.replace(tzinfo=timezone.utc)
    if isinstance(val, (int, float)):
        v = float(val)
        # Huawei Health Kit v2 uses nanoseconds in some endpoints, milliseconds in others
        if v > 1e16:
            ts = v / 1e9
        elif v > 1e12:
            ts = v / 1e3
        else:
            ts = v
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    s = str(val).strip()
    if s.isdigit():
        return _to_datetime_any(int(s))
    for candidate in (s, s.replace("Z", "+00:00")):
        try:
            dt = datetime.fromisoformat(candidate)
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


def _extract_field_number(field_val: Any) -> float | None:
    if isinstance(field_val, (int, float)):
        return float(field_val)
    if isinstance(field_val, dict):
        for k in ("integerValue", "floatValue", "doubleValue", "longValue", "value"):
            if k in field_val and field_val[k] is not None:
                try:
                    return float(field_val[k])
                except (ValueError, TypeError):
                    pass
    if isinstance(field_val, str):
        try:
            return float(field_val)
        except ValueError:
            pass
    return None


def _parse_sample_value(point: dict[str, Any]) -> float | None:
    values = point.get("value")
    if not isinstance(values, list) or not values:
        return None
    first = values[0]
    if isinstance(first, dict):
        return _extract_field_number(first)
    return None


async def _huawei_polymerize(
    client: httpx.AsyncClient,
    base_url: str,
    headers: dict[str, str],
    data_type_name: str,
    start_ms: int,
    end_ms: int,
    tz_offset: str = "+0530",
) -> list[dict[str, Any]]:
    body = {
        "startTime": start_ms,
        "endTime": end_ms,
        "polymerizeWith": [{"dataTypeName": data_type_name}],
        "groupByTime": {
            "groupPeriod": {
                "timeZone": tz_offset,
                "unit": "day",
                "value": 1,
            }
        },
    }
    resp = await client.post(
        f"{base_url}/healthkit/v2/sampleSet:polymerize",
        headers=headers,
        json=body,
    )
    if resp.status_code != 200:
        raise ValueError(f"{data_type_name} returned HTTP {resp.status_code}: {resp.text[:220]}")
    payload = resp.json()
    return payload.get("group") or []


async def sync_huawei_cloud(
    db: Session,
    cfg: dict[str, Any],
    days: int = 90,
    tz_offset: str = "+0530",
) -> dict[str, Any]:
    """Pull steps, HR, resting HR, calories, sleep/naps, and cardio from Huawei Health Kit Cloud REST API."""
    client_id = (cfg.get("client_id") or "").strip()
    client_secret = (cfg.get("client_secret") or "").strip()
    access_token = (cfg.get("access_token") or "").strip()
    refresh_token = (cfg.get("refresh_token") or "").strip()
    base_url = get_huawei_base_url(cfg.get("region"))

    if not client_id:
        raise ValueError("Huawei Health Kit Client ID (App ID) is not configured.")
    if not access_token and not refresh_token:
        raise ValueError("Huawei Health is not authorized yet. Click 'Connect Huawei ID' first.")

    updated_tokens: dict[str, Any] = {}
    expires_at_raw = cfg.get("token_expires_at")
    needs_refresh = not access_token
    if expires_at_raw and not needs_refresh:
        exp_dt = _to_datetime_any(expires_at_raw)
        if exp_dt and exp_dt <= datetime.now(timezone.utc):
            needs_refresh = True

    if needs_refresh and refresh_token and client_secret:
        updated_tokens = await refresh_huawei_token(client_id, client_secret, refresh_token)
        access_token = updated_tokens["access_token"]

    if not access_token:
        raise ValueError("Huawei access token missing or expired and cannot be refreshed.")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "x-client-id": client_id,
    }

    now_utc = datetime.now(timezone.utc)
    start_utc = now_utc - timedelta(days=max(1, min(365, days)))
    start_ms = int(start_utc.timestamp() * 1000)
    end_ms = int(now_utc.timestamp() * 1000)
    start_ns = start_ms * 1_000_000
    end_ns = end_ms * 1_000_000

    agg: dict[date, dict[str, Any]] = defaultdict(dict)
    warnings: list[str] = []
    cardio_processed = 0
    cardio_created = 0

    async with httpx.AsyncClient(timeout=25.0) as client:
        # 1. Steps (daily grouped)
        try:
            groups = await _huawei_polymerize(
                client, base_url, headers, "com.huawei.continuous.steps.delta", start_ms, end_ms, tz_offset
            )
            for grp in groups:
                dt = _to_datetime_any(grp.get("startTime"))
                if not dt:
                    continue
                d = dt.date()
                total = 0.0
                for ds in grp.get("sampleSet") or []:
                    for sp in ds.get("samplePoints") or []:
                        val = _parse_sample_value(sp)
                        if val is not None:
                            total += val
                if total > 0:
                    agg[d]["steps"] = int(round(total))
        except Exception as exc:
            warnings.append(f"Steps: {exc}")

        # 2. Active Calories (daily grouped)
        try:
            groups = await _huawei_polymerize(
                client, base_url, headers, "com.huawei.continuous.calories.burnt", start_ms, end_ms, tz_offset
            )
            for grp in groups:
                dt = _to_datetime_any(grp.get("startTime"))
                if not dt:
                    continue
                d = dt.date()
                total = 0.0
                for ds in grp.get("sampleSet") or []:
                    for sp in ds.get("samplePoints") or []:
                        val = _parse_sample_value(sp)
                        if val is not None:
                            total += val
                if total > 0:
                    agg[d]["active_calories"] = round(total, 1)
        except Exception as exc:
            warnings.append(f"Calories: {exc}")

        # 3. Instantaneous Heart Rate (avg & max per day)
        try:
            groups = await _huawei_polymerize(
                client, base_url, headers, "com.huawei.instantaneous.heart_rate", start_ms, end_ms, tz_offset
            )
            for grp in groups:
                dt = _to_datetime_any(grp.get("startTime"))
                if not dt:
                    continue
                d = dt.date()
                hrs: list[float] = []
                for ds in grp.get("sampleSet") or []:
                    for sp in ds.get("samplePoints") or []:
                        val = _parse_sample_value(sp)
                        if val is not None and 30 <= val <= 230:
                            hrs.append(val)
                if hrs:
                    agg[d]["avg_hr"] = round(sum(hrs) / len(hrs), 1)
                    agg[d]["max_hr"] = round(max(hrs), 1)
        except Exception as exc:
            warnings.append(f"Heart rate: {exc}")

        # 4. Resting Heart Rate
        try:
            groups = await _huawei_polymerize(
                client, base_url, headers, "com.huawei.instantaneous.resting_heart_rate", start_ms, end_ms, tz_offset
            )
            for grp in groups:
                dt = _to_datetime_any(grp.get("startTime"))
                if not dt:
                    continue
                d = dt.date()
                rhrs: list[float] = []
                for ds in grp.get("sampleSet") or []:
                    for sp in ds.get("samplePoints") or []:
                        val = _parse_sample_value(sp)
                        if val is not None and 30 <= val <= 150:
                            rhrs.append(val)
                if rhrs:
                    agg[d]["resting_hr"] = round(sum(rhrs) / len(rhrs), 1)
        except Exception as exc:
            warnings.append(f"Resting HR: {exc}")

        # 5. Sleep & Naps (healthRecords)
        try:
            resp = await client.get(
                f"{base_url}/healthkit/v2/healthRecords",
                headers=headers,
                params={
                    "startTime": start_ns,
                    "endTime": end_ns,
                    "dataType": "com.huawei.health.record.sleep",
                    "subDataType": "com.huawei.continuous.sleep.fragment",
                },
            )
            if resp.status_code != 200:
                raise ValueError(f"Sleep records returned HTTP {resp.status_code}: {resp.text[:220]}")
            sleep_records = (resp.json() or {}).get("healthRecord") or []
            sessions_by_day: dict[date, list[dict[str, float]]] = defaultdict(list)

            for rec in sleep_records:
                end_dt = _to_datetime_any(rec.get("endTime"))
                start_dt = _to_datetime_any(rec.get("startTime"))
                if not end_dt or not start_dt:
                    continue
                val_map: dict[str, float] = {}
                for item in rec.get("value") or []:
                    fname = str(item.get("fieldName") or "")
                    num = _extract_field_number(item)
                    if fname and num is not None:
                        val_map[fname] = num

                duration_min = val_map.get("all_sleep_time") or max(0.0, (end_dt - start_dt).total_seconds() / 60.0)
                if duration_min <= 0:
                    continue
                sessions_by_day[end_dt.date()].append({
                    "duration_min": duration_min,
                    "deep_min": val_map.get("deep_sleep_time") or 0.0,
                    "rem_min": val_map.get("dream_time") or 0.0,
                    "light_min": val_map.get("light_sleep_time") or 0.0,
                    "awake_min": val_map.get("awake_time") or 0.0,
                    "sleep_score": val_map.get("sleep_score") or 0.0,
                })

            for d, sessions in sessions_by_day.items():
                sorted_s = sorted(sessions, key=lambda x: x["duration_min"], reverse=True)
                main_s = next((s for s in sorted_s if s["duration_min"] >= 180.0), None)
                total_min = sum(s["duration_min"] for s in sorted_s)
                nap_min = sum(s["duration_min"] for s in sorted_s if main_s is None or s is not main_s)
                agg[d]["sleep_hours"] = round(total_min / 60.0, 2)
                if nap_min > 0:
                    agg[d]["nap_minutes"] = round(nap_min, 1)
                deep = sum(s["deep_min"] for s in sorted_s)
                rem = sum(s["rem_min"] for s in sorted_s)
                light = sum(s["light_min"] for s in sorted_s)
                awake = sum(s["awake_min"] for s in sorted_s)
                if deep > 0:
                    agg[d]["deep_sleep_min"] = round(deep, 1)
                if rem > 0:
                    agg[d]["rem_sleep_min"] = round(rem, 1)
                if light > 0:
                    agg[d]["light_sleep_min"] = round(light, 1)
                if awake > 0:
                    agg[d]["awake_min"] = round(awake, 1)
                if main_s and main_s["sleep_score"] > 0:
                    agg[d]["sleep_score"] = round(main_s["sleep_score"], 1)
        except Exception as exc:
            warnings.append(f"Sleep: {exc}")

        # 6. Tracked Cardio Workouts (activityRecords)
        try:
            resp = await client.get(
                f"{base_url}/healthkit/v2/activityRecords",
                headers=headers,
                params={"startTime": start_ms, "endTime": end_ms},
            )
            if resp.status_code != 200:
                raise ValueError(f"Activity records returned HTTP {resp.status_code}: {resp.text[:220]}")
            activities = (resp.json() or {}).get("activityRecord") or []
            for act in activities:
                act_type_code = int(act.get("activityType") or 0)
                if act_type_code in _HUAWEI_STRENGTH_TYPES:
                    continue
                start_dt = _to_datetime_any(act.get("startTime"))
                end_dt = _to_datetime_any(act.get("endTime"))
                if not start_dt or not end_dt or end_dt <= start_dt:
                    continue
                duration_min = round((end_dt - start_dt).total_seconds() / 60.0, 1)
                if duration_min < 1.0:
                    continue

                summary_metrics: dict[str, float] = {}
                summary = act.get("activitySummary") or {}
                for ds in summary.get("dataSummary") or []:
                    dtype = str(ds.get("dataTypeName") or "")
                    for val_item in ds.get("value") or []:
                        fname = str(val_item.get("fieldName") or "")
                        num = _extract_field_number(val_item)
                        if num is not None:
                            summary_metrics[f"{dtype}:{fname}"] = num

                distance_m = 0.0
                calories = None
                avg_hr = None
                for k, v in summary_metrics.items():
                    kl = k.lower()
                    if "distance" in kl and distance_m <= 0:
                        distance_m = v
                    elif "calories" in kl and calories is None:
                        calories = v
                    elif "heart_rate" in kl and "avg" in kl and avg_hr is None:
                        avg_hr = v

                distance_km = round(distance_m / 1000.0, 2) if distance_m > 0 else 0.0
                activity_type = _HUAWEI_ACTIVITY_TYPES.get(act_type_code, "Workout")
                name = str(act.get("name") or "").strip() or activity_type
                ext_id = f"huawei-act:{act.get('id') or int(start_dt.timestamp())}"
                pace = round(duration_min / distance_km, 2) if distance_km > 0.2 else None

                is_new = upsert_cardio_activity(
                    db,
                    external_id=ext_id,
                    data={
                        "source": "huawei_health",
                        "name": name,
                        "activity_type": activity_type,
                        "started_at": start_dt,
                        "duration_minutes": duration_min,
                        "distance_km": distance_km,
                        "elevation_m": 0.0,
                        "avg_hr": avg_hr,
                        "max_hr": None,
                        "avg_pace_min_km": pace,
                        "calories": calories,
                        "suffer_score": None,
                    },
                )
                cardio_processed += 1
                if is_new:
                    cardio_created += 1
            if cardio_processed:
                db.commit()
                deduplicate_cardio_activities(db)
        except Exception as exc:
            warnings.append(f"Activities: {exc}")

    records = [{"day": d, **vals} for d, vals in sorted(agg.items())]
    bio_stats = upsert_daily_biometrics(db, records, source="huawei_health") if records else {"processed": 0, "created": 0}

    if bio_stats["processed"] == 0 and cardio_processed == 0 and warnings:
        raise ValueError(f"Huawei Health Kit sync returned no data. {'; '.join(warnings[:3])}")

    msg = (
        f"Synced {bio_stats['processed']} biometric day(s) ({bio_stats['created']} new) "
        f"and {cardio_processed} cardio session(s) ({cardio_created} new) from Huawei Health Kit."
    )
    if warnings:
        msg += f" Warnings: {len(warnings)} scope(s) unavailable ({warnings[0][:120]})."

    return {
        "processed": bio_stats["processed"] + cardio_processed,
        "biometrics": bio_stats,
        "cardio": {"processed": cardio_processed, "created": cardio_created},
        "warnings": warnings,
        "updated_tokens": updated_tokens,
        "message": msg,
    }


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
                ("nap_minutes", "nap_minutes"),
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
