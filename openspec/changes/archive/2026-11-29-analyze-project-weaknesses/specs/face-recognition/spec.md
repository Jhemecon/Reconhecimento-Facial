# Spec Delta

## Purpose

Enables real face detection, landmark analysis, embedding generation, and recognition matching for a attendance control system, replacing simulated checks with deterministic, testable behavior.

## ADDED Requirements

### Requirement: Face detector shall return bounding boxes with confidence above threshold
The system SHALL detect faces using the YuNet model and return bounding boxes with confidence >= DETECT_CONF_THRESHOLD (0.5). Boxes smaller than MIN_FACE (80 pixels) SHALL be filtered out.

#### Scenario: Single face detected in frame
- **WHEN** a frame contains one detectable face
- **THEN** the detector returns exactly one bounding box with confidence >= 0.5 and width/height >= 80 pixels

#### Scenario: No face detected
- **WHEN** a frame contains no faces or only faces below MIN_FACE
- **THEN** the detector returns an empty list

#### Scenario: Multiple faces detected
- **WHEN** a frame contains multiple faces
- **THEN** the detector returns only the highest-confidence face, sorted by confidence descending

### Requirement: Face embeddings shall be L2-normalized 128-dimensional vectors
The system SHALL generate SFace embeddings as 128-dimensional float32 vectors with unit L2 norm. Embeddings from the same face across consecutive frames SHALL vary by no more than 0.15 cosine similarity when temporal smoothing is applied.

#### Scenario: Embedding generation from aligned face
- **WHEN** a valid aligned face image (112x112) is provided to the embedder
- **THEN** a 128-dimensional vector is returned with L2 norm = 1.0

#### Scenario: Temporal smoothing of embeddings
- **WHEN** embeddings are generated across consecutive frames with prev_embedding present
- **THEN** the smoothed embedding is 0.7 * new + 0.3 * previous, re-normalized to unit L2 norm

### Requirement: Face recognition matching shall use cosine similarity threshold
The system SHALL compare embeddings using dot product similarity and accept a match when dot_product >= THRESHOLD (0.6). No match SHALL be returned when the dot product is below threshold.

#### Scenario: Match with known student
- **WHEN** a live embedding is compared against a stored embedding from the same student
- **THEN** the dot product >= 0.6 and the student is identified

#### Scenario: No match with known students
- **WHEN** a live embedding is compared against all stored embeddings
- **THEN** the highest dot product < 0.6 and "unknown" is returned

#### Scenario: Rejection of corrupted embedding
- **WHEN** an embedding vector contains NaN or infinite values
- **THEN** the system returns "no match" without crashing

### Requirement: Face analysis shall compute EAR and MAR for liveness detection
The system SHALL compute Eye Aspect Ratio (EAR) and Mouth Aspect Ratio (MAR) from MediaPipe landmarks. EAR SHALL be calculated from 6 eye landmarks; MAR SHALL be calculated from 13 mouth inner landmarks. Both values SHALL be floating point in range [0, 1].

#### Scenario: EAR computation from left and right eye landmarks
- **WHEN** 6 left eye and 6 right eye landmark coordinates are provided
- **THEN** EAR = (v1 + v2) / (2 * h) where v1 and v2 are vertical eye distances and h is horizontal eye distance, returning a value in [0, 1]

#### Scenario: MAR computation from mouth inner landmarks
- **WHEN** 13 mouth inner landmark coordinates are provided
- **THEN** MAR = vertical_distance / horizontal_distance, returning a value in [0, 1]

#### Scenario: Low EAR indicates potential closed eyes
- **WHEN** EAR < 0.25
- **THEN** the system flags potential eye closure for liveness check

#### Scenario: Low MAR indicates potential closed mouth
- **WHEN** MAR < 0.3
- **THEN** the system flags potential mouth closure for liveness check

### Requirement: Head pose shall be estimated with correct 3D-2D correspondences
The system SHALL estimate head pose (pitch, yaw, roll) using solvePnP with correct 3D model points matched to 2D image landmarks. The LEFT_EYE_OUTER landmark (index 133) SHALL correspond to the left eye left corner model point, and RIGHT_EYE_OUTER (index 362) to the right eye right corner model point.

#### Scenario: Pitch estimation when head tilted up
- **WHEN** the nose landmark moves upward relative to the eyes
- **THEN** pitch positive value (upward tilt) is returned, with yaw and roll computed from the rotation matrix decomposition

#### Scenario: Yaw estimation when head turned sideways
- **WHEN** the left eye corner has significantly different x-coordinate from the right eye corner
- **THEN** yaw value reflects the rotation angle, in range [-180, 180] degrees

#### Scenario: Roll estimation when head tilted sideways
- **WHEN** the left and right eye corners have similar y-coordinates but different x-coordinates
- **THEN** roll value reflects the tilt angle, in range [-90, 90] degrees

## MODIFIED Requirements

_(no existing capabilities to modify - this is a new foundation)

---