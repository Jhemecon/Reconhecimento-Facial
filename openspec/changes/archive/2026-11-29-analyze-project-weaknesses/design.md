# Design

## Context

The project consists of two disconnected halves: a static frontend (app.js/views) that simulates face recognition without API integration, and a backend (main.py, main_backup.py) with functional face detection/embedding/attendance logic but critical defects. The frontend never calls an API; the backend has no authentication, poses incorrect 3D-2D correspondences, stores biometric data in version control, and lacks foreign key integrity. This design proposes unifying them under a single FastAPI backend with a real API contract, fixing the pose bug, adding liveness checks, and securing the database.

## Goals / Non-Goals

**Goals:**
- Replace simulated frontend recognition with real API calls to a FastAPI backend
- Fix head_pose_estimation 3D-2D landmark correspondences (LEFT_EYE_OUTER/RIGHT_EYE_OUTER → correct model points)
- Add EAR/MAR liveness checks before recognition
- Migrate attendance.db off-git; add foreign keys, CHECK constraints, WAL journal, indexes
- Add authentication (API key) and restricted CORS to FastAPI
- Add rate limiting and upload size limits (max 5MB, image/* content-type)
- Add vector dimension validation (128 float32) in embeddings insert
- Decouple FaceEngine from Tkinter for testability
- Write unit tests for EAR/MAR/pose/quality functions

**Non-Goals:**
- Implementing a full mobile client or web interface beyond the existing frontend
- Real-time anti-spoofing (liveness) beyond EAR/MAR basic checks
- Rewriting the entire FaceEngine in a different framework
- Changing the model architectures (YuNet/SFace/MediaPipe remain)
- Removing all existing biometric data — only removing it from git tracking

## Decisions

### 1. Backend: FastAPI over Tkinter + custom RPC
**Rationale:** FastAPI provides automatic OpenAPI docs, request validation, and async support. The existing main_backup.py already has the API skeleton; Tkinter is desktop-only and cannot serve the frontend. FastAPI also enables the frontend `fetch` calls already conceptualized in the UI code.

**Alternatives considered:**
- Flask: simpler but less type safety, no automatic docs
- Stay with Tkinter + custom socket: cannot serve frontend, limits deployment

### 2. API contract: POST /recognize for image-based recognition, POST /students for registration, POST /attendance for manual marking
**Rationale:** Aligns with the frontend's existing expectations (camera image capture, student form submission) and the backup API's existing endpoints. Keeps the contract minimal and focused.

**Alternatives considered:**
- WebSocket streaming: adds complexity for a demo; polling via fetch is sufficient
- GraphQL: overkill for a fixed set of operations

### 3. Database schema changes
- Add `PRAGMA foreign_keys=ON` permanently
- Change journal_mode to WAL for concurrent read/write
- Add `CHECK (type IN ('entry','exit'))` on attendance.type
- Add index on embeddings(student_id), attendance(student_id)
- Remove attendance.db and model files from git; add to .gitignore
- Add vectors table migration: export existing embeddings, recreate schema

**Alternatives considered:**
- Keep SQLite without foreign keys: simpler but allows orphan data (current state)
- Switch to PostgreSQL: beyond scope; SQLite suffices with proper pragmas

### 4. Liveness check: EAR < 0.25 or MAR < 0.3 → reject recognition
**Rationale:** EAR and MAR are already computed in the FaceEngine (face_engine_v2.py). Using existing signals avoids adding new model dependencies. A person displaying closed eyes or mouth is unlikely to be a live person.

**Alternatives considered:**
- Eye blink frequency: requires temporal tracking across frames, more complex
- Texture/skin color analysis: requires additional model, supply chain risk

### 5. Threshold calibration: THRESHOLD = 0.6 remains but with guard conditions
**Rationale:** The existing 0.6 dot-product threshold is kept, but recognition is now gated by liveness checks first. This prevents the current bug where a photo of a student triggers recognition.

**Alternatives considered:**
- Lower threshold (e.g., 0.5): increases false accepts; not advisable without liveness
- Higher threshold (e.g., 0.7): increases false rejects; degrades usability

### 6. Cooldown: 30 seconds between same-type attendance records
**Rationale:** Prevents the current bug where attendance.db has alternating entry/exit pairs with ~0.5s intervals (witnessed 14 rows of noise). A 30s window is sufficient for a person to leave and re-enter, and is long enough to prevent replay of a single detection.

**Alternatives considered:**
- 10 seconds: too short; could still produce entry/exit pairs from one detection
- 60 seconds: too long; users would perceive the system as broken when moving between rooms

### 7. Frontend: fetch-based integration over WebSocket
**Rationale:** The frontend already uses `window.AppViews` and innerHTML; adding fetch is minimally invasive. WebSocket would require a full connection layer, reconnection handling, and state synchronization that the current UI architecture does not support.

**Alternatives considered:**
- axios: same fetch functionality, larger bundle; not needed for 3 endpoints
- Socket.IO: real-time but overkill; the UI updates on button click anyway

## Risks / Trade-offs

- **[Risk]** Removing attendance.db from git may lose historical data if not migrated properly. **Mitigation:** Export existing rows before removal, store in a temp file, re-insert after schema update.
- **[Risk]** FastAPI + uvicorn not currently installed in venv. **Mitigation:** Add to requirements.txt; user installs via `venv/bin/pip install fastapi uvicorn`.
- **[Risk]** Pose estimation fix may change yaw/pitch values for existing recordings. **Mitigation:** This is a bug fix; the old values were incorrect. New recordings will have correct pose.
- **[Risk]** Liveness checks (EAR/MAR) can be spoofed with a printed photo keeping eyes/mouth open. **Mitigation:** This is a basic demo; production would need texture/skin analysis. Document as known limitation.
- **[Trade-off]** Keeping models in the repo (even with gitignore) means new clones still download them via `download_models()` on first run. This is acceptable for a demo; LFS would be preferred for >100MB models.

## Open Questions

- Should the frontend show a "Connecting to backend..." state while the camera initializes, or is the current "Câmera ativa" text sufficient?
- Should the API return student name/recognition result in the same `/recognize` call, or separate `/recognize` and `/attendance` calls? (Current design combines them for simplicity; can split later.)
- Should `class_id` in students be a foreign key to a (non-existent) classes table, or remain free text? Design keeps it free text for simplicity.

---