"""Setup tests: model download, lazy engine initialization and preprocessing."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

import main_backup

ROOT = Path(__file__).resolve().parents[1]


def test_download_models_requests_all_three_models(tmp_path, monkeypatch):
    detector = tmp_path / "detector.onnx"
    recognizer = tmp_path / "recognizer.onnx"
    landmarker = tmp_path / "face_landmarker.task"
    monkeypatch.setattr(
        main_backup,
        "MODEL_FILES",
        (
            (detector, main_backup.DETECTOR_URL),
            (recognizer, main_backup.RECOGNIZER_URL),
            (landmarker, main_backup.MEDIAPIPE_URL),
        ),
    )

    requested = []

    def fake_urlretrieve(url, path):
        requested.append((url, str(path)))
        Path(path).write_bytes(b"model-bytes")

    monkeypatch.setattr(main_backup.urllib.request, "urlretrieve", fake_urlretrieve)
    main_backup.download_models()

    assert len(requested) == 3
    assert {url for url, _ in requested} == {
        main_backup.DETECTOR_URL,
        main_backup.RECOGNIZER_URL,
        main_backup.MEDIAPIPE_URL,
    }
    assert detector.exists() and recognizer.exists() and landmarker.exists()


def test_download_failure_raises_clear_error(tmp_path, monkeypatch):
    missing = tmp_path / "missing.onnx"
    monkeypatch.setattr(
        main_backup,
        "MODEL_FILES",
        ((missing, "https://example.invalid/model.onnx"),),
    )

    def failing_urlretrieve(url, path):
        raise OSError("network down")

    monkeypatch.setattr(main_backup.urllib.request, "urlretrieve", failing_urlretrieve)
    try:
        main_backup.download_models()
    except RuntimeError as exc:
        assert "missing.onnx" in str(exc)
    else:  # pragma: no cover - the assertion above is the expected path
        raise AssertionError("download_models should raise RuntimeError")


def test_get_engine_is_lazy_and_cached(monkeypatch):
    main_backup.reset_engine()
    created = []

    class DummyEngine:
        def __init__(self):
            created.append(True)

    monkeypatch.setattr(main_backup, "download_models", lambda: None)
    monkeypatch.setattr(main_backup, "FaceEngine", DummyEngine)

    assert main_backup._ENGINE is None
    first = main_backup.get_engine()
    second = main_backup.get_engine()
    assert first is second
    assert len(created) == 1
    main_backup.reset_engine()


def test_importing_app_does_not_load_models():
    code = "import main_backup; print(main_backup._ENGINE is None)"
    output = subprocess.check_output(
        [sys.executable, "-c", code], cwd=str(ROOT), text=True
    )
    assert output.strip() == "True"


def test_embed_pipeline_outputs_unit_norm_and_alignment_shape():
    class StubRecognizer:
        def __init__(self):
            self.blob = None

        def setInput(self, blob):
            self.blob = blob

        def forward(self):
            return np.arange(1, 129, dtype=np.float32).reshape(1, 128)

    engine = main_backup.FaceEngine.__new__(main_backup.FaceEngine)
    engine.recognizer = StubRecognizer()

    frame = np.full((200, 200, 3), 120, dtype=np.uint8)
    keypoints = np.array(
        [[60.0, 80.0], [140.0, 80.0], [100.0, 110.0], [70.0, 150.0], [130.0, 150.0]],
        dtype=np.float32,
    )
    aligned = engine.align(frame, keypoints)
    assert aligned.shape[:2] == (112, 112)

    embedding = engine.embed(aligned)
    assert embedding.shape == (128,)
    assert np.isclose(np.linalg.norm(embedding), 1.0)
