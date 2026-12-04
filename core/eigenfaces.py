"""Eigenfaces (PCA) gallery, projection and classification helpers.

The gallery stores aligned grayscale faces as row vectors.  A Gram matrix is
diagonalized when the number of samples is smaller than the number of pixels
(the usual case) and the resulting eigenvectors are lifted back to pixel space
to obtain the eigenfaces.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

import numpy as np

from core.linear_algebra import (
    center_data,
    eigen_decomposition,
    gram_matrix,
    l2_normalize,
    project,
    reconstruct,
    reconstruction_error,
)


def flatten_image(image) -> np.ndarray:
    """Flatten an image to a float vector in [0, 1]."""
    array = np.asarray(image, dtype=np.float64)
    if array.ndim == 3:
        # Use the first channel for already-grayscale 3-channel images.
        array = array[..., 0]
    vector = array.ravel()
    if vector.size and float(np.max(vector)) > 1.0:
        vector = vector / 255.0
    return vector


def _unpack(records: Iterable) -> tuple[list, np.ndarray]:
    labels = []
    rows = []
    for record in records:
        if isinstance(record, Mapping):
            label = record["label"]
            image = record["image"]
        else:
            label, image = record
        labels.append(label)
        rows.append(flatten_image(image))
    if not rows:
        return labels, np.zeros((0, 0), dtype=np.float64)
    return labels, np.vstack(rows)


def build_gallery(records: Iterable, n_components: int = 20) -> dict:
    """Build an eigenfaces gallery from ``(label, image)`` records.

    Raises ``ValueError("insufficient_gallery")`` when fewer than two faces
    (or no usable component) are available.
    """
    labels, data = _unpack(records)
    n_samples = data.shape[0]
    if n_samples < 2:
        raise ValueError("insufficient_gallery")

    centered, mean = center_data(data)
    max_components = min(int(n_components), n_samples - 1, data.shape[1])
    if max_components < 1:
        raise ValueError("insufficient_gallery")

    # Small-sample case: diagonalize the Gram matrix (n x n) and lift the
    # eigenvectors back to pixel space.  Otherwise diagonalize the covariance.
    gram = gram_matrix(centered, assume_centered=True)
    eigenvalues, eigenvectors = eigen_decomposition(gram)

    components = []
    retained_values = []
    for index in range(min(max_components, len(eigenvalues))):
        value = float(eigenvalues[index])
        if value <= 1e-12:
            continue
        direction = centered.T @ eigenvectors[:, index] / np.sqrt(value)
        direction = l2_normalize(direction)
        if float(np.linalg.norm(direction)) <= 1e-12:
            continue
        components.append(direction)
        retained_values.append(value)

    if not components:
        raise ValueError("insufficient_gallery")

    basis = np.column_stack(components)
    projections = project(data, basis, mean)
    rebuilt = reconstruct(projections, basis, mean)
    gallery_errors = np.mean((data - rebuilt) ** 2, axis=1)
    variance = float(np.mean(np.var(data, axis=0)))
    return {
        "labels": labels,
        "mean": mean,
        "components": basis,
        "eigenvalues": retained_values,
        "projections": projections,
        "reconstruction_errors": gallery_errors,
        "reference_reconstruction_error": float(np.max(gallery_errors)),
        "variance": variance,
        "n_samples": n_samples,
        "n_components": len(components),
    }


def _cosine(a, b) -> float:
    a = np.asarray(a, dtype=np.float64).ravel()
    b = np.asarray(b, dtype=np.float64).ravel()
    if a.size == 0 or b.size == 0:
        return 0.0
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denominator <= 1e-12:
        return 0.0
    return float(np.clip(np.dot(a, b) / denominator, -1.0, 1.0))


def classify(image, gallery: dict, threshold: float = 0.6) -> dict:
    """Project ``image`` and classify it against the gallery.

    The nearest neighbour is selected by Euclidean distance in coefficient
    space; a match is accepted only when the cosine similarity of the
    coefficients meets ``threshold``.
    """
    if "components" not in gallery or not gallery["labels"]:
        raise ValueError("insufficient_gallery")

    query = flatten_image(image)
    coefficients = project(query, gallery["components"], gallery["mean"])
    differences = gallery["projections"] - coefficients
    distances = np.linalg.norm(differences, axis=1)
    best_index = int(np.argmin(distances))
    best_distance = float(distances[best_index])
    similarity = _cosine(coefficients, gallery["projections"][best_index])
    rebuilt = reconstruct(coefficients, gallery["components"], gallery["mean"])
    error = reconstruction_error(query, rebuilt)

    # With a single retained component the cosine of scalar coefficients is
    # always +/-1, so cosine alone cannot reject an unknown face.  A face is
    # accepted only when it also lies close to the retained subspace, judged
    # against the reconstruction error of the gallery itself.
    reference_error = float(gallery.get("reference_reconstruction_error", 0.0))
    variance = float(gallery.get("variance", 0.0))
    error_limit = max(2.0 * reference_error, 0.25 * variance, 1e-9)
    accepted = similarity >= float(threshold) and error <= error_limit

    return {
        "accepted": bool(accepted),
        "label": gallery["labels"][best_index] if accepted else None,
        "candidate_label": gallery["labels"][best_index],
        "distance": best_distance,
        "similarity": similarity,
        "coefficients": coefficients.tolist(),
        "reconstruction_error": error,
        "reconstruction_error_limit": error_limit,
        "n_components": int(gallery["components"].shape[1]),
    }


def denoise(image, gallery: dict, k: int | None = None):
    """Project and reconstruct an image, keeping only ``k`` components."""
    if "components" not in gallery:
        raise ValueError("insufficient_gallery")
    basis = gallery["components"]
    if k is not None:
        k = max(1, min(int(k), basis.shape[1]))
        basis = basis[:, :k]
    original = np.asarray(image)
    query = flatten_image(original)
    rebuilt = reconstruct(project(query, basis, gallery["mean"]), basis, gallery["mean"])
    # Keep the caller's scale (flatten_image normalizes to [0, 1]).
    scale = 255.0 if original.size and float(np.max(original)) > 1.0 else 1.0
    return np.clip(rebuilt.reshape(original.shape) * scale, 0.0, 255.0)


def math_details(gallery: dict, result: dict) -> dict:
    """Return a JSON-friendly summary of the eigenfaces computation."""
    return {
        "mode": "eigenfaces",
        "eigenvalues": [float(value) for value in gallery.get("eigenvalues", [])],
        "n_components": int(gallery.get("n_components", 0)),
        "coefficients": result.get("coefficients", []),
        "distance": float(result.get("distance", 0.0)),
        "reconstruction_error": float(result.get("reconstruction_error", 0.0)),
        "reconstruction_error_limit": float(
            result.get("reconstruction_error_limit", 0.0)
        ),
    }
