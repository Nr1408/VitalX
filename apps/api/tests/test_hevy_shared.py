import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.connectors.hevy import extract_hevy_workout_url, import_hevy_csv
from app.connectors.hevy_shared import ingest_hevy_sessions, parse_shared_rows
from app.database import Base, get_db
from app.models import CardioActivity, ConnectorConfig, Workout
from app.routers import dashboard, mobile_sync
from app.schemas import MobileHevySession
from app.seed import ensure_connectors


class HevySharedTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.link = "https://hevy.com/workout/ba4b59e7-36b1-40ec-9c9e-96339d67b8ec"
        self.session = MobileHevySession(
            record_id="test-record", title="Chest + Back",
            started_at=datetime(2026, 12, 21, 13, 45, tzinfo=timezone.utc),
            ended_at=datetime(2026, 12, 21, 15, 27, tzinfo=timezone.utc),
            timezone_offset_minutes=330, workout_url=self.link,
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_link_extraction(self):
        self.assertEqual(extract_hevy_workout_url("Logged with @hevyapp\n" + self.link), self.link)
        self.assertIsNone(extract_hevy_workout_url("https://example.com/workout/123"))

    def test_repeated_sync_and_csv_reuse_one_workout(self):
        first, pending = ingest_hevy_sessions(self.db, [self.session])
        self.assertEqual(first["created"], 1)
        second, _ = ingest_hevy_sessions(self.db, [self.session])
        self.assertEqual(second["created"], 0)
        self.assertEqual(self.db.query(Workout).count(), 1)
        workout_id = pending[0]
        csv = b"Title,start_time,end_time,exercise_title,set_index,weight_kg,reps\nChest + Back,2026-12-21 19:15:00,2026-12-21 20:57:00,Bench Press,1,60,8\n"
        result = import_hevy_csv(self.db, csv)
        self.assertEqual(result["created"], 0)
        workout = self.db.get(Workout, workout_id)
        self.assertEqual(workout.total_sets, 1)
        self.assertEqual(workout.total_volume_kg, 480)
        self.assertEqual(extract_hevy_workout_url(workout.notes), self.link)
        self.assertEqual(self.db.query(Workout).count(), 1)

    def test_existing_csv_is_reused_on_phone_sync(self):
        csv = b"Title,start_time,end_time,exercise_title,set_index,weight_kg,reps\nChest + Back,2026-12-21 19:15:00,2026-12-21 20:57:00,Bench Press,1,60,8\n"
        import_hevy_csv(self.db, csv)
        stats, pending = ingest_hevy_sessions(self.db, [self.session])
        self.assertEqual(stats["created"], 0)
        self.assertEqual(pending, [])
        self.assertEqual(self.db.query(Workout).count(), 1)
        self.assertEqual(extract_hevy_workout_url(self.db.query(Workout).one().notes), self.link)

    def test_parse_units_and_reject_unsupported_sets(self):
        rows = [{"name": "Bench Press", "rows": [
            {"label": "W", "text": "100 lbs x 8 reps", "all": "W\n100 lbs x 8 reps"},
            {"label": "1", "text": "60kg x 10 reps", "all": "1\n60kg x 10 reps\n@ 8.5 rpe"},
        ]}]
        sets = parse_shared_rows(rows)
        self.assertEqual(sets[0]["weight_kg"], 45.36)
        self.assertEqual(sets[0]["set_type"], "warmup")
        self.assertEqual(sets[1]["rpe"], 8.5)
        with self.assertRaises(ValueError):
            parse_shared_rows([{"name": "Plank", "rows": [{"label": "1", "text": "60 seconds"}]}])

    def test_ensure_connectors_removes_legacy_strava_config_and_keeps_cardio(self):
        self.db.add(
            ConnectorConfig(
                key="strava",
                display_name="Strava",
                status="connected",
                config_json='{"access_token":"legacy-token"}',
            )
        )
        self.db.add(
            CardioActivity(
                external_id="legacy-strava-cardio",
                source="strava",
                name="Morning Run",
                started_at=self.session.started_at,
                duration_minutes=30,
                distance_km=5,
            )
        )
        self.db.commit()

        ensure_connectors(self.db)

        self.assertIsNone(self.db.query(ConnectorConfig).filter_by(key="strava").first())
        cardio = self.db.query(CardioActivity).filter_by(external_id="legacy-strava-cardio").one()
        self.assertEqual(cardio.source, "cardio")
        self.assertIsNotNone(self.db.query(ConnectorConfig).filter_by(key="hevy").first())

    def test_mobile_sync_imports_link_and_reclassifies_legacy_cardio(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine)
        with factory() as db:
            ensure_connectors(db)
            db.add(CardioActivity(external_id="hc-ex:test-record", source="gadgetbridge",
                name="Chest + Back", started_at=self.session.started_at, duration_minutes=102,
                distance_km=0, activity_type="Workout", is_demo=False))
            db.commit()

        api = FastAPI()
        api.include_router(mobile_sync.router)
        api.include_router(dashboard.router)

        def get_test_db():
            with factory() as db:
                yield db

        api.dependency_overrides[get_db] = get_test_db
        parsed = parse_shared_rows([{"name": "Bench Press", "rows": [
            {"label": "1", "text": "60kg x 8 reps", "all": "@ 8 rpe"},
        ]}])
        with patch("app.connectors.hevy_shared.SessionLocal", factory), \
             patch("app.connectors.hevy_shared.read_shared_workout", return_value=parsed), \
             TestClient(api) as client:
            payload = {"hevy_sessions": [self.session.model_dump(mode="json")],
                       "origins": ["hevy", "openscale"],
                       "weights": [{"external_id": "scale-1", "measured_at": "2026-12-21T07:00:00Z",
                                    "weight_kg": 77.5, "source": "openscale"}]}
            headers = {"X-VitalX-Token": "vitalx-local-sync"}
            response = client.post("/api/v1/sync/mobile", json=payload, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["hevy_links_queued"], 1)
            self.assertEqual(client.post("/api/v1/sync/mobile", json=payload, headers=headers).status_code, 200)
            workouts = client.get("/api/v1/workouts").json()
            self.assertEqual(len(workouts), 1)
            self.assertEqual(workouts[0]["workout_url"], self.link)
            self.assertEqual(workouts[0]["total_volume_kg"], 480)
            self.assertEqual(client.get("/api/v1/cardio").json(), [])
            self.assertEqual(len(client.get("/api/v1/body-metrics").json()), 1)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
