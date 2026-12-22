from __future__ import annotations

import csv
import io
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from api.models import NutritionEntry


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
    key = external_key or f"{source}:{day.isoformat()}:{meal_name.strip().lower()}"
    existing = db.query(NutritionEntry).filter(NutritionEntry.external_key == key).first()
    if existing:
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
        existing.is_demo = False
        return False

    db.add(
        NutritionEntry(
            day=day,
            meal_name=meal_name.strip() or "Daily Total",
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
        meal = norm.get("meal") or norm.get("meal_name") or "Daily Total"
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
