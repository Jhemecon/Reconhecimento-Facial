# Spec Delta

## Purpose

Provides the required administrative screens and navigation for managing students, capturing faces, reviewing access history, and configuring recognition.

## ADDED Requirements

### Requirement: The console shall expose all required screens
The console SHALL provide navigation to a dashboard, student registration and list, face capture/recognition, access history, and settings. Each navigation entry SHALL open a working view without requiring a page reload.

#### Scenario: Navigate to every screen
- **WHEN** an administrator selects any navigation entry
- **THEN** the corresponding view renders and the browser URL fragment reflects the selected screen

#### Scenario: Settings view is reachable
- **WHEN** an administrator selects the settings entry
- **THEN** the settings view renders instead of raising a script error

### Requirement: The dashboard shall display live metrics
The dashboard SHALL show the total number of registered students, the number of authorized and blocked attempts for the current day, and the average similarity of authorized attempts. Values SHALL come from backend data, not hard-coded placeholders.

#### Scenario: Dashboard reflects stored data
- **WHEN** the dashboard loads and the backend has students and attempts
- **THEN** the displayed totals match the backend counts for the current day

#### Scenario: Empty state
- **WHEN** no students or attempts exist
- **THEN** the dashboard displays zero values without errors

### Requirement: The student list shall show biometric status
The student list SHALL show each student's code, name, class, and biometric status (`registered`, `pending`, or `failed`), and SHALL offer an action to register or update that student's face.

#### Scenario: Student with registered face
- **WHEN** a student has a stored embedding
- **THEN** the list shows the student as registered

#### Scenario: Student without a face
- **WHEN** a student has no stored embedding
- **THEN** the list shows the student as pending and offers a face-registration action

### Requirement: The recognition screen shall support camera and photo input
The recognition screen SHALL allow recognition from a live camera snapshot or an uploaded photograph, SHALL send the selected image to the recognition API, and SHALL display an explicit authorized or blocked result with reason and similarity score.

#### Scenario: Authorized recognition from a photo
- **WHEN** an administrator uploads a photograph of a registered student and submits it
- **THEN** the screen displays an authorized result with the student's name and similarity score

#### Scenario: Blocked recognition
- **WHEN** the recognition API returns a blocked result
- **THEN** the screen displays a blocked result with the reason and no attendance confirmation

#### Scenario: Camera capture
- **WHEN** the camera is active and the administrator triggers capture
- **THEN** the current video frame is submitted to the recognition API

### Requirement: The history screen shall display stored attempts
The history screen SHALL load access attempts from the backend and display timestamp, student code or unknown identity, status, reason, and similarity score. Search SHALL filter by student code or name case-insensitively.

#### Scenario: History loads persisted attempts
- **WHEN** the history screen opens
- **THEN** it displays attempts previously stored by the backend, including blocked attempts

#### Scenario: Search filters history
- **WHEN** an administrator types a partial name or code in the search field
- **THEN** only matching rows remain visible

### Requirement: The settings screen shall configure recognition behavior
The settings screen SHALL display the current similarity threshold and SHALL persist changes through the settings API. It SHALL also allow toggling the display of mathematical details.

#### Scenario: Update threshold
- **WHEN** an administrator changes the threshold and saves
- **THEN** the settings API stores the new value and subsequent recognition decisions use it

#### Scenario: Invalid threshold
- **WHEN** a threshold outside the range 0.0 to 1.0 is submitted
- **THEN** the API rejects the value and the screen reports the validation error

#### Scenario: Toggle math details
- **WHEN** an administrator toggles mathematical details
- **THEN** the preference is stored and the recognition view shows or hides eigenvalues and scores accordingly
