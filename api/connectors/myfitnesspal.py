from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from api.models import NutritionEntry

_MEAL_CANONICAL = {
    "breakfast": "Breakfast",
    "lunch": "Lunch",
    "dinner": "Dinner",
    "snack": "Snack",
    "snacks": "Snack",
    "daily total": "Daily Total",
}

_MEAL_ALIASES = {
    "Snack": ("snack", "snacks"),
}


def canonical_meal_name(name: str | None) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        return "Daily Total"
    return _MEAL_CANONICAL.get(cleaned.lower(), cleaned)


def _meal_aliases(canonical: str) -> tuple[str, ...]:
    if canonical in _MEAL_ALIASES:
        return _MEAL_ALIASES[canonical]
    return (canonical.lower(),)


def _to_date(val: Any) -> date | None:
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if not val:
        return None
    s = str(val).strip()
    for candidate in (s, s.replace("Z", "+00:00")):
        try:
            return datetime.fromisoformat(candidate).date()
        except ValueError:
            pass
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _num(row: dict[str, str], keys: list[str]) -> float | None:
    for k in keys:
        if k in row and row[k] not in ("", None):
            try:
                return float(str(row[k]).replace(",", "").strip())
            except ValueError:
                pass
    for rk, rv in row.items():
        if any(k in rk for k in keys) and rv not in ("", None):
            try:
                return float(str(rv).replace(",", "").strip())
            except ValueError:
                pass
    return None


def upsert_nutrition_entry(
    db: Session,
    day: date,
    meal_name: str,
    calories: float,
    protein_g: float = 0.0,
    carbs_g: float = 0.0,
    fat_g: float = 0.0,
    fiber_g: float | None = None,
    sugar_g: float | None = None,
    sodium_mg: float | None = None,
    water_ml: float | None = None,
    notes: str | None = None,
    source: str = "myfitnesspal",
    external_key: str | None = None,
) -> bool:
    canon_meal = canonical_meal_name(meal_name)
    key = external_key or f"{source}:{day.isoformat()}:{canon_meal.lower()}"
    existing = db.query(NutritionEntry).filter(NutritionEntry.external_key == key).first()

    # Also match equivalent meal aliases (e.g. "Snacks" vs "Snack", or CSV vs Health Connect)
    # for synced meals so importing/re-syncing never duplicates the same meal on a day.
    is_manual = key.startswith("manual-mfp:")
    same_meal_rows: list[NutritionEntry] = []
    if not is_manual:
        aliases = _meal_aliases(canon_meal)
        same_meal_rows = (
            db.query(NutritionEntry)
            .filter(
                NutritionEntry.day == day,
                NutritionEntry.source == source,
                func.lower(NutritionEntry.meal_name).in_(aliases),
            )
            .order_by(NutritionEntry.id.asc())
            .all()
        )
        if not existing and same_meal_rows:
            existing = same_meal_rows[0]

    if existing:
        existing.meal_name = canon_meal
        existing.calories = round(calories, 1)
        existing.protein_g = round(protein_g, 1)
        existing.carbs_g = round(carbs_g, 1)
        existing.fat_g = round(fat_g, 1)
        if fiber_g is not None:
            existing.fiber_g = round(fiber_g, 1)
        if sugar_g is not None:
            existing.sugar_g = round(sugar_g, 1)
        if sodium_mg is not None:
            existing.sodium_mg = round(sodium_mg, 1)
        if water_ml is not None:
            existing.water_ml = round(water_ml, 1)
        if notes:
            existing.notes = notes
        existing.source = source
        existing.external_key = key
        existing.is_demo = False
        for dup in same_meal_rows:
            if dup.id != existing.id:
                db.delete(dup)
        return False

    db.add(
        NutritionEntry(
            day=day,
            meal_name=canon_meal,
            source=source,
            calories=round(calories, 1),
            protein_g=round(protein_g, 1),
            carbs_g=round(carbs_g, 1),
            fat_g=round(fat_g, 1),
            fiber_g=round(fiber_g, 1) if fiber_g is not None else None,
            sugar_g=round(sugar_g, 1) if sugar_g is not None else None,
            sodium_mg=round(sodium_mg, 1) if sodium_mg is not None else None,
            water_ml=round(water_ml, 1) if water_ml is not None else None,
            notes=notes,
            external_key=key,
            is_demo=False,
        )
    )
    return True


def deduplicate_nutrition_entries(db: Session) -> int:
    """Remove duplicate synced meal rows on the same day (e.g. 'Snacks' + 'Snack')."""
    rows = db.query(NutritionEntry).order_by(NutritionEntry.day.asc(), NutritionEntry.id.desc()).all()
    groups: dict[tuple[date, str, str], list[NutritionEntry]] = defaultdict(list)
    for row in rows:
        if row.external_key and row.external_key.startswith("manual-mfp:"):
            continue
        canon = canonical_meal_name(row.meal_name)
        groups[(row.day, row.source, canon.lower())].append(row)

    deleted = 0
    for (day, source, canon_lower), items in groups.items():
        canon = canonical_meal_name(canon_lower)
        keeper = items[0]
        if keeper.meal_name != canon:
            keeper.meal_name = canon
        for extra in items[1:]:
            db.delete(extra)
            deleted += 1
        # Normalize keeper external_key after extras are deleted so unique constraint won't collide
        if source == "myfitnesspal" and keeper.external_key and keeper.external_key.startswith("hc-mfp:"):
            keeper.external_key = f"hc-mfp:{day.isoformat()}:{canon.lower()}"

    if deleted:
        db.commit()
    return deleted


def import_myfitnesspal_csv(db: Session, content_bytes: bytes) -> dict[str, Any]:
    """
    Supports standard MyFitnessPal Nutrition Summary CSV exports:
    Date, Meal, Calories, Fat (g), Saturated Fat, ..., Carbohydrates (g), Fiber, Sugar, Protein (g), Sodium (mg)
    """
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Empty or invalid MyFitnessPal CSV file.")

    processed = 0
    created = 0
    for row in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        d = _to_date(norm.get("date") or norm.get("day"))
        if not d:
            continue
        calories = _num(norm, ["calories", "kcal", "energy"])
        if calories is None:
            continue
        meal = canonical_meal_name(norm.get("meal") or norm.get("meal_name") or "Daily Total")
        protein = _num(norm, ["protein (g)", "protein"]) or 0.0
        carbs = _num(norm, ["carbohydrates (g)", "carbs (g)", "carbohydrates", "carbs"]) or 0.0
        fat = _num(norm, ["fat (g)", "total fat", "fat"]) or 0.0
        fiber = _num(norm, ["fiber", "dietary fiber"])
        sugar = _num(norm, ["sugar", "sugars"])
        sodium = _num(norm, ["sodium (mg)", "sodium"])
        water = _num(norm, ["water (ml)", "water"])

        is_new = upsert_nutrition_entry(
            db=db,
            day=d,
            meal_name=meal,
            calories=calories,
            protein_g=protein,
            carbs_g=carbs,
            fat_g=fat,
            fiber_g=fiber,
            sugar_g=sugar,
            sodium_mg=sodium,
            water_ml=water,
            notes=norm.get("note") or norm.get("notes") or None,
            source="myfitnesspal",
            external_key=f"mfp-csv:{d.isoformat()}:{meal.lower()}",
        )
        processed += 1
        if is_new:
            created += 1

    if processed == 0:
        raise ValueError("No valid nutrition rows found. Expected Date, Meal, Calories, Protein, Carbs, Fat columns.")

    db.commit()
    return {
        "processed": processed,
        "created": created,
        "message": f"Imported {processed} meal/nutrition entries from MyFitnessPal ({created} new).",
    }
