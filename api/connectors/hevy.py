from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session
from sqlalchemy import func

from api.models import Workout, WorkoutSet

HEVY_BASE_URL = "https://api.hevyapp.com"
HEVY_LINK_PATTERN = re.compile(
    r"https?://(?:www\.)?hevy\.com/workout/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?![0-9a-f-])",
    re.IGNORECASE,
)


def extract_hevy_workout_url(value: str | None) -> str | None:
    match = HEVY_LINK_PATTERN.search(value or "")
    return f"https://hevy.com/workout/{match.group(1).lower()}" if match else None


def find_matching_hevy_workout(
    db: Session, title: str, started_at: datetime, offset_minutes: int | None = None
) -> Workout | None:
    # Hevy CSV exports can contain local wall-clock times without an offset.
    utc = started_at.astimezone(timezone.utc).replace(tzinfo=None) if started_at.tzinfo else started_at
    offset = offset_minutes
    if offset is None:
        offset = int((datetime.now().astimezone().utcoffset() or timedelta()).total_seconds() / 60)
    alternatives = (utc, utc + timedelta(minutes=offset), utc - timedelta(minutes=offset))
    rows = db.query(Workout).filter(
        Workout.source == "hevy", Workout.is_demo.is_(False),
        func.lower(Workout.title) == title.strip().lower(),
        Workout.started_at >= min(alternatives) - timedelta(minutes=5),
        Workout.started_at <= max(alternatives) + timedelta(minutes=5),
    ).all()
    matches = [
        row for row in rows
        if min(abs((row.started_at.replace(tzinfo=None) - candidate).total_seconds())
               for candidate in alternatives) <= 300
    ]
    return matches[0] if len(matches) == 1 else None

MUSCLE_KEYWORDS: dict[str, list[str]] = {
    "Chest": ["bench", "chest", "fly", "dip", "push up", "push-up", "incline press"],
    "Back": ["row", "pull up", "pull-up", "pulldown", "lat", "chin up", "deadlift"],
    "Shoulders": ["overhead", "ohp", "shoulder", "lateral raise", "rear delt", "face pull"],
    "Quads": ["squat", "leg press", "leg extension", "lunge", "bulgarian"],
    "Hamstrings": ["rdl", "romanian", "leg curl", "hamstring", "hip thrust"],
    "Arms": ["curl", "tricep", "skull", "pushdown", "hammer"],
    "Core": ["plank", "crunch", "leg raise", "ab ", "cable crunch"],
}


def infer_muscle_group(exercise_name: str, fallback: str | None = None) -> str:
    if fallback and fallback.strip():
        return fallback.strip().title()
    lower = exercise_name.lower()
    for group, keywords in MUSCLE_KEYWORDS.items():
        if any(k in lower for k in keywords):
            return group
    return "Full Body"


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    cleaned = value.strip()
    
    # Try parsing as ISO format with timezone info
    for candidate in (cleaned, cleaned.replace("Z", "+00:00")):
        try:
            dt = datetime.fromisoformat(candidate)
            # If timezone-aware, convert to UTC; if naive, assume UTC
            if dt.tzinfo:
                return dt.astimezone(timezone.utc)
            else:
                return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    
    # Try common date formats (assume UTC if no timezone)
    for fmt in (
        "%d %b %Y, %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M",
    ):
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _upsert_workout(
    db: Session,
    external_id: str,
    title: str,
    started_at: datetime,
    ended_at: datetime | None,
    notes: str | None,
    parsed_sets: list[dict[str, Any]],
    source: str = "hevy",
) -> bool:
    existing = db.query(Workout).filter(Workout.external_id == external_id).first()
    if existing:
        # Delete sets explicitly to avoid orphaned records
        for s in existing.sets:
            db.delete(s)
        db.flush()

    duration_min = 0.0
    if ended_at and ended_at >= started_at:
        duration_min = round((ended_at - started_at).total_seconds() / 60.0, 1)
    elif parsed_sets:
        duration_min = float(max(25, len(parsed_sets) * 3))

    total_volume = 0.0
    rpes: list[float] = []
    muscles: set[str] = set()
    best_by_ex: dict[str, float] = {}

    for s in parsed_sets:
        set_type = s.get("set_type", "normal")
        # Hevy API sometimes returns "warmup" or "warm_up" - normalize it
        if set_type and set_type.lower().replace("_", "").replace("-", "") == "warmup":
            set_type = "warmup"
        
        if set_type != "warmup":
            total_volume += float(s["weight_kg"]) * int(s["reps"])
        if s.get("rpe") is not None:
            rpes.append(float(s["rpe"]))
        muscles.add(s["muscle_group"])
        est_1rm = float(s["weight_kg"]) * (1.0 + int(s["reps"]) / 30.0)
        ex = s["exercise_name"]
        if est_1rm > best_by_ex.get(ex, 0.0):
            best_by_ex[ex] = est_1rm
    
    # Safety check: if we have sets but calculated 0 volume, something is wrong
    # This can happen if all sets are warmup, but that's unusual
    if parsed_sets and total_volume == 0:
        # Recalculate including ALL sets regardless of type
        total_volume = sum(float(s["weight_kg"]) * int(s["reps"]) for s in parsed_sets)
        print(f"WARNING: Workout '{title}' had 0 volume (all warmup sets?). Recalculated to {total_volume} kg including all sets.")

    workout = existing or Workout(external_id=external_id)
    workout.source = source
    workout.title = title or "Hevy Workout"
    workout.started_at = started_at
    workout.ended_at = ended_at
    workout.duration_minutes = duration_min
    workout.total_volume_kg = round(total_volume, 1)
    workout.total_sets = len(parsed_sets)
    workout.avg_rpe = round(sum(rpes) / len(rpes), 2) if rpes else None
    workout.muscle_groups_json = json.dumps(sorted(muscles))
    workout.notes = notes
    workout.is_demo = False
    
    if not existing:
        db.add(workout)
    db.flush()  # Ensure workout.id is available before adding sets

    # Now add sets with the workout_id
    for s in parsed_sets:
        est_1rm = float(s["weight_kg"]) * (1.0 + int(s["reps"]) / 30.0)
        ex = s["exercise_name"]
        is_pr = est_1rm > 0 and abs(est_1rm - best_by_ex.get(ex, 0.0)) < 1e-6 and s.get("set_type") != "warmup"
        db.add(
            WorkoutSet(
                workout_id=workout.id,
                exercise_name=ex,
                muscle_group=s["muscle_group"],
                set_index=int(s["set_index"]),
                set_type=str(s.get("set_type", "normal")),
                weight_kg=round(float(s["weight_kg"]), 2),
                reps=int(s["reps"]),
                rpe=float(s["rpe"]) if s.get("rpe") is not None else None,
                is_pr=is_pr,
            )
        )
    db.flush()  # Ensure sets are written
    return existing is None


async def sync_hevy_workouts(db: Session, api_key: str, max_pages: int = 50) -> dict[str, Any]:
    if not api_key or not api_key.strip():
        raise ValueError("Hevy API key is required. Generate one at hevy.com/settings?developer (Hevy Pro).")

    headers = {"api-key": api_key.strip(), "Accept": "application/json"}
    processed = 0
    created = 0

    async with httpx.AsyncClient(timeout=20.0) as client:
        for page in range(1, max_pages + 1):
            resp = await client.get(
                f"{HEVY_BASE_URL}/v1/workouts",
                headers=headers,
                params={"page": page, "pageSize": 10},
            )
            if resp.status_code == 401:
                raise ValueError("Invalid Hevy API key (401 Unauthorized).")
            if resp.status_code != 200:
                raise ValueError(f"Hevy API returned HTTP {resp.status_code}: {resp.text[:200]}")

            payload = resp.json()
            workouts = payload.get("workouts", [])
            if not workouts:
                break

            for w in workouts:
                ext_id = f"hevy:{w.get('id')}"
                started_at = _parse_dt(w.get("start_time"))
                ended_at = _parse_dt(w.get("end_time")) if w.get("end_time") else None
                parsed_sets: list[dict[str, Any]] = []
                for ex in w.get("exercises", []):
                    ex_name = ex.get("title") or "Exercise"
                    muscle = infer_muscle_group(ex_name, ex.get("muscle_group"))
                    for idx, st in enumerate(ex.get("sets", []), start=1):
                        weight = float(st.get("weight_kg") or 0.0)
                        reps = int(st.get("reps") or 0)
                        rpe = st.get("rpe")
                        parsed_sets.append(
                            {
                                "exercise_name": ex_name,
                                "muscle_group": muscle,
                                "set_index": idx,
                                "set_type": st.get("type") or "normal",
                                "weight_kg": weight,
                                "reps": reps,
                                "rpe": float(rpe) if rpe is not None else None,
                            }
                        )
                
                # Skip workouts with no sets (incomplete/placeholder workouts)
                if not parsed_sets:
                    continue
                
                is_new = _upsert_workout(
                    db=db,
                    external_id=ext_id,
                    title=w.get("title") or "Hevy Workout",
                    started_at=started_at,
                    ended_at=ended_at,
                    notes=w.get("description"),
                    parsed_sets=parsed_sets,
                    source="hevy",
                )
                processed += 1
                if is_new:
                    created += 1

            page_count = payload.get("page_count", page)
            if page >= page_count:
                break

    db.commit()
    return {"processed": processed, "created": created, "message": f"Synced {processed} workouts from Hevy API ({created} new)."}


def import_hevy_csv(db: Session, content_bytes: bytes) -> dict[str, Any]:
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Empty or invalid Hevy CSV file.")

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        title = norm.get("title") or norm.get("workout") or "Hevy Workout"
        start = norm.get("start_time") or norm.get("date") or ""
        key = f"{title}::{start}"
        grouped[key].append(norm)

    if not grouped:
        raise ValueError("No workout rows found in CSV.")

    processed = 0
    created = 0
    for key, rows in grouped.items():
        first = rows[0]
        title = first.get("title") or first.get("workout") or "Hevy Workout"
        started_at = _parse_dt(first.get("start_time") or first.get("date"))
        ended_at = _parse_dt(first.get("end_time")) if first.get("end_time") else None
        ext_id = f"hevy-csv:{key}"
        matched = find_matching_hevy_workout(db, title, started_at)
        if matched and matched.external_id:
            ext_id = matched.external_id
        notes = first.get("description") or first.get("workout_notes") or None
        link = extract_hevy_workout_url(matched.notes if matched else None)
        if link and not extract_hevy_workout_url(notes):
            notes = f"{notes}\n{link}" if notes else link
        parsed_sets: list[dict[str, Any]] = []
        for idx, r in enumerate(rows, start=1):
            ex_name = r.get("exercise_title") or r.get("exercise") or "Exercise"
            weight_kg = 0.0
            if r.get("weight_kg"):
                weight_kg = float(r["weight_kg"])
            elif r.get("weight_lbs"):
                weight_kg = float(r["weight_lbs"]) * 0.453592
            elif r.get("weight"):
                weight_kg = float(r["weight"])
            reps = int(float(r.get("reps") or 0))
            rpe = float(r["rpe"]) if r.get("rpe") else None
            parsed_sets.append(
                {
                    "exercise_name": ex_name,
                    "muscle_group": infer_muscle_group(ex_name, r.get("muscle_group")),
                    "set_index": int(float(r.get("set_index") or idx)),
                    "set_type": r.get("set_type") or "normal",
                    "weight_kg": weight_kg,
                    "reps": reps,
                    "rpe": rpe,
                }
            )
        is_new = _upsert_workout(
            db=db,
            external_id=ext_id,
            title=title,
            started_at=started_at,
            ended_at=ended_at,
            notes=notes,
            parsed_sets=parsed_sets,
            source="hevy",
        )
        processed += 1
        if is_new:
            created += 1

    db.commit()
    return {"processed": processed, "created": created, "message": f"Imported {processed} workouts from Hevy CSV ({created} new)."}
