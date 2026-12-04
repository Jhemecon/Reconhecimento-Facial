# Proposal

## Why

The project claims to implement a facial-recognition access-control system for the `requisitos.txt` assignment, but a read-only audit found that the end-to-end flow is broken and several required capabilities exist only as dead code or placeholder UI. Critical defects include a `NameError` in face registration, an `IndexError` that crashes `/recognize`, a student form that references an undefined variable and sends the wrong content type, a settings view that is never loaded, CORS preflight being blocked by the API-key middleware, and linear-algebra helpers (eigenfaces, projection) that are never called by the recognition pipeline. As a result, the project does not currently satisfy the functional, screen, or linear-algebra requirements of the assignment.

## What Changes

### Functional corrections (P0)

- Fix face registration so it returns a valid structured response and persists `biometric_status` reliably.
- Fix landmark handling in `/recognize` so EAR/MAR analysis no longer crashes, and correct the liveness rule so a normal closed mouth does not block every user.
- Select the **best** match (highest similarity above threshold) instead of the first match found.
- Fix student registration end to end: correct frontend variable, align `registration`/`code` and `name`/`class_id` fields, use JSON as the API contract, and optionally register the face in the same flow.
- Fix CORS preflight so browser requests with `X-API-Key` reach the API; apply authentication only to protected routes.
- Load the settings view and align its `AppViews` key with the router; wire the threshold slider to `GET/PUT /settings`.
- Make webcam capture send an actual snapshot and make photo upload use the recognition image, not the registration preview.
- Download `face_landmarker.task` on first run so a fresh clone can start.

### Required screens and audit (P1)

- Add a real access-attempt history API (`GET /access-attempts`) and load the history screen from it (authorized and blocked attempts, reason, score, timestamp).
- Populate the admin dashboard from backend data: total students, authorized vs. blocked today, average similarity.
- Show biometric status in the student list and provide a quick action to register/update a face.
- Keep the optional login out of scope; document that decision.

### Linear-algebra integration (P2)

- Make the image-transformation helpers (`matrix_resize`, `matrix_align`, `l2_normalize`) part of the real pipeline and document them as linear maps.
- Implement a working eigenfaces/PCA path over face images or embeddings: mean-centering, covariance (or Gram) matrix, eigen-decomposition, top-k projection, and classification by distance.
- Fix `project_embedding` (currently mathematically incorrect) and expose eigenvalues, projected components, and similarity in the UI.
- Add orthogonal projection / Gram-Schmidt and a noise-reduction demonstration (reconstruction from k components).
- Document kernel/image and change-of-basis concepts with executable examples tied to the pipeline.

### Quality and delivery (P1/P2)

- Replace random-noise tests with deterministic fixtures and add tests for the algebra functions, the fixed recognition paths, and the frontend flow.
- Fix the broken integration test route (`GET /students/{code}` does not exist).
- Remove the duplicate OpenCV dependency and reconcile the repository state (models, database, entrypoint naming).

**BREAKING**: `/students` request contract is standardized on JSON (`code`, `name`, `class_id`); the frontend and tests are updated accordingly.

## Capabilities

### New Capabilities

- `access-audit`: recording and querying access attempts (authorized/blocked, reason, similarity score, timestamp), including pagination and filters.
- `admin-console`: navigation and screens for dashboard, student list with biometric status, face capture, access history, and settings; wired to the backend.
- `linear-algebra`: explicit matrix transformations, eigenfaces/PCA, inner-product similarity, Gram-Schmidt/orthogonal projection, and noise reduction used by the recognition pipeline.
- `api-security`: API-key authentication, CORS preflight behavior, rate limiting, and upload validation for the FastAPI service.

### Modified Capabilities

- `face-recognition`: liveness rule correction, best-match selection, stable face registration response, real-time/photo capture semantics, and use of the algebra pipeline.
- `attendance-management`: cooldown transitions aligned with the spec, duplicate attendance prevention on repeated recognition, case-insensitive student search, and date-range reports.

## Impact

- **Backend**: `main_backup.py` (registration, recognition, middleware, settings, new access-attempts endpoint, startup model download), `core/face_engine_v2.py` (landmark handling, algebra pipeline, module-level engine initialization).
- **Frontend**: `app.js`, `index.html`, `views/students.js`, `views/recognition.js`, `views/history.js`, `views/dashboard.js`, `views/settings.js`.
- **Database**: `access_attempts` is already present; add any missing indexes/query support; no destructive migration planned.
- **Dependencies**: no new runtime libraries required (NumPy/OpenCV already available); remove the duplicate `opencv-python` / `opencv-contrib-python` pin conflict.
- **Tests**: `tests/test_api.py`, `tests/test_integration.py`, `tests/test_face_engine.py`, plus new tests for algebra and frontend flow.
- **Docs**: `README.md` and `CHANGES.md` updated to match actual behavior; optional login documented as out of scope.
