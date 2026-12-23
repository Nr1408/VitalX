"""Import shared Hevy workout pages referenced by Health Connect sessions."""

from __future__ import annotations

import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from api.connectors.hevy import (
    _upsert_workout,
    extract_hevy_workout_url,
    find_matching_hevy_workout,
    infer_muscle_group,
)
from api.database import SessionLocal
from api.models import CardioActivity, SyncLog, Workout
from api.schemas import MobileHevySession

_IMPORT_LOCK = threading.Lock()
_WEIGHT_REPS = re.compile(r"^([\d,.]+)\s*(kg|lbs?|kilograms?|pounds?)\s*[x×]\s*(\d+)\s*reps?\b", re.I)
_REPS = re.compile(r"^(\d+)\s*reps?\b", re.I)
_RPE = re.compile(r"@\s*(\d+(?:\.\d+)?)\s*rpe\b", re.I)
_NEXT_DATA_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
_DESC_VOL_RE = re.compile(r"([\d,.]+)\s*(kg|lbs?)\b", re.I)
_DESC_SETS_RE = re.compile(r"(\d+)\s*sets?\b", re.I)

_HEVY_PUBLIC_HEADERS = {
    "x-api-key": "shelobs_hevy_web",
    "Origin": "https://hevy.com",
    "User-Agent": "Mozilla/5.0",
}

_HEVY_MUSCLE_MAP = {
    "chest": "Chest",
    "lats": "Back",
    "upper_back": "Back",
    "lower_back": "Back",
    "traps": "Back",
    "neck": "Back",
    "shoulders": "Shoulders",
    "quadriceps": "Quads",
    "adductors": "Quads",
    "abductors": "Quads",
    "hamstrings": "Hamstrings",
    "glutes": "Hamstrings",
    "calves": "Calves",
    "biceps": "Arms",
    "triceps": "Arms",
    "forearms": "Arms",
    "abdominals": "Core",
    "cardio": "Full Body",
    "full_body": "Full Body",
}


def _normalize_hevy_muscle(raw: str | None, exercise_name: str) -> str:
    if raw:
        key = raw.strip().lower().replace(" ", "_")
        if key in _HEVY_MUSCLE_MAP:
            return _HEVY_MUSCLE_MAP[key]
    return infer_muscle_group(exercise_name, raw)


def parse_shared_rows(exercises: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sets = []
    for exercise in exercises:
        name = str(exercise.get("name") or "").strip()
        rows = exercise.get("rows") or []
        if not name or not rows:
            raise ValueError("The shared page contains an incomplete exercise.")
        for index, row in enumerate(rows, start=1):
            text = str(row.get("text") or "").strip()
            label = str(row.get("label") or "").strip().upper()
            weight_match = _WEIGHT_REPS.match(text)
            reps_match = _REPS.match(text)
            if weight_match:
                weight = float(weight_match.group(1).replace(",", ""))
                if weight_match.group(2).lower() in ("lb", "lbs", "pound", "pounds"):
                    weight *= 0.45359237
                reps = int(weight_match.group(3))
            elif reps_match:
                weight, reps = 0.0, int(reps_match.group(1))
            else:
                raise ValueError(f"Unsupported set format for {name}. Use the Hevy CSV for this workout.")
            rpe_match = _RPE.search(str(row.get("all") or ""))
            sets.append({
                "exercise_name": name,
                "muscle_group": infer_muscle_group(name),
                "set_index": index,
                "set_type": {"W": "warmup", "D": "drop", "F": "failure"}.get(label, "normal"),
                "weight_kg": round(weight, 2),
                "reps": reps,
                "rpe": float(rpe_match.group(1)) if rpe_match else None,
            })
    if not sets:
        raise ValueError("No readable sets were found on the shared page.")
    return sets


def read_shared_workout_api(
    url: str,
    expected_title: str,
    http_client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Fetch complete exercises and sets from Hevy's public workout JSON endpoint."""
    canonical = extract_hevy_workout_url(url)
    if not canonical or canonical != url:
        raise ValueError("Invalid Hevy workout link.")
    workout_uuid = canonical.rsplit("/", 1)[-1]
    api_url = f"https://api.hevyapp.com/workout/{workout_uuid}"

    if http_client is not None:
        resp = http_client.get(api_url, headers=_HEVY_PUBLIC_HEADERS)
    else:
        resp = httpx.get(api_url, headers=_HEVY_PUBLIC_HEADERS, timeout=15.0)
    if resp.status_code != 200:
        raise ValueError(f"Hevy public workout API returned HTTP {resp.status_code}.")

    data = resp.json()
    title = str(data.get("name") or "").strip()
    if title and expected_title and title.casefold() != expected_title.strip().casefold():
        raise ValueError("The shared workout title does not match the Health Connect session.")

    parsed_sets: list[dict[str, Any]] = []
    for ex in data.get("exercises") or []:
        ex_name = str(ex.get("title") or "").strip() or "Exercise"
        muscle = _normalize_hevy_muscle(ex.get("muscle_group"), ex_name)
        for idx, st in enumerate(ex.get("sets") or [], start=1):
            indicator = str(st.get("indicator") or "normal").strip().lower()
            set_type = {
                "warmup": "warmup",
                "warm_up": "warmup",
                "dropset": "drop",
                "drop": "drop",
                "failure": "failure",
            }.get(indicator, "normal")
            weight_kg = float(st.get("weight_kg") or 0.0)
            reps = int(st.get("reps") or 0)
            rpe = st.get("rpe")
            parsed_sets.append({
                "exercise_name": ex_name,
                "muscle_group": muscle,
                "set_index": idx,
                "set_type": set_type,
                "weight_kg": round(weight_kg, 2),
                "reps": reps,
                "rpe": float(rpe) if rpe is not None else None,
            })

    if not parsed_sets:
        raise ValueError("No readable sets were found in the shared Hevy workout.")
    return parsed_sets


def read_shared_workout_summary(
    url: str,
    expected_title: str,
    http_client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Read summary volume and set count from a public Hevy share page's SSR metadata."""
    canonical = extract_hevy_workout_url(url)
    if not canonical or canonical != url:
        raise ValueError("Invalid Hevy workout link.")

    if http_client is not None:
        resp = http_client.get(canonical, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
    else:
        resp = httpx.get(canonical, follow_redirects=True, timeout=15.0, headers={"User-Agent": "Mozilla/5.0"})
    if resp.status_code != 200:
        raise ValueError(f"The shared workout page returned HTTP {resp.status_code}.")

    match = _NEXT_DATA_RE.search(resp.text)
    if not match:
        raise ValueError("The shared workout page did not include metadata.")

    payload = json.loads(match.group(1))
    metadata = payload.get("props", {}).get("pageProps", {}).get("metadata", {}) or {}
    page_title = str(metadata.get("title") or "").partition(" | ")[2].strip()
    if page_title and expected_title and page_title.casefold() != expected_title.strip().casefold():
        raise ValueError("The shared workout title does not match the Health Connect session.")

    desc = str(metadata.get("description") or "")
    vol_match = _DESC_VOL_RE.search(desc)
    sets_match = _DESC_SETS_RE.search(desc)
    if not vol_match and not sets_match:
        raise ValueError("No volume or set metadata found on the shared workout page.")

    volume_kg = 0.0
    if vol_match:
        volume_kg = float(vol_match.group(1).replace(",", ""))
        if vol_match.group(2).lower().startswith("lb"):
            volume_kg *= 0.45359237

    total_sets = int(sets_match.group(1)) if sets_match else 0
    return {
        "total_volume_kg": round(volume_kg, 1),
        "total_sets": total_sets,
    }


def read_shared_workout(
    url: str,
    expected_title: str,
    http_client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    # Prefer Hevy's public workout JSON endpoint (fast, works in serverless without Chromium).
    try:
        return read_shared_workout_api(url, expected_title, http_client=http_client)
    except Exception as api_exc:
        canonical = extract_hevy_workout_url(url)
        if not canonical or canonical != url:
            raise ValueError("Invalid Hevy workout link.") from api_exc
        archive = os.getenv("VITALX_BROWSER_ARCHIVE")
        if archive:
            from api.connectors.hevy_dom import browser_from_archive, render_exercises

            return parse_shared_rows(render_exercises(canonical, expected_title, browser_from_archive(Path(archive))))
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise ValueError(f"Hevy shared workout API failed ({api_exc}) and Chromium is not installed.") from exc

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(locale="en-US")
                response = page.goto(canonical, wait_until="domcontentloaded", timeout=25000)
                if not response or not response.ok:
                    raise ValueError("The shared workout page is unavailable.")
                page.get_by_text("SETS", exact=True).first.wait_for(timeout=20000)
                title = page.title().partition(" | ")[2].strip()
                if title and expected_title and title.casefold() != expected_title.strip().casefold():
                    raise ValueError("The shared workout title does not match the Health Connect session.")
                exercises = page.evaluate("""() => [...document.querySelectorAll('h5')]
                  .filter(h => h.parentElement?.nextElementSibling?.innerText.trim().startsWith('SETS'))
                  .map(h => ({
                    name: h.textContent,
                    rows: [...h.parentElement.parentElement.children].slice(2).map(r => ({
                      label: r.querySelector('h5')?.textContent,
                      text: r.querySelector('p')?.textContent,
                      all: r.innerText
                    }))
                  }))""")
                return parse_shared_rows(exercises)
            finally:
                browser.close()


def ingest_hevy_sessions(db: Session, sessions: list[MobileHevySession]) -> tuple[dict[str, int], list[int]]:
    created = 0
    pending: list[int] = []
    for item in sessions:
        # Earlier mobile builds classified every Health Connect session as cardio.
        # Keep that imported row, but exclude it from cardio totals once identified as Hevy.
        legacy = db.query(CardioActivity).filter(
            CardioActivity.external_id == f"hc-ex:{item.record_id}",
            CardioActivity.source == "gadgetbridge",
            CardioActivity.is_demo.is_(False),
        ).first()
        if legacy:
            legacy.source = "hevy_legacy"
        link = extract_hevy_workout_url(item.workout_url)
        started = item.started_at
        ended = item.ended_at
        if not started.tzinfo:
            started = started.replace(tzinfo=timezone.utc)
        if not ended.tzinfo:
            ended = ended.replace(tzinfo=timezone.utc)
        if ended < started or ended - started > timedelta(days=1):
            continue
        key = f"hevy-hc:{item.record_id}"
        workout = db.query(Workout).filter(Workout.external_id == key).first()
        if not workout and link:
            workout = db.query(Workout).filter(
                Workout.source == "hevy", Workout.notes.contains(link)
            ).first()
        if not workout:
            workout = find_matching_hevy_workout(db, item.title, started, item.timezone_offset_minutes)
        if not workout:
            workout = Workout(
                external_id=key, source="hevy", title=item.title or "Hevy Workout",
                started_at=started.astimezone(timezone.utc),
                ended_at=ended.astimezone(timezone.utc),
                duration_minutes=round((ended - started).total_seconds() / 60, 1),
                total_volume_kg=0, total_sets=0, muscle_groups_json="[]",
                notes=link, is_demo=False,
            )
            db.add(workout)
            db.flush()
            created += 1
        elif link and not extract_hevy_workout_url(workout.notes):
            workout.notes = f"{workout.notes}\n{link}" if workout.notes else link
        if link and (not workout.sets or not workout.total_sets or workout.total_volume_kg <= 0):
            pending.append(workout.id)
    db.commit()
    return {"processed": len(sessions), "created": created}, list(dict.fromkeys(pending))


def import_pending_hevy_links(workout_ids: list[int], ignore_cooldown: bool = False) -> dict[str, int]:
    # A later sync retries work left behind by a running import.
    if not _IMPORT_LOCK.acquire(blocking=False):
        return {"processed": 0, "updated": 0}
    processed = 0
    updated = 0
    try:
        with httpx.Client(follow_redirects=True, timeout=15.0, headers={"User-Agent": "Mozilla/5.0"}) as http_client:
            for workout_id in workout_ids:
                db = SessionLocal()
                action = "hevy_link:" + str(workout_id)
                try:
                    workout = db.get(Workout, workout_id)
                    link = extract_hevy_workout_url(workout.notes if workout else None)
                    if not workout or not link:
                        continue
                    if workout.sets and workout.total_volume_kg > 0:
                        continue
                    action = "hevy_link:" + link.rsplit("/", 1)[-1]
                    if not ignore_cooldown:
                        recent_error = db.query(SyncLog).filter(
                            SyncLog.action == action, SyncLog.status == "error",
                            SyncLog.created_at >= datetime.now(timezone.utc) - timedelta(minutes=15),
                        ).first()
                        if recent_error and "Hevy link importer" not in (recent_error.message or "") and "Chromium" not in (recent_error.message or ""):
                            continue
                    # Release the database transaction while the page loads.
                    key, title, notes = workout.external_id, workout.title, workout.notes
                    started, ended = workout.started_at, workout.ended_at
                    already_has_summary = bool(workout.total_sets and workout.total_volume_kg > 0)
                    db.close()

                    processed += 1
                    try:
                        sets = read_shared_workout(link, title, http_client=http_client)
                        if started.tzinfo is None:
                            started = started.replace(tzinfo=timezone.utc)
                        if ended and ended.tzinfo is None:
                            ended = ended.replace(tzinfo=timezone.utc)
                        _upsert_workout(db, key, title, started, ended, notes, sets, source="hevy")
                        db.add(SyncLog(source="hevy", action=action, status="success",
                                       records_processed=1, message=f"Imported shared workout: {title} ({len(sets)} sets)"))
                        db.commit()
                        updated += 1
                    except ValueError as render_exc:
                        msg = str(render_exc)
                        if "Chromium" not in msg and "Hevy link importer" not in msg:
                            raise
                        if already_has_summary:
                            continue
                        summary = read_shared_workout_summary(link, title, http_client=http_client)
                        w = db.get(Workout, workout_id)
                        if w:
                            w.total_volume_kg = summary["total_volume_kg"]
                            w.total_sets = summary["total_sets"]
                            db.add(SyncLog(
                                source="hevy",
                                action=action,
                                status="success",
                                records_processed=1,
                                message=(
                                    f"Imported shared workout summary: {title} "
                                    f"({summary['total_volume_kg']} kg, {summary['total_sets']} sets)"
                                ),
                            ))
                            db.commit()
                            updated += 1
                except Exception as exc:
                    db.rollback()
                    db.add(SyncLog(source="hevy", action=action,
                                   status="error", records_processed=0,
                                   message=f"Hevy shared workout {workout_id}: {str(exc)[:350]}"))
                    db.commit()
                finally:
                    db.close()
    finally:
        _IMPORT_LOCK.release()
    return {"processed": processed, "updated": updated}


def backfill_hevy_links(db: Session) -> dict[str, int]:
    """Backfill exercises and sets for existing Hevy workouts that have a shared URL in notes."""
    candidates = db.query(Workout).filter(
        Workout.source == "hevy",
        Workout.notes.isnot(None),
    ).all()
    ids = [
        w.id
        for w in candidates
        if extract_hevy_workout_url(w.notes) and (not w.sets or w.total_volume_kg <= 0 or w.total_sets <= 0)
    ]
    if not ids:
        return {"processed": 0, "updated": 0}
    return import_pending_hevy_links(ids, ignore_cooldown=True)
