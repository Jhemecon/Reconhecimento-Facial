# Spec Delta

## Purpose

Defines how the API authenticates clients, permits browser cross-origin access, limits request volume, and validates uploaded images.

## ADDED Requirements

### Requirement: Protected endpoints shall require a valid API key
The system SHALL require a valid API key on every data endpoint, including student management, face registration, recognition, attendance, reports, settings, and access history. Requests with a missing or invalid key SHALL be rejected with HTTP 403.

#### Scenario: Valid key
- **WHEN** a request includes the configured API key
- **THEN** the request is processed normally

#### Scenario: Missing or invalid key
- **WHEN** a request omits the key or sends a different value
- **THEN** the system returns HTTP 403 and does not read or modify data

#### Scenario: Health check is public
- **WHEN** a client requests the health endpoint without a key
- **THEN** the system returns the health status

### Requirement: CORS preflight shall not require an API key
The system SHALL allow cross-origin preflight requests from configured origins without an API key, so browsers can send authenticated requests. Only configured origins SHALL receive CORS approval.

#### Scenario: Preflight from an allowed origin
- **WHEN** a browser sends an OPTIONS preflight from an allowed origin
- **THEN** the system responds successfully with the allowed methods and headers

#### Scenario: Request from a disallowed origin
- **WHEN** a browser sends a request from an origin that is not configured
- **THEN** the system does not grant cross-origin access

### Requirement: Request rate shall be limited per client
The system SHALL limit the number of requests a single client may make within a fixed time window and SHALL return HTTP 429 when the limit is exceeded. The counter SHALL reflect all recent requests from that client, not only the latest one.

#### Scenario: Requests within the limit
- **WHEN** a client sends fewer requests than the limit within the window
- **THEN** all requests are processed

#### Scenario: Limit exceeded
- **WHEN** a client sends more requests than the limit within the window
- **THEN** the excess requests receive HTTP 429 until the window resets

### Requirement: Uploaded images shall be validated
The system SHALL accept only JPEG and PNG uploads, SHALL reject files larger than 5 MB, and SHALL reject content that cannot be decoded as an image.

#### Scenario: Valid image
- **WHEN** a JPEG or PNG image within the size limit is uploaded
- **THEN** the system decodes and processes it

#### Scenario: Unsupported content type
- **WHEN** a file with another content type is uploaded
- **THEN** the system returns HTTP 400

#### Scenario: Oversized file
- **WHEN** an upload exceeds 5 MB
- **THEN** the system returns HTTP 400 without processing the image

#### Scenario: Undecodable image
- **WHEN** the uploaded bytes cannot be decoded as an image
- **THEN** the system returns HTTP 400 with a clear error
