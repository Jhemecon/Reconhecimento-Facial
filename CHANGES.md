# Changes — fix-requirements-compliance

This change repairs the end-to-end facial-recognition flow and implements the
functional, screen, audit, security and linear-algebra requirements of the
assignment. The previous summary (`analyze-project-weaknesses`) is superseded.

## Backend (`main_backup.py`, `main.py`)

- Added `main.py`, a documented `uvicorn main:app` entrypoint that re-exports
  the application from `main_backup.py`.
- Face models are loaded by one lazily initialized shared engine. Importing the
  app no longer constructs a `FaceEngine`; repeated `/recognize` calls reuse it.
- `download_models()` now guarantees YuNet, SFace and `face_landmarker.task` and
  raises a clear startup error when a download fails.
- Fixed face registration: the undefined `bio_status` reference is gone, the
  endpoint returns the structured success payload and sets
  `registered`/`pending`/`failed` consistently.
- Recognition now selects the **best** similarity across all embeddings and
  reports the best score even when blocked (order-independent).
- Liveness blocks only on `EAR < 0.25`; `MAR` is returned as diagnostic data.
- `engine_analyze` passes the complete MediaPipe landmark array; EAR/MAR have
  bounds checks and return neutral values instead of raising.
- Added a cooldown helper shared by manual attendance and recognition-triggered
  marking, preventing duplicate same-type attendance.
- Authentication is path-aware: `OPTIONS` and `/health` are public, every data
  route still requires `X-API-Key` and returns 403 otherwise.
- Rate limiting is a per-client sliding window (deque) that counts every recent
  request and returns 429 when the limit is exceeded.
- Upload validation is centralized: JPEG/PNG only, 5 MB limit, undecodable
  bytes rejected with 400.
- The image pipeline uses `matrix_resize`, `matrix_align` and `l2_normalize`.

## New endpoints and persistence

- `GET /settings` / `PUT /settings` backed by a persistent `settings` table
  seeded with `similarity_threshold=0.6`, `recognition_mode=sface`,
  `eigenfaces_components=20` and `show_math_details=true`. Invalid values
  return 400.
- `GET /access-attempts` with `status`, `student_code`, `start`, `end`, `limit`
  and `offset`, newest first, returning `{items, total, limit, offset}`.
- `GET /stats` with total students, authorized/blocked today and average
  similarity today.
- `GET /students/{code}` returns a student with embedding/image availability.
- `GET /report` accepts an optional class and inclusive date range; the legacy
  `GET /report/{class_id}` remains available.
- Added the `face_images` table (student FK, aligned 112×112 grayscale image,
  index) and idempotent schema creation for `settings`; existing students,
  embeddings and attendance are preserved.

## Linear algebra and Eigenfaces

- New `core/linear_algebra.py` with pure NumPy helpers: `matrix_resize`,
  `matrix_align`, `l2_normalize`, `center_data`, `covariance_matrix`,
  `gram_matrix`, `eigen_decomposition`, `project`, `reconstruct`,
  `gram_schmidt`, `kernel_image_example` and `change_of_basis`.
- New `core/eigenfaces.py` builds a centered gallery, diagonalizes the Gram
  matrix, keeps the top-k eigenfaces, projects queries and classifies by
  distance with a reconstruction-error acceptance gate.
- Fixed `project_embedding` to compute `V_kᵀ (x − μ)` without incorrect slicing.
- `recognition_mode` (`sface` | `eigenfaces`) and `eigenfaces_components` are
  honored by `/recognize`; math details (eigenvalues, coefficients, distance,
  reconstruction error) are returned when `show_math_details` is true.
- Insufficient Eigenfaces data returns the clear `insufficient_gallery` reason.
- Noise reduction is implemented by projecting onto k components and
  reconstructing the face.
- README documents the linear-algebra mapping (transformations,
  diagonalization, inner product, Gram-Schmidt, projection, kernel/image and
  change of basis).

## Frontend (`api.js`, `app.js`, `index.html`, `views/*`)

- Added a shared API client (`api.js`) with base URL, API key header,
  JSON/multipart helpers, error extraction and toast reporting.
- Loaded `views/settings.js`; its key is now `configuracoes`, matching the
  router, and the view is wired to `GET/PUT /settings`.
- Student form now uses `FormData` correctly, sends JSON `{code, name,
  class_id}`, and enrolls the face via `/students/{code}/face` when an image is
  selected. The list shows biometric status and a quick face action.
- Recognition sends the selected photo or an actual webcam canvas snapshot to
  `/recognize` and renders authorized/blocked status, reason, score, liveness
  and optional math details.
- History loads persisted attempts from `/access-attempts` (including blocked
  attempts) with case-insensitive search.
- Dashboard loads live metrics from `/stats` and refreshes after recognition.
- Fixed the undefined `menuToggle` reference in the Escape handler.
- CORS preflight is no longer blocked by the API-key middleware.

## Tests

- Replaced random-noise API tests with deterministic fixtures, a temporary
  database per test and a mocked engine (`tests/conftest.py`).
- Added coverage for setup/model download, lazy engine reuse, upload validation,
  authentication/CORS/rate limit, best-match selection, liveness, cooldown,
  settings persistence, access history, stats, reports, Eigenfaces, algebra and
  schema migration.
- `tests/test_integration.py` now verifies the full registration → enrollment →
  recognition → audit → dashboard flow and the existing-data migration.
- `venv/bin/python -m pytest tests -q` passes (69 tests).

## Breaking change

`POST /students` is standardized on JSON (`code`, `name`, `class_id`). Multipart
is accepted only by `POST /students/{code}/face`. The frontend and tests follow
the new contract.

## Known limitations

- EAR-based liveness can be spoofed by a printed photo with open eyes.
- Eigenfaces accuracy is lower than SFace, especially with one image per student.
- Only the aligned grayscale face is stored; the original image is not kept.
- The demo API key is a constant; production should read it from the environment.
- The app targets a single uvicorn worker with a shared, locked engine.
