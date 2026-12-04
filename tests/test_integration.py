"""End-to-end integration tests using deterministic fixtures."""

from __future__ import annotations

import sqlite3

import cv2
import numpy as np

import main_backup
from conftest import HEADERS, add_student, make_image, register_face


def _pattern_image(seed: int) -> np.ndarray:
    y, x = np.mgrid[0:112, 0:112]
    image = 128 + 35 * np.sin((x + y) / 12 + seed) + 25 * np.cos(x / 18 - seed)
    return np.clip(image, 0, 255).astype(np.uint8)


def test_full_pipeline_registration_recognition_audit_dashboard(client, fake_engine):
    # 1. Register a student.
    add_student(client, code="INT001", name="Integration Student", class_id="CC")

    # 2. Enroll a face.
    embedding = np.zeros(128)
    embedding[0] = 1.0
    fake_engine.embedding = embedding
    assert register_face(client, "INT001").status_code == 200

    # 3. Recognize the same face.
    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert body["status"] == "authorized"
    assert body["student"]["code"] == "INT001"
    assert body["attendance_marked"] is True

    # 4. History contains the authorized attempt.
    history = client.get("/access-attempts", headers=HEADERS).json()
    assert history["total"] == 1
    assert history["items"][0]["status"] == "authorized"
    assert history["items"][0]["student_name"] == "Integration Student"

    # 5. Dashboard metrics reflect backend data.
    stats = client.get("/stats", headers=HEADERS).json()
    assert stats["total_students"] == 1
    assert stats["authorized_today"] == 1
    assert stats["blocked_today"] == 0
    assert stats["average_similarity_today"] == 1.0


def test_threshold_change_affects_recognition(client, fake_engine):
    add_student(client, code="TH1")

    stored = np.zeros(128)
    stored[0] = 0.8
    stored[1] = np.sqrt(1 - 0.8**2)
    fake_engine.embedding = stored
    assert register_face(client, "TH1").status_code == 200

    query = np.zeros(128)
    query[0] = 1.0
    fake_engine.embedding = query

    default = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert default["status"] == "authorized"

    client.put(
        "/settings", json={"similarity_threshold": 0.9}, headers=HEADERS
    )
    stricter = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert stricter["status"] == "blocked"


def test_switch_to_eigenfaces_mode(client, fake_engine):
    add_student(client, code="G1", name="Gallery One")
    add_student(client, code="G2", name="Gallery Two")

    image_one = _pattern_image(0)
    image_two = _pattern_image(1)

    fake_engine.aligned = cv2.cvtColor(image_one, cv2.COLOR_GRAY2BGR)
    assert register_face(client, "G1").status_code == 200
    fake_engine.aligned = cv2.cvtColor(image_two, cv2.COLOR_GRAY2BGR)
    assert register_face(client, "G2").status_code == 200

    client.put(
        "/settings",
        json={
            "recognition_mode": "eigenfaces",
            "eigenfaces_components": 2,
            "show_math_details": True,
        },
        headers=HEADERS,
    )

    fake_engine.aligned = cv2.cvtColor(image_one, cv2.COLOR_GRAY2BGR)
    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert body["mode"] == "eigenfaces"
    assert body["status"] == "authorized"
    assert body["student"]["code"] == "G1"
    assert body["math"]["n_components"] >= 1

    # Switch back to the default mode.
    client.put(
        "/settings", json={"recognition_mode": "sface"}, headers=HEADERS
    )
    back = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert back["mode"] == "sface"


def test_existing_data_survives_schema_migration(tmp_path, monkeypatch):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        "CREATE TABLE students (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, class_id TEXT)"
    )
    conn.execute(
        "INSERT INTO students (code, name, class_id) VALUES ('OLD1', 'Legacy', 'CC')"
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(main_backup, "DB", str(legacy_db))
    main_backup.init_db()

    conn = sqlite3.connect(legacy_db)
    try:
        row = conn.execute(
            "SELECT code, name, class_id, biometric_status FROM students WHERE code = 'OLD1'"
        ).fetchone()
        tables = {
            name
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    finally:
        conn.close()

    assert row == ("OLD1", "Legacy", "CC", "pending")
    assert {"settings", "face_images", "access_attempts", "embeddings"} <= tables


def test_student_by_code_endpoint(client):
    add_student(client, code="BY1", name="By Code")
    response = client.get("/students/BY1", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["code"] == "BY1"
