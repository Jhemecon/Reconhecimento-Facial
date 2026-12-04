"""Known-answer tests for the pure linear-algebra helpers."""

from __future__ import annotations

import numpy as np

from core.linear_algebra import (
    center_data,
    change_of_basis,
    covariance_matrix,
    eigen_decomposition,
    gram_matrix,
    gram_schmidt,
    kernel_image_example,
    l2_normalize,
    matrix_align,
    matrix_resize,
    project,
    reconstruct,
    scaling_matrix,
)


def test_matrix_resize_returns_target_shape():
    image = np.arange(8 * 6 * 3, dtype=np.uint8).reshape(8, 6, 3)
    resized = matrix_resize(image, (112, 112))
    assert resized.shape[:2] == (112, 112)


def test_matrix_align_returns_canonical_shape():
    image = np.zeros((200, 200, 3), dtype=np.uint8)
    aligned = matrix_align(image, (60, 80), (140, 80), output_size=(112, 112))
    assert aligned.shape[:2] == (112, 112)


def test_scaling_matrix_is_diagonal():
    matrix = scaling_matrix(2.0, 3.0)
    assert np.allclose(np.diag(matrix), [2.0, 3.0, 1.0])


def test_l2_normalize_unit_length_and_zero_vector():
    vector = np.array([3.0, 4.0])
    normalized = l2_normalize(vector)
    assert np.isclose(np.linalg.norm(normalized), 1.0)
    assert np.allclose(normalized, [0.6, 0.8])
    assert np.allclose(l2_normalize(np.zeros(3)), np.zeros(3))


def test_center_data_has_zero_mean():
    data = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
    centered, mean = center_data(data)
    assert np.allclose(centered.mean(axis=0), 0.0)
    assert np.allclose(mean, [3.0, 4.0])


def test_covariance_known_answer():
    # Centered samples [[1, 0], [-1, 0]] give C = (1/2) XᵀX = diag(1, 0).
    data = np.array([[1.0, 0.0], [-1.0, 0.0]])
    covariance = covariance_matrix(data)
    assert np.allclose(covariance, np.diag([1.0, 0.0]))


def test_gram_matrix_known_answer():
    data = np.array([[1.0, 0.0], [0.0, 1.0]])
    gram = gram_matrix(data, assume_centered=True)
    assert np.allclose(gram, np.eye(2))


def test_eigen_decomposition_descending_and_orthonormal():
    matrix = np.array([[2.0, 0.0], [0.0, 1.0]])
    values, vectors = eigen_decomposition(matrix)
    assert np.allclose(values, [2.0, 1.0])
    assert np.allclose(vectors.T @ vectors, np.eye(2))


def test_eigen_decomposition_top_k():
    matrix = np.diag([5.0, 4.0, 3.0, 2.0])
    values, vectors = eigen_decomposition(matrix, k=2)
    assert len(values) == 2
    assert np.allclose(values, [5.0, 4.0])
    assert vectors.shape == (4, 2)


def test_project_and_reconstruct_roundtrip():
    components = np.eye(3)[:, :2]
    mean = np.array([1.0, 1.0, 1.0])
    vector = np.array([2.0, 3.0, 9.0])
    coefficients = project(vector, components, mean)
    assert np.allclose(coefficients, [1.0, 2.0])
    rebuilt = reconstruct(coefficients, components, mean)
    # The discarded third component is replaced by the mean.
    assert np.allclose(rebuilt, [2.0, 3.0, 1.0])


def test_projection_is_idempotent():
    components = gram_schmidt(np.array([[1.0, 1.0, 0.0], [1.0, 0.0, 1.0]])).T
    vector = np.array([2.0, 1.0, 3.0])
    once_coefficients = project(vector, components)
    projected_vector = reconstruct(once_coefficients, components)
    twice_coefficients = project(projected_vector, components)
    assert np.allclose(once_coefficients, twice_coefficients)


def test_gram_schmidt_orthonormal_basis():
    vectors = np.array([[1.0, 1.0, 0.0], [1.0, 0.0, 1.0], [0.0, 1.0, 1.0]])
    basis = gram_schmidt(vectors)
    assert basis.shape == (3, 3)
    assert np.allclose(basis @ basis.T, np.eye(3))


def test_kernel_image_example():
    matrix = np.array([[1.0, 0.0], [0.0, 0.0]])
    example = kernel_image_example(matrix, vector=np.array([0.0, 1.0]))
    assert example["in_kernel"] is True
    assert example["rank"] == 1
    # Image of e0 is the first column; e1 maps to zero.
    assert np.allclose(example["image_vectors"][:, 0], [1.0, 0.0])
    assert np.allclose(example["image_vectors"][:, 1], [0.0, 0.0])


def test_change_of_basis_roundtrip():
    vector = np.array([3.0, 4.0])
    basis = np.array([[1.0, 0.0], [0.0, 1.0]])
    coordinates, recovered = change_of_basis(vector, basis)
    assert np.allclose(coordinates, vector)
    assert np.allclose(recovered, vector)

    rotated = np.array([[0.0, -1.0], [1.0, 0.0]])
    coordinates, recovered = change_of_basis(vector, rotated)
    assert np.allclose(rotated @ coordinates, recovered)
