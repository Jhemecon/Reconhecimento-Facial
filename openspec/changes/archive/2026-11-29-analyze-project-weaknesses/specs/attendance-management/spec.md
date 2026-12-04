# Spec Delta

## Purpose

Manages student registration, attendance marking with entry/exit cooldown, and historical reporting for a face-based attendance system, replacing ad-hoc database operations with integrity-constrained schemas.

## ADDED Requirements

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

### Requirement: Embedding records shall be linked to valid students via foreign key
The system SHALL enforce that every embedding's `student_id` references an existing student's `id`. Embeddings with invalid student_id SHALL be rejected at insert time.

#### Scenario: Inserting embedding for existing student
- **WHEN** an embedding is inserted with a student_id that matches an existing student
- **THEN** the embedding record is accepted and linked via foreign key

#### Scenario: Inserting embedding for non-existent student
- **WHEN** an embedding is inserted with a student_id that does not exist in the students table
- **THEN** the insert fails with a foreign key violation, and no embedding record is created

### Requirement: Attendance records shall be linked to valid students via foreign key
The system SHALL enforce that every attendance record's `student_id` references an existing student's `id`. Attendance with invalid student_id SHALL be rejected at insert time.

#### Scenario: Marking attendance for existing student
- **WHEN** attendance is recorded for a student_id that matches an existing student
- **THEN** the attendance record is inserted with the student reference valid

#### Scenario: Marking attendance for non-existent student
- **WHEN** attendance is attempted for a student_id that does not exist
- **THEN** the insert fails with a foreign key violation, and no attendance record is created

### Requirement: Attendance type shall be constrained to 'entry' or 'exit'
The system SHALL enforce that the `type` column in the attendance table only accepts the values 'entry' or 'exit'. Any other value SHALL be rejected at insert time.

#### Scenario: Recording entry attendance
- **WHEN** a student checks in with type='entry'
- **THEN** the attendance record is inserted successfully

#### Scenario: Recording exit attendance
- **WHEN** a student checks out with type='exit'
- **THEN** the attendance record is inserted successfully

#### Scenario: Recording invalid attendance type
- **WHEN** an attempt is made to insert attendance with type='unknown' or any value other than 'entry' or 'exit'
- **THEN** the insert fails with a check constraint violation

### Requirement: Attendance shall have cooldown between entry and exit for same student
The system SHALL prevent recording an 'entry' within 30 seconds of a prior 'entry' or an 'exit' within 30 seconds of a prior 'exit' for the same student. The cooldown SHALL be evaluated against the most recent attendance record's timestamp.

#### Scenario: Entry after previous entry within 30 seconds
- **WHEN** a student attempts entry and their most recent prior record is an 'entry' within the last 30 seconds
- **THEN** the system rejects the new entry and returns a cooldown violation error

#### Scenario: Entry after previous exit within 30 seconds
- **WHEN** a student attempts entry and their most recent prior record is an 'exit' within the last 30 seconds
- **THEN** the entry is accepted (transition from exit to entry)

#### Scenario: Exit after previous exit within 30 seconds
- **WHEN** a student attempts exit and their most recent prior record is an 'exit' within the last 30 seconds
- **THEN** the system rejects the new exit and returns a cooldown violation error

#### Scenario: Exit after previous entry within 30 seconds
- **WHEN** a student attempts exit and their most recent prior record is an 'entry' within the last 30 seconds
- **THEN** the exit is accepted (transition from entry to exit)

### Requirement: Student search by code or name shall use case-insensitive matching
The system SHALL support searching students by code or name using case-insensitive comparison. The SQL query SHALL use ILIKE or equivalent for case-insensitive matching.

#### Scenario: Search student by exact code match
- **WHEN** searching for code "A123" and a student with code "a123" exists
- **THEN** the search returns that student (case-insensitive match)

#### Scenario: Search student by partial code match
- **WHEN** searching for code "123" and a student with code "prefix123" exists
- **THEN** the search returns that student (partial case-insensitive match)

#### Scenario: Search student by name (case-insensitive)
- **WHEN** searching for name "João" and a student with name "joão" exists
- **THEN** the search returns that student (case-insensitive match)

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

## MODIFIED Requirements

_(no existing capabilities to modify - this is a new foundation)

---