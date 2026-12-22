import asyncio
import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import (
    BodyMetric,
    CardioActivity,
    ConnectorConfig,
    DailyBiometric,
    NutritionEntry,
    Workout,
    WorkoutSet,
)
from app.services.ai_coach import answer_coach_question
from app.services.recovery_engine import _compute_day_score, build_snapshot


class ReadinessCalculationTests(unittest.TestCase):
    def test_withholds_score_when_no_signals_are_available(self):
        result = _compute_day_score(None, None, None, None)

        self.assertIsNone(result["score"])
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["score_coverage"], 0)
        self.assertIsNone(result["acwr"])

    def test_requires_two_signal_groups_and_reports_coverage(self):
        sleep_only = _compute_day_score(
            SimpleNamespace(sleep_hours=8.0, resting_hr=None, hrv_ms=None),
            None,
            None,
            None,
        )
        self.assertIsNone(sleep_only["score"])
        self.assertEqual(sleep_only["score_coverage"], 40)
        self.assertEqual(sleep_only["sleep_component"], 100.0)

    def test_uses_personal_baselines_and_computed_acwr(self):
        result = _compute_day_score(
            SimpleNamespace(sleep_hours=8.0, resting_hr=55.0, hrv_ms=50.0),
            55.0,
            50.0,
            2.0,
        )

        self.assertEqual(result["acwr"], 2.0)
        self.assertEqual(result["load_component"], 65.0)
        self.assertEqual(result["score_coverage"], 100)
        self.assertEqual(result["score"], 90)

    def test_empty_database_snapshot_does_not_invent_a_readiness_score(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as db:
                snapshot = build_snapshot(db)
            self.assertIsNone(snapshot["score"])
            self.assertEqual(snapshot["status"], "unknown")
            self.assertEqual(snapshot["score_coverage"], 0)
        finally:
            engine.dispose()


class CoachContextTests(unittest.TestCase):
    def test_builtin_coach_answers_from_workout_and_returns_all_source_context(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as db:
                now = datetime.now(timezone.utc)
                db.add(
                    Workout(
                        title="Upper Body",
                        started_at=now,
                        duration_minutes=45,
                        total_volume_kg=480,
                        total_sets=1,
                        avg_rpe=7,
                        sets=[
                            WorkoutSet(
                                exercise_name="Bench Press",
                                muscle_group="Chest",
                                set_index=1,
                                set_type="normal",
                                weight_kg=60,
                                reps=8,
                            )
                        ],
                    )
                )
                db.add(
                    CardioActivity(
                        name="Easy Run",
                        activity_type="Run",
                        started_at=now,
                        duration_minutes=30,
                        distance_km=5,
                    )
                )
                db.add(
                    DailyBiometric(
                        day=date.today(),
                        sleep_hours=7.5,
                        resting_hr=60,
                        hrv_ms=45,
                        steps=8000,
                    )
                )
                db.add(BodyMetric(measured_at=now, weight_kg=80))
                db.add(
                    NutritionEntry(
                        day=date.today(),
                        meal_name="Daily Total",
                        calories=2400,
                        protein_g=140,
                        carbs_g=250,
                        fat_g=70,
                    )
                )
                db.add(
                    ConnectorConfig(
                        key="ai_provider",
                        display_name="AI Provider",
                        config_json='{"provider":"builtin"}',
                    )
                )
                db.commit()

                snapshot = build_snapshot(db)
                result = asyncio.run(answer_coach_question(db, "What was my last bench press?", snapshot))
                nutrition_result = asyncio.run(answer_coach_question(db, "How much protein am I logging?", snapshot))

                provider_config = db.query(ConnectorConfig).filter_by(key="ai_provider").first()
                provider_config.config_json = '{"provider":"openai"}'
                db.commit()
                with patch("app.services.ai_coach._call_llm", new_callable=AsyncMock) as call_llm:
                    call_llm.return_value = ("openai", "Your latest bench press was 60 kg for 8 reps.")
                    external_result = asyncio.run(
                        answer_coach_question(db, "What was my last bench press?", snapshot)
                    )

                provider_config.config_json = '{"provider":"builtin"}'
                db.commit()
                db.query(WorkoutSet).delete()
                db.commit()
                missing_set_result = asyncio.run(answer_coach_question(db, "What was my last bench press?", snapshot))

            self.assertIn("60 kg for 8 reps", result["answer"])
            self.assertIn("140.0 g protein", nutrition_result["answer"])
            self.assertIn("couldn't find set-level records", missing_set_result["answer"])
            context = result["context_snapshot"]["health_context"]
            self.assertEqual(context["all_time"]["strength_sessions"], 1)
            self.assertEqual(context["all_time"]["cardio_sessions"], 1)
            self.assertEqual(context["all_time"]["nutrition_days"], 1)
            self.assertEqual(context["all_time"]["weigh_ins"], 1)
            self.assertEqual(external_result["answer"], "Your latest bench press was 60 kg for 8 reps.")
            provider_prompt = call_llm.await_args.args[2]
            self.assertIn('"recent_sets"', provider_prompt)
            self.assertIn('"all_time"', provider_prompt)
            self.assertIn("Bench Press", provider_prompt)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
