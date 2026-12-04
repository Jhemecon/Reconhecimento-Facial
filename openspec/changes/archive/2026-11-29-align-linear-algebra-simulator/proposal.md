# Proposal

## Why

The "Reconhecimento Facial" project integrates face detection, embedding, and attendance management, but the connection between the algebraic signal processing pipeline and the biometric system is not explicitly modeled. This change creates the `align-linear-algebra-simulator` to make the linear algebra concepts behind face recognition explicit and verifiable: matrix-based image transformations (alignment, resizing, normalization), eigenface-based dimensionality reduction, and cosine similarity decision making using product inner spaces. By formalizing these concepts, the system becomes more transparent, testable, and educational.

## What Changes

- **New capability: Linear Algebra Integration** — Explicit modeling of the mathematical operations behind face recognition: capture → alignment → resize → normalize → eigenface reduction → cosine similarity comparison.
- **Enhanced face registration** — Connection between `/students/{code}/face` endpoint and the algebraic preprocessing pipeline, with feedback on face detection success/failure.
- **New screens and API endpoints** — Dashboard, recognition interface with authorized/blocked feedback, access history (authorized + blocked attempts), settings with adjustable similarity threshold, and optional admin login.
- **Educational integration** — Each algebraic concept (matrices, transformations, eigenvalues, inner product spaces) is mapped to a concrete step in the face processing pipeline, enabling verification and experimentation.

## Capabilities

### New Capabilities

- `linear-algebra-simulator`: Models the full pipeline of face processing through the lens of linear algebra: matrix transformations, eigenface diagonalization, and inner-product-based similarity decision.
- `face-registration-with-feedback`: Students registered with immediate face capture/upload, embedding generation, and clear success/failure feedback on face detection and embedding quality.
- `access-control-and-history`: Full access control with authorized/blocked decisions, liveness checks (EAR/MAR), and historical recording of all access attempts.
- `configurable-threshold`: Dynamic adjustment of the cosine similarity threshold for recognition decisions.

### Modified Capabilities

- `/students/{code}/face` now returns structured feedback including whether a face was detected, whether embedding was generated, and any warnings.
- `/recognize` endpoint now includes liveness check results and similarity score in its response.
- Student list now displays biometric status (registered / pending) with quick-action button.

## Impact

- **Backend** (`main_backup.py`): Add algebraic pipeline steps to face registration and recognition endpoints; add threshold configuration endpoint; add biometric status to student listing; add historical recording of blocked attempts.
- **Frontend** (`app.js`): Add dashboard page; add recognition result display with authorized/blocked status; add history entries for both authorized and blocked attempts; add settings page for threshold and detail visibility; add biometric status indicators in student list.
- **Database** (`attendance.db`): Add `access_attempts` table to log both authorized and blocked attempts with timestamp, student code (or "Desconhecido"), status, reason, and similarity score. Add `biometric_status` column to `students` table. Add index on `access_attempts.student_id`.
- **Face Engine** (`core/face_engine_v2.py`): Explicit matrix transformation steps (alignment as rotation+translation, resize as scaling, normalization as L2 normalization) as separate, testable functions. Add EAR/MAR liveness reporting in recognition flow.
- **Documentation**: All algebraic concepts mapped to pipeline steps with verifiable outputs.

## Open Questions

- Should the `/students/{code}/face` endpoint return the embedding vector, or only a success/failure status with feedback? (Current design: feedback + optional embedding for inspection.)
- Should `class_id` in students be a free text field or should a classes table be created? Design keeps it free text for simplicity.
- Should the default similarity threshold be 0.6 (as established) or configurable via a settings endpoint? Design: configurable with 0.6 default.
- Should the historical recording of blocked attempts include the captured image, or only the metadata? Design: metadata only (timestamp, status, reason, score) to preserve privacy.