# Tasks

## 1. Project Setup and Configuration

- [x] 1.1 Verify project stack (FastAPI, SQLite, vanilla JS frontend) is unchanged; note any required additions/removals for the algebraic pipeline.
- [x] 1.2 OpenSpec validate: ensure the new change passes validation against existing schema and constraints.
- [x] 1.3 Update `.gitignore` if new temporary files are introduced (e.g., algebraic pipeline debug outputs).
- [x] 1.4 Confirm `.gitattributes` LFS tracking for model files remains appropriate.
- [x] 1.5 Verify algebraic pipeline integration with project stack; note additions/removals

## 2. Backend API: main_backup.py

- [x] 2.1 Add algebraic pipeline functions to `core/face_engine_v2.py`:
    - [x] 2.1.1 `matrix_resize(img, target_size)` — models resize as scaling matrix operation
    - [x] 2.1.2 `matrix_align(img, left_eye, right_eye)` — models alignment as rotation+translation matrix
    - [x] 2.1.3 `l2_normalize(vector)` — models normalization as L2 normalization vector operation
    - [x] 2.1.4 `covariance_matrix(embeddings)` — computes covariance for eigenface diagonalization
    - [x] 2.1.5 `eigen_decomposition(cov)` — extracts eigenvalues and eigenvectors via characteristic polynomial
    - [x] 2.1.6 `project_embedding(embedding, eigenvectors, k)` — projects onto first k principal components
- [x] 2.2 Add `/settings` endpoint returning current threshold and display options.
- [x] 2.3 Add `PUT /settings` endpoint for dynamic threshold and display option adjustment.
- [x] 2.4 Add `biometric_status` column to `students` table migration (default 'pending').
- [x] 2.5 Add `access_attempts` table creation with columns: `id`, `student_id` (nullable, FK), `student_code` (nullable, 'Desconhecido'), `timestamp`, `status` (`authorized`/`blocked`), `reason` (free text), `similarity_score` (float).
- [x] 2.6 Add index on `access_attempts.student_id` and `access_attempts.timestamp`.
- [x] 2.7 Modify `/students/{code}/face` endpoint to:
    - Detect face and generate embedding as before.
    - Include `class_id` from the student record in the response.
    - Return structured feedback: `{success, face_detected, embedding_generated, warning, class_id}`.
    - Update student's `biometric_status` based on success/failure.
- [x] 2.8 Modify `/recognize` endpoint to:
    - Include liveness check (EAR/MAR) before embedding comparison.
    - Return structured result: `{match, student, status, reason, similarity_score}` where `status` is `authorized`/`blocked`.
    - Log the access attempt to `access_attempts` table (both authorized and blocked).
- [x] 2.9 Add `GET /access-history` endpoint returning filtered access attempts with pagination, including timestamp, student code, status, reason, and similarity score.
- [x] 2.10 Modify student list query to include `biometric_status` and `class_id` fields.
- [x] 2.11 Modify `/report/{class_id}` endpoint to also include biometric status and access attempt counts (authorized/blocked) per student.

## 3. Face Engine: core/face_engine_v2.py Algebraic Pipeline

- [x] 3.1 Add `matrix_resize(img, target_size)` — return resized image; document as scaling matrix operation.
- [x] 3.2 Add `matrix_align(img, left_eye, right_eye)` — compute rotation angle = arctan2, getRotationMatrix2D, warpAffine; document as rotation+translation matrix.
- [x] 3.3 Add `l2_normalize(vector)` — return vector / np.linalg.norm(vector); document as L2 normalization in inner product space.
- [x] 3.4 Add `covariance_matrix(embedding_set)` — compute C = (1/n) * X^T X where X is centered data matrix; return 128×128 symmetric matrix.
- [x] 3.5 Add `eigen_decomposition(cov, k=5)` — solve characteristic polynomial det(C - λI) = 0 for eigenvalues λ₁ ≥ ... ≥ λₖ; extract corresponding eigenvectors; return (eigenvalues, eigenvectors).
- [x] 3.6 Add `project_embedding(embedding, eigenvectors, k)` — compute reduced representation z = V_k^T (e - μ) where μ is mean embedding.
- [x] 3.7 Ensure all new functions are pure (no cv2/mediapipe dependencies beyond what's already imported) and testable in isolation.
- [x] 3.8 Add unit tests for `matrix_resize`, `matrix_align`, `l2_normalize`, `covariance_matrix`, `eigen_decomposition`, `project_embedding` (use deterministic test data).

## 4. Frontend: app.js and views/

- [x] 4.1 Add dashboard page (`AppViews.dashboard`) showing:
    - Total de utilizadores cadastrados
    - Acessos autorizados vs. bloqueados hoje
    - Taxa média de similaridade
- [x] 4.2 Add recognition page with webcam/upload selector toggle (students can choose between capturing via webcam or uploading a photograph), showing clearly **ACESSO AUTORIZADO** or **ACESSO BLOQUEADO** with motivo and similarity score.
- [x] 4.3 Add historical access page (`AppViews.historico`) recording both authorized and blocked attempts with timestamp, student code (or "Desconhecido"), status, reason, and score.
- [x] 4.4 Add settings page (`AppViews.settings`) allowing:
    - Free calibration of similarity threshold (default 0.6, adjustable via slider or input field).
    - Toggle to display mathematical details (eigenvalues, similarity score, liveness status).
- [x] 4.5 Update student list item to include biometric status indicator (registered/pending/failed) and `class_id` field with quick-action button to open face capture modal for existing students.
- [x] 4.6 Update `/students/{code}/face` form submission handler to display backend feedback (face detected? embedding generated? warning if no face?).
- [x] 4.7 Add `<meta name="description">` and favicon to `index.html` if not present.
- [x] 4.8 Add case-insensitive search to history search matching API behavior.
- [x] 4.9 Add toast error handling for API failure responses (network errors, 4xx/5xx) on all new endpoints.

## 5. Database Migration and Cleanup

- [x] 5.1 Create migration script to add `biometric_status` column to existing `students` table (default 'pending').
- [x] 5.2 Create migration script to create `access_attempts` table with proper columns and indexes.
- [x] 5.3 Export existing student and attendance data if needed before schema changes.
- [x] 5.4 Run `migrate_db.py` or equivalent to apply schema changes to `attendance.db`.
- [x] 5.5 Verify that existing embeddings and attendance data are preserved after migration.

## 6. Testing and Verification

- [x] 6.1 Run `openspec validate --change align-linear-algebra-simulator` — confirm all artifacts pass validation.
- [x] 6.2 Run unit tests for new algebraic pipeline functions (matrix_resize, matrix_align, l2_normalize, covariance_matrix, eigen_decomposition, project_embedding).
- [x] 6.3 Manual verification: start API, register student, capture face (webcam + upload), verify biometric_status update and feedback display.
- [x] 6.4 Manual verification: test recognition with valid student → authorized access attempt logged with similarity score.
- [x] 6.5 Manual verification: test recognition with unknown student → blocked access attempt logged with reason 'below_threshold' and score.
- [x] 6.6 Manual verification: test recognition with closed eyes (EAR < 0.25) → blocked with reason 'liveness_failure'.
- [x] 6.7 Manual verification: adjust threshold via /settings → recognition decisions update dynamically.
- [x] 6.8 Manual verification: access history shows both authorized and blocked attempts with all fields.
- [x] 6.9 Manual verification: student list shows biometric status indicator.
- [x] 6.10 Manual verification: dashboard shows total users, today's authorized/blocked counts, and average similarity score.

## 7. Documentation and Finalization

- [x] 7.1 Update `README.md` with new setup instructions and algebraic pipeline description.
- [x] 7.2 Document new API endpoints in openspec artifacts (proposal.md, design.md reference the spec files created).
- [x] 7.3 Create a brief `CHANGES.md` summarizing what was fixed/added from the original project state, focusing on the linear algebra integration.
- [x] 7.4 Run `openspec status --change align-linear-algebra-simulator` — confirm all artifacts `done` or `skipped`.
- [x] 7.5 Review user requirements against implemented features and note any open questions for future refinement.