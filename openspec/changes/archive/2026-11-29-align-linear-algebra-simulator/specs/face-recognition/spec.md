# Spec Delta

## Purpose

Integrates the linear algebra concepts that underpin the face recognition pipeline into the system's specifications, making the mathematical operations explicit, verifiable, and educational. This change adds requirements for matrix-based image transformations, eigenface dimensionality reduction, and cosine similarity decision making using product inner spaces, while maintaining the existing face recognition and attendance management capabilities.

## ADDED Requirements

### Requirement: Image preprocessing shall be modeled as matrix transformations
The system SHALL model capture, alignment, resizing, and normalization as sequential matrix operations. Each step SHALL be verifiable: alignment is a rotation+translation matrix, resize is a scaling matrix, and normalization is an L2 normalization vector operation.

#### Scenario: Image capture as matrix operation
- **WHEN** a student captures an image via webcam or uploads a photograph
- **THEN** the system models the operation as: (1) resizing to matrix-compatible dimensions, (2) converting to numpy array, (3) applying matrix-based preprocessing steps.

#### Scenario: Alignment as rotation+translation matrix
- **WHEN** facial landmarks are detected (eye corners)
- **THEN** the system computes a rotation matrix M = getRotationMatrix2D(center, angle, 1.0) where angle = arctan2(right_eye_y - left_eye_y, right_eye_x - left_eye_x), followed by a translation to shift the center to (56, 39), and applies warpAffine to produce the aligned output.

#### Scenario: Resize as scaling matrix
- **WHEN** the aligned face needs to be a fixed size for embedding
- **THEN** the system applies cv2.warpAffine with target dimensions (112, 112), modeling this as a scaling+translation matrix operation.

#### Scenario: Normalization as L2 normalization
- **WHEN** the face embedding vector is generated
- **THEN** the system computes emb / np.linalg.norm(emb), modeling this as L2 normalization of a 128-dimensional vector, producing a unit vector with cosine similarity compatibility.

### Requirement: Eigenface-based dimensionality reduction shall use diagonalization
The system SHALL support optional eigenface-style dimensionality reduction via characteristic polynomial, eigenvalue extraction, and eigenvector selection. The covariance matrix of a set of face embeddings SHALL be diagonalized to principal components, and embeddings may be projected onto the first k components.

#### Scenario: Covariance matrix computation from embeddings
- **WHEN** a set of 128-dimensional face embeddings is collected
- **THEN** the system computes the covariance matrix C = (1/n) * X^T X where X is the centered data matrix, and C is a 128×128 symmetric matrix.

#### Scenario: Characteristic polynomial and eigenvalues
- **WHEN** the covariance matrix C is available
- **THEN** the system solves the characteristic polynomial det(C - λI) = 0 to extract eigenvalues λ₁ ≥ λ₂ ≥ ... ≥ λ₁₂₈, representing the variance explained by each principal component.

#### Scenario: Eigenvector extraction (eigenfaces)
- **WHEN** eigenvalues are computed
- **THEN** the system extracts corresponding eigenvectors v₁, v₂, ..., v₁₂₈, where each eigenvector represents a direction of maximum variance in face space (an "eigenface").

#### Scenario: Projection onto principal components
- **WHEN** embeddings are projected onto the first k eigenvectors
- **THEN** the reduced representation is z = V_k^T (e - μ) where V_k are the first k eigenvectors, e is the original embedding, and μ is the mean face vector.

### Requirement: Cosine similarity decision making via product inner space
The system SHALL compare face embeddings using cosine similarity, which is equivalent to the dot product of L2-normalized vectors in an inner product space. The recognition decision SHALL be: accept match when dot_product(e₁, e₂) ≥ threshold, where the threshold is configurable (default 0.6).

#### Scenario: Cosine similarity computation
- **WHEN** two L2-normalized 128-dimensional embeddings are available
- **THEN** the system computes similarity = e₁ · e₂ = Σ(e₁ᵢ × e₂ᵢ) for i = 1..128, returning a value in [−1, 1].

#### Scenario: Recognition match decision
- **WHEN** a live embedding is compared against stored embeddings
- **THEN** the system returns the highest dot product score and accepts a match when score ≥ threshold (default 0.6); otherwise returns "unknown".

#### Scenario: Threshold configuration
- **WHEN** an administrator adjusts the similarity threshold via the settings screen
- **THEN** the system updates the decision boundary dynamically, affecting all subsequent recognition comparisons without requiring a backend restart.

#### Scenario: Similarity score reporting
- **WHEN** a recognition attempt is made (authorized or blocked)
- **THEN** the system reports the exact cosine similarity score alongside the authorization decision, enabling analysis and tuning.

### Requirement: Liveness detection using inner product space properties
The system SHALL compute Eye Aspect Ratio (EAR) and Mouth Aspect Ratio (MAR) using geometric formulas derived from facial landmark coordinates, and SHALL reject recognition when EAR < 0.25 or MAR < 0.3, indicating potential closed eyes or mouth (non-live spoof).

#### Scenario: EAR computation from eye landmarks
- **WHEN** 6 left eye and 6 right eye landmark coordinates are provided
- **THEN** EAR = (v1 + v2) / (2 × h) where v1 and v2 are vertical eye distances between consecutive landmarks, and h is the horizontal eye distance, returning a float in [0, 1].

#### Scenario: MAR computation from mouth landmarks
- **WHEN** 13 mouth inner landmark coordinates are provided
- **THEN** MAR = vertical_distance / horizontal_distance between mouth inner landmarks, returning a float in [0, 1].

#### Scenario: Liveness-based rejection
- **WHEN** a recognition request is processed
- **THEN** the system first checks EAR and MAR; if EAR < 0.25 or MAR < 0.3, the request is rejected with error "Falha na verificação de vida: olhos ou boca fechados detectados" without proceeding to embedding comparison.

### Requirement: Access attempts shall be logged for both authorized and blocked recognitions
The system SHALL record every recognition attempt, whether authorized or blocked, storing timestamp, student code (or "Desconhecido"), status (`authorized`/`blocked`), reason for decision, and cosine similarity score.

#### Scenario: Authorized access attempt logging
- **WHEN** a recognition matches a known student and access is granted
- **THEN** the system inserts an access_attempt record with student_code, timestamp, status='authorized', reason='match', and similarity_score.

#### Scenario: Blocked access attempt logging
- **WHEN** a recognition does not match any known student or fails liveness check
- **THEN** the system inserts an access_attempt record with student_code='Desconhecido' or the matched student code, timestamp, status='blocked', reason (e.g., 'no_face', 'below_threshold', 'liveness_failure'), and similarity_score.

#### Scenario: Access attempt query by date range and status
- **WHEN** a report requests access attempts filtered by date range and status
- **THEN** the system returns all records within the date range matching the specified status, including student code, timestamp, status, reason, and score.

## MODIFIED Requirements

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

### Requirement: Attendance report shall filter by date range and optional class_id
The system SHALL support generating attendance reports filtered by start date, end date, and optional class_id. The report SHALL include student code, name, and their entry/exit timestamps within the date range.

#### Scenario: Report for single date, no class filter
- **WHEN** a report is requested for date "2024-01-15" with no class_id filter
- **THEN** the report includes all students with attendance on that date, showing entry and exit timestamps

#### Scenario: Report with class_id filter
- **WHEN** a report is requested for date "2024-01-15" with class_id "Ciência da Computação"
- **THEN** the report includes only students in that class with attendance on that date

#### Scenario: Report for date range
- **WHEN** a report is requested for date range "2024-01-01" to "2024-01-31"
- **THEN** the report includes all attendance records within that range, grouped by student

### Requirement: Student records shall have unique code, name, and optional class_id
The system SHALL ensure that student `code` is UNIQUE across the database. The `name` field SHALL not be empty. The `class_id` field MAY be empty or reference a valid class identifier.

#### Scenario: Adding a new student with valid data
- **WHEN** a student is registered with a unique code, non-empty name, and optional class_id
- **THEN** the student record is inserted with auto-incremented id, and code has a UNIQUE constraint

#### Scenario: Adding a student with duplicate code
- **WHEN** a student attempts to register with a code that already exists
- **THEN** the insert fails with an integrity error, and no duplicate row is created

#### Scenario: Adding a student with empty name
- **WHEN** a student is registered with an empty name
- **THEN** the insert fails validation, and no student record is created