"""
Fix existing Hevy workout data:
1. Recalculate volumes (fix 0 kg issues)
2. No timezone changes needed (Health Connect handles that)
"""
from api.database import SessionLocal
from api.models import Workout

db = SessionLocal()

print("=== Fixing Hevy Workout Data ===\n")

workouts = db.query(Workout).filter(Workout.source == "hevy").order_by(Workout.started_at.desc()).all()

print(f"Found {len(workouts)} Hevy workouts\n")

fixed_count = 0
for workout in workouts:
    # Recalculate volume from sets
    total_volume = 0.0
    total_sets_count = len(workout.sets)
    
    for s in workout.sets:
        set_type = s.set_type or "normal"
        # Normalize set type
        if set_type and set_type.lower().replace("_", "").replace("-", "") == "warmup":
            set_type = "warmup"
        
        # Include all non-warmup sets in volume
        if set_type != "warmup":
            total_volume += float(s.weight_kg) * int(s.reps)
    
    # If we have sets but calculated 0 volume, include ALL sets
    if total_sets_count > 0 and total_volume == 0:
        total_volume = sum(float(s.weight_kg) * int(s.reps) for s in workout.sets)
        print(f"⚠️  {workout.title} ({workout.started_at.date()}): Had 0 volume with {total_sets_count} sets")
        print(f"   Recalculated including all sets: {total_volume:.1f} kg")
    
    # Update if volume changed
    if abs(workout.total_volume_kg - total_volume) > 0.1:
        old_volume = workout.total_volume_kg
        workout.total_volume_kg = round(total_volume, 1)
        workout.total_sets = total_sets_count
        print(f"✅ Fixed {workout.title} ({workout.started_at.date()})")
        print(f"   {old_volume:.1f} kg → {total_volume:.1f} kg ({total_sets_count} sets)")
        fixed_count += 1

db.commit()

print(f"\n=== DONE ===")
print(f"Fixed {fixed_count} workouts")
print(f"Checked {len(workouts)} total workouts")

db.close()
