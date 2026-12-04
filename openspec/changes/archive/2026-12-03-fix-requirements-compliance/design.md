# Design

## Context

See `proposal.md` for motivation. The current system is a FastAPI service (`main_backup.py`) with a vanilla-JS single-page console (`index.html`, `app.js`, `views/*.js`), SQLite persistence, and a face engine (`core/face_engine_v2.py`) built on YuNet, MediaPipe FaceLandmarker, and SFace. The existing specs (`face-recognition`, `attendance-management`) describe behavior that the code does not yet deliver, and the assignment additionally requires explicit linear-algebra behavior that is currently dead code. The frontend and backend were built separately and their contracts diverged.

Constraints:

- Keep the stack: FastAPI, SQLite, vanilla JS, NumPy/OpenCV/MediaPipe. No new runtime frameworks.
- No destructive database migration; existing students, embeddings, and attendance must be preserved.
- Browser camera requires `localhost` or HTTPS; the app must remain usable with photo upload.
- The optional login screen is not required by the assignment and remains out of scope.
- Model binaries are large and excluded from git; startup must handle a missing model gracefully.

## Goals / Non-Goals

**Goals:**

- Make registration, recognition, audit history, settings, and dashboard work end to end.
- Align the frontend/backend contract and fix the P0 defects identified in the audit.
- Make the linear-algebra pipeline real and testable: transformations, eigenfaces, inner-product matching, orthogonal projection, noise reduction.
- Keep the deep-learning path (SFace) as the default for accuracy and add Eigenfaces as a selectable, explainable path that satisfies the assignment.

**Non-Goals:**

- Production-grade anti-spoofing beyond the EAR check and basic image validation.
- Multi-tenant authentication, roles, or a full login system.
- A React/Vue rewrite or a new CSS framework.
- Training a new deep model or changing YuNet/SFace/MediaPipe architectures.
- Storing raw camera video; only aligned face images needed for Eigenfaces are stored.

## Decisions

### 1. Keep `main_backup.py` as the app module; add a `main.py` entrypoint alias

**Rationale:** Tests and the README already import `main_backup:app`. Renaming would break them and add churn. A tiny `main.py` that imports and re-exports `app` gives a conventional entrypoint while keeping compatibility.

**Alternatives:** Rename the module and update every import (more churn, no behavioral benefit).

### 2. Single shared face-engine instances

**Rationale:** `engine_analyze` currently constructs a new `FaceEngineV2` per recognition request, and `core/face_engine_v2.py` instantiates an engine at import time. This loads models repeatedly and doubles memory. Create one `FaceEngine` (detector + recognizer + landmarker) lazily via a module-level singleton and reuse it; remove the import-time instantiation.

**Alternatives:** Keep per-request construction (simple but slow and memory-heavy); use a dependency-injection framework (unnecessary).

### 3. Landmark contract: pass the complete landmark array

**Rationale:** `eye_aspect_ratio` and `mouth_aspect_ratio` index landmarks by their global MediaPipe indices (33, 160, 317, ...). The bug is that callers pass a pre-filtered 6/8-element list. Fix callers to pass the full landmark list; keep the ratio functions index-based so they remain compatible with the existing tests. Add a defensive bounds check that returns a neutral value instead of raising.

**Alternatives:** Change the ratio functions to accept 6/8 coordinate tuples and update all callers/tests (cleaner API but larger diff and risk to existing tests).

### 4. Liveness: EAR blocks, MAR is diagnostic

**Rationale:** A closed mouth is normal and must not block authentication. The pipeline computes both values, blocks only on `EAR < 0.25`, and returns `mar` plus a `liveness` block in the response for transparency. A future active challenge (blink/smile) can use MAR without changing the contract.

**Alternatives:** Require an open mouth (current behavior; unusable); require a blink sequence (needs temporal frames, out of scope).

### 5. Recognition selects the best candidate

**Rationale:** The current loop returns the first embedding above threshold, which is order-dependent. Load all embeddings, compute the score for each, keep the maximum, and compare that maximum to the configured threshold. Return the best score even when blocked, so the audit log is useful.

**Alternatives:** Keep first-match (incorrect); average top-k (more complex, not needed).

### 6. Student contract: JSON, with face registration as a second step

**Rationale:** `POST /students` accepts JSON (`code`, `name`, `class_id`) and the frontend will send JSON. If an image is attached in the form, the frontend then calls `POST /students/{code}/face` with `multipart/form-data`. This keeps the API typed and separates identity creation from biometric enrollment. The form field `registration` maps to `code`.

**Alternatives:** Accept multipart on `/students` (mixes concerns, weaker validation); send the image in the same JSON as base64 (larger payload, encoding overhead).

### 7. Auth/CORS middleware: protect data routes, skip preflight and health

**Rationale:** The current global middleware blocks `OPTIONS` before CORS can answer, and blocks `/health`. Implement a path-aware check: allow `OPTIONS` and `/health` without a key, require the key for data routes. Configure `CORSMiddleware` with the dev origins and the headers the client sends. This preserves the API-key requirement while making the browser flow possible.

**Alternatives:** Remove auth entirely (insecure); move auth into every route (repetitive, easy to forget).

### 8. Rate limiting with a per-client sliding window

**Rationale:** The current dictionary overwrites the timestamp, so the limit never triggers. Store a deque of timestamps per client, discard entries older than the window, and reject when the deque length reaches the limit. Bound the number of tracked clients to avoid unbounded memory.

**Alternatives:** Token bucket (equivalent complexity); external Redis (new dependency, out of scope).

### 9. Persistent settings table

**Rationale:** The settings API must survive restarts. Add a `settings` table (`key TEXT PRIMARY KEY, value TEXT`) created with `CREATE TABLE IF NOT EXISTS`, seeded with `similarity_threshold=0.6`, `recognition_mode=sface`, and `show_math_details=true`. `GET/PUT /settings` read and write this table.

**Alternatives:** In-memory globals (lost on restart); config file (harder to update at runtime).

### 10. Access audit endpoint

**Rationale:** The `access_attempts` table already exists. Add `GET /access-attempts` with optional `status`, `student_code`, `start`, `end`, `limit`, `offset`, returning `{items, total, limit, offset}` ordered by timestamp descending. The history screen consumes it. Logging stays in `/recognize`; a shared helper avoids duplicated insert code.

**Alternatives:** Reuse `/report` (mixes attendance and audit); return unbounded rows (bad for large tables).

### 11. Dashboard stats endpoint

**Rationale:** Add `GET /stats` returning `total_students`, `authorized_today`, `blocked_today`, and `average_similarity_today` computed with SQL over `students` and `access_attempts` using the server's local date. The dashboard calls it on load and after each recognition.

**Alternatives:** Compute in the frontend from full lists (extra payload, wrong timezone handling).

### 12. Linear algebra module and Eigenfaces mode

**Rationale:** Move the algebra helpers into `core/linear_algebra.py` as pure NumPy functions, and make them part of the pipeline:

- `matrix_resize`, `matrix_align`, `l2_normalize` are used by preprocessing.
- `center_data`, `covariance_matrix`, `gram_matrix`, `eigen_decomposition` (via `np.linalg.eigh` on a symmetric matrix, documented as solving `det(C - λI) = 0`), `project`, `reconstruct`, `gram_schmidt`, `kernel_image_example`, `change_of_basis` are pure and unit-tested.
- `project_embedding` is fixed to `V_k^T (x - μ)` using the stored mean and the full eigenvector matrix.

For the assignment, add an **Eigenfaces** recognition mode over aligned grayscale images:

1. On face registration, store the aligned 112×112 grayscale image in a new `face_images` table in addition to the SFace embedding.
2. To recognize in Eigenfaces mode, load registered images, build the centered data matrix, compute the Gram matrix (when samples < pixels) or covariance, extract the top-k eigenfaces, project the query and the gallery, and classify by Euclidean distance (or cosine) with a configurable threshold.
3. Return the eigenvalues, the projected coefficients, and the reconstruction error when math details are enabled.
4. Keep SFace as the default mode; the settings API exposes `recognition_mode` (`sface` | `eigenfaces`) and `eigenfaces_components` (default 20).

Storing aligned grayscale images is necessary for a genuine Eigenfaces implementation. Images are small (112×112 bytes) and remain local to the demo database. If a student has no stored image, Eigenfaces mode falls back to SFace for that student and reports the fallback.

**Alternatives:** Apply PCA only to SFace embeddings (valid PCA but not classic Eigenfaces; does not satisfy the assignment as clearly); replace SFace entirely (lower accuracy and more risk); require multiple images per student (better eigenfaces quality but more UX work).

### 13. Noise reduction via reconstruction

**Rationale:** Projecting a face onto k eigenfaces and reconstructing it is an orthogonal projection that discards components outside the retained subspace. Expose `reconstruct(project(x))` in the math details and optionally use the reconstruction as the Eigenfaces query, demonstrating noise reduction without a separate denoising model.

**Alternatives:** Gaussian blur (not linear algebra); wavelet denoising (new dependency).

### 14. Frontend: keep the `AppViews` pattern, add a shared API client

**Rationale:** Add `views/settings.js` to `index.html`, rename its key to `configuracoes`, and introduce a small `api.js` helper with the base URL, API key, JSON/multipart helpers, and error handling. Camera capture uses a hidden `<canvas>` to snapshot the video frame and convert it to a Blob. The recognition screen keeps both webcam and upload paths and renders authorized/blocked results from the API.

**Alternatives:** Inline fetch calls in each view (duplication, inconsistent errors); a framework (out of scope).

### 15. Tests: deterministic units plus mocked API integration

**Rationale:** YuNet cannot detect synthetic random noise, so the current tests never exercise success paths. Use deterministic NumPy fixtures for algebra and ratio functions. For API integration, monkeypatch the engine's `detect`/`embed`/`analyze` methods to return controlled values, so registration and recognition success paths are tested without model files. Keep a manual checklist for real camera/model verification.

**Alternatives:** Commit real face images (privacy/licensing concerns); download images in tests (network flakiness); skip integration tests (leaves the P0 bugs uncovered).

### 16. Dependency and repository cleanup

**Rationale:** Remove the duplicate OpenCV pin (keep `opencv-contrib-python`, which provides the `dnn` modules used by YuNet/SFace) and keep `opencv-python` out. Ensure `download_models()` fetches YuNet, SFace, and `face_landmarker.task`, with a clear startup error if a download fails. Keep models out of git via `.gitignore` and LFS attributes.

**Alternatives:** Pin both OpenCV packages (conflicting installs); vendor models in git (large binaries).

## Risks / Trade-offs

- **[Risk] Eigenfaces accuracy is lower than SFace, especially with one image per student.** → Keep SFace as the default; label Eigenfaces as the educational mode; recommend multiple enrollment images and report confidence.
- **[Risk] Storing aligned face images increases privacy exposure.** → Store only the aligned grayscale crop (not the original), keep the DB local and gitignored, and document the demo limitation.
- **[Risk] In-memory model singletons are not thread-safe under concurrent requests.** → Guard detection/embedding with a lock, as the existing engine already hints; keep the default single-worker uvicorn setup.
- **[Risk] CORS changes could accidentally expose data routes.** → Keep the explicit origin allowlist and require the key on every data route; add tests for allowed/disallowed origins.
- **[Risk] Settings stored in SQLite add a schema change.** → Use `CREATE TABLE IF NOT EXISTS` and seed defaults; no destructive migration.
- **[Risk] The Eigenfaces path needs a gallery with enough images.** → Return a clear `insufficient_gallery` block reason instead of crashing; fall back to SFace when configured.
- **[Trade-off] Keeping `main_backup.py` preserves a non-idiomatic name.** → Add `main.py` as the documented entrypoint and note the alias.

## Migration Plan

1. Add idempotent schema additions in `init_db()`: `settings` table and `face_images` table with a foreign key and index. Existing tables are untouched.
2. Backfill `settings` defaults; existing students keep `biometric_status` and embeddings.
3. On first face registration after the change, store the aligned image; existing students without an image remain usable through SFace and are marked as needing re-enrollment for Eigenfaces.
4. Deploy by restarting the API; rollback is safe by stopping the service and dropping the two new tables (no existing data is modified).
5. Update `README.md` with the new setup (including the MediaPipe model download) and the optional login note.

## Open Questions

- None blocking. The default recognition mode, component count, and threshold are decided (SFace, 20, 0.6) and configurable at runtime.
