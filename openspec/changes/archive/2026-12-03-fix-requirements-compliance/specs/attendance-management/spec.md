# Spec Delta

## MODIFIED Requirements

### Requirement: Attendance shall have cooldown between entry and exit for same student
The system SHALL prevent recording an 'entry' within 30 seconds of a prior 'entry' or an 'exit' within 30 seconds of a prior 'exit' for the same student. Transitions between different types (entry then exit, exit then entry) SHALL be accepted regardless of elapsed time. The cooldown SHALL be evaluated against the most recent attendance record's timestamp and SHALL apply equally to manual marking and recognition-triggered marking.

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

#### Scenario: Recognition-triggered marking obeys the same cooldown
- **WHEN** a recognized student already has a same-type attendance record within the cooldown window
- **THEN** the system does not create a duplicate attendance record

### Requirement: Attendance report shall filter by date range and optional class_id
The system SHALL support generating attendance reports filtered by a start date, an end date, and an optional class_id. Dates SHALL be inclusive. When no date range is supplied, the report SHALL default to the current day. The report SHALL include student code, name, biometric status, and entry/exit timestamps within the range.

#### Scenario: Report for single date, no class filter
- **WHEN** a report is requested for date "2024-01-15" with no class_id filter
- **THEN** the report includes all students with attendance on that date, showing entry and exit timestamps

#### Scenario: Report with class_id filter
- **WHEN** a report is requested for date "2024-01-15" with class_id "Ciência da Computação"
- **THEN** the report includes only students in that class with attendance on that date

#### Scenario: Report for date range
- **WHEN** a report is requested for start date "2024-01-01" and end date "2024-01-31"
- **THEN** the report includes all attendance records within that inclusive range, grouped by student

#### Scenario: Default range
- **WHEN** a report is requested without start or end date
- **THEN** the report covers the current day

## ADDED Requirements

### Requirement: Recognition shall not duplicate attendance records
When recognition identifies a student and attempts to mark attendance, the system SHALL apply the same-type cooldown before inserting a record. A successful recognition SHALL still return an authorized result even when the attendance insert is skipped because of the cooldown.

#### Scenario: Repeated recognition within cooldown
- **WHEN** a student is recognized twice within 30 seconds and both attempts would mark entry
- **THEN** the first attempt inserts an entry and the second returns authorized without inserting another entry

#### Scenario: Recognition after a valid transition
- **WHEN** a student is recognized and the most recent record is the opposite type
- **THEN** the system inserts the new attendance record for the current type
