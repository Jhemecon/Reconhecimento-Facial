# Tasks

## 1. Setup and baseline

- [x] 1.1 Add `main.py` that re-exports `app` from `main_backup.py`; verify `python -c "from main import app"` succeeds and `uvicorn main:app` starts.
- [x] 1.2 Remove the duplicate OpenCV pin from `requirements.txt` (keep `opencv-contrib-python`); verify a clean `pip install -r requirements.txt` resolves without conflicts.
- [x] 1.3 Extend `download_models()` to fetch `face_landmarker.task` and raise a clear startup error on failure; verify with a unit test that mocks `urlretrieve` and asserts all three paths are requested.
- [x] 1.4 Update `README.md` setup/execution sections (entrypoint, model download, camera/HTTPS note, optional login out of scope); verify the documented commands run as written.

## 2. Face engine and recognition correctness

- [x] 2.1 Fix `engine_analyze` to pass the complete landmark array to `eye_aspect_ratio`/`mouth_aspect_ratio` and add bounds checks that return a neutral value instead of raising; verify with a unit test using a 478-point landmark list.
- [x] 2.2 Change the liveness rule to block only on `EAR < 0.25` and return MAR as diagnostic data; verify unit tests for closed eyes (blocked) and closed mouth (not blocked).
- [x] 2.3 Replace first-match recognition with best-score selection across all embeddings, returning the best score even when blocked; verify a test where the highest-scoring student is not first in the database.
- [x] 2.4 Fix `POST /students/{code}/face` so it returns the defined structured response and sets `biometric_status` to `registered`/`pending`/`failed`; verify with an API test that mocks detection/embedding and checks the response and database state.
- [x] 2.5 Replace per-request and import-time engine construction with one lazily initialized shared engine; verify that importing the app does not load models and that repeated `/recognize` calls reuse the instance.
- [x] 2.6 Extract the cooldown rule into a helper and apply it to both manual attendance and recognition-triggered marking; verify tests for same-type rejection, cross-type acceptance, and no duplicate attendance on repeated recognition.

## 3. API infrastructure and audit

- [x] 3.1 Make authentication path-aware: skip API-key checks for `OPTIONS` and `/health`, keep them on all data routes; verify tests for valid key, missing key (403), health without key, and preflight without key.
- [x] 3.2 Replace the rate-limit dictionary with a per-client sliding window that counts every recent request; verify a test that sends more than the limit and receives HTTP 429.
- [x] 3.3 Add a `settings` table seeded with `similarity_threshold`, `recognition_mode`, `eigenfaces_components`, and `show_math_details`; verify `GET /settings` and `PUT /settings` persist across a database reopen, and invalid thresholds return 400.
- [x] 3.4 Add `GET /access-attempts` with `status`, `student_code`, `start`, `end`, `limit`, and `offset` filters ordered newest first; verify tests for listing, filtering, and pagination.
- [x] 3.5 Add `GET /stats` returning total students, authorized today, blocked today, and average similarity today; verify with seeded data and an empty database.
- [x] 3.6 Harden upload validation (JPEG/PNG only, 5 MB limit, undecodable bytes) and verify tests for each rejection case and one success case.
- [x] 3.7 Document the final API contract (endpoints, request/response shapes, error codes) in `README.md`; verify every documented endpoint exists in the FastAPI schema.

## 4. Linear algebra and Eigenfaces

- [x] 4.1 Create `core/linear_algebra.py` with pure NumPy functions: `matrix_resize`, `matrix_align`, `l2_normalize`, `center_data`, `covariance_matrix`, `gram_matrix`, `eigen_decomposition`, `project`, `reconstruct`, `gram_schmidt`; verify unit tests with known-answer matrices.
- [x] 4.2 Fix `project_embedding` to compute `V_k^T (x - μ)` and remove the incorrect slicing; verify against a hand-computed projection.
- [x] 4.3 Use `matrix_resize`, `matrix_align`, and `l2_normalize` inside the real preprocessing/embedding path; verify a test that the pipeline output is 112×112 and unit-norm.
- [x] 4.4 Add a `face_images` table (student FK, aligned grayscale blob, index) and store the aligned 112×112 grayscale image on face registration; verify an API test that registration stores one image and a migration test that existing data is preserved.
- [x] 4.5 Implement Eigenfaces gallery construction, top-k eigen-decomposition, projection, and classification by distance; verify a unit test with a synthetic gallery that identifies the nearest face and rejects a distant one.
- [x] 4.6 Add `recognition_mode` and `eigenfaces_components` handling to `/recognize` and expose eigenvalues, coefficients, and reconstruction error when `show_math_details` is true; verify API tests for both modes and for insufficient gallery data.
- [x] 4.7 Implement noise reduction by reconstructing the query from k components; verify a test that reconstruction uses only retained components and reduces error on a noisy synthetic face.
- [x] 4.8 Add executable kernel/image and change-of-basis examples with unit tests; document the linear-algebra mapping (transformations, diagonalization, inner product, Gram-Schmidt, projection) in `README.md`.

## 5. Frontend integration

- [x] 5.1 Load `views/settings.js` in `index.html` and rename its key to `configuracoes`; verify clicking every navigation entry renders without a console error.
- [x] 5.2 Add a shared API client (base URL, API key header, JSON/multipart helpers, error handling); verify no view duplicates fetch boilerplate and 4xx/5xx responses show a toast.
- [x] 5.3 Fix the student form: use the correct `FormData` variable, send JSON with `code`/`name`/`class_id`, and call `/students/{code}/face` when an image is selected; verify a registration with and without an image through the UI.
- [x] 5.4 Fix recognition to send the recognition image and to snapshot the webcam frame through a canvas; verify photo upload and camera capture both reach `/recognize`.
- [x] 5.5 Load the history screen from `GET /access-attempts`, including blocked attempts, reason, and score, with case-insensitive search; verify the table matches the backend records.
- [x] 5.6 Load dashboard metrics from `GET /stats` and refresh after recognition; verify the values match the backend.
- [x] 5.7 Wire the settings screen to `GET/PUT /settings` for threshold, recognition mode, component count, and math-details toggle; verify a change persists after reload.
- [x] 5.8 Fix the undefined `menuToggle` reference in the Escape handler; verify Escape closes the menu without a console error.

## 6. Integration verification and finalization

- [x] 6.1 Replace random-noise API tests with deterministic fixtures and mocked engine methods so registration and recognition success paths are covered; verify `pytest tests/` passes.
- [x] 6.2 Fix or remove the broken `GET /students/{code}` expectation in `tests/test_integration.py`; verify the full integration suite passes.
- [x] 6.3 Run the manual end-to-end checklist: register a student, enroll a face, recognize authorized and blocked cases, confirm history and dashboard, change the threshold, switch to Eigenfaces mode.
- [x] 6.4 Update `CHANGES.md` with the fixes, the new endpoints, the Eigenfaces mode, and the known limitations; verify it matches the implemented behavior.
- [x] 6.5 Run `openspec validate fix-requirements-compliance --type change --strict` and the full test suite; verify both succeed.

## Workflow follow-up

- Archive the change after the project review requirements are satisfied.
- Verify the archived result and that the main specs reflect the new behavior.
