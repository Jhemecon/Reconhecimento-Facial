# Spec Delta

## Purpose

Makes the linear-algebra concepts required by the assignment explicit and operational in the facial-recognition pipeline, including matrix transformations, eigenfaces, inner-product similarity, and orthogonal projection.

## ADDED Requirements

### Requirement: Image preprocessing shall be expressed as linear transformations
The pipeline SHALL apply resizing, face alignment, and vector normalization as explicit linear maps. Resizing SHALL be represented by a scaling matrix, alignment by a rotation plus translation matrix, and normalization by division by the L2 norm.

#### Scenario: Resize to the model input size
- **WHEN** a captured image is prepared for the recognizer
- **THEN** it is mapped to the required input dimensions by a scaling transformation

#### Scenario: Align using eye positions
- **WHEN** two eye-corner landmarks are available
- **THEN** a rotation and translation matrix aligns the eyes horizontally and centers the face in the output image

#### Scenario: Normalize a feature vector
- **WHEN** a feature vector has a non-zero norm
- **THEN** it is divided by its L2 norm and the result has unit length

### Requirement: The system shall extract eigenfaces by diagonalization
The system SHALL build a centered data matrix from face images or embeddings, compute its covariance or Gram matrix, obtain eigenvalues and eigenvectors, and retain the top-k components ordered by descending eigenvalue. The implementation SHALL document the characteristic polynomial and diagonalization interpretation.

#### Scenario: Eigen-decomposition of a covariance matrix
- **WHEN** a set of at least two centered feature vectors is provided
- **THEN** the system returns real eigenvalues in descending order and orthonormal eigenvectors of the same dimension

#### Scenario: Select top-k components
- **WHEN** the requested number of components is smaller than the number of available eigenvectors
- **THEN** the system returns exactly k eigenvectors associated with the k largest eigenvalues

#### Scenario: Insufficient data
- **WHEN** fewer samples than requested components are available
- **THEN** the system returns the components it can compute without crashing

### Requirement: Faces shall be projected and classified in a reduced space
The system SHALL project a face representation onto the retained eigenfaces and SHALL classify it by comparing the projected representation with registered projections using a distance or inner-product rule.

#### Scenario: Projection onto eigenfaces
- **WHEN** a face representation and k eigenfaces are available
- **THEN** the system returns a k-dimensional coefficient vector

#### Scenario: Classification of a known face
- **WHEN** a projected face is closest to a registered projection within the acceptance criterion
- **THEN** the system identifies the corresponding student

#### Scenario: Classification of an unknown face
- **WHEN** a projected face is not close enough to any registered projection
- **THEN** the system reports an unknown face instead of forcing a match

### Requirement: Recognition shall use inner-product similarity
The system SHALL compare normalized face representations using an inner product (cosine similarity) and SHALL accept a match only when the best score is greater than or equal to the configured threshold.

#### Scenario: Best match above threshold
- **WHEN** multiple registered students are compared and the highest score meets the threshold
- **THEN** the student with the highest score is returned, regardless of database order

#### Scenario: All scores below threshold
- **WHEN** every registered comparison scores below the threshold
- **THEN** the system returns no match and records the best score as the attempt score

#### Scenario: Degenerate vector
- **WHEN** a representation contains NaN, infinite, or zero-norm values
- **THEN** the system rejects it as invalid without crashing

### Requirement: Orthogonal projection shall support noise reduction
The system SHALL provide an orthogonal projection of a face representation onto the retained subspace and a reconstruction from the projected coefficients, so noise and discarded components can be removed and visualized.

#### Scenario: Reconstruct from k components
- **WHEN** a face is projected onto k eigenfaces and reconstructed
- **THEN** the reconstruction contains only the retained components and can be displayed

#### Scenario: Orthogonalize a basis
- **WHEN** a set of linearly independent vectors is provided
- **THEN** the Gram-Schmidt process returns an orthonormal basis spanning the same subspace

#### Scenario: Projection is idempotent
- **WHEN** an already projected vector is projected again onto the same subspace
- **THEN** the result is unchanged within numerical tolerance

### Requirement: Kernel, image, and change of basis shall be demonstrated
The system SHALL document and demonstrate, with executable examples, the kernel and image of the linear transformations used in preprocessing and the effect of changing basis between the pixel space and the eigenface space.

#### Scenario: Kernel of a transformation
- **WHEN** a transformation maps a non-zero vector to zero
- **THEN** the example identifies that vector as belonging to the kernel

#### Scenario: Image of a transformation
- **WHEN** a transformation is applied to basis vectors
- **THEN** the example shows the span of the results as the image

#### Scenario: Change of basis
- **WHEN** a representation is converted between pixel coordinates and eigenface coefficients
- **THEN** the example shows the change-of-basis matrix and the recovered representation
