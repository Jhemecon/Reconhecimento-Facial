# Proposal

## Why

The "Reconhecimento Facial" project has a frontend demonstration that is completely disconnected from a backend system. The static UI simulates recognition without any real API integration, while the historical backend (Tkinter desktop app + FastAPI) contains functional face detection, embedding, and attendance logic but suffers from critical defects: incorrect pose estimation, uncalibrated similarity thresholds, no liveness detection, data integrity issues, and biometric data stored in a version-controlled database without privacy safeguards. This proposal addresses the need to reconcile these two halves, fix critical bugs, and establish a secure, maintainable architecture.

## What Changes

- Replace the simulated frontend recognition with a real API integration layer.
- Fix pose estimation bug (wrong 3D-2D landmark correspondences in `head_pose_estimation`).
- Add liveness/orientation checks before face recognition.
- Migrate attendance database to use foreign keys, WAL journal, and proper indexes.
- Remove `attendance.db` and model files from git tracking; add proper `.gitignore`/`.gitattributes`.
- Add authentication + restricted CORS to the FastAPI backend.
- Add rate limiting and upload size limits to API endpoints.
- Add `CHECK` constraints on `attendance.type` and `embeddings` vector dimension.
- Decouple the FaceEngine from Tkinter-specific code for testability.
- Add unit tests for EAR/MAR/pose quality functions.

## Capabilities

### New Capabilities

- `face-recognition`: Handles face detection (YuNet), landmark detection (MediaPipe), embedding generation (SFace), and recognition matching with calibrated threshold. Covers the full pipeline from capture to identification.
- `attendance-management`: Manages student registration, attendance marking (entry/exit with cooldown), and historical reporting with proper database integrity.

### Modified Capabilities

_(none - this is a new project foundation)

## Impact

- **Frontend** (`app.js`, `views/`): Replace `simulateRecognition` with `fetch` calls to `/recognize` endpoint; add real camera/status handling; fix accessibility (text size ≥12px, contrast ≥4.5:1, Manrope font loaded).
- **Backend API** (`main_backup.py`): Add `/health`, auth middleware, rate limiting, upload validation; fix `/recognize` to not auto-grant entry; add `/students` pagination; add vector dimension validation.
- **Database** (`attendance.db`): Add `PRAGMA foreign_keys=ON`, WAL journal, `CHECK` constraints, indexes on `student_id` in `embeddings` and `attendance`; migrate existing biometric data out of version control.
- **Face Engine** (`core/face_engine_v2.py`): Fix `head_pose_estimation` landmark correspondences; add embedding identity reset when no face detected; add liveness check using EAR/MAR thresholds; separate detection/analysis locks for thread safety.
- **Dependencies**: Add `fastapi`, `uvicorn`, `python-jose`, `python-multipart` to requirements; add Git LFS for model files.

---