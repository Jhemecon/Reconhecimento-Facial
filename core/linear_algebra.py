"""Pure NumPy linear-algebra helpers used by the recognition pipeline.

The functions in this module are deliberately free of database and model
state so they can be unit-tested with known-answer matrices.  They make the
linear-algebra content of the assignment explicit:

* resizing / alignment / normalization are linear maps;
* covariance (or Gram) matrices are diagonalized to obtain eigenfaces;
* projection and reconstruction are orthogonal projections;
* Gram-Schmidt builds an orthonormal basis;
* kernel/image and change-of-basis are demonstrated with executable helpers.
"""

from __future__ import annotations

import numpy as np

try:  # OpenCV is optional for the pure-numpy tests.
    import cv2
except Exception:  # pragma: no cover - exercised only without OpenCV
    cv2 = None


# ---------------------------------------------------------------------------
# Linear transformations
# ---------------------------------------------------------------------------
def scaling_matrix(scale_x: float, scale_y: float) -> np.ndarray:
    """Return the homogeneous scaling matrix for an image resize."""
    return np.array(
        [[float(scale_x), 0.0, 0.0], [0.0, float(scale_y), 0.0], [0.0, 0.0, 1.0]],
        dtype=float,
    )


def translation_matrix(tx: float, ty: float) -> np.ndarray:
    """Return the homogeneous translation matrix."""
    return np.array(
        [[1.0, 0.0, float(tx)], [0.0, 1.0, float(ty)], [0.0, 0.0, 1.0]],
        dtype=float,
    )


def rotation_matrix(angle_degrees: float) -> np.ndarray:
    """Return the homogeneous rotation matrix around the origin."""
    theta = np.deg2rad(float(angle_degrees))
    cos, sin = np.cos(theta), np.sin(theta)
    return np.array(
        [[cos, -sin, 0.0], [sin, cos, 0.0], [0.0, 0.0, 1.0]],
        dtype=float,
    )


def matrix_resize(image, target_size):
    """Resize ``image`` to ``target_size`` = (width, height).

    A resize is a scaling map: each output coordinate samples the input at
    ``(x / sx, y / sy)``.  OpenCV is used when available for high-quality
    interpolation; a nearest-neighbour NumPy implementation keeps the
    function usable without OpenCV.
    """
    out_w, out_h = int(target_size[0]), int(target_size[1])
    if out_w <= 0 or out_h <= 0:
        raise ValueError("target_size must contain positive values")

    array = np.asarray(image)
    if cv2 is not None:
        return cv2.resize(array, (out_w, out_h), interpolation=cv2.INTER_AREA)

    src_h, src_w = array.shape[:2]
    ys = np.clip((np.arange(out_h) * src_h / out_h).astype(int), 0, src_h - 1)
    xs = np.clip((np.arange(out_w) * src_w / out_w).astype(int), 0, src_w - 1)
    return array[ys][:, xs]


def matrix_align(image, left_eye, right_eye, output_size=(112, 112)):
    """Align a face with a rotation + translation matrix.

    The eyes are rotated to the horizontal axis and the eye midpoint is
    translated to the canonical position (56, 39) inside the output image.
    """
    out_w, out_h = int(output_size[0]), int(output_size[1])
    left = np.asarray(left_eye, dtype=float)
    right = np.asarray(right_eye, dtype=float)

    dx = float(right[0] - left[0])
    dy = float(right[1] - left[1])
    angle = float(np.degrees(np.arctan2(dy, dx)))
    center = ((left[0] + right[0]) / 2.0, (left[1] + right[1]) / 2.0)

    array = np.asarray(image)
    if cv2 is None:  # pragma: no cover - OpenCV is a runtime dependency
        return matrix_resize(array, (out_w, out_h))

    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    matrix[0, 2] += (out_w / 2.0) - center[0]
    matrix[1, 2] += 39.0 - center[1]
    return cv2.warpAffine(
        array,
        matrix,
        (out_w, out_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def l2_normalize(vector, eps: float = 1e-12) -> np.ndarray:
    """Divide a vector by its L2 norm (returns zeros for a zero vector)."""
    array = np.asarray(vector, dtype=np.float64).ravel()
    norm = float(np.linalg.norm(array))
    if norm <= eps:
        return np.zeros_like(array)
    return array / norm


# ---------------------------------------------------------------------------
# Mean centering, covariance and diagonalization
# ---------------------------------------------------------------------------
def center_data(data, mean=None):
    """Return ``(data - mean, mean)`` for a matrix with samples as rows."""
    array = np.asarray(data, dtype=np.float64)
    if mean is None:
        mean = np.mean(array, axis=0)
    mean = np.asarray(mean, dtype=np.float64)
    return array - mean, mean


def covariance_matrix(data, assume_centered: bool = False) -> np.ndarray:
    """Covariance C = (1/n) Xᵀ X for a data matrix with samples as rows."""
    array = np.asarray(data, dtype=np.float64)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    if array.shape[0] == 0:
        return np.zeros((array.shape[1], array.shape[1]), dtype=np.float64)
    centered = array if assume_centered else center_data(array)[0]
    return (centered.T @ centered) / float(array.shape[0])


def gram_matrix(data, assume_centered: bool = False) -> np.ndarray:
    """Gram matrix G = X Xᵀ (useful when samples < pixels)."""
    array = np.asarray(data, dtype=np.float64)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    centered = array if assume_centered else center_data(array)[0]
    return centered @ centered.T


def eigen_decomposition(matrix, k=None):
    """Diagonalize a symmetric matrix.

    Solves ``det(C - λI) = 0`` with ``numpy.linalg.eigh`` (which guarantees
    real eigenvalues for a symmetric matrix) and returns eigenvalues in
    descending order together with orthonormal eigenvectors as columns.
    """
    array = np.asarray(matrix, dtype=np.float64)
    if array.ndim != 2 or array.shape[0] != array.shape[1]:
        raise ValueError("eigen_decomposition expects a square matrix")
    if array.size == 0:
        return np.array([], dtype=float), np.zeros((0, 0), dtype=float)

    values, vectors = np.linalg.eigh(array)
    order = np.argsort(values)[::-1]
    values = np.clip(values[order], 0.0, None)
    vectors = vectors[:, order]
    if k is not None:
        k = max(0, int(k))
        values = values[:k]
        vectors = vectors[:, :k]
    return values, vectors


def project(data, components, mean=None) -> np.ndarray:
    """Project data onto the retained components: Z = Vᵀ (x - μ)."""
    array = np.asarray(data, dtype=np.float64)
    basis = np.asarray(components, dtype=np.float64)
    if basis.ndim == 1:
        basis = basis.reshape(-1, 1)
    if mean is not None:
        array = array - np.asarray(mean, dtype=np.float64)
    if array.ndim == 1:
        return basis.T @ array
    return array @ basis


def reconstruct(coefficients, components, mean=None) -> np.ndarray:
    """Reconstruct from coefficients: x̂ = V z + μ."""
    coefs = np.asarray(coefficients, dtype=np.float64)
    basis = np.asarray(components, dtype=np.float64)
    if basis.ndim == 1:
        basis = basis.reshape(-1, 1)
    if coefs.ndim == 1:
        restored = basis @ coefs
    else:
        restored = coefs @ basis.T
    if mean is not None:
        restored = restored + np.asarray(mean, dtype=np.float64)
    return restored


def reconstruction_error(original, reconstructed) -> float:
    """Mean squared reconstruction error."""
    a = np.asarray(original, dtype=np.float64).ravel()
    b = np.asarray(reconstructed, dtype=np.float64).ravel()
    return float(np.mean((a - b) ** 2))


def gram_schmidt(vectors, tol: float = 1e-10) -> np.ndarray:
    """Orthonormalize a set of row vectors with the Gram-Schmidt process.

    Returns the orthonormal basis as rows; linearly dependent vectors are
    dropped so the result spans the same subspace with independent rows.
    """
    array = np.asarray(vectors, dtype=np.float64)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    basis = []
    for vector in array:
        residual = vector.astype(np.float64).copy()
        for direction in basis:
            residual -= np.dot(residual, direction) * direction
        norm = float(np.linalg.norm(residual))
        if norm > tol:
            basis.append(residual / norm)
    if not basis:
        return np.zeros((0, array.shape[1]), dtype=np.float64)
    return np.vstack(basis)


# ---------------------------------------------------------------------------
# Kernel / image / change of basis demonstrations
# ---------------------------------------------------------------------------
def kernel_image_example(matrix, vector=None) -> dict:
    """Show the kernel and image of a linear map.

    Returns the mapped vector, the images of the canonical basis (the
    columns of the matrix), the rank and a basis for the kernel (nullspace).
    """
    array = np.asarray(matrix, dtype=np.float64)
    if array.ndim != 2:
        raise ValueError("matrix must be two-dimensional")
    if vector is None:
        vector = np.ones(array.shape[1], dtype=np.float64)
    vector = np.asarray(vector, dtype=np.float64)

    mapped = array @ vector
    identity = np.eye(array.shape[1], dtype=np.float64)
    image_vectors = array @ identity  # columns of A
    rank = int(np.linalg.matrix_rank(array))
    _, _, vt = np.linalg.svd(array)
    nullspace = vt[rank:].T if rank < array.shape[1] else np.zeros((array.shape[1], 0))
    return {
        "mapped": mapped,
        "in_kernel": bool(np.allclose(mapped, 0.0, atol=1e-10)),
        "image_vectors": image_vectors,
        "rank": rank,
        "nullspace_basis": nullspace,
    }


def change_of_basis(vector, basis):
    """Convert a vector between pixel coordinates and a new basis.

    ``basis`` is a matrix whose columns are the new basis vectors.  Returns
    ``(coordinates, recovered)`` where ``coordinates`` are the coefficients
    in the new basis and ``recovered = basis @ coordinates``.
    """
    array = np.asarray(vector, dtype=np.float64).ravel()
    basis_array = np.asarray(basis, dtype=np.float64)
    if basis_array.ndim == 1:
        basis_array = basis_array.reshape(-1, 1)
    coordinates, *_ = np.linalg.lstsq(basis_array, array, rcond=None)
    return coordinates, basis_array @ coordinates
