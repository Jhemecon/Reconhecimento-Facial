import sqlite3
import json
import numpy as np
from pathlib import Path

DB = 'attendance.db'

# Load previously exported data - focus on JSON which has real data
print("=== Loading exported data ===")
exported_json_path = Path('exported_data.json')

students_data = []
embeddings_data = []
attendance_data = []

if exported_json_path.exists():
    with open(exported_json_path, 'r') as f:
        data = json.load(f)
    students_data = data.get('students', [])
    embeddings_data = data.get('embeddings', [])
    attendance_data = data.get('attendance', [])
    print(f"  Loaded from exported_data.json: {len(students_data)} students, {len(embeddings_data)} embeddings, {len(attendance_data)} attendance rows")

# Convert attendance data to tuple format
attendance_tuples = []
for a in attendance_data:
    # a: {'id': int, 'student_id': int, 'timestamp': str, 'type': str}
    attendance_tuples.append((a['id'], a['student_id'], a['timestamp'], a['type']))

# Convert students data to dict format
students_dicts = []
for s in students_data:
    # s: {'id': int, 'code': str, 'name': str, 'class_id': str}
    students_dicts.append({'id': s['id'], 'code': s['code'], 'name': s['name'], 'class_id': s.get('class_id', '')})

print(f"\n  Converted: {len(students_dicts)} students, {len(attendance_tuples)} attendance rows")

print("\n=== Step 2: Recreate database with new schema ===")
import os
os.remove(DB)

conn = sqlite3.connect(DB)
conn.execute('PRAGMA foreign_keys = ON')
conn.execute(f"PRAGMA journal_mode = WAL")

conn.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        class_id TEXT
    )
""")

conn.execute("""
    CREATE TABLE IF NOT EXISTS embeddings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        vector BLOB NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )
""")

conn.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        timestamp TEXT NOT NULL,
        type TEXT NOT NULL,
        CHECK (type IN ('entry', 'exit')),
        FOREIGN KEY (student_id) REFERENCES students(id)
    )
""")

# Create indexes
conn.execute("CREATE INDEX IF NOT EXISTS ix_embeddings_student_id ON embeddings(student_id)")
conn.execute("CREATE INDEX IF NOT EXISTS ix_attendance_student_id ON attendance(student_id)")

conn.commit()

print("\n=== Step 3: Re-insert students ===")
for s in students_dicts:
    # s: {'id': int, 'code': str, 'name': str, 'class_id': str}
    try:
        conn.execute("INSERT INTO students (id, code, name, class_id) VALUES (?, ?, ?, ?)",
                    (s['id'], s['code'], s['name'], s['class_id']))
        print(f"  Inserted student: {s['code']} ({s['name']})")
    except sqlite3.IntegrityError as e:
        print(f"  Error inserting {s['code']}: {e}")

conn.commit()

print("\n=== Step 4: Re-insert attendance data ===")
for a in attendance_tuples:
    # a: (id, student_id, timestamp, type)
    try:
        conn.execute("INSERT INTO attendance (id, student_id, timestamp, type) VALUES (?, ?, ?, ?)", a)
        print(f"  Inserted attendance: id={a[0]}, student_id={a[1]}, type={a[3]}")
    except sqlite3.IntegrityError as e:
        print(f"  Error inserting attendance id={a[0]}: {e}")

conn.commit()

print("\n=== Step 5: Migrate existing embeddings ===")
corrupt_count = 0
for e in embeddings_data:
    # e: {'id': int, 'student_id': int, 'vector_size': int, 'vector': bytes or None}
    vec_blob = e.get('vector', None)
    if vec_blob is not None:
        if isinstance(vec_blob, bytes):
            vec_array = np.frombuffer(vec_blob, dtype=np.float32)
            if len(vec_array) == 128:
                # Valid 128 float32 vector, re-insert
                conn.execute("INSERT OR REPLACE INTO embeddings (id, student_id, vector) VALUES (?, ?, ?)",
                            (e['id'], e['student_id'], vec_blob))
                print(f"  Valid embedding: student_id={e['student_id']}, vector_size={len(vec_array)}")
            else:
                print(f"  Corrupt embedding: student_id={e['student_id']}, vector_size={len(vec_array)} (expected 128)")
                corrupt_count += 1
        else:
            print(f"  Non-blob embedding: student_id={e['student_id']}, type={type(vec_blob)}")
            corrupt_count += 1
    else:
        # No vector data, skip (will need re-enrollment)
        print(f"  Missing vector data: student_id={e.get('student_id', '?')}")
        corrupt_count += 1

conn.commit()

# Verify final state
print("\n=== Verification ===")
conn = sqlite3.connect(DB)
print(f"Students: {conn.execute('SELECT COUNT(*) FROM students').fetchone()[0]}")
print(f"Embeddings: {conn.execute('SELECT COUNT(*) FROM embeddings').fetchone()[0]}")
print(f"Attendance: {conn.execute('SELECT COUNT(*) FROM attendance').fetchone()[0]}")
print(f"Foreign keys enabled: {conn.execute('PRAGMA foreign_keys').fetchone()[0]}")
print(f"Journal mode: {conn.execute('PRAGMA journal_mode').fetchone()[0]}")
schema = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='attendance'").fetchone()[0]
print(f"Attendance schema: {schema}")
conn.close()

print(f"\nCorrupt/missing embeddings: {corrupt_count}")
print("Database migration complete!")