"""FastAPI backend for the educational facial-recognition prototype.

The public entrypoint is ``main:app`` (``main_backup.py`` keeps the historical
module name).  Models are loaded lazily through a single shared engine so
importing the application does not touch the model files.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import urllib.request
from collections import defaultdict, deque
from datetime import date, datetime
from pathlib import Path

import cv2
import mediapipe as mp
import mediapipe.tasks as mp_tasks
import numpy as np
import uvicorn
from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.eigenfaces import build_gallery, classify, math_details
from core.face_engine_v2 import LM, eye_aspect_ratio, mouth_aspect_ratio
from core.linear_algebra import l2_normalize, matrix_align, matrix_resize

# ===== CONFIG =====
DB = "attendance.db"
MODEL_DIR = Path("models")
MODEL_DIR.mkdir(exist_ok=True)

DETECTOR_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
RECOGNIZER_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"
MEDIAPIPE_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

DETECTOR_PATH = MODEL_DIR / "detector.onnx"
RECOGNIZER_PATH = MODEL_DIR / "recognizer.onnx"
MEDIAPIPE_MODEL = MODEL_DIR / "face_landmarker.task"

MODEL_FILES = (
    (DETECTOR_PATH, DETECTOR_URL),
    (RECOGNIZER_PATH, RECOGNIZER_URL),
    (MEDIAPIPE_MODEL, MEDIAPIPE_URL),
)

MIN_FACE = 80
DETECT_CONF_THRESHOLD = 0.5
COOLDOWN_SECONDS = 30

MAX_UPLOAD_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png")
UNKNOWN_IDENTITY = "Desconhecido"

# Rate limiting: per-client sliding window that counts every recent request.
RATE_LIMIT_MAX = 10
RATE_LIMIT_WINDOW = 60.0
RATE_LIMITS: dict[str, deque] = defaultdict(deque)
RATE_LIMIT_LOCK = threading.Lock()
MAX_TRACKED_CLIENTS = 10000

# API key auth
EXPECTED_API_KEY = "demo-key-change-in-production"

DEFAULT_SETTINGS = {
    "similarity_threshold": 0.6,
    "recognition_mode": "sface",
    "eigenfaces_components": 20,
    "show_math_details": True,
}


# ===== MODEL DOWNLOAD =====
def download_models():
    """Ensure YuNet, SFace and FaceLandmarker are present.

    A missing model is downloaded; any failure raises a clear ``RuntimeError``
    so a fresh clone fails loudly at startup instead of at the first request.
    """
    for path, url in MODEL_FILES:
        if path.exists() and path.stat().st_size > 0:
            continue
        print(f"Baixando modelo {path.name}...")
        try:
            urllib.request.urlretrieve(url, path)
        except Exception as exc:  # pragma: no cover - network dependent
            raise RuntimeError(
                f"Não foi possível baixar o modelo {path.name} de {url}: {exc}. "
                "Verifique a conexão ou coloque o arquivo em models/."
            ) from exc
        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(
                f"O download do modelo {path.name} não produziu um arquivo válido."
            )
    print("Modelos OK")


# ===== DATABASE =====
def init_db():
    """Create the schema and seed defaults without touching existing data."""
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            class_id TEXT,
            biometric_status TEXT DEFAULT 'pending'
        )
        """
    )

    columns = {row[1] for row in conn.execute("PRAGMA table_info(students)")}
    if "biometric_status" not in columns:
        conn.execute(
            "ALTER TABLE students ADD COLUMN biometric_status TEXT DEFAULT 'pending'"
        )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            vector BLOB NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            type TEXT NOT NULL,
            CHECK (type IN ('entry', 'exit')),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS access_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            student_code TEXT,
            timestamp TEXT NOT NULL,
            status TEXT NOT NULL,
            reason TEXT,
            similarity_score REAL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS face_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            image BLOB NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )

    for key, value in DEFAULT_SETTINGS.items():
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (key, json.dumps(value)),
        )

    index_statements = (
        "CREATE INDEX IF NOT EXISTS ix_access_attempts_student_id ON access_attempts(student_id)",
        "CREATE INDEX IF NOT EXISTS ix_access_attempts_timestamp ON access_attempts(timestamp)",
        "CREATE INDEX IF NOT EXISTS ix_access_attempts_status ON access_attempts(status)",
        "CREATE INDEX IF NOT EXISTS ix_access_attempts_student_code ON access_attempts(student_code)",
        "CREATE INDEX IF NOT EXISTS ix_embeddings_student_id ON embeddings(student_id)",
        "CREATE INDEX IF NOT EXISTS ix_attendance_student_id ON attendance(student_id)",
        "CREATE INDEX IF NOT EXISTS ix_face_images_student_id ON face_images(student_id)",
    )
    for statement in index_statements:
        conn.execute(statement)

    conn.commit()
    conn.close()


def get_conn():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ===== SETTINGS =====
def _decode_setting(raw):
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def get_settings_dict(conn=None) -> dict:
    owns_connection = conn is None
    conn = conn or get_conn()
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    finally:
        if owns_connection:
            conn.close()

    values = dict(DEFAULT_SETTINGS)
    for key, raw in rows:
        values[key] = _decode_setting(raw)

    # Type hardening for rows written by hand or by older versions.
    values["similarity_threshold"] = float(values["similarity_threshold"])
    values["eigenfaces_components"] = int(values["eigenfaces_components"])
    values["show_math_details"] = bool(values["show_math_details"])
    values["recognition_mode"] = str(values["recognition_mode"])
    return values


def get_setting(key: str):
    return get_settings_dict()[key]


def set_setting(conn, key: str, value):
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps(value)),
    )


# ===== RATE LIMITING =====
def check_rate_limit(client_host: str | None):
    """Sliding-window limiter that counts every recent request per client."""
    now = time.monotonic()
    key = client_host or "unknown"
    with RATE_LIMIT_LOCK:
        bucket = RATE_LIMITS[key]
        while bucket and now - bucket[0] >= RATE_LIMIT_WINDOW:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX:
            raise HTTPException(status_code=429, detail="Too many requests")
        bucket.append(now)
        if len(RATE_LIMITS) > MAX_TRACKED_CLIENTS:
            for stale_key in list(RATE_LIMITS)[: MAX_TRACKED_CLIENTS // 2]:
                if stale_key != key:
                    RATE_LIMITS.pop(stale_key, None)


# ===== FACE ENGINE =====
class FaceEngine:
    """YuNet detector + SFace recognizer + MediaPipe landmarker."""

    def __init__(self):
        self.detector = cv2.dnn.readNet(str(DETECTOR_PATH))
        self.detector.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.detector.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        self.recognizer = cv2.dnn.readNet(str(RECOGNIZER_PATH))
        self.recognizer.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.recognizer.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

        from mediapipe.tasks.python.vision import (
            FaceLandmarker,
            FaceLandmarkerOptions,
        )

        options = FaceLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(
                model_asset_path=str(MEDIAPIPE_MODEL)
            ),
            running_mode=mp_tasks.vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        self.landmarker = FaceLandmarker.create_from_options(options)

    def detect(self, frame):
        h, w = frame.shape[:2]
        blob = cv2.dnn.blobFromImage(
            frame, 1.0, (320, 320), (0, 0, 0), swapRB=True, crop=False
        )
        self.detector.setInput(blob)
        outs = self.detector.forward(
            self.detector.getUnconnectedOutLayers().flatten().tolist()
        )

        boxes = []
        confs = []
        kps_list = []
        strides = [8, 16, 32]
        scale_x = w / 320.0
        scale_y = h / 320.0

        for idx, stride in enumerate(strides):
            conf_map = outs[idx].reshape(-1, 1)
            bbox_map = outs[idx + 6].reshape(-1, 4)
            kps_map = outs[idx + 9].reshape(-1, 10)

            fm_w = 320 // stride
            for i, conf in enumerate(conf_map):
                if conf[0] < DETECT_CONF_THRESHOLD:
                    continue

                cx_off, cy_off, bw, bh = bbox_map[i]
                cell_x = i % fm_w
                cell_y = i // fm_w
                cell_cx = (cell_x + 0.5) * stride
                cell_cy = (cell_y + 0.5) * stride

                abs_cx = (cell_cx + cx_off * stride) * scale_x
                abs_cy = (cell_cy + cy_off * stride) * scale_y
                abs_w = bw * stride * scale_x
                abs_h = bh * stride * scale_y

                x1 = int(abs_cx - abs_w / 2)
                y1 = int(abs_cy - abs_h / 2)
                x2 = int(abs_cx + abs_w / 2)
                y2 = int(abs_cy + abs_h / 2)

                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                if x2 - x1 < MIN_FACE or y2 - y1 < MIN_FACE:
                    continue

                kps = kps_map[i].reshape(-1, 2)
                kps[:, 0] = (kps[:, 0] * stride * scale_x).astype(int)
                kps[:, 1] = (kps[:, 1] * stride * scale_y).astype(int)

                boxes.append([x1, y1, x2 - x1, y2 - y1])
                confs.append(float(conf[0]))
                kps_list.append(kps)

        if not boxes:
            return []

        indices = cv2.dnn.NMSBoxes(boxes, confs, DETECT_CONF_THRESHOLD, 0.4)
        if len(indices) == 0:
            return []

        faces = []
        for i in np.array(indices).flatten():
            x, y, bw, bh = boxes[i]
            faces.append((x, y, x + bw, y + bh, kps_list[i]))
        return faces

    def align(self, frame, landmarks):
        """Align the face using the two eye keypoints from YuNet."""
        first, second = landmarks[0], landmarks[1]
        if first[0] <= second[0]:
            left_eye, right_eye = first, second
        else:
            left_eye, right_eye = second, first
        return matrix_align(frame, left_eye, right_eye, output_size=(112, 112))

    def embed(self, aligned):
        """Generate an L2-normalized SFace embedding."""
        resized = matrix_resize(aligned, (112, 112))
        blob = cv2.dnn.blobFromImage(
            resized, 1 / 255.0, (112, 112), (0, 0, 0), swapRB=True
        )
        self.recognizer.setInput(blob)
        return l2_normalize(self.recognizer.forward().flatten())

    def analyze(self, frame):
        """Compute EAR/MAR from the complete MediaPipe landmark set."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self.landmarker.detect(mp_image)
        if not result.face_landmarks:
            return None
        landmarks = result.face_landmarks[0]
        left_ear = eye_aspect_ratio(landmarks, LM.LEFT_EYE)
        right_ear = eye_aspect_ratio(landmarks, LM.RIGHT_EYE)
        mar = mouth_aspect_ratio(landmarks, LM.MOUTH_INNER)
        return {
            "landmarks": landmarks,
            "left_ear": float(left_ear),
            "right_ear": float(right_ear),
            "ear": float((left_ear + right_ear) / 2.0),
            "mar": float(mar),
        }


_ENGINE = None
_ENGINE_LOCK = threading.Lock()


def get_engine() -> FaceEngine:
    """Return the process-wide lazily initialized face engine."""
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                download_models()
                _ENGINE = FaceEngine()
    return _ENGINE


def reset_engine():
    """Drop the cached engine (used by tests and model reloads)."""
    global _ENGINE
    with _ENGINE_LOCK:
        _ENGINE = None


def engine_analyze(frame, engine=None):
    """Run EAR/MAR analysis, accepting a shared engine when provided."""
    engine = engine or get_engine()
    return engine.analyze(frame)


# ===== HELPERS =====
async def read_upload_image(file: UploadFile):
    """Validate type/size/decode and return a BGR frame."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400, detail="Tipo de arquivo inválido. Use JPG ou PNG."
        )
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Imagem vazia")
    if len(data) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Arquivo muito grande: {len(data) / 1024 / 1024:.1f}MB (máximo 5MB)",
        )
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Imagem inválida")
    return frame


def record_attempt(conn, student_id, student_code, status, reason, score):
    conn.execute(
        "INSERT INTO access_attempts "
        "(student_id, student_code, timestamp, status, reason, similarity_score) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            student_id,
            student_code,
            datetime.now().isoformat(),
            status,
            reason,
            float(score),
        ),
    )


def cooldown_violation(conn, student_id: int, attendance_type: str):
    """Return an error message when the same-type cooldown is still active."""
    last = conn.execute(
        "SELECT timestamp, type FROM attendance WHERE student_id = ? "
        "ORDER BY timestamp DESC, id DESC LIMIT 1",
        (student_id,),
    ).fetchone()
    if not last or last[1] != attendance_type:
        return None
    try:
        last_ts = datetime.fromisoformat(last[0])
    except ValueError:
        return None
    elapsed = (datetime.now() - last_ts).total_seconds()
    if elapsed < COOLDOWN_SECONDS:
        return (
            f"Cooldown de {COOLDOWN_SECONDS}s ainda vigente desde "
            f"{'entrada' if attendance_type == 'entry' else 'saída'} anterior"
        )
    return None


def insert_attendance(conn, student_id: int, attendance_type: str):
    """Insert attendance unless the same-type cooldown is active."""
    violation = cooldown_violation(conn, student_id, attendance_type)
    if violation:
        return False, violation
    conn.execute(
        "INSERT INTO attendance (student_id, timestamp, type) VALUES (?, ?, ?)",
        (student_id, datetime.now().isoformat(), attendance_type),
    )
    return True, None


# ===== FASTAPI =====
app = FastAPI(title="Reconhecimento Facial", version="2.0.0")

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "null",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)

PUBLIC_PATHS = {"/health"}


@app.middleware("http")
async def auth_and_rate_middleware(request, call_next):
    # CORS preflight and health must work without an API key.
    if request.method == "OPTIONS" or request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    api_key = request.headers.get("X-API-Key")
    if not api_key or api_key != EXPECTED_API_KEY:
        return JSONResponse(
            status_code=403, content={"detail": "Invalid or missing API key"}
        )

    client_host = request.client.host if request.client else "unknown"
    try:
        check_rate_limit(client_host)
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    return await call_next(request)


# Initialize the schema at import time; models remain untouched until first use.
init_db()


class StudentIn(BaseModel):
    code: str
    name: str
    class_id: str = ""


class SettingsIn(BaseModel):
    similarity_threshold: float | None = None
    threshold: float | None = None
    recognition_mode: str | None = None
    eigenfaces_components: int | None = None
    show_math_details: bool | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/students")
def create_student(student: StudentIn):
    conn = get_conn()
    try:
        cursor = conn.execute(
            "INSERT INTO students (code, name, class_id) VALUES (?, ?, ?)",
            (student.code, student.name, student.class_id),
        )
        conn.commit()
        return {
            "id": cursor.lastrowid,
            "code": student.code,
            "name": student.name,
            "class_id": student.class_id,
            "biometric_status": "pending",
        }
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Código já existe")
    finally:
        conn.close()


@app.get("/students")
def list_students(class_id: str = ""):
    conn = get_conn()
    try:
        if class_id:
            rows = conn.execute(
                "SELECT id, code, name, class_id, biometric_status "
                "FROM students WHERE class_id = ?",
                (class_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, code, name, class_id, biometric_status FROM students"
            ).fetchall()
    finally:
        conn.close()
    return [
        {
            "id": row[0],
            "code": row[1],
            "name": row[2],
            "class_id": row[3],
            "biometric_status": row[4] or "pending",
        }
        for row in rows
    ]


@app.get("/students/{code}")
def get_student(code: str):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, code, name, class_id, biometric_status FROM students WHERE code = ?",
            (code,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Aluno não encontrado")
        has_embedding = (
            conn.execute(
                "SELECT COUNT(*) FROM embeddings WHERE student_id = ?", (row[0],)
            ).fetchone()[0]
            > 0
        )
        has_face_image = (
            conn.execute(
                "SELECT COUNT(*) FROM face_images WHERE student_id = ?", (row[0],)
            ).fetchone()[0]
            > 0
        )
    finally:
        conn.close()
    return {
        "id": row[0],
        "code": row[1],
        "name": row[2],
        "class_id": row[3],
        "biometric_status": row[4] or "pending",
        "has_embedding": has_embedding,
        "has_face_image": has_face_image,
    }


@app.post("/students/{code}/face")
async def register_face(code: str, file: UploadFile = File(...)):
    frame = await read_upload_image(file)

    conn = get_conn()
    student = conn.execute(
        "SELECT id, code, name, class_id, biometric_status FROM students WHERE code = ?",
        (code,),
    ).fetchone()
    if not student:
        conn.close()
        raise HTTPException(status_code=404, detail="Aluno não encontrado")
    student_id, _, _, class_id, _ = student

    engine = get_engine()
    faces = engine.detect(frame)
    if not faces:
        conn.execute(
            "UPDATE students SET biometric_status = 'failed' WHERE id = ?",
            (student_id,),
        )
        conn.commit()
        conn.close()
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "face_detected": False,
                "embedding_generated": False,
                "biometric_status": "failed",
                "message": "Nenhum rosto detectado",
            },
        )

    _, _, _, _, landmarks = faces[0]
    try:
        aligned = engine.align(frame, landmarks)
        embedding = np.asarray(engine.embed(aligned), dtype=np.float32).ravel()
    except Exception as exc:  # pragma: no cover - defensive
        conn.execute(
            "UPDATE students SET biometric_status = 'failed' WHERE id = ?",
            (student_id,),
        )
        conn.commit()
        conn.close()
        raise HTTPException(status_code=400, detail=f"Falha ao gerar embedding: {exc}")

    if embedding.size != 128 or not np.all(np.isfinite(embedding)):
        conn.execute(
            "UPDATE students SET biometric_status = 'failed' WHERE id = ?",
            (student_id,),
        )
        conn.commit()
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Embedding inválido: {embedding.size} valores (esperado 128)",
        )

    grayscale = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
    grayscale = matrix_resize(grayscale, (112, 112))

    # Re-enrollment replaces the previous embedding/image for this student.
    conn.execute("DELETE FROM embeddings WHERE student_id = ?", (student_id,))
    conn.execute("DELETE FROM face_images WHERE student_id = ?", (student_id,))
    conn.execute(
        "INSERT INTO embeddings (student_id, vector) VALUES (?, ?)",
        (student_id, embedding.astype(np.float32).tobytes()),
    )
    conn.execute(
        "INSERT INTO face_images (student_id, image, created_at) VALUES (?, ?, ?)",
        (student_id, grayscale.tobytes(), datetime.now().isoformat()),
    )
    conn.execute(
        "UPDATE students SET biometric_status = 'registered' WHERE id = ?",
        (student_id,),
    )
    conn.commit()
    conn.close()

    return {
        "success": True,
        "face_detected": True,
        "embedding_generated": True,
        "biometric_status": "registered",
        "class_id": class_id,
        "code": code,
        "message": "Rosto cadastrado",
    }


@app.post("/attendance")
async def mark_attendance(code: str = Form(...), type: str = Form(...)):
    if type not in ("entry", "exit"):
        raise HTTPException(status_code=400, detail="Tipo: entry ou exit")

    conn = get_conn()
    try:
        student = conn.execute(
            "SELECT id FROM students WHERE code = ?", (code,)
        ).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Aluno não encontrado")

        inserted, violation = insert_attendance(conn, student[0], type)
        if not inserted:
            raise HTTPException(status_code=400, detail=violation)
        conn.commit()
    finally:
        conn.close()
    return {"message": f"Ponto {type} registrado"}


def _recognize_sface(conn, embedding, threshold):
    rows = conn.execute(
        "SELECT s.id, s.code, s.name, e.vector "
        "FROM students s JOIN embeddings e ON e.student_id = s.id"
    ).fetchall()

    best_score = None
    best = None
    for student_id, code, name, vector in rows:
        stored = np.frombuffer(vector, dtype=np.float32).astype(np.float64)
        if stored.size != embedding.size or not np.all(np.isfinite(stored)):
            continue
        norm = float(np.linalg.norm(stored))
        if norm <= 1e-12:
            continue
        score = float(np.dot(embedding, stored / norm))
        if best_score is None or score > best_score:
            best_score = score
            best = (student_id, code, name)

    if best is None:
        return {
            "status": "blocked",
            "reason": "no_match",
            "student": None,
            "similarity_score": 0.0,
        }

    authorized = best_score >= float(threshold)
    return {
        "status": "authorized" if authorized else "blocked",
        "reason": "match" if authorized else "no_match",
        "student": (
            {"id": best[0], "code": best[1], "name": best[2]} if authorized else None
        ),
        "best_match": {"code": best[1], "name": best[2], "score": best_score},
        "similarity_score": best_score,
    }


def _recognize_eigenfaces(conn, aligned, settings):
    rows = conn.execute(
        "SELECT s.id, s.code, s.name, f.image "
        "FROM face_images f JOIN students s ON s.id = f.student_id"
    ).fetchall()
    records = []
    for student_id, code, name, blob in rows:
        array = np.frombuffer(blob, dtype=np.uint8)
        if array.size != 112 * 112:
            continue
        records.append(((student_id, code, name), array.reshape(112, 112)))

    try:
        gallery = build_gallery(records, int(settings["eigenfaces_components"]))
        result = classify(
            aligned, gallery, float(settings["similarity_threshold"])
        )
    except ValueError:
        return {
            "status": "blocked",
            "reason": "insufficient_gallery",
            "student": None,
            "similarity_score": 0.0,
        }

    student = None
    if result["accepted"] and result["label"] is not None:
        student_id, code, name = result["label"]
        student = {"id": student_id, "code": code, "name": name}

    response = {
        "status": "authorized" if result["accepted"] else "blocked",
        "reason": "match" if result["accepted"] else "no_match",
        "student": student,
        "similarity_score": float(result["similarity"]),
        "eigenfaces": {
            "distance": float(result["distance"]),
            "candidate": (
                result["candidate_label"][1] if result["candidate_label"] else None
            ),
        },
    }
    if settings.get("show_math_details"):
        response["math"] = math_details(gallery, result)
    return response


@app.post("/recognize")
async def recognize(file: UploadFile = File(...)):
    frame = await read_upload_image(file)
    engine = get_engine()

    analysis = engine_analyze(frame, engine)
    if not analysis:
        conn = get_conn()
        try:
            record_attempt(conn, None, UNKNOWN_IDENTITY, "blocked", "no_face", 0.0)
            conn.commit()
        finally:
            conn.close()
        return {
            "match": False,
            "status": "blocked",
            "reason": "no_face",
            "similarity_score": 0.0,
        }

    ear = float(analysis["ear"])
    mar = float(analysis["mar"])
    liveness = {"ear": ear, "mar": mar}

    # Only closed eyes block; MAR is diagnostic and does not reject a face.
    if ear < 0.25:
        conn = get_conn()
        try:
            record_attempt(
                conn, None, UNKNOWN_IDENTITY, "blocked", "liveness_failure", 0.0
            )
            conn.commit()
        finally:
            conn.close()
        return {
            "match": False,
            "status": "blocked",
            "reason": "liveness_failure",
            "similarity_score": 0.0,
            "liveness": liveness,
        }

    faces = engine.detect(frame)
    if not faces:
        conn = get_conn()
        try:
            record_attempt(conn, None, UNKNOWN_IDENTITY, "blocked", "no_face", 0.0)
            conn.commit()
        finally:
            conn.close()
        return {
            "match": False,
            "status": "blocked",
            "reason": "no_face",
            "similarity_score": 0.0,
            "liveness": liveness,
        }

    _, _, _, _, landmarks = faces[0]
    aligned = engine.align(frame, landmarks)
    settings = get_settings_dict()
    mode = settings["recognition_mode"]

    conn = get_conn()
    try:
        if mode == "eigenfaces":
            grayscale = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
            outcome = _recognize_eigenfaces(conn, grayscale, settings)
        else:
            embedding = np.asarray(engine.embed(aligned), dtype=np.float64).ravel()
            outcome = _recognize_sface(
                conn, embedding, settings["similarity_threshold"]
            )

        status = outcome["status"]
        student = outcome.get("student")
        record_attempt(
            conn,
            student["id"] if student else None,
            student["code"] if student else UNKNOWN_IDENTITY,
            status,
            outcome["reason"],
            outcome.get("similarity_score", 0.0),
        )

        attendance_marked = False
        attendance_message = None
        if status == "authorized" and student:
            attendance_marked, attendance_message = insert_attendance(
                conn, student["id"], "entry"
            )
        conn.commit()
    finally:
        conn.close()

    response = {
        "match": status == "authorized",
        "status": status,
        "reason": outcome["reason"],
        "similarity_score": float(outcome.get("similarity_score", 0.0)),
        "student": student,
        "liveness": liveness,
        "mode": mode,
        "attendance_marked": attendance_marked,
    }
    if attendance_message:
        response["attendance_message"] = attendance_message
    if "best_match" in outcome:
        response["best_match"] = outcome["best_match"]
    if "math" in outcome:
        response["math"] = outcome["math"]
    if "eigenfaces" in outcome:
        response["eigenfaces"] = outcome["eigenfaces"]
    return response


@app.get("/attendance/{code}")
def get_attendance(code: str):
    conn = get_conn()
    try:
        student = conn.execute(
            "SELECT id FROM students WHERE code = ?", (code,)
        ).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Não encontrado")
        rows = conn.execute(
            "SELECT timestamp, type FROM attendance WHERE student_id = ? "
            "ORDER BY timestamp, id",
            (student[0],),
        ).fetchall()
    finally:
        conn.close()
    return [{"timestamp": row[0], "type": row[1]} for row in rows]


def _attendance_report(class_id, start, end):
    conn = get_conn()
    try:
        query = (
            "SELECT id, code, name, class_id, biometric_status FROM students"
        )
        params = []
        if class_id:
            query += " WHERE class_id = ?"
            params.append(class_id)
        students = conn.execute(query, params).fetchall()

        attendance_rows = conn.execute(
            "SELECT student_id, type, timestamp FROM attendance "
            "WHERE date(timestamp) >= date(?) AND date(timestamp) <= date(?) "
            "ORDER BY timestamp, id",
            (start, end),
        ).fetchall()
    finally:
        conn.close()

    attendance_map = {}
    for student_id, attendance_type, timestamp in attendance_rows:
        entry = attendance_map.setdefault(student_id, {"entry": None, "exit": None})
        if attendance_type == "entry" and entry["entry"] is None:
            entry["entry"] = timestamp
        elif attendance_type == "exit":
            entry["exit"] = timestamp

    result = []
    for student_id, code, name, student_class, biometric_status in students:
        record = attendance_map.get(student_id, {})
        result.append(
            {
                "code": code,
                "name": name,
                "class_id": student_class,
                "biometric_status": biometric_status,
                "entry": record.get("entry"),
                "exit": record.get("exit"),
            }
        )
    return result


@app.get("/report")
def attendance_report(
    class_id: str = "",
    start: str | None = None,
    end: str | None = None,
    date: str | None = None,
):
    """Class report filtered by inclusive date range and optional class."""
    if date:
        start = end = date
    if start and not end:
        end = start
    if end and not start:
        start = end
    if not start and not end:
        start = end = datetime.now().date().isoformat()
    return _attendance_report(class_id, start, end)


@app.get("/report/{class_id}")
def class_report(class_id: str, date: str | None = None):
    return attendance_report(class_id=class_id, date=date)


@app.get("/access-attempts")
def list_access_attempts(
    status: str | None = None,
    student_code: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    limit = max(1, min(int(limit), 500))
    offset = max(0, int(offset))

    where = []
    params = []
    if status:
        where.append("a.status = ?")
        params.append(status)
    if student_code:
        where.append("a.student_code = ?")
        params.append(student_code)
    if start:
        where.append("date(a.timestamp) >= date(?)")
        params.append(start)
    if end:
        where.append("date(a.timestamp) <= date(?)")
        params.append(end)
    clause = f"WHERE {' AND '.join(where)}" if where else ""

    conn = get_conn()
    try:
        total = conn.execute(
            f"SELECT COUNT(*) FROM access_attempts a {clause}", params
        ).fetchone()[0]
        rows = conn.execute(
            "SELECT a.id, a.student_id, a.student_code, s.name, a.timestamp, "
            "a.status, a.reason, a.similarity_score "
            f"FROM access_attempts a LEFT JOIN students s ON s.id = a.student_id "
            f"{clause} ORDER BY a.timestamp DESC, a.id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    finally:
        conn.close()

    items = [
        {
            "id": row[0],
            "student_id": row[1],
            "student_code": row[2],
            "student_name": row[3] or UNKNOWN_IDENTITY,
            "timestamp": row[4],
            "status": row[5],
            "reason": row[6],
            "similarity_score": row[7],
        }
        for row in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get("/stats")
def stats():
    today = date.today().isoformat()
    conn = get_conn()
    try:
        total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        authorized_today = conn.execute(
            "SELECT COUNT(*) FROM access_attempts "
            "WHERE status = 'authorized' AND date(timestamp) = date(?)",
            (today,),
        ).fetchone()[0]
        blocked_today = conn.execute(
            "SELECT COUNT(*) FROM access_attempts "
            "WHERE status = 'blocked' AND date(timestamp) = date(?)",
            (today,),
        ).fetchone()[0]
        average_similarity = conn.execute(
            "SELECT COALESCE(AVG(similarity_score), 0.0) FROM access_attempts "
            "WHERE status = 'authorized' AND date(timestamp) = date(?)",
            (today,),
        ).fetchone()[0]
    finally:
        conn.close()
    return {
        "total_students": int(total_students),
        "authorized_today": int(authorized_today),
        "blocked_today": int(blocked_today),
        "average_similarity_today": float(average_similarity),
        "date": today,
    }


@app.get("/settings")
def read_settings():
    values = get_settings_dict()
    return {
        **values,
        "min_face": MIN_FACE,
        "detect_conf_threshold": DETECT_CONF_THRESHOLD,
    }


@app.put("/settings")
def update_settings(payload: SettingsIn = Body(...)):
    conn = get_conn()
    try:
        threshold = (
            payload.similarity_threshold
            if payload.similarity_threshold is not None
            else payload.threshold
        )
        if threshold is not None:
            if not (0.0 <= float(threshold) <= 1.0):
                raise HTTPException(
                    status_code=400,
                    detail="Threshold must be between 0.0 and 1.0",
                )
            set_setting(conn, "similarity_threshold", float(threshold))
        if payload.recognition_mode is not None:
            if payload.recognition_mode not in ("sface", "eigenfaces"):
                raise HTTPException(
                    status_code=400,
                    detail="recognition_mode must be 'sface' or 'eigenfaces'",
                )
            set_setting(conn, "recognition_mode", payload.recognition_mode)
        if payload.eigenfaces_components is not None:
            components = int(payload.eigenfaces_components)
            if not (1 <= components <= 512):
                raise HTTPException(
                    status_code=400,
                    detail="eigenfaces_components must be between 1 and 512",
                )
            set_setting(conn, "eigenfaces_components", components)
        if payload.show_math_details is not None:
            set_setting(conn, "show_math_details", bool(payload.show_math_details))
        conn.commit()
    finally:
        conn.close()
    return get_settings_dict()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
