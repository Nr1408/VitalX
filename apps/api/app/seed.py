from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import (
    BodyMetric,
    CardioActivity,
    ConnectorConfig,
    DailyBiometric,
    NutritionEntry,
    RecoveryAnalysis,
    SyncLog,
    Workout,
    WorkoutSet,
)

DEFAULT_CONNECTORS = [
    ("hevy", "Hevy (Health Connect)", "ready", {"api_key": "", "mode": "health_connect"}),
    ("simple_weight_tracker", "OpenScale (Health Connect)", "ready", {"mode": "health_connect"}),
    ("huawei_health", "Gadgetbridge (Health Connect)", "connected", {"mode": "health_connect"}),
    ("myfitnesspal", "MyFitnessPal (Health Connect)", "connected", {"mode": "health_connect", "calorie_target": 2350, "protein_target_g": 165}),
    ("mobile_companion", "VitalX Mobile (Health Connect)", "connected", {"sync_token": "vitalx-local-sync"}),
    ("sync_schedule", "Auto Sync Schedule", "connected", {"enabled": True, "slots": ["07:30", "12:30", "18:00", "22:30"], "auto_analyze_after_sync": True, "last_triggered_slot": ""}),
    ("ai_provider", "AI Recovery Engine", "connected", {"provider": "builtin", "gemini_model": "gemini-2.5-flash", "openai_model": "gpt-4o-mini"}),
]


def ensure_connectors(db: Session) -> None:
    legacy_strava = db.query(ConnectorConfig).filter(ConnectorConfig.key == "strava").first()
    if legacy_strava:
        db.delete(legacy_strava)
    db.query(CardioActivity).filter(CardioActivity.source == "strava").update(
        {"source": "cardio"},
        synchronize_session=False,
    )
    for key, name, status, cfg in DEFAULT_CONNECTORS:
        existing = db.query(ConnectorConfig).filter(ConnectorConfig.key == key).first()
        if not existing:
            db.add(
                ConnectorConfig(
                    key=key,
                    display_name=name,
                    status=status,
                    config_json=json.dumps(cfg),
                    last_message="Ready to configure",
                )
            )
        elif existing.display_name != name:
            existing.display_name = name
    db.commit()


def seed_demo_data(db: Session, force: bool = False) -> int:
    ensure_connectors(db)
    has_any = (
        db.query(Workout).count()
        + db.query(CardioActivity).count()
        + db.query(DailyBiometric).count()
        + db.query(BodyMetric).count()
    )
    if has_any > 0 and not force:
        return 0

    if force:
        clear_demo_data(db)

    rng = random.Random(42)
    today = date.today()
    start_day = today - timedelta(days=29)

    splits = [
        (
            "Push Day — Hypertrophy",
            ["Chest", "Shoulders", "Arms"],
            [
                ("Incline Dumbbell Press", "Chest", 32.0, 10),
                ("Barbell Bench Press", "Chest", 82.5, 6),
                ("Overhead Press", "Shoulders", 50.0, 8),
                ("Lateral Raise", "Shoulders", 12.5, 14),
                ("Cable Tricep Pushdown", "Arms", 30.0, 12),
            ],
        ),
        (
            "Pull Day — Strength",
            ["Back", "Arms"],
            [
                ("Barbell Row", "Back", 85.0, 8),
                ("Weighted Pull-Up", "Back", 15.0, 7),
                ("Lat Pulldown", "Back", 70.0, 10),
                ("Face Pull", "Shoulders", 22.5, 15),
                ("Hammer Curl", "Arms", 16.0, 12),
            ],
        ),
        (
            "Legs — Power & Posterior",
            ["Quads", "Hamstrings"],
            [
                ("Back Squat", "Quads", 112.5, 5),
                ("Romanian Deadlift", "Hamstrings", 100.0, 8),
                ("Bulgarian Split Squat", "Quads", 22.5, 10),
                ("Lying Leg Curl", "Hamstrings", 47.5, 12),
            ],
        ),
        (
            "Upper Mix — Athletic",
            ["Chest", "Back", "Shoulders"],
            [
                ("Dumbbell Bench Press", "Chest", 34.0, 10),
                ("Seated Cable Row", "Back", 67.5, 10),
                ("Arnold Press", "Shoulders", 20.0, 10),
                ("Incline Bicep Curl", "Arms", 14.0, 12),
            ],
        ),
    ]

    records_added = 0
    weight = 78.8
    existing_bio_days = {row[0] for row in db.query(DailyBiometric.day).all()}

    for day_idx in range(30):
        d = start_day + timedelta(days=day_idx)
        is_recent_recovery = day_idx >= 27

        # Progressive trend with realistic variance
        sleep_hours = round(
            max(5.8, min(8.9, (7.7 if is_recent_recovery else 7.3) + rng.uniform(-0.85, 0.9))), 2
        )
        if day_idx in (13, 21):
            sleep_hours = round(rng.uniform(5.9, 6.4), 2)
        deep_min = round(sleep_hours * 60 * rng.uniform(0.18, 0.25), 1)
        rem_min = round(sleep_hours * 60 * rng.uniform(0.20, 0.26), 1)
        awake_min = round(rng.uniform(14, 34), 1)
        light_min = round(max(60, sleep_hours * 60 - deep_min - rem_min - awake_min), 1)
        sleep_score = round(min(96, max(58, (sleep_hours / 8.2) * 84 + rng.uniform(-6, 7))), 1)

        rhr = round(55.5 - (day_idx * 0.05) + (2.5 if sleep_hours < 6.4 else 0) + rng.uniform(-1.6, 1.8), 1)
        hrv = round(56 + (day_idx * 0.18) - (8 if sleep_hours < 6.4 else 0) + rng.uniform(-5, 6), 1)
        steps = int(rng.randint(7200, 13400))

        if d not in existing_bio_days:
            db.add(
                DailyBiometric(
                    day=d,
                    source="gadgetbridge",
                    sleep_hours=sleep_hours,
                    deep_sleep_min=deep_min,
                    rem_sleep_min=rem_min,
                    light_sleep_min=light_min,
                    awake_min=awake_min,
                    sleep_score=sleep_score,
                    resting_hr=rhr,
                    avg_hr=round(rhr + rng.uniform(13, 21), 1),
                    max_hr=round(rng.uniform(136, 182), 1),
                    hrv_ms=hrv,
                    steps=steps,
                    active_calories=round(steps * 0.042 + rng.uniform(140, 320), 1),
                    is_demo=True,
                )
            )
            records_added += 1

        if d not in existing_bio_days:
            pass
        # Weight tracker (slight lean cut from 78.8 -> ~77.4 kg)
        if not db.query(BodyMetric).filter(BodyMetric.external_key == f"demo-wt:{d.isoformat()}").first():
            weight += -0.048 + rng.uniform(-0.18, 0.18)
            db.add(
                BodyMetric(
                    measured_at=datetime.combine(d, time(7, 15), tzinfo=timezone.utc),
                    source="simple_weight_tracker",
                    weight_kg=round(weight, 2),
                    body_fat_pct=round(16.8 - day_idx * 0.03 + rng.uniform(-0.15, 0.15), 2),
                    bmi=round(weight / (1.79 ** 2), 2),
                    notes="Morning fasted weigh-in" if day_idx % 5 == 0 else None,
                    external_key=f"demo-wt:{d.isoformat()}",
                    is_demo=True,
                )
            )
            records_added += 1

        # MyFitnessPal daily nutrition (4 meals scaled slightly by training day)
        is_heavy = day_idx % 7 in (0, 1, 3, 5)
        target_kcal = 2420 if is_heavy else 2180
        meals_template = [
            ("Breakfast", 0.24, 0.24, 0.26, 0.22),
            ("Lunch", 0.31, 0.33, 0.30, 0.30),
            ("Snacks", 0.14, 0.15, 0.12, 0.18),
            ("Dinner", 0.31, 0.28, 0.32, 0.30),
        ]
        day_kcal = target_kcal + rng.uniform(-140, 150)
        day_prot = (168 if is_heavy else 156) + rng.uniform(-14, 15)
        day_fat = 68 + rng.uniform(-9, 10)
        day_carbs = max(120.0, (day_kcal - day_prot * 4.0 - day_fat * 9.0) / 4.0)
        for meal_name, k_f, p_f, c_f, f_f in meals_template:
            db.add(
                NutritionEntry(
                    day=d,
                    meal_name=meal_name,
                    source="myfitnesspal",
                    calories=round(day_kcal * k_f, 1),
                    protein_g=round(day_prot * p_f, 1),
                    carbs_g=round(day_carbs * c_f, 1),
                    fat_g=round(day_fat * f_f, 1),
                    fiber_g=round(rng.uniform(5.0, 9.5), 1),
                    sugar_g=round(rng.uniform(6.0, 15.0), 1),
                    sodium_mg=round(rng.uniform(380, 720), 0),
                    water_ml=round(rng.uniform(550, 850), 0),
                    external_key=f"demo-mfp:{d.isoformat()}:{meal_name.lower()}",
                    is_demo=True,
                )
            )
            records_added += 1

        # Hevy Workouts: 4-5 days/week
        if day_idx % 7 in (0, 1, 3, 5):
            split_idx = (day_idx // 7 * 4 + [0, 1, 3, 5].index(day_idx % 7)) % len(splits)
            title, muscles, exercises = splits[split_idx]
            started = datetime.combine(d, time(17, 30), tzinfo=timezone.utc)
            dur = round(rng.uniform(54, 72), 1)
            progression = 1.0 + (day_idx / 30.0) * 0.05

            sets_payload: list[WorkoutSet] = []
            total_vol = 0.0
            rpe_vals: list[float] = []
            for ex_name, mg, base_w, base_r in exercises:
                w_kg = round((base_w * progression) * 2) / 2.0
                for s_i in range(1, 4):
                    reps = max(4, base_r - (1 if s_i == 3 and rng.random() > 0.55 else 0))
                    rpe = round(rng.uniform(7.0, 9.0), 1)
                    total_vol += w_kg * reps
                    rpe_vals.append(rpe)
                    sets_payload.append(
                        WorkoutSet(
                            exercise_name=ex_name,
                            muscle_group=mg,
                            set_index=s_i,
                            set_type="normal",
                            weight_kg=w_kg,
                            reps=reps,
                            rpe=rpe,
                            is_pr=(day_idx >= 22 and s_i == 1),
                        )
                    )

            workout = Workout(
                external_id=f"demo-hevy:{d.isoformat()}",
                source="hevy",
                title=title,
                started_at=started,
                ended_at=started + timedelta(minutes=dur),
                duration_minutes=dur,
                total_volume_kg=round(total_vol, 1),
                total_sets=len(sets_payload),
                avg_rpe=round(sum(rpe_vals) / len(rpe_vals), 2),
                muscle_groups_json=json.dumps(sorted(muscles)),
                notes="Solid progressive overload session" if day_idx >= 22 else None,
                is_demo=True,
                sets=sets_payload,
            )
            db.add(workout)
            records_added += 1

        # Cardio: 3x/week
        if day_idx % 7 in (2, 4, 6):
            kind = ["Easy Zone 2 Run", "Tempo 5K Run", "Endurance Ride"][
                [2, 4, 6].index(day_idx % 7)
            ]
            is_ride = "Ride" in kind
            dist = round(rng.uniform(22, 34) if is_ride else (rng.uniform(5.2, 6.8) if "Tempo" in kind else rng.uniform(6.0, 8.8)), 2)
            dur = round((dist * rng.uniform(2.1, 2.5)) if is_ride else (dist * (rng.uniform(4.7, 5.1) if "Tempo" in kind else rng.uniform(5.6, 6.1))), 1)
            avg_hr = round(rng.uniform(158, 169) if "Tempo" in kind else rng.uniform(136, 148), 1)
            db.add(
                CardioActivity(
                    external_id=f"demo-cardio:{d.isoformat()}",
                    source="cardio",
                    name=kind,
                    activity_type="Ride" if is_ride else "Run",
                    started_at=datetime.combine(d, time(6, 45), tzinfo=timezone.utc),
                    duration_minutes=dur,
                    distance_km=dist,
                    elevation_m=round(rng.uniform(110, 290) if is_ride else rng.uniform(24, 92), 1),
                    avg_hr=avg_hr,
                    max_hr=round(avg_hr + rng.uniform(14, 24), 1),
                    avg_pace_min_km=round(dur / dist, 2),
                    calories=round(dur * (10.8 if "Tempo" in kind else 8.7), 0),
                    suffer_score=round(dur * (1.25 if "Tempo" in kind else 0.78), 1),
                    is_demo=True,
                )
            )
            records_added += 1

    db.add(
        SyncLog(
            source="demo",
            action="seed",
            status="info",
            records_processed=records_added,
            message="Loaded 30-day realistic VitalX sample dataset across training, cardio, nutrition, and health metrics.",
        )
    )
    db.commit()
    return records_added


def clear_demo_data(db: Session) -> dict[str, int]:
    deleted_workouts = db.query(Workout).filter(Workout.is_demo.is_(True)).delete(synchronize_session=False)
    deleted_cardio = db.query(CardioActivity).filter(CardioActivity.is_demo.is_(True)).delete(synchronize_session=False)
    deleted_weights = db.query(BodyMetric).filter(BodyMetric.is_demo.is_(True)).delete(synchronize_session=False)
    deleted_bios = db.query(DailyBiometric).filter(DailyBiometric.is_demo.is_(True)).delete(synchronize_session=False)
    deleted_nutrition = db.query(NutritionEntry).filter(NutritionEntry.is_demo.is_(True)).delete(synchronize_session=False)
    db.query(RecoveryAnalysis).delete(synchronize_session=False)
    db.commit()
    return {
        "workouts": deleted_workouts,
        "cardio": deleted_cardio,
        "weights": deleted_weights,
        "biometrics": deleted_bios,
        "nutrition": deleted_nutrition,
    }
