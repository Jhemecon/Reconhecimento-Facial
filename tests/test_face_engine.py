"""Unit tests for the face-engine helpers and landmark handling."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import main_backup
from core.face_engine_v2 import (
    LM,
    eye_aspect_ratio,
    face_quality_score,
    head_pose_estimation,
    iris_position,
    mouth_aspect_ratio,
    project_embedding,
)


class Point:
    def __init__(self, x, y, z=0.0):
        self.x = x
        self.y = y
        self.z = z


def open_eye_landmarks():
    landmarks = [Point(0.0, 0.0, 0.0) for _ in range(478)]
    landmarks[33] = Point(0.45, 0.55, 0.0)
    landmarks[160] = Point(0.40, 0.60, 0.0)
    landmarks[158] = Point(0.50, 0.60, 0.0)
    landmarks[133] = Point(0.55, 0.55, 0.0)
    landmarks[153] = Point(0.50, 0.50, 0.0)
    landmarks[144] = Point(0.45, 0.50, 0.0)
    landmarks[362] = Point(0.55, 0.55, 0.0)
    landmarks[385] = Point(0.60, 0.55, 0.0)
    landmarks[387] = Point(0.50, 0.60, 0.0)
    landmarks[263] = Point(0.45, 0.55, 0.0)
    landmarks[373] = Point(0.40, 0.50, 0.0)
    landmarks[380] = Point(0.50, 0.50, 0.0)
    return landmarks


def mouth_landmarks(open_mouth=True):
    landmarks = [Point(0.0, 0.0, 0.0) for _ in range(478)]
    landmarks[78] = Point(0.4, 0.5, 0.0)
    landmarks[308] = Point(0.6, 0.5, 0.0)
    landmarks[13] = Point(0.5, 0.7 if open_mouth else 0.5, 0.0)
    landmarks[14] = Point(0.5, 0.2 if open_mouth else 0.5, 0.0)
    return landmarks


def test_eye_aspect_ratio_full_landmarks():
    landmarks = open_eye_landmarks()
    ear = eye_aspect_ratio(landmarks, LM.LEFT_EYE)
    assert 0.0 < ear <= 1.0
    assert eye_aspect_ratio(landmarks, LM.RIGHT_EYE) > 0.0


def test_eye_aspect_ratio_handles_incomplete_landmarks():
    # Missing indices must return the neutral value rather than raising.
    assert eye_aspect_ratio([Point(0, 0) for _ in range(10)], LM.LEFT_EYE) == 0.0
    assert eye_aspect_ratio([], LM.LEFT_EYE) == 0.0


def test_mouth_aspect_ratio_open_and_closed():
    assert mouth_aspect_ratio(mouth_landmarks(True), LM.MOUTH_INNER) > 0.0
    assert mouth_aspect_ratio(mouth_landmarks(False), LM.MOUTH_INNER) < 0.1
    assert mouth_aspect_ratio([], LM.MOUTH_INNER) == 0.0


def test_engine_analyze_uses_the_complete_landmark_array():
    """``FaceEngine.analyze`` must pass all 478 landmarks to the ratios."""

    class StubLandmarker:
        def __init__(self, landmarks):
            self.landmarks = landmarks
            self.received = None

        def detect(self, image):
            self.received = image
            return SimpleNamespace(face_landmarks=[self.landmarks])

    landmarks = open_eye_landmarks()
    mouth = mouth_landmarks(True)
    for index in LM.MOUTH_INNER:
        landmarks[index] = mouth[index]

    engine = main_backup.FaceEngine.__new__(main_backup.FaceEngine)
    engine.landmarker = StubLandmarker(landmarks)
    result = engine.analyze(np.zeros((120, 120, 3), dtype=np.uint8))

    assert result is not None
    assert result["ear"] > 0.0
    assert result["mar"] > 0.0
    assert len(result["landmarks"]) == 478


def test_project_embedding_matches_hand_computation():
    eigenvectors = np.eye(5)
    mean = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
    embedding = np.array([3.0, 2.0, 1.0, 0.0, 4.0])

    projected = project_embedding(embedding, eigenvectors, mean=mean, k=2)
    # V_k^T (x - mean) = [2, 1]
    assert np.allclose(projected, [2.0, 1.0])


def test_head_pose_estimation():
    landmarks = [Point(0.0, 0.0, 0.0) for _ in range(478)]
    landmarks[1] = Point(0.5, 0.5, 0.0)
    landmarks[152] = Point(0.5, 0.55, 0.0)
    landmarks[33] = Point(0.45, 0.45, 0.0)
    landmarks[263] = Point(0.55, 0.45, 0.0)
    landmarks[61] = Point(0.4, 0.5, 0.0)
    landmarks[291] = Point(0.6, 0.5, 0.0)

    pose = head_pose_estimation(landmarks, 640, 480)
    assert pose is not None
    assert {"pitch", "yaw", "roll"} <= set(pose)


def test_iris_position():
    landmarks = [Point(0.0, 0.0, 0.0) for _ in range(478)]
    landmarks[468] = Point(0.48, 0.5, 0.0)
    landmarks[473] = Point(0.52, 0.5, 0.0)
    landmarks[33] = Point(0.45, 0.45, 0.0)
    landmarks[263] = Point(0.55, 0.45, 0.0)
    landmarks[133] = Point(0.55, 0.5, 0.0)
    landmarks[362] = Point(0.45, 0.5, 0.0)

    position = iris_position(landmarks)
    assert 0 <= position["left"] <= 1
    assert 0 <= position["right"] <= 1


def test_face_quality_score():
    landmarks = [Point(0.0, 0.0, 0.0) for _ in range(478)]
    landmarks[1] = Point(0.5, 0.5, 0.0)
    landmarks[152] = Point(0.5, 0.55, 0.0)
    landmarks[33] = Point(0.45, 0.45, 0.0)
    landmarks[263] = Point(0.55, 0.45, 0.0)
    landmarks[10] = Point(0.5, 0.4, 0.0)

    quality = face_quality_score(landmarks, 640, 480)
    for key in ("symmetry", "size", "visibility", "overall"):
        assert 0 <= quality[key] <= 1
