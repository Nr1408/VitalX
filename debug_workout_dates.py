"""
Debug script to check workout dates and volume data
"""
import sys
sys.path.insert(0, 'c:\\VitalX')

from api.database import SessionLocal
from api.models import Workout, WorkoutSet
from sqlalchemy import func
from datetime import datetime, timedelta

db = SessionLocal()

print("=== Recent Workouts ===\n")
workouts = db.query(Workout).order_by(Workout.started_at.desc()).limit(10).all()

for w in workouts:
    sets_count = len(w.sets)
    actual_volume = sum(s.weight_kg * s.reps for s in w.sets if s.set_type != "warmup")
    
    print(f"ID: {w.id}")
    print(f"Title: {w.title}")
    print(f"Started At: {w.started_at} (UTC: {w.started_at.tzinfo})")
    print(f"External ID: {w.external_id}")
    print(f"Stored Volume: {w.total_volume_kg} kg")
    print(f"Calculated Volume: {actual_volume:.1f} kg")
    print(f"Stored Sets: {w.total_sets}")
    print(f"Actual Sets: {sets_count}")
    print(f"Source: {w.source}")
    print(f"Demo: {w.is_demo}")
    
    if sets_count > 0:
        print(f"Sample sets:")
        for s in w.sets[:3]:
            print(f"  - {s.exercise_name}: {s.weight_kg} kg × {s.reps} reps ({s.muscle_group})")
    else:
        print("  NO SETS FOUND!")
    
    print("-" * 60)

print(f"\n=== Checking for Monday/Tuesday issue ===\n")
# Check workouts from last week
week_ago = datetime.now() - timedelta(days=7)
recent = db.query(Workout).filter(Workout.started_at >= week_ago).order_by(Workout.started_at.desc()).all()

for w in recent:
    day_of_week = w.started_at.strftime("%A")
    print(f"{w.started_at.date()} ({day_of_week}): {w.title} - {w.total_volume_kg} kg - {len(w.sets)} sets")

db.close()
