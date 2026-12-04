"""Shared pytest fixtures.

Every test gets an isolated SQLite database and a controllable fake engine so
the suite is deterministic and does not need YuNet/SFace model inference.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import main_backup  # noqa: E402

API_KEY = main_backup.EXPECTED_API_KEY
HEADERS = {"X-API-Key": API_KEY}


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Point the application at a fresh database for each test."""
    db_path = tmp_path / "test_attendance.db"
    monkeypatch.setattr(main_backup, "DB", str(db_path))
    monkeypatch.setattr(main_backup, "RATE_LIMIT_MAX", 1000)
    main_backup.RATE_LIMITS.clear()
    main_backup.reset_engine()
    main_backup.init_db()
    yield db_path
    main_backup.reset_engine()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    return TestClient(main_backup.app)


def make_image(frame=None, color=(120, 120, 120), size=(120, 120)) -> bytes:
    """Return encoded JPEG bytes for a deterministic image."""
    if frame is None:
        frame = np.full((size[1], size[0], 3), color, dtype=np.uint8)
    ok, buffer = cv2.imencode(".jpg", frame)
    assert ok
    return buffer.tobytes()


class FakeEngine:
    """Deterministic stand-in for the YuNet/SFace/MediaPipe engine."""

    def __init__(self):
        self.embedding = np.ones(128, dtype=np.float64) / np.sqrt(128)
        self.aligned = None
        self.faces = True
        self.ear = 0.32
        self.mar = 0.55
        self.detect_calls = 0

    def detect(self, frame):
        self.detect_calls += 1
        if not self.faces:
            return []
        landmarks = np.array(
            [[30.0, 40.0], [80.0, 40.0], [55.0, 55.0], [35.0, 80.0], [75.0, 80.0]],
            dtype=np.float32,
        )
        return [(0, 0, 112, 112, landmarks)]

    def align(self, frame, landmarks):
        if self.aligned is not None:
            return np.asarray(self.aligned).copy()
        return cv2.resize(frame, (112, 112))

    def embed(self, aligned):
        return np.asarray(self.embedding, dtype=np.float64)

    def analyze(self, frame):
        if not self.faces:
            return None
        return {
            "ear": self.ear,
            "mar": self.mar,
            "left_ear": self.ear,
            "right_ear": self.ear,
            "landmarks": [object()] * 478,
        }


@pytest.fixture
def fake_engine(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(main_backup, "get_engine", lambda: engine)
    return engine


def add_student(client, code="2024001", name="Ana Souza", class_id="CC"):
    response = client.post(
        "/students",
        json={"code": code, "name": name, "class_id": class_id},
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    return response.json()


def register_face(client, code, image_bytes=None):
    if image_bytes is None:
        image_bytes = make_image()
    return client.post(
        f"/students/{code}/face",
        files={"file": ("face.jpg", image_bytes, "image/jpeg")},
        headers=HEADERS,
    )
