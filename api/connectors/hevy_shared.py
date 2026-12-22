"""Import shared Hevy workout pages referenced by Health Connect sessions."""

from __future__ import annotations

import re
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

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


def read_shared_workout(url: str, expected_title: str) -> list[dict[str, Any]]:
    # Only canonical Hevy workout links are opened. The page is read as a visitor.
    canonical = extract_hevy_workout_url(url)
    if not canonical or canonical != url:
        raise ValueError("Invalid Hevy workout link.")
    archive = os.getenv("VITALX_BROWSER_ARCHIVE")
    if archive:
        from api.connectors.hevy_dom import browser_from_archive, render_exercises

        return parse_shared_rows(render_exercises(canonical, expected_title, browser_from_archive(Path(archive))))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ValueError("Install the optional Hevy link importer and Chromium. See README.md.") from exc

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
        if link and not workout.total_sets:
            pending.append(workout.id)
    db.commit()
    return {"processed": len(sessions), "created": created}, list(dict.fromkeys(pending))


def import_pending_hevy_links(workout_ids: list[int]) -> None:
    # A later sync retries work left behind by a running import.
    if not _IMPORT_LOCK.acquire(blocking=False):
        return
    try:
        for workout_id in workout_ids:
            db = SessionLocal()
            action = "hevy_link:" + str(workout_id)
            try:
                workout = db.get(Workout, workout_id)
                link = extract_hevy_workout_url(workout.notes if workout else None)
                if not workout or workout.total_sets or not link:
                    continue
                action = "hevy_link:" + link.rsplit("/", 1)[-1]
                recent_error = db.query(SyncLog).filter(
                    SyncLog.action == action, SyncLog.status == "error",
                    SyncLog.created_at >= datetime.now(timezone.utc) - timedelta(minutes=15),
                ).first()
                if recent_error:
                    continue
                # Release the database transaction while the page loads.
                key, title, notes = workout.external_id, workout.title, workout.notes
                started, ended = workout.started_at, workout.ended_at
                db.close()
                sets = read_shared_workout(link, title)
                if started.tzinfo is None:
                    started = started.replace(tzinfo=timezone.utc)
                if ended and ended.tzinfo is None:
                    ended = ended.replace(tzinfo=timezone.utc)
                _upsert_workout(db, key, title, started, ended, notes, sets, source="hevy")
                db.add(SyncLog(source="hevy", action=action, status="success",
                               records_processed=1, message=f"Imported shared workout: {title}"))
                db.commit()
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
