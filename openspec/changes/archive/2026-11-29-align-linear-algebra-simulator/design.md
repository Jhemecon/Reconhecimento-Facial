# Design

## Context

The project already has a functional face recognition pipeline (YuNet detection, MediaPipe landmarks, SFace embedding, cosine similarity matching) and attendance management, but the linear algebra concepts that make the pipeline work are not explicitly modeled. The `align-linear-algebra-simulator` change makes these concepts explicit: matrix-based image transformations (alignment, resizing, normalization), eigenface diagonalization for dimensionality reduction, and cosine similarity decision making in product inner product spaces. This design unifies the algebraic pipeline with the existing biometric system.

## Goals / Non-Goals

**Goals:**

- Model each face processing step as a verifiable matrix operation: capture (via webcam upload selector) → resize → alignment (rotation+translation) → normalization (L2).
- Add eigenface-style diagonalization: covariance matrix computation, eigenvalue extraction, eigenvector (eigenface) extraction, and projection onto principal components.
- Add cosine similarity decision making in an inner product space, with configurable threshold and score reporting.
- Add access attempt logging for both authorized and blocked recognitions, with reason and score.
- Add biometric status to student listing and `/report/{class_id}` endpoints, including `class_id` field in student form and list.
- Add `/settings` endpoint for threshold configuration, with free calibration UI.
- Add `access_attempts` table to log all recognition attempts.
- Add `biometric_status` column to `students` table.
- Expose algebraic pipeline steps as separate, testable functions in the face engine.
- Ensure the frontend displays dashboard, recognition result with authorized/blocked, history (authorized + blocked), and settings page.

**Non-Goals:**

- Implementing a full eigenface classifier for recognition (the system already uses SFace embeddings + cosine similarity; eigenface reduction is optional/educational).
- Real-time anti-spoofing beyond EAR/MAR basic checks.
- Rewriting the entire FaceEngine in a different framework.
- Changing the model architectures (YuNet/SFace/MediaPipe remain).
- Removing all existing biometric data — only adding new tables/columns and logging.
- Creating a full classes database — `class_id` remains free text.

## Decisions

### 1. Backend: FastAPI endpoints for algebraic pipeline and access control

**Rationale:** The existing `main_backup.py` already has the API skeleton (face detection, embedding, recognition). Adding new endpoints for the algebraic pipeline, threshold configuration, and access attempt logging is minimally invasive. FastAPI provides automatic OpenAPI docs and request validation.

**Alternatives considered:**
- Flask: simpler but less type safety, no automatic docs
- Stay with current custom routes: lacks validation and docs

### 2. API contract: New endpoints

- `GET /settings` — returns current threshold and display options
- `PUT /settings` — updates threshold and display options
- `GET /students/{code}/face-status` — returns biometric status (registered/pending) for a student
- `POST /access-attempts` — logs a recognition attempt (internal use, called from /recognize)
- `GET /access-history` — returns filtered access attempt history

**Rationale:** Aligns with the frontend's existing expectations and the backup API's pattern. Keeps the contract minimal and focused on the algebraic integration.

**Alternatives considered:**
- WebSocket streaming: adds complexity for a demo; polling via fetch is sufficient
- GraphQL: overkill for a fixed set of operations

### 3. Database schema changes

- Add `access_attempts` table with columns: `id`, `student_id` (nullable), `timestamp`, `status` (`authorized`/`blocked`), `reason` (free text), `similarity_score` (float), `student_code` (nullable, for "Desconhecido" cases).
- Add `biometric_status` column to `students` table: `'registered'` / `'pending'` / `'failed'`.
- Add index on `access_attempts.student_id`, `access_attempts.timestamp`.
- Keep existing tables and constraints unchanged.

**Alternatives considered:**
- Remove existing tables and recreate: would lose historical data; migration is preferred.
- Switch to PostgreSQL: beyond scope; SQLite suffices with proper pragmas.

### 4. Liveness check: EAR < 0.25 or MAR < 0.3 → reject recognition

**Rationale:** EAR and MAR are already computed in the FaceEngine (face_engine_v2.py). Using existing signals avoids adding new model dependencies. A person displaying closed eyes or mouth is unlikely to be a live person.

**Alternatives considered:**
- Eye blink frequency: requires temporal tracking across frames, more complex.
- Texture/skin color analysis: requires additional model, supply chain risk.

### 5. Threshold calibration: configurable THRESHOLD with default 0.6

**Rationale:** The existing 0.6 dot-product threshold is kept, but recognition is now gated by liveness checks first. The threshold is exposed via a settings endpoint for dynamic adjustment.

**Alternatives considered:**
- Lower threshold (e.g., 0.5): increases false accepts; not advisable without liveness.
- Higher threshold (e.g., 0.7): increases false rejects; degrades usability.

### 6. Access attempt logging: metadata only

**Rationale:** Log only timestamp, student code (or "Desconhecido"), status, reason, and similarity score. Do not store captured images in the database to preserve privacy and keep database size manageable.

**Alternatives considered:**
- Store base64-encoded images: increases DB size significantly; privacy concerns; not needed for the use case.
- Store image paths on disk: adds file management complexity; not consistent with the existing attendance model.

### 7. Frontend: new pages and algebraic visualizations

**Rationale:** The frontend already uses `window.AppViews` and innerHTML-based rendering. Adding new pages (dashboard, recognition, history, settings) is minimally invasive. The recognition page includes a webcam/upload selector for face capture, and the student registration form includes a `class_id` field. Algebraic pipeline steps can be visualized as textual descriptions or simple charts.

**Alternatives considered:**
- Full React/Vue rewrite: beyond scope; the existing vanilla JS architecture is functional.
- Real-time algebraic charting: would require adding a charting library; for now, textual descriptions suffice.
- Omitting the webcam/upload selector: would limit capture methods; design includes both options for flexibility.

## Risks / Trade-offs

- **[Risk]** Adding new endpoints and tables increases backend surface area. **Mitigation:** All new endpoints follow the existing pattern of API key authentication, rate limiting, and input validation.
- **[Risk]** `biometric_status` column may have stale values if the face registration flow fails partway. **Mitigation:** The `/students/{code}/face` endpoint always updates `biometric_status` based on whether face detection and embedding generation succeeded.
- **[Risk]** Eigenface diagonalization may be computationally expensive for large embedding sets. **Mitigation:** The feature is optional and can be disabled; covariance matrix is only computed when explicitly requested (e.g., via /settings or a debug endpoint).
- **[Trade-off]** Keeping `class_id` as free text simplifies the schema but loses referential integrity with a classes table. **Mitigation:** Design acknowledges this trade-off; future work could introduce a classes table.
- **[Trade-off]** Storing only metadata (not images) in `access_attempts` means we cannot reconstruct the captured face later. **Mitigation:** This is acceptable for a demo; production would need secure image storage with access controls.

## Open Questions

- Should the `/students/{code}/face` endpoint return the embedding vector, or only a success/failure status with biometric feedback? (Design: return feedback status + optional embedding norm for inspection.)
- Should the `access_attempts` table use `student_id` (FK to students) or `student_code` (free text)? **Design:** Use `student_id` when a match is found; use `student_code='Desconhecido'` when no match. Add index on `student_code` for filtering.
- Should the eigenface diagonalization be a runtime feature or a debug-only feature? **Design:** Runtime feature exposed via /settings, with a toggle to enable/disable for performance control.
- Should the frontend display the cosine similarity score as a percentage (0–100%) or as a raw decimal (0–1)? **Design:** Display as percentage for usability, but store the raw decimal in the database for precision.
- Should the dashboard show "today's accesses" based on UTC or the server's local time zone? **Design:** Use the server's local time zone (as the existing attendance logic does).