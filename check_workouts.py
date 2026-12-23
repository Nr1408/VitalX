import sqlite3
from datetime import datetime

conn = sqlite3.connect('vitalx.db')
cursor = conn.cursor()

print("=== TABLES ===")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
for row in cursor.fetchall():
    print(row[0])

print("\n=== RECENT WORKOUTS ===")
try:
    cursor.execute('''
        SELECT id, title, started_at, total_volume_kg, total_sets 
        FROM workouts 
        ORDER BY started_at DESC 
        LIMIT 10
    ''')

    for row in cursor.fetchall():
        workout_id, title, started_at, volume, sets = row
        # Parse the datetime
        dt = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
        print(f"{workout_id}: {title} | {dt} | {volume} kg | {sets} sets")
except Exception as e:
    print(f"Error: {e}")

conn.close()
