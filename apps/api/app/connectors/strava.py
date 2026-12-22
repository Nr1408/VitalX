from __future__ import annotations

import csv
import io
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.models import CardioActivity

STRAVA_AUTH_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
STRAVA_API_BASE = "https://www.strava.com/api/v3"


def build_strava_auth_url(client_id: str, redirect_uri: str, state: str = "vitalx") -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "approval_prompt": "auto",
        "scope": "read,activity:read_all",
        "state": state,
    }
    return f"{STRAVA_AUTH_URL}?{urlencode(params)}"


async def exchange_strava_code(client_id: str, client_secret: str, code: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            STRAVA_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
            },
        )
        if resp.status_code != 200:
            raise ValueError(f"Strava token exchange failed ({resp.status_code}): {resp.text[:250]}")
        return resp.json()


async def refresh_strava_token(client_id: str, client_secret: str, refresh_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            STRAVA_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if resp.status_code != 200:
            raise ValueError(f"Strava token refresh failed ({resp.status_code}): {resp.text[:250]}")
        return resp.json()


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    cleaned = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%b %d, %Y, %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value.strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _upsert_activity(db: Session, external_id: str, data: dict[str, Any]) -> bool:
    existing = db.query(CardioActivity).filter(CardioActivity.external_id == external_id).first()
    if existing:
        for k, v in data.items():
            setattr(existing, k, v)
        existing.is_demo = False
        return False
    db.add(CardioActivity(external_id=external_id, is_demo=False, **data))
    return True


async def sync_strava_activities(db: Session, config: dict[str, Any], per_page: int = 50) -> tuple[dict[str, Any], dict[str, Any]]:
    access_token = config.get("access_token", "")
    refresh_token = config.get("refresh_token", "")
    expires_at = int(config.get("expires_at") or 0)
    client_id = config.get("client_id", "")
    client_secret = config.get("client_secret", "")

    if not access_token and not refresh_token:
        raise ValueError("Strava is not connected yet. Add your Client ID & Secret and authorize via OAuth.")

    updated_config = dict(config)
    if refresh_token and client_id and client_secret and expires_at <= int(time.time()) + 120:
        token_data = await refresh_strava_token(client_id, client_secret, refresh_token)
        access_token = token_data["access_token"]
        updated_config.update(
            {
                "access_token": access_token,
                "refresh_token": token_data.get("refresh_token", refresh_token),
                "expires_at": token_data.get("expires_at", expires_at),
            }
        )

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{STRAVA_API_BASE}/athlete/activities",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"per_page": per_page, "page": 1},
        )
        if resp.status_code == 401:
            raise ValueError("Strava token expired or invalid. Reconnect Strava OAuth.")
        if resp.status_code != 200:
            raise ValueError(f"Strava API returned HTTP {resp.status_code}: {resp.text[:200]}")
        activities = resp.json()

    processed = 0
    created = 0
    for act in activities:
        distance_km = round(float(act.get("distance") or 0.0) / 1000.0, 2)
        duration_min = round(float(act.get("moving_time") or act.get("elapsed_time") or 0.0) / 60.0, 1)
        pace = round(duration_min / distance_km, 2) if distance_km > 0.2 else None
        is_new = _upsert_activity(
            db,
            external_id=f"strava:{act.get('id')}",
            data={
                "source": "strava",
                "name": act.get("name") or "Strava Activity",
                "activity_type": act.get("sport_type") or act.get("type") or "Run",
                "started_at": _parse_dt(act.get("start_date_local") or act.get("start_date")),
                "duration_minutes": duration_min,
                "distance_km": distance_km,
                "elevation_m": round(float(act.get("total_elevation_gain") or 0.0), 1),
                "avg_hr": float(act["average_heartrate"]) if act.get("average_heartrate") else None,
                "max_hr": float(act["max_heartrate"]) if act.get("max_heartrate") else None,
                "avg_pace_min_km": pace,
                "calories": float(act["calories"]) if act.get("calories") else None,
                "suffer_score": float(act["suffer_score"]) if act.get("suffer_score") else None,
            },
        )
        processed += 1
        if is_new:
            created += 1

    db.commit()
    return (
        {"processed": processed, "created": created, "message": f"Synced {processed} activities from Strava ({created} new)."},
        updated_config,
    )


def import_strava_csv(db: Session, content_bytes: bytes) -> dict[str, Any]:
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Empty or invalid Strava CSV file.")

    processed = 0
    created = 0
    for row in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        act_id = norm.get("activity id") or f"{norm.get('activity name', 'act')}-{norm.get('activity date', processed)}"
        raw_dist = norm.get("distance") or "0"
        dist_val = float(raw_dist.replace(",", "")) if raw_dist else 0.0
        # Strava CSV exports sometimes use km or meters depending on column
        distance_km = round(dist_val / 1000.0, 2) if dist_val > 250 else round(dist_val, 2)
        moving_sec = float((norm.get("moving time") or norm.get("elapsed time") or "0").replace(",", "") or 0)
        duration_min = round(moving_sec / 60.0, 1) if moving_sec > 100 else round(moving_sec, 1)
        pace = round(duration_min / distance_km, 2) if distance_km > 0.2 else None
        avg_hr = float(norm["average heart rate"]) if norm.get("average heart rate") else None
        is_new = _upsert_activity(
            db,
            external_id=f"strava-csv:{act_id}",
            data={
                "source": "strava",
                "name": norm.get("activity name") or "Strava Activity",
                "activity_type": norm.get("activity type") or "Run",
                "started_at": _parse_dt(norm.get("activity date") or norm.get("date")),
                "duration_minutes": duration_min,
                "distance_km": distance_km,
                "elevation_m": round(float((norm.get("elevation gain") or "0").replace(",", "") or 0), 1),
                "avg_hr": avg_hr,
                "max_hr": float(norm["max heart rate"]) if norm.get("max heart rate") else None,
                "avg_pace_min_km": pace,
                "calories": float(norm["calories"]) if norm.get("calories") else None,
                "suffer_score": float(norm["relative effort"]) if norm.get("relative effort") else None,
            },
        )
        processed += 1
        if is_new:
            created += 1

    db.commit()
    return {"processed": processed, "created": created, "message": f"Imported {processed} activities from Strava CSV ({created} new)."}
