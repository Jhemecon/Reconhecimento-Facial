# Spec Delta

## MODIFIED Requirements

### Requirement: Face recognition matching shall use cosine similarity threshold
The system SHALL compare embeddings using dot product similarity, SHALL select the candidate with the highest score among all registered embeddings, and SHALL accept a match only when that best score is greater than or equal to the configured THRESHOLD. The threshold SHALL default to 0.6 and SHALL be changeable through the settings API. No match SHALL be returned when the best score is below the threshold.

#### Scenario: Match with known student
- **WHEN** a live embedding is compared against a stored embedding from the same student
- **THEN** the dot product >= the configured threshold and the student is identified

#### Scenario: Best candidate wins regardless of database order
- **WHEN** a live embedding is compared against several registered students and more than one score meets the threshold
- **THEN** the student with the highest score is returned, even if a lower-scoring student appears first in the database

#### Scenario: No match with known students
- **WHEN** a live embedding is compared against all stored embeddings
- **THEN** the highest dot product is below the threshold and "unknown" is returned along with that best score

#### Scenario: Rejection of corrupted embedding
- **WHEN** an embedding vector contains NaN, infinite, or zero-norm values
- **THEN** the system returns "no match" without crashing

#### Scenario: Threshold is configurable
- **WHEN** an administrator changes the threshold through the settings API
- **THEN** subsequent recognition decisions use the new value

### Requirement: Face analysis shall compute EAR and MAR for liveness detection
The system SHALL compute Eye Aspect Ratio (EAR) and Mouth Aspect Ratio (MAR) from the complete set of MediaPipe landmarks. EAR SHALL be calculated from 6 eye landmarks per eye; MAR SHALL be calculated from mouth landmarks. Both values SHALL be floating point. A closed eye (EAR below 0.25) SHALL block recognition. A closed mouth SHALL NOT by itself block recognition; MAR SHALL be reported for diagnostics and MAY support an explicit challenge.

#### Scenario: EAR computation from left and right eye landmarks
- **WHEN** the full landmark set with 6 left eye and 6 right eye coordinates is provided
- **THEN** EAR = (v1 + v2) / (2 * h) where v1 and v2 are vertical eye distances and h is horizontal eye distance, returning a value in [0, 1]

#### Scenario: MAR computation from mouth inner landmarks
- **WHEN** the full landmark set with mouth inner coordinates is provided
- **THEN** MAR = vertical_distance / horizontal_distance, returning a finite non-negative value

#### Scenario: Low EAR indicates potential closed eyes
- **WHEN** EAR is below 0.25
- **THEN** the system flags potential eye closure for the liveness check

#### Scenario: Low MAR indicates potential closed mouth
- **WHEN** MAR is below 0.3
- **THEN** the system reports potential mouth closure as diagnostic information without treating it as a block by itself

#### Scenario: Complete landmark set is handled without index errors
- **WHEN** analysis receives the complete landmark collection from the face landmarker
- **THEN** EAR and MAR are computed successfully and recognition continues to the matching stage

#### Scenario: Recognition is blocked when EAR is below threshold
- **WHEN** EAR is below 0.25 during a recognition request
- **THEN** the system blocks recognition and records the reason as a liveness failure

#### Scenario: Closed mouth does not block recognition
- **WHEN** EAR is at or above 0.25 and the mouth is closed
- **THEN** recognition proceeds and MAR is reported without causing a block

## ADDED Requirements

### Requirement: Face registration shall return structured biometric status
The system SHALL generate and store an embedding for a registered student, SHALL update the student's biometric status to `registered`, and SHALL return a structured response containing success, face detection, embedding generation, biometric status, and class. When no valid face is found, the system SHALL leave the status as `pending` or mark it `failed` and return a clear error.

#### Scenario: Successful face registration
- **WHEN** a valid image containing one detectable face is submitted for an existing student
- **THEN** the embedding is stored, the biometric status becomes `registered`, and the response reports success with the student's class

#### Scenario: No face in the registration image
- **WHEN** the submitted image contains no detectable face
- **THEN** the system returns an error explaining that no face was detected and does not store an embedding

#### Scenario: Unknown student
- **WHEN** a face is submitted for a student code that does not exist
- **THEN** the system returns not-found and stores nothing
