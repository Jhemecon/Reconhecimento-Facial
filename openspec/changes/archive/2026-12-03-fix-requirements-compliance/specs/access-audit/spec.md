# Spec Delta

## Purpose

Records every access attempt and exposes it for auditing, so administrators can review authorized and blocked recognitions with reason, similarity score, and timestamp.

## ADDED Requirements

### Requirement: Every recognition attempt shall be recorded
The system SHALL persist one access-attempt record for every recognition request, including the timestamp, identified student when available, status (`authorized` or `blocked`), reason, and similarity score. Attempts with no identified student SHALL be stored with an unknown identity marker.

#### Scenario: Authorized recognition is recorded
- **WHEN** a recognition request matches a registered student above the threshold
- **THEN** an access-attempt row is stored with status `authorized`, the student reference, reason `match`, and the similarity score

#### Scenario: Blocked recognition is recorded
- **WHEN** a recognition request is blocked because no face was found, liveness failed, or similarity was below the threshold
- **THEN** an access-attempt row is stored with status `blocked`, reason identifying the cause, and score `0.0` when no match exists

#### Scenario: Unknown identity is recorded
- **WHEN** a blocked attempt cannot be associated with a student
- **THEN** the record uses the unknown identity marker and a null student reference

### Requirement: Access attempts shall be queryable for auditing
The system SHALL expose access-attempt records through an authenticated API with optional filters by status, student code, and date, returning newest records first with pagination.

#### Scenario: List recent attempts
- **WHEN** an administrator requests access attempts without filters
- **THEN** the system returns the most recent attempts first with timestamp, student code, status, reason, and similarity score

#### Scenario: Filter by status
- **WHEN** an administrator requests only blocked attempts
- **THEN** the system returns only records whose status is `blocked`

#### Scenario: Filter by student
- **WHEN** an administrator requests attempts for a specific student code
- **THEN** the system returns only records associated with that student

#### Scenario: Pagination
- **WHEN** more records exist than the requested page size
- **THEN** the system returns the requested page and enough metadata to request the next page

### Requirement: Access attempts shall be immutable
The system SHALL NOT update or delete an access-attempt record after it is written. Corrections SHALL be represented by new records.

#### Scenario: Attempt history remains stable
- **WHEN** new recognitions occur for a student who already has attempts
- **THEN** previously stored attempts remain unchanged and the new attempts are appended
