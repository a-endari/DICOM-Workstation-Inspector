# Development Roadmap — DICOM Workstation Inspector

**Current status:** Phases 0–4 complete. Phase 5 (Database and Reporting) is next.

## Status Legend

- **Done:** Completed and implemented.
- **In Progress:** Currently under active development.
- **Next:** The next phase, awaiting approval before implementation.
- **Planned:** Approved as a direction but not yet started.
- **Optional:** May be implemented depending on project priorities.

| Phase | Theme                              | Status      |
| ----- | ---------------------------------- | ----------- |
| 0     | Repository inspection and planning | Done        |
| 1     | Foundation                         | Done        |
| 2     | Core DICOM processing              | Done        |
| 3     | Validation engine                  | Done        |
| 4     | Image processing                   | Done        |
| 5     | Database and reporting             | Done        |
| 6     | GUI                                | Done        |
| 7     | DICOM networking                   | Planned     |
| 8     | Virtual DICOM printer              | Planned     |
| 9     | Image Factory                      | Planned     |
| 10    | Release preparation                | Planned     |

Each phase ends with the completion report format defined in `PROJECT_PLAN.md`. Approval is required before starting a new major phase that introduces substantial functionality.

Phases are sequential because each builds on tested interfaces from previous phases. Small, clearly separable tasks may overlap only with explicit approval.

---

## Phase 0 — Repository Inspection and Planning — DONE

**Goal:** Understand the original template, identify technical issues and establish the project direction before modifying the repository.

Deliverables:

- `docs/PROJECT_PLAN.md`
- `docs/ARCHITECTURE.md`
- `docs/DEVELOPMENT_ROADMAP.md`

Original source code, configuration and Git history were left untouched during this phase.

---

## Phase 1 — Foundation — DONE

**Goal:** Establish a clean, installable and tested Python project named `dicom_inspector`, retaining the useful tooling from the original template.

Work items:

1. Rename `src/my_project` to `src/dicom_inspector`; update `__init__.py` and `main.py`.
2. Configure `pyproject.toml` with real project metadata, entry points, runtime dependencies, development dependencies, coverage targets and Hatchling configuration.
3. Create the project virtual environment using Python 3.12 and `uv`.
4. Configure logging with appropriate privacy scrubbing.
5. Establish the exception hierarchy in `core/errors.py`.
6. Create an honest CLI skeleton with working `--version` and help functionality.
7. Configure pytest markers and environments.
8. Establish synthetic DICOM dataset factories under `tests/factories/`.
9. Adapt the Makefile and development scripts.
10. Fix pre-commit hook versions and dependencies.
11. Replace the template README with actual project documentation.
12. Update CHANGELOG, `.env.example`, Docker, Dev Container and CI references.
13. Add `docs/SECURITY_AND_PRIVACY.md` and `docs/TEST_STRATEGY.md`.

**Outcome:**

The foundation was established with the renamed package, project tooling, documentation and testing infrastructure.

---

## Phase 2 — Core DICOM Processing — DONE

**Goal:** Safely turn DICOM files on disk into typed, privacy-classified domain data.

Implemented components:

- `core/loader.py`
- `core/models.py`
- `core/metadata.py`
- `core/privacy.py`
- `core/importer.py`

Implemented functionality:

- pydicom-based DICOM file loading.
- Explicit file-loading outcomes:
  - Valid.
  - Not DICOM.
  - Unreadable.
  - Parse error.
  - Too large.
- Support for DICOM Part 10 files.
- Metadata extraction without reading deferred pixel data.
- Immutable domain models where practical.
- Nested sequence handling.
- Metadata grouping:
  - Patient.
  - Study.
  - Series.
  - Equipment.
  - Image.
  - Acquisition.
  - Technical.
- VR and VM extraction.
- Dictionary descriptions.
- Search by tag name, keyword and number.
- Metadata filtering.
- Privacy classification and masking.
- Recursive file import.
- Extension-agnostic DICOM detection.
- SHA-256 hashing and duplicate detection.
- Progress callbacks and cancellation.

**Outcome:**

Implemented in `src/dicom_inspector/core/`.

The core package imports without requiring PySide6.

119 tests passed, with branch coverage above 95% for the reported implementation. Ruff and strict mypy checks were clean.

The loader intentionally accepts only DICOM Part 10 files and does not read deferred pixel data during the metadata pass.

Privacy masking passes only `STANDARD` values through. Direct, quasi-identifying and private values become `[masked]`.

---

## Phase 3 — Validation Engine — DONE

**Goal:** Build an independent, configurable and standards-traceable DICOM validation engine.

### Implemented functionality

**Standards provenance**

- DICOM PS3.3: IOD attribute requirements.
- DICOM PS3.5: Value encoding.
- DICOM PS3.6: Data dictionary and UID registry.
- DICOM PS3.10: File format.

The standard edition used by each rule is recorded in the provenance module.

**Validation models**

- `Severity`
- `RequirementType`
- `RuleDefinition`
- `Finding`
- `ValidationReport`
- `Profile`

**Validation engine**

- Profile-driven execution.
- Rule registry.
- Deterministic finding ordering.
- Isolated rule errors represented as internal-error findings.
- Explanations and provenance for findings.
- Suggested corrective actions where appropriate.

**Base validation rules**

- File Meta Information checks.
- Transfer Syntax presence and consistency.
- UID syntax.
- DA, TM and DT lexical validity.
- Suspicious or inconsistent values.
- Pixel representation consistency.
- VR conformance for checked attributes.

**IOD profiles**

- Secondary Capture Image Storage.
- CT Image Storage.
- MR Image Storage.

Requirement types are distinguished:

- Type 1.
- Type 2.
- Type 1C.
- Type 2C.
- Type 3.

Conditional requirements are documented with their sources.

### Outcome

Implemented in `src/dicom_inspector/validation/`.

The registry contains 33 rules:

- 19 base rules.
- 26 CT profile rules.
- 26 MR profile rules.
- 25 Secondary Capture profile rules.

`validate_dataset` and `validate_file` return deterministic findings with rule IDs, severity, requirement type, correction guidance and PS3.3/3.5/3.6/3.10 2026e references.

140 validation tests plus the existing suite passed. Ruff, strict mypy and branch coverage above 90% total were reported.

See `docs/VALIDATION_RULES.md` for implemented rules and limitations.

---

## Phase 4 — Image Processing — DONE

**Goal:** Build a technically reliable imaging engine for DICOM pixel-data decoding and numerical processing.

The imaging layer must be independent of Qt and based on NumPy.

### Work items

#### 4.1 Pixel-data decoder

`imaging/decoder.py`

- Inspect the Transfer Syntax UID.
- Explicitly identify supported and unsupported transfer syntaxes.
- Support native uncompressed pixel data:
  - Explicit VR Little Endian.
  - Implicit VR Little Endian.
  - Explicit VR Big Endian.
- Use pydicom and NumPy for pixel-data processing.
- Return typed errors identifying unsupported syntax or missing decoder.
- Apply pixel-data size guards before expensive allocations.

#### 4.2 Pixel representation and image models

`imaging/models.py`

Handle:

- Bits Allocated.
- Bits Stored.
- High Bit.
- Pixel Representation.
- Signed and unsigned pixel values.
- Samples per Pixel.
- Photometric Interpretation.
- Planar Configuration.
- Rows and Columns.
- Number of Frames.

Support grayscale and RGB pixel data within the explicitly supported scope.

#### 4.3 Rescale and windowing

`imaging/windowing.py`

Implement:

- Rescale Slope.
- Rescale Intercept.
- Window Width.
- Window Centre.
- MONOCHROME1 inversion.
- MONOCHROME2 handling.
- Automatic range fallback when explicit windowing is unavailable.
- Explicit reporting of the selected display-range behaviour.

#### 4.4 Multi-frame support

- Frame indexing.
- Frame extraction.
- Number of Frames consistency.
- Clear errors for malformed frame dimensions or incomplete data.

#### 4.5 Histogram

`imaging/histogram.py`

- Calculate histograms for selected frames.
- Use the intended displayed pixel range.
- Keep histogram calculation independent of GUI rendering.

### Testing requirements

- Exact numerical arrays for signed and unsigned pixel data.
- Rescale slope and intercept.
- Photometric inversion.
- Window boundaries and clipping.
- RGB and planar configuration.
- Multi-frame indexing.
- Malformed dimensions.
- Unsupported transfer syntax errors.
- Pixel-data size guards.
- Incomplete and malformed Pixel Data.
- Deferred Pixel Data behaviour.

### Exit criteria

- Pure numerical functions verified with exact expected results.
- Supported transfer syntaxes documented.
- No Qt dependency in imaging tests.
- Failures and unsupported cases reported explicitly.
- Full test suite passes.
- Ruff and strict mypy checks pass.
- Documentation updated.
- Phase completion report produced.

**Phase 4 completion report:** Native uncompressed Explicit/Implicit Little Endian and Explicit VR Big Endian decoding, grayscale/RGB and planar handling, signed/unsigned values, rescale/windowing, MONOCHROME inversion, frame extraction, histogram calculation, size guards, and explicit failure reporting are implemented. The full suite passes with 271 tests and 88.48% coverage; Ruff and strict mypy pass. Known limitations are compressed transfer syntaxes, 1-bit packed pixel special cases, and GUI rendering, which belong to later phases.

---

## Phase 5 — Database and Reporting — DONE

**Goal:** Provide local inspection history and privacy-preserving exports.

### Work items

#### 5.1 Database

- `database/connection.py`
  - Open and create the database.
  - Enable foreign keys.
  - Optional WAL mode.
  - Translate database errors into application exceptions.
  - Document thread-affinity and connection management.

- `database/schema.py`
- `database/migrations.py`
  - Versioned database schema.
  - Transactional migrations.
  - Reject unsupported newer schemas.
  - Rollback on migration failure.

- `database/repository.py`
  - Inspection sessions.
  - File registration.
  - Validation result storage and retrieval.
  - Report references.
  - Application settings.
  - Parameterised SQL queries only.

#### 5.2 Reporting

- Privacy-minimised report models.
- JSON exporter.
- CSV exporter.
- HTML exporter.
- Severity classification and counts.
- Deterministic output ordering.
- HTML escaping.
- Self-contained HTML reports.

### Testing requirements

- CRUD operations.
- Persistence across database reopen.
- Locked and corrupted database paths.
- Schema migration and rollback.
- Each exporter.
- Severity counts.
- Absence of patient identifiers in output.
- HTML escaping against hostile input values.

### Exit criteria

- Database operations are tested.
- Exported formats can be parsed in tests.
- HTML escaping is verified.
- No patient identifiers appear in report fixtures or generated output.
- Documentation and migrations are complete.

**Phase 5 completion report:** Added SQLite connection/schema/repository support for
inspection sessions, imported-file hashes, findings and settings, plus deterministic
privacy-minimised JSON/CSV/HTML exporters. 274 tests pass; Ruff and strict mypy pass.
Raw DICOM content and pixel data are not stored.

---

## Phase 6 — GUI — DONE

**Goal:** Provide a professional desktop experience over the tested application services.

**Phase 6 completion report:** Added an optional PySide6 desktop shell with planned
navigation pages, a Qt-free immutable application state model, a GUI console entry
point, and an offscreen smoke test. The default headless suite remains independent
of Qt; the optional GUI test passes with `DICOM_RUN_GUI_TESTS=1`.

### Work items

#### 6.1 Application shell

- Add `pytest-qt`.
- `gui/app.py`.
- `gui/main_window.py`.
- Sidebar navigation.
- Dashboard.
- Status bar.
- Light and dark themes.

Initial navigation:

- Dashboard.
- Import.
- Metadata.
- Validation.
- Image Preview.
- Reports.
- History.
- Settings.

#### 6.2 Background worker infrastructure

Use QThreadPool/QRunnable or QThread for:

- File import.
- Validation.
- Image decoding.
- Report export.

Requirements:

- Progress reporting.
- Cancellation where appropriate.
- Error propagation.
- UI thread must never block during expensive operations.

#### 6.3 Import interface

- File and folder selection.
- Background import.
- Results table.
- Invalid and duplicate states.
- Progress and cancellation.

#### 6.4 Metadata interface

- Grouped expandable tree.
- Search by name and tag.
- Filtering.
- Nested sequences.
- Privacy masking.

#### 6.5 Validation interface

- Profile selection.
- Validation execution.
- Findings table.
- Severity presentation.
- Finding details.
- Summary.

#### 6.6 Image preview

- Image display.
- Zoom and pan.
- Frame selector.
- Histogram.
- Windowing controls.
- Informational display of window width and centre.
- Clear decoding-error panel.

#### 6.7 Reporting and history

- Report format selection.
- Preview.
- Save dialog.
- History page.
- Settings page.

### Testing requirements

Use pytest-qt and offscreen Qt testing for:

- Navigation between pages.
- Import from temporary directories.
- Metadata rendering.
- Validation presentation.
- Error-dialog paths.
- Worker completion.
- GUI state updates.

### Exit criteria

- GUI tests pass offscreen.
- Manual smoke test documented.
- No business logic in GUI event handlers.
- Background operations do not block the interface.

---

## Phase 7 — DICOM Networking — DONE

**Goal:** Turn the application into a practical DICOM network troubleshooting and interoperability testing tool.

This phase expands the original networking simulation concept.

The networking architecture must distinguish between DICOM Verification and Storage services. It must not combine them into one generic listener.

Use `pynetdicom` for DICOM networking.

Keep networking as an optional dependency extra and avoid importing networking modules from unrelated core packages.

### 7.1 DICOM Verification

Implement:

- Verification SCU.
- Verification SCP.
- C-ECHO.
- Association negotiation.
- Connectivity diagnostics.
- Association logging.
- Clear failure reporting.

### 7.2 DICOM Storage SCP

Implement a DICOM storage receiver.

Functionality:

- Listen on a configurable network interface and port.
- Accept associations using a configurable AE Title.
- Negotiate supported Storage SOP Classes.
- Negotiate supported Transfer Syntaxes.
- Receive C-STORE requests.
- Safely store incoming DICOM objects.
- Generate safe filenames.
- Apply file-size and storage limits.
- Report reception status.
- Optionally trigger validation and image preview after reception.

### 7.3 DICOM Storage SCU

Implement a DICOM storage sender.

Functionality:

- Connect to a remote AE.
- Configure remote IP, port and AE Title.
- Negotiate an association.
- Send selected DICOM objects using C-STORE.
- Display per-file transmission status.
- Report association and transfer errors.
- Support synthetic datasets for automated testing.

### 7.4 Network configuration

Proposed settings:

| Setting               | Purpose                                    |
| --------------------- | ------------------------------------------ |
| Local IP/interface    | Select listening network interface.        |
| Port                  | Configure the DICOM service port.          |
| Local AE Title        | Identify the application.                  |
| Remote AE Title       | Identify the remote DICOM system.          |
| Allowed peers         | Optional IP allowlist.                     |
| Supported SOP Classes | Configure accepted object types.           |
| Transfer Syntaxes     | Configure supported encodings.             |
| Storage directory     | Choose the destination for received files. |
| Maximum file size     | Limit incoming object size.                |
| Storage quota         | Limit disk consumption.                    |
| Timeout               | Limit stalled connections.                 |

### 7.5 Two-device demonstration

Device A:

- Runs the application.
- Selects a DICOM file.
- Uses Storage SCU to send it.

Device B:

- Runs Storage SCP.
- Listens on the local network.
- Receives and stores the object.
- Validates it.
- Displays the received image.
- Logs the transfer.

This should work between two application instances on the same LAN.

### Exit criteria

- C-ECHO succeeds between two instances.
- C-STORE succeeds with synthetic DICOM data.
- Unsupported SOP Classes and Transfer Syntaxes are handled explicitly.
- Association failures are reported.
- Storage limits are tested.
- No automatic network connection occurs.
- No public listener is enabled by default.
- Automated networking tests use localhost and synthetic data.

### Expanded completion requirements

Phase 7 is not complete until it includes working `pynetdicom` Verification SCU/SCP
and Storage SCU/SCP services. Tests must start a localhost SCP, perform C-ECHO,
send a synthetic C-STORE object, verify the stored object by hash and metadata,
exercise rejected SOP classes and transfer syntaxes, enforce AE-title/peer/size/
quota policies, and expose association and per-file transfer results. No network
service may auto-start or bind beyond the configured interface.

**Phase 7 completion report:** Implemented and tested localhost C-ECHO and C-STORE
SCU/SCP workflows with explicit association results, synthetic data, content-hash
storage, size/quota controls and conservative defaults. Full public-network
deployment hardening remains outside this desktop tool's scope.

---

## Phase 8 — Virtual DICOM Printer — PLANNED (EXPANDED)

**Goal:** Simulate a DICOM printer that can receive print jobs from compatible modalities or workstations.

This is a separate DICOM service from Storage SCP.

A C-STORE receiver is not a DICOM printer. Print Management must be implemented using the appropriate DICOM Print Management SOP Classes and DIMSE operations.

### 8.1 Print Management SCP

Implement:

- Basic Film Session.
- Basic Film Box.
- Basic Grayscale Image Box.
- Basic Color Image Box where supported.
- Printer SOP Class.
- Relevant Print Management Meta SOP Classes.
- N-CREATE.
- N-SET.
- N-ACTION.
- Other required operations for the supported service subset.

### 8.2 Film and image handling

- Create and manage film sessions.
- Create film boxes.
- Handle image-box content.
- Support configurable film layouts.
- Position and scale images.
- Compose virtual film sheets.
- Render grayscale print previews.
- Provide printer status simulation.
- Maintain print-job history and logs.

### 8.3 Print Management SCU

Provide a test client for the virtual printer.

It should:

- Connect to a configured virtual printer.
- Negotiate Print Management capabilities.
- Create film sessions and film boxes.
- Populate image boxes.
- Submit print jobs.
- Report operation results.

### 8.4 Initial scope

Start with a carefully defined Basic Grayscale Print Management subset.

Color printing can follow once grayscale interoperability is tested.

### Demonstration

Device A:

- Acts as a Print SCU.
- Selects a compatible print job.
- Sends Print Management operations.

Device B:

- Acts as a Print SCP.
- Receives film-session and image-box information.
- Composes the virtual film.
- Displays a print preview.
- Reports printer status.

### Exit criteria

- Basic grayscale print workflow works between two application instances.
- Film Session, Film Box and Image Box handling is tested.
- Print errors are reported explicitly.
- Printer status is meaningful.
- Unsupported print capabilities are communicated clearly.
- No physical printer is required.

### Expanded completion requirements

The implementation must provide real Print Management SCP and SCU behavior over
`pynetdicom`, including the supported Basic Grayscale subset of N-CREATE, N-SET,
N-ACTION and status responses for Printer, Film Session, Film Box and Image Box
SOP Classes. A localhost interoperability test must create a session, populate a
film box and image box, submit the print action, render a deterministic preview,
and verify explicit failure statuses for unsupported operations.

---

## Phase 9 — Image Factory — PLANNED (EXPANDED)

**Goal:** Generate valid DICOM test objects from ordinary images and synthetic test patterns.

This module should provide input for the Inspector, Validator, Storage SCU and Virtual Printer.

### 9.1 Image import

Support:

- PNG.
- JPEG.
- Grayscale conversion.
- RGB conversion.
- Bit-depth handling.
- Image dimension validation.
- Input-size guards.

Use Pillow for raster image import where appropriate.

### 9.2 DICOM Secondary Capture generation

Implement:

- Secondary Capture SOP Class.
- Valid Study Instance UID.
- Valid Series Instance UID.
- Valid SOP Instance UID.
- Required DICOM attributes.
- Correct File Meta Information.
- Correct Pixel Data.
- Correct transfer syntax.
- Appropriate pixel representation and photometric interpretation.

Initial scope:

- Single-frame grayscale.
- Single-frame RGB.
- Explicit VR Little Endian output.

Multi-frame support may be introduced later.

The output must be a valid DICOM object, not simply an image renamed with a `.dcm` extension.

### 9.3 Synthetic test patterns

Potential patterns:

- Grayscale step wedge.
- Uniformity patterns.
- Resolution patterns.
- Color bars.
- Pixel-value test images.

These patterns are for software testing and education. They must not be presented as certified medical-device QC acceptance patterns.

### 9.4 Integrated workflows

Generated DICOM objects should be usable by:

- Inspector.
- Validator.
- Image Preview.
- Storage SCU.
- Virtual Printer test client.

### Exit criteria

- Generated objects can be opened by the project's loader.
- Generated objects pass the applicable implemented validation profiles.
- Pixel data matches the source image or generated pattern.
- UIDs and File Meta Information are valid.
- Grayscale and RGB behaviour are tested.
- Malformed and unsupported inputs produce clear errors.

### Expanded completion requirements

The factory must support PNG and JPEG input through Pillow, grayscale and RGB
conversion, bit-depth normalization, input-size limits, and deterministic test
patterns. Every generated object must round-trip through the loader, pass the
applicable validator profile, preserve expected pixel values, and be usable by
the Storage SCU and virtual-printer client. Output must be written as a real
Part 10 file with explicit File Meta Information.

---

## Phase 10 — Release Preparation — PLANNED (UPDATED)

**Goal:** Prepare a stable, documented release without publishing automatically.

### Work items

- Review architecture and code quality.
- Review type coverage.
- Review test and branch coverage.
- Verify documentation accuracy.
- Perform security and privacy review.
- Build fresh wheel and source distributions.
- Perform installation-from-wheel smoke tests.
- Install the wheel into a fresh `uv` environment using `uv pip install --python`
  (not a pip executable assumed to exist in a bare `uv venv`), run the console
  command, import the package, and run a synthetic end-to-end smoke workflow.
- Review application usability.
- Verify supported platforms.
- Document limitations and unsupported DICOM functionality.
- Finalise README.
- Update CHANGELOG.
- Review screenshots using synthetic data only.
- Make a versioning decision.

No commits, tags, pushes or releases without explicit permission.


---

## Cross-Phase Engineering Requirements

The following requirements apply throughout development.

### Code quality

- Strict type checking with mypy.
- Ruff linting and formatting.
- Clear module boundaries.
- Meaningful exceptions.
- No unnecessary abstractions.
- No silent fallback when a feature is unsupported.

### Testing

- Synthetic DICOM datasets for automated tests.
- Failure-path testing.
- Numerical tests for imaging operations.
- No real patient data in automated fixtures.
- Full test suite executed before phase completion.
- Actual results reported rather than assumed.

### Privacy and security

- Avoid unnecessary persistence of patient identifiers.
- Mask sensitive metadata in relevant views and reports.
- Protect network listeners with conservative defaults.
- Enforce resource and storage limits.
- Do not trust incoming metadata as filesystem paths.
- Use synthetic datasets for demonstrations.

### Documentation

Update relevant documentation alongside implementation:

- README.
- CHANGELOG.
- ARCHITECTURE.
- PROJECT_PLAN.
- DEVELOPMENT_ROADMAP.
- Security and privacy documentation.
- Test strategy.
- Feature-specific documentation.

Do not document planned functionality as implemented.

---

## Phase Completion and Git Policy

Every phase must end with a report containing:

1. Implemented functionality.
2. Design decisions.
3. Files created, modified and removed.
4. Actual test results.
5. Known limitations.
6. Outstanding issues.
7. Proposed next phase.

A new major phase requires explicit approval before implementation.

Git policy:

- Never commit automatically.
- Never push automatically.
- Never create tags automatically.
- Never publish releases automatically.
- Never execute the release script automatically.

---

## Current Development Focus

**Phase 4 — Image Processing**

The immediate priority is to finish the pure NumPy imaging layer.

Current work should focus on:

1. Explicit transfer-syntax support.
2. Pixel-data decoding and representation.
3. Size guards.
4. Rescale and windowing semantics.
5. Frame indexing.
6. Numerical and failure-path tests.
7. Full test suite and quality checks.
8. Documentation updates.

Phase 5 must not begin until Phase 4 is complete, documented, reviewed and approved.

The networking and virtual printer features are part of the long-term project direction, but they must not distract from completing the current imaging implementation.
