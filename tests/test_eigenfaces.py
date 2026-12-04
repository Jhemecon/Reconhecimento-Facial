"""Tests for the Eigenfaces gallery, classification and denoising."""

from __future__ import annotations

import numpy as np
import pytest

from core.eigenfaces import build_gallery, classify, denoise
from core.linear_algebra import reconstruction_error


def _face(seed: int, size: int = 24) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size]
    image = 128 + 35 * np.sin((x + y) / 4 + seed) + 20 * np.cos(x / 6 - seed)
    return np.clip(image, 0, 255).astype(np.uint8)


def test_build_gallery_returns_components_and_projections():
    records = [(f"student-{i}", _face(i)) for i in range(5)]
    gallery = build_gallery(records, n_components=3)

    assert gallery["n_samples"] == 5
    assert 1 <= gallery["n_components"] <= 3
    assert gallery["components"].shape[0] == 24 * 24
    assert gallery["projections"].shape[0] == 5
    assert all(value >= 0 for value in gallery["eigenvalues"])


def test_classify_nearest_face():
    records = [(f"student-{i}", _face(i)) for i in range(4)]
    gallery = build_gallery(records, n_components=4)

    result = classify(_face(2), gallery, threshold=0.6)
    assert result["accepted"] is True
    assert result["label"] == "student-2"
    assert result["similarity"] > 0.9


def test_classify_rejects_distant_face():
    records = [(f"student-{i}", _face(i)) for i in range(4)]
    gallery = build_gallery(records, n_components=4)

    rng = np.random.default_rng(42)
    distant = rng.integers(0, 256, (24, 24), dtype=np.uint8)
    result = classify(distant, gallery, threshold=0.99)
    assert result["accepted"] is False
    assert result["label"] is None


def test_insufficient_gallery_raises():
    with pytest.raises(ValueError, match="insufficient_gallery"):
        build_gallery([("only", _face(0))])


def test_denoise_reduces_reconstruction_error():
    clean = [_face(i) for i in range(6)]
    records = [(f"student-{i}", image) for i, image in enumerate(clean)]
    gallery = build_gallery(records, n_components=5)

    rng = np.random.default_rng(7)
    noisy = np.clip(
        clean[0].astype(np.float64) + rng.normal(0, 18, clean[0].shape), 0, 255
    ).astype(np.uint8)

    denoised = denoise(noisy, gallery)
    noisy_error = reconstruction_error(clean[0], noisy)
    denoised_error = reconstruction_error(clean[0], denoised)
    assert denoised_error < noisy_error


def test_reconstruction_uses_only_retained_components():
    records = [(f"student-{i}", _face(i)) for i in range(4)]
    gallery = build_gallery(records, n_components=2)

    one_component = denoise(_face(1), gallery, k=1)
    two_components = denoise(_face(1), gallery, k=2)
    # More retained components cannot increase the representation error.
    assert reconstruction_error(_face(1), two_components) <= reconstruction_error(
        _face(1), one_component
    ) + 1e-9
