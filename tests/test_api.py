"""API tests with deterministic fixtures and a mocked face engine."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

import cv2
import numpy as np

import main_backup
from conftest import HEADERS, add_student, make_image, register_face


# ---------------------------------------------------------------------------
# Health, authentication, CORS and rate limiting
# ---------------------------------------------------------------------------
def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_api_key_is_rejected(client):
    response = client.get("/students")
    assert response.status_code == 403


def test_invalid_api_key_is_rejected(client):
    response = client.get("/students", headers={"X-API-Key": "wrong"})
    assert response.status_code == 403


def test_valid_api_key_is_accepted(client):
    response = client.get("/students", headers=HEADERS)
    assert response.status_code == 200


def test_preflight_is_public_and_allows_configured_origin(client):
    response = client.options(
        "/students",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-API-Key",
        },
    )
    assert response.status_code in (200, 204)
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_disallowed_origin_gets_no_cors_header(client):
    response = client.get("/health", headers={"Origin": "http://evil.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_rate_limit_counts_all_recent_requests(client, monkeypatch):
    monkeypatch.setattr(main_backup, "RATE_LIMIT_MAX", 2)
    main_backup.RATE_LIMITS.clear()

    assert client.get("/students", headers=HEADERS).status_code == 200
    assert client.get("/students", headers=HEADERS).status_code == 200
    assert client.get("/students", headers=HEADERS).status_code == 429


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------
def test_student_registration_and_duplicate(client):
    student = add_student(client, code="88000001", name="Ana Silva")
    assert student["code"] == "88000001"
    assert student["biometric_status"] == "pending"

    duplicate = client.post(
        "/students",
        json={"code": "88000001", "name": "Other", "class_id": "CC"},
        headers=HEADERS,
    )
    assert duplicate.status_code == 400


def test_student_list_and_filter(client):
    add_student(client, code="A1", name="Ana", class_id="CC")
    add_student(client, code="B1", name="Bruno", class_id="Math")

    all_students = client.get("/students", headers=HEADERS).json()
    assert len(all_students) == 2

    filtered = client.get("/students?class_id=CC", headers=HEADERS).json()
    assert [student["code"] for student in filtered] == ["A1"]


def test_get_student_by_code(client):
    add_student(client, code="C1", name="Carla")
    response = client.get("/students/C1", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["name"] == "Carla"
    assert response.json()["has_embedding"] is False

    missing = client.get("/students/DOES-NOT-EXIST", headers=HEADERS)
    assert missing.status_code == 404


# ---------------------------------------------------------------------------
# Upload validation
# ---------------------------------------------------------------------------
def test_face_registration_rejects_wrong_content_type(client, fake_engine):
    add_student(client, code="U1")
    response = client.post(
        "/students/U1/face",
        files={"file": ("x.txt", b"not an image", "text/plain")},
        headers=HEADERS,
    )
    assert response.status_code == 400


def test_face_registration_rejects_oversized_file(client, fake_engine):
    add_student(client, code="U2")
    oversized = b"\x00" * (main_backup.MAX_UPLOAD_SIZE + 1)
    response = client.post(
        "/students/U2/face",
        files={"file": ("big.jpg", oversized, "image/jpeg")},
        headers=HEADERS,
    )
    assert response.status_code == 400


def test_face_registration_rejects_undecodable_bytes(client, fake_engine):
    add_student(client, code="U3")
    response = client.post(
        "/students/U3/face",
        files={"file": ("broken.jpg", b"definitely-not-jpeg", "image/jpeg")},
        headers=HEADERS,
    )
    assert response.status_code == 400


def test_recognize_rejects_invalid_upload(client, fake_engine):
    response = client.post(
        "/recognize",
        files={"file": ("x.gif", b"gif", "image/gif")},
        headers=HEADERS,
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Face registration
# ---------------------------------------------------------------------------
def test_face_registration_success_persists_embedding_and_image(client, fake_engine):
    add_student(client, code="F1", class_id="CC")
    response = register_face(client, "F1")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    assert body["face_detected"] is True
    assert body["embedding_generated"] is True
    assert body["biometric_status"] == "registered"
    assert body["class_id"] == "CC"

    conn = main_backup.get_conn()
    try:
        student_id = conn.execute(
            "SELECT id FROM students WHERE code = 'F1'"
        ).fetchone()[0]
        status = conn.execute(
            "SELECT biometric_status FROM students WHERE id = ?", (student_id,)
        ).fetchone()[0]
        embeddings = conn.execute(
            "SELECT COUNT(*) FROM embeddings WHERE student_id = ?", (student_id,)
        ).fetchone()[0]
        images = conn.execute(
            "SELECT COUNT(*) FROM face_images WHERE student_id = ?", (student_id,)
        ).fetchone()[0]
    finally:
        conn.close()
    assert status == "registered"
    assert embeddings == 1
    assert images == 1


def test_face_registration_without_face_marks_failed(client, fake_engine):
    add_student(client, code="F2")
    fake_engine.faces = False
    response = register_face(client, "F2")
    assert response.status_code == 400
    assert response.json()["detail"]["face_detected"] is False

    conn = main_backup.get_conn()
    try:
        status = conn.execute(
            "SELECT biometric_status FROM students WHERE code = 'F2'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert status == "failed"


def test_face_registration_unknown_student(client, fake_engine):
    response = register_face(client, "NOPE")
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Recognition
# ---------------------------------------------------------------------------
def test_recognition_authorized_records_attendance_and_audit(client, fake_engine):
    add_student(client, code="R1", name="Rita", class_id="CC")
    assert register_face(client, "R1").status_code == 200

    response = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["match"] is True
    assert body["status"] == "authorized"
    assert body["student"]["code"] == "R1"
    assert body["similarity_score"] >= 0.6
    assert body["attendance_marked"] is True

    attendance = client.get("/attendance/R1", headers=HEADERS).json()
    assert len(attendance) == 1
    assert attendance[0]["type"] == "entry"

    attempts = client.get("/access-attempts", headers=HEADERS).json()
    assert attempts["total"] == 1
    assert attempts["items"][0]["status"] == "authorized"


def test_recognition_blocked_when_no_match(client, fake_engine):
    add_student(client, code="R2")
    fake_engine.embedding = np.ones(128) / np.sqrt(128)
    assert register_face(client, "R2").status_code == 200

    fake_engine.embedding = np.zeros(128)
    fake_engine.embedding[1] = 1.0
    response = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    )
    body = response.json()
    assert body["status"] == "blocked"
    assert body["reason"] == "no_match"
    assert body["similarity_score"] < 0.6

    attempts = client.get("/access-attempts", headers=HEADERS).json()
    assert attempts["items"][0]["status"] == "blocked"


def test_best_score_wins_regardless_of_database_order(client, fake_engine):
    add_student(client, code="LOW", name="Low Score")
    add_student(client, code="HIGH", name="High Score")

    # Both are unit vectors; the query is e0.
    low = np.zeros(128)
    low[0] = 0.7
    low[1] = np.sqrt(1 - 0.7**2)
    high = np.zeros(128)
    high[0] = 0.9
    high[2] = np.sqrt(1 - 0.9**2)

    fake_engine.embedding = low
    assert register_face(client, "LOW").status_code == 200
    fake_engine.embedding = high
    assert register_face(client, "HIGH").status_code == 200

    query = np.zeros(128)
    query[0] = 1.0
    fake_engine.embedding = query

    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert body["status"] == "authorized"
    assert body["student"]["code"] == "HIGH"


def test_closed_eyes_block_but_closed_mouth_does_not(client, fake_engine):
    add_student(client, code="LIVE")
    assert register_face(client, "LIVE").status_code == 200

    fake_engine.ear = 0.10
    fake_engine.mar = 0.55
    blocked = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert blocked["status"] == "blocked"
    assert blocked["reason"] == "liveness_failure"
    assert blocked["liveness"]["mar"] == 0.55

    fake_engine.ear = 0.32
    fake_engine.mar = 0.05  # closed mouth is diagnostic only
    allowed = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert allowed["status"] == "authorized"
    assert allowed["liveness"]["mar"] == 0.05


def test_repeated_recognition_does_not_duplicate_attendance(client, fake_engine):
    add_student(client, code="DUP")
    assert register_face(client, "DUP").status_code == 200

    first = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    second = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()

    assert first["status"] == "authorized" and first["attendance_marked"] is True
    assert second["status"] == "authorized" and second["attendance_marked"] is False
    assert len(client.get("/attendance/DUP", headers=HEADERS).json()) == 1


# ---------------------------------------------------------------------------
# Attendance and reports
# ---------------------------------------------------------------------------
def test_attendance_cooldown_same_type_and_cross_type(client):
    add_student(client, code="AT1")

    assert client.post(
        "/attendance", data={"code": "AT1", "type": "entry"}, headers=HEADERS
    ).status_code == 200
    # Same type within the window is rejected.
    assert client.post(
        "/attendance", data={"code": "AT1", "type": "entry"}, headers=HEADERS
    ).status_code == 400
    # Cross-type is accepted immediately.
    assert client.post(
        "/attendance", data={"code": "AT1", "type": "exit"}, headers=HEADERS
    ).status_code == 200
    # Same-type exit within the window is rejected.
    assert client.post(
        "/attendance", data={"code": "AT1", "type": "exit"}, headers=HEADERS
    ).status_code == 400


def test_report_filters_by_class_and_date_range(client):
    add_student(client, code="REP1", name="Rep One", class_id="CC")
    add_student(client, code="REP2", name="Rep Two", class_id="MATH")

    conn = main_backup.get_conn()
    try:
        ids = dict(conn.execute("SELECT code, id FROM students").fetchall())
        conn.execute(
            "INSERT INTO attendance (student_id, timestamp, type) VALUES (?, ?, ?)",
            (ids["REP1"], "2024-01-15T08:00:00", "entry"),
        )
        conn.execute(
            "INSERT INTO attendance (student_id, timestamp, type) VALUES (?, ?, ?)",
            (ids["REP1"], "2024-01-15T17:00:00", "exit"),
        )
        conn.execute(
            "INSERT INTO attendance (student_id, timestamp, type) VALUES (?, ?, ?)",
            (ids["REP2"], "2024-01-15T09:00:00", "entry"),
        )
        conn.commit()
    finally:
        conn.close()

    report = client.get(
        "/report?class_id=CC&start=2024-01-01&end=2024-01-31", headers=HEADERS
    ).json()
    assert len(report) == 1
    assert report[0]["code"] == "REP1"
    assert report[0]["entry"].startswith("2024-01-15")
    assert report[0]["exit"].startswith("2024-01-15")

    legacy = client.get("/report/CC?date=2024-01-15", headers=HEADERS).json()
    assert len(legacy) == 1


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def test_settings_roundtrip_and_persistence(client, isolated_database):
    response = client.put(
        "/settings",
        json={
            "similarity_threshold": 0.55,
            "recognition_mode": "eigenfaces",
            "eigenfaces_components": 12,
            "show_math_details": False,
        },
        headers=HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["similarity_threshold"] == 0.55
    assert response.json()["recognition_mode"] == "eigenfaces"
    assert response.json()["eigenfaces_components"] == 12
    assert response.json()["show_math_details"] is False

    # Re-open the database directly to prove the values were persisted.
    reopened = sqlite3.connect(isolated_database)
    try:
        values = dict(reopened.execute("SELECT key, value FROM settings").fetchall())
    finally:
        reopened.close()
    assert values["similarity_threshold"] == "0.55"
    assert values["recognition_mode"] == '"eigenfaces"'
    assert values["eigenfaces_components"] == "12"
    assert values["show_math_details"] == "false"

    again = client.get("/settings", headers=HEADERS).json()
    assert again["similarity_threshold"] == 0.55
    assert again["recognition_mode"] == "eigenfaces"


def test_settings_reject_invalid_values(client):
    assert client.put(
        "/settings", json={"similarity_threshold": 1.5}, headers=HEADERS
    ).status_code == 400
    assert client.put(
        "/settings", json={"recognition_mode": "invalid"}, headers=HEADERS
    ).status_code == 400
    assert client.put(
        "/settings", json={"eigenfaces_components": 0}, headers=HEADERS
    ).status_code == 400


# ---------------------------------------------------------------------------
# Access attempts and stats
# ---------------------------------------------------------------------------
def test_access_attempts_filters_and_pagination(client):
    add_student(client, code="H1", name="History One")
    add_student(client, code="H2", name="History Two")

    conn = main_backup.get_conn()
    try:
        rows = [
            ("H1", "2024-01-01T10:00:00", "authorized", "match", 0.91),
            ("H1", "2024-01-02T10:00:00", "blocked", "no_match", 0.42),
            ("H2", "2024-01-03T10:00:00", "authorized", "match", 0.88),
            ("Desconhecido", "2024-01-04T10:00:00", "blocked", "no_face", 0.0),
        ]
        for code, timestamp, status, reason, score in rows:
            student_id = None
            if code != "Desconhecido":
                student_id = conn.execute(
                    "SELECT id FROM students WHERE code = ?", (code,)
                ).fetchone()[0]
            conn.execute(
                "INSERT INTO access_attempts "
                "(student_id, student_code, timestamp, status, reason, similarity_score) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (student_id, code, timestamp, status, reason, score),
            )
        conn.commit()
    finally:
        conn.close()

    listing = client.get("/access-attempts", headers=HEADERS).json()
    assert listing["total"] == 4
    assert listing["items"][0]["timestamp"].startswith("2024-01-04")  # newest first
    assert listing["items"][0]["student_name"] == "Desconhecido"

    blocked = client.get("/access-attempts?status=blocked", headers=HEADERS).json()
    assert blocked["total"] == 2

    by_student = client.get("/access-attempts?student_code=H1", headers=HEADERS).json()
    assert by_student["total"] == 2

    by_date = client.get(
        "/access-attempts?start=2024-01-02&end=2024-01-03", headers=HEADERS
    ).json()
    assert by_date["total"] == 2

    page = client.get("/access-attempts?limit=2&offset=2", headers=HEADERS).json()
    assert page["limit"] == 2 and page["offset"] == 2
    assert len(page["items"]) == 2


def test_stats_empty_and_seeded(client):
    empty = client.get("/stats", headers=HEADERS).json()
    assert empty["total_students"] == 0
    assert empty["authorized_today"] == 0
    assert empty["blocked_today"] == 0
    assert empty["average_similarity_today"] == 0.0

    add_student(client, code="S1")
    conn = main_backup.get_conn()
    try:
        student_id = conn.execute(
            "SELECT id FROM students WHERE code = 'S1'"
        ).fetchone()[0]
        main_backup.record_attempt(conn, student_id, "S1", "authorized", "match", 0.8)
        main_backup.record_attempt(conn, student_id, "S1", "authorized", "match", 1.0)
        main_backup.record_attempt(conn, None, "Desconhecido", "blocked", "no_face", 0.0)
        conn.commit()
    finally:
        conn.close()

    stats = client.get("/stats", headers=HEADERS).json()
    assert stats["total_students"] == 1
    assert stats["authorized_today"] == 2
    assert stats["blocked_today"] == 1
    assert stats["average_similarity_today"] == 0.9


# ---------------------------------------------------------------------------
# Eigenfaces API path
# ---------------------------------------------------------------------------
def _pattern_image(seed: int) -> np.ndarray:
    y, x = np.mgrid[0:112, 0:112]
    image = 128 + 35 * np.sin((x + y) / 12 + seed) + 25 * np.cos(x / 18 - seed)
    return np.clip(image, 0, 255).astype(np.uint8)


def _insert_face_image(student_code: str, image: np.ndarray):
    conn = main_backup.get_conn()
    try:
        student_id = conn.execute(
            "SELECT id FROM students WHERE code = ?", (student_code,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO face_images (student_id, image, created_at) VALUES (?, ?, ?)",
            (student_id, image.tobytes(), datetime.now().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def test_eigenfaces_mode_recognizes_gallery_face(client, fake_engine):
    add_student(client, code="E1", name="Eigen One")
    add_student(client, code="E2", name="Eigen Two")
    image_one = _pattern_image(0)
    image_two = _pattern_image(1)
    _insert_face_image("E1", image_one)
    _insert_face_image("E2", image_two)

    assert client.put(
        "/settings",
        json={
            "recognition_mode": "eigenfaces",
            "eigenfaces_components": 2,
            "similarity_threshold": 0.6,
            "show_math_details": True,
        },
        headers=HEADERS,
    ).status_code == 200

    fake_engine.aligned = cv2.cvtColor(image_one, cv2.COLOR_GRAY2BGR)
    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()

    assert body["mode"] == "eigenfaces"
    assert body["status"] == "authorized"
    assert body["student"]["code"] == "E1"
    assert "math" in body
    assert body["math"]["eigenvalues"]
    assert body["math"]["coefficients"]
    assert "reconstruction_error" in body["math"]


def test_eigenfaces_rejects_distant_face(client, fake_engine):
    add_student(client, code="E3")
    add_student(client, code="E4")
    _insert_face_image("E3", _pattern_image(0))
    _insert_face_image("E4", _pattern_image(1))

    client.put(
        "/settings",
        json={"recognition_mode": "eigenfaces", "similarity_threshold": 0.99},
        headers=HEADERS,
    )

    rng = np.random.default_rng(1234)
    noise = rng.integers(0, 256, (112, 112), dtype=np.uint8)
    fake_engine.aligned = cv2.cvtColor(noise, cv2.COLOR_GRAY2BGR)
    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()

    assert body["status"] == "blocked"
    assert body["reason"] == "no_match"


def test_eigenfaces_reports_insufficient_gallery(client, fake_engine):
    add_student(client, code="E5")
    _insert_face_image("E5", _pattern_image(0))
    client.put(
        "/settings",
        json={"recognition_mode": "eigenfaces"},
        headers=HEADERS,
    )

    body = client.post(
        "/recognize",
        files={"file": ("face.jpg", make_image(), "image/jpeg")},
        headers=HEADERS,
    ).json()
    assert body["status"] == "blocked"
    assert body["reason"] == "insufficient_gallery"
