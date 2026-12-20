
# Project Plan — DICOM Workstation Inspector

**Status:** Phases 1–4 complete; Phase 5 (Database and Reporting) is next. Later phases remain planned.

Section 2 preserves the original Phase 0 baseline as a historical record. It does not describe the current project state. The README and CHANGELOG are the authoritative sources for implemented functionality and project history.

---

## 1. Purpose

A desktop application for inspecting, validating, visualising and reporting on DICOM medical imaging files, serving education, technical QA and development.

The project also aims to provide practical DICOM interoperability and troubleshooting tools, including network communication testing, virtual printer simulation and image-to-DICOM conversion.

It is **not** a diagnostic workstation, certified clinical software or a compliance-certification tool.

The long-term vision is a practical DICOM engineering toolkit combining four capabilities:

1. **Inspector:** Examine DICOM files and their contents.
2. **Validator:** Identify structural, metadata and pixel-data problems.
3. **Network Simulator:** Simulate DICOM communication, storage receivers and printers.
4. **Image Factory:** Generate and convert images into valid DICOM test objects.

The intended audience includes medical imaging engineers, biomedical technicians, DICOM developers and technical QA personnel.

## 2. Baseline: Original Project State

Inspected on 2026-12-19.

This section is retained as a historical record of the original template before implementation. The Git repository was initialised on `main` with no commits at that time; every file was untracked and constituted the original baseline.

| Area | Original baseline finding |
|---|---|
| Package | `src/my_project` with `__init__.py` (`__version__ = "0.1.0"`) and `main.py` (`greet` + `main` printing a greeting). |
| Tests | `tests/test_main.py` — 4 trivial tests for `greet`/`main`. |
| Packaging | Hatchling; project name, URLs and keywords still template (`python-template`); script `python-template = my_project.main:main`; `dependencies = []`. |
| Dev dependencies | `pytest`, `pytest-cov`, `mypy`, `ruff`, `pre-commit` declared twice: `[project.optional-dependencies].dev` and deprecated `[tool.uv].dev-dependencies`. `build` missing although the build script uses `python -m build`. |
| Quality config | Ruff (E, W, F, I, B, C4, UP, N, S, ANN; line 88), mypy strict on `src`, coverage `source = ["src"]`, `fail_under = 80`, pytest strict markers and per-file test ignores. |
| Tooling drift | `.pre-commit-config.yaml` pins older Ruff (v0.4.10) and mypy (v1.10.0) than declared minimums; pre-commit mypy hook has no `additional_dependencies`. `Makefile` `load` uses `python3`; help text says "Modern Python Project". |
| Scripts | `lint.sh` (ruff check, ruff format --check, mypy), `build.sh` (`python -m build`), `release.sh` (version bump, commit, tag and push). |
| Docs | `README.md` was the full template manual; `CHANGELOG.md` contained template history; `docs/` was empty (`.gitkeep`); `LICENSE` MIT. |
| Infrastructure | Docker multi-stage build on `python:3.14-slim`, non-root `appuser`, Compose app + test profile, `.devcontainer/` Python 3.13 image. |
| CI | `ci.yml`: lint job (Ruff, mypy) + test matrix Python 3.12/3.13 with coverage. Other workflows: Docker, release, CodeQL, Dependabot and issue/PR templates. |
| Local environment | macOS arm64; Python 3.15.0 default, Python 3.12.4 and 3.14.7 also installed; uv 0.13.8; no `.venv` at baseline. |

The historical baseline must not be used to infer current installed dependencies, current file contents or current test results.

## 3. What Is Preserved and Reused

- `src/` layout, `tests/`, `scripts/`, `docs/`, `.github/` and `.devcontainer/`.
- Hatchling build backend.
- Ruff, strict mypy, pytest and coverage configuration.
- Makefile command surface.
- Lint, build and release scripts, adapted to the real package.
- MIT licence.
- README as the single project overview.
- CHANGELOG updated as each phase is completed.
- Existing issue and PR templates.

No automatic Git commits, pushes, tags or releases.

## 4. Architectural Principles

The project should remain modular. Imaging, validation, networking, printing and GUI functionality must not become one large collection of interdependent classes.

### 4.1 Separation of responsibilities

- **Core:** Common models, configuration, exceptions and utilities.
- **Imaging:** Pixel-data decoding and numerical processing.
- **Validation:** Rules, profiles and findings.
- **Networking:** DICOM association management and DIMSE services.
- **Printing:** DICOM Print Management services and film rendering.
- **Image Factory:** Creation and conversion of synthetic DICOM objects.
- **Database:** Local history and application settings.
- **Reports:** Exportable inspection and validation results.
- **GUI:** Presentation and user interaction.

### 4.2 Technical principles

- Explicit transfer-syntax support.
- No silent assumptions about pixel-data interpretation.
- Clear distinction between unsupported features and invalid data.
- Strict size and resource limits.
- Synthetic data for development and demonstrations.
- Privacy-first handling of DICOM metadata.
- No automatic modification of original DICOM files.
- Testable service layers independent of the GUI.
- Explicit documentation of supported functionality and limitations.

## 5. Scope by Module

| Module | Planned functionality | Explicit non-goals and limitations |
|---|---|---|
| 1. File management | Open single files; recursive folder import; worker threads; extension-agnostic DICOM detection; SHA-256 deduplication; per-file status; session grouping; size and safety limits. | No cloud storage, initial DICOMDIR media import or automatic file organisation. |
| 2. Metadata inspector | Structured metadata tree/table; tag search; filtering; nested sequences; VR, VM, name, description and value; privacy masking. | No complete private-tag dictionary. Private tags are identified with their raw tag. |
| 3. Validation engine | Rule/profile registry; structural and lexical checks; selected IOD profiles; provenance; explicit requirement types. | No claim of complete conformance; no IHE profiles; no automatic correction. |
| 4. Image preview | Native uncompressed grayscale/RGB; MONOCHROME1/2; signed/unsigned data; rescale; window width/centre; zoom; histogram; multi-frame navigation; metadata panel. | Compressed syntax support only where installed decoders support it. Not for diagnosis. |
| 5. Database/history | SQLite with versioned migrations; sessions; imported-file records; hashes; validation summaries/findings; settings; report references. | No storage of pixel data or raw DICOM files in the database. |
| 6. Reports | JSON, CSV and HTML from privacy-minimised models; preview before export; severity distinction. | No PDF in the first release; no signatures. |
| 7. GUI | Sidebar navigation; modern styling; light/dark themes; background workers; progress and error reporting; keyboard accessibility. | Desktop only. |
| 8. DICOM networking | Verification SCU/SCP; Storage SCU/SCP; C-ECHO and C-STORE communication; configurable network settings. | No uncontrolled public listener or clinical deployment. |
| 9. Virtual DICOM printer | Print Management SCP/SCU simulation; film sessions; film boxes; image boxes; virtual print preview. | No physical printer driver or clinical hard-copy certification. |
| 10. Image Factory | PNG/JPEG import; DICOM Secondary Capture generation; synthetic test patterns. | Not a replacement for modality acquisition software. |

## 6. Proposed Dependency Set

Versions below represent proposed constraints, not verified compatibility guarantees. Actual versions must be tested and recorded in the lock file.

| Dependency | Role | Proposed constraint |
|---|---|---|
| `pydicom` | Runtime: DICOM parsing and writing | `>=3.0.2,<4` |
| `numpy` | Runtime: pixel-data processing | `>=2.0,<3` |
| `PySide6-Essentials` | Runtime: desktop GUI | `>=6.10,<7` |
| `pynetdicom` | Optional networking extra | `>=3.0.4,<4` |
| `Pillow` | Image Factory, introduced when needed | `>=11,<13` |
| `pytest` | Development testing | `>=9.1.1` |
| `pytest-cov` | Development coverage | `>=7.1.0` |
| `mypy` | Development typing | `>=2.3.0` |
| `ruff` | Development linting and formatting | `>=0.16.0` |
| `pre-commit` | Development hooks | `>=4.6.1` |
| `build` | Development package building | `>=1.2` |
| `pytest-qt` | GUI testing, introduced in GUI phase | `>=4.5` |

Deliberately not included:

- SQLAlchemy: standard-library `sqlite3` is sufficient.
- pandas/matplotlib: not required for the initial tables and histograms.
- Cloud and telemetry SDKs.
- Additional image-processing libraries without a concrete requirement.

`pynetdicom` should remain an optional networking dependency until the networking phase is approved and implemented.

Pillow should be added when Image Factory implementation begins, not prematurely.

## 7. Implementation Roadmap

The project is currently in **Phase 4**. Phases 1–3 are complete. All phases from Phase 5 onward remain planned.

### Phase 1: Foundation

**Status: COMPLETE**

- Replace template identifiers.
- Establish the real package structure.
- Configure packaging and dependencies.
- Adapt development scripts and CI.
- Establish documentation and project conventions.
- Add security and privacy documentation.
- Establish synthetic test-data infrastructure.

### Phase 2: Core DICOM Handling

**Status: COMPLETE**

- Implement the agreed core DICOM handling functionality.
- Establish common data models and parsing infrastructure.
- Add error handling and automated tests.
- Maintain separation between core functionality and future application layers.

### Phase 3: Initial Application and Infrastructure

**Status: COMPLETE — COMMITTED**

- Complete the agreed initial implementation.
- Establish the initial imaging module structure.
- Maintain strict typing and code-quality standards.
- Establish testable separation between application components.
- Preserve the existing project architecture.

### Phase 4: Imaging Engine

**Status: COMPLETE — COMMITTED**

**Objective:** Build a reliable, pure NumPy imaging layer with explicit pixel-data semantics and predictable behaviour.

Planned functionality:

- Explicit transfer-syntax support.
- Pixel-data decoding.
- Pixel representation and bit-depth handling.
- Signed and unsigned pixel data.
- Grayscale and RGB support.
- Rescale slope and intercept.
- Window width and window centre.
- MONOCHROME1 and MONOCHROME2 handling.
- Frame indexing and multi-frame support.
- Input-size and resource guards.
- Predictable error reporting.

Testing requirements:

- Synthetic DICOM datasets.
- Numerical tests for pixel transformations.
- Signed/unsigned edge cases.
- Windowing and clipping tests.
- Frame indexing.
- RGB behaviour.
- Invalid and incomplete pixel data.
- Deferred pixel-data behaviour.
- Unsupported transfer syntaxes.
- Input-size guard behaviour.

The imaging layer must not depend on Qt. GUI-specific rendering belongs in a separate layer.

**Phase 4 completion results:**

1. Core imaging behaviour is implemented and documented.
2. Supported transfer syntaxes are explicit.
3. Pixel-data handling is covered by numerical and failure-path tests.
4. The full test suite passes.
5. Ruff and strict mypy checks pass.
6. README, CHANGELOG and relevant architecture documentation are updated.
7. Actual test and quality-check results are reported.
8. 271 tests passed with 88.48% total coverage; Ruff and strict mypy passed.

### Phase 5: Validation Engine

**Status: PLANNED — NOT STARTED**

**Objective:** Build a structured DICOM validation system.

Planned functionality:

- Rule registry.
- Severity levels.
- Requirement types.
- Validation findings with provenance.
- Structural and lexical validation.
- File Meta Information checks.
- Selected IOD profiles.

Initial IOD profiles:

- Secondary Capture.
- CT Image.
- MR Image.

Each validation rule must distinguish between:

- Required attributes.
- Conditional requirements.
- Optional attributes.
- Recommendations.
- Unsupported or unverified requirements.

The validator must not claim complete DICOM conformance.

### Phase 6: Image Presentation and Study Management

**Status: PLANNED — NOT STARTED**

**Objective:** Make the application useful for inspecting DICOM datasets.

Planned functionality:

- Grayscale and RGB image display.
- Window/level interaction.
- Zoom and pan.
- Histogram presentation.
- Multi-frame navigation.
- Metadata panel.
- Basic study and series grouping.
- Background image loading.
- Clear unsupported-transfer-syntax messages.

The application should display images for technical inspection, not diagnosis.

### Phase 7: Local Database and Reporting

**Status: PLANNED — NOT STARTED**

**Objective:** Make inspection and validation results persistent and exportable.

Planned functionality:

- SQLite database.
- Versioned database migrations.
- Inspection sessions.
- Imported-file records.
- SHA-256 hashes.
- Validation summaries and findings.
- Application settings.
- JSON, CSV and HTML reports.
- Privacy-minimised export models.

Raw DICOM files and pixel data should not be stored in SQLite.

### Phase 8: DICOM Networking

**Status: PLANNED — NOT STARTED**

**Objective:** Allow two devices on the same local network to exchange DICOM objects and test connectivity.

This phase introduces two independent DICOM service roles.

#### 8.1 DICOM Verification

Implement:

- Verification SCU.
- Verification SCP.
- C-ECHO.
- Association negotiation.
- Basic connectivity diagnostics.
- Association logs and failure reporting.

#### 8.2 DICOM Storage

Implement:

- Storage SCU.
- Storage SCP.
- C-STORE sending and receiving.
- Supported SOP Class configuration.
- Transfer Syntax negotiation.
- Configurable AE Titles.
- Configurable IP address and port.
- Storage directory management.
- Incoming-object validation.
- Image preview after successful reception.

The receiver should be able to accept DICOM objects from another application instance or a compatible modality/PACS test environment.

#### 8.3 Network configuration

Proposed settings:

| Setting | Purpose |
|---|---|
| Local IP/interface | Select the listening network interface. |
| Port | Configure the DICOM service port. |
| Local AE Title | Identify the receiving application. |
| Remote AE Title | Identify or restrict remote systems. |
| Allowed peers | Optional IP allowlist. |
| Supported SOP Classes | Define accepted object types. |
| Transfer Syntaxes | Define accepted encoding formats. |
| Storage directory | Choose where received objects are stored. |
| Maximum file size | Prevent oversized incoming objects. |
| Storage quota | Limit disk consumption. |
| Timeout | Limit stalled connections. |

The default should be a conservative local-network configuration, not an unrestricted public listener.

### Phase 9: Virtual DICOM Printer

**STATUS: PLANNED — NOT STARTED**

**Objective:** Simulate a DICOM printer so that a compatible modality or workstation can send print jobs to the application.

This is a distinct DICOM service from Storage SCP.

The virtual printer must implement the relevant DICOM Print Management services rather than pretending that a C-STORE receiver is a printer.

Planned functionality:

- Print Management SCP.
- Print Management SCU for testing.
- Basic Film Session.
- Basic Film Box.
- Basic Grayscale Image Box.
- Basic Color Image Box where supported.
- Printer SOP Class support.
- N-CREATE, N-SET, N-ACTION and relevant DIMSE operations.
- Film layout configuration.
- Image placement and scaling.
- Virtual film-sheet rendering.
- Print preview.
- Printer status simulation.
- Print-job logging and error reporting.

The initial version should focus on a carefully defined subset of Basic Grayscale Print Management, followed by color support if implementation and interoperability tests justify it.

**Important distinction:**

| DICOM operation | Purpose |
|---|---|
| C-STORE | Transfers DICOM image objects to a storage service. |
| C-ECHO | Tests DICOM connectivity. |
| Print Management | Sends print-related information and image-box content to a printer service. |

A modality sending an image through C-STORE is not performing a DICOM print job.

### Phase 10: Image Factory

**STATUS: PLANNED — NOT STARTED**

**Objective:** Create valid DICOM test objects from ordinary images and generate synthetic images for testing.

Planned functionality:

- PNG import.
- JPEG import.
- Grayscale conversion.
- RGB conversion.
- Bit-depth handling.
- DICOM Secondary Capture generation.
- Valid Study, Series and SOP Instance UIDs.
- Required DICOM attributes.
- Correct File Meta Information.
- Correct Pixel Data encoding.
- Generated test patterns.

Potential synthetic test patterns:

- Grayscale step wedge.
- Uniformity patterns.
- Resolution patterns.
- Color bars.
- Pixel-value test images.

The output should be a valid DICOM file, not merely an image with a `.dcm` extension.

The first version should support single-frame grayscale and RGB Secondary Capture. Multi-frame support can follow.

### Phase 11: Integrated GUI and Workflow Refinement

**STATUS: PLANNED — NOT STARTED**

**Objective:** Integrate the application into a coherent engineering workstation.

Potential navigation:

```text
DICOM Workstation Inspector
│
├── Inspector
│   ├── Open File
│   ├── Import Folder
│   ├── Metadata
│   └── Image Preview
│
├── Validator
│   ├── Validate File
│   ├── Validation Profiles
│   └── Findings
│
├── Network
│   ├── Verification
│   ├── Storage Receiver
│   ├── Storage Sender
│   └── Network Logs
│
├── Virtual Printer
│   ├── Printer Configuration
│   ├── Print Jobs
│   └── Film Preview
│
├── Image Factory
│   ├── Import Image
│   ├── Generate Test Pattern
│   └── Export DICOM
│
├── History
│
└── Settings
```

The GUI must remain a presentation layer. DICOM processing, networking, validation and printing logic should remain independently testable.

## 8. Proposed Package Architecture

The architecture is expected to evolve as implementation progresses.

```text
src/dicom_inspector/
│
├── core/
│   ├── models.py
│   ├── exceptions.py
│   └── config.py
│
├── imaging/
│   ├── decoder.py
│   ├── models.py
│   ├── windowing.py
│   ├── histogram.py
│   └── frames.py
│
├── validation/
│   ├── engine.py
│   ├── rules/
│   └── profiles/
│
├── networking/
│   ├── association.py
│   ├── verification.py
│   ├── storage_scp.py
│   ├── storage_scu.py
│   └── receiver.py
│
├── printing/
│   ├── print_scp.py
│   ├── print_scu.py
│   ├── film_session.py
│   ├── film_box.py
│   ├── image_box.py
│   ├── renderer.py
│   └── printer_status.py
│
├── image_factory/
│   ├── importer.py
│   ├── converter.py
│   ├── secondary_capture.py
│   └── test_patterns.py
│
├── database/
│
├── reports/
│
└── gui/
```

Not every module needs to exist immediately. Directories and modules should be introduced when their implementation phase begins.

## 9. Two-Device Demonstration Scenario

One of the main demonstrations should involve two computers on the same LAN.

### Device A: Modality Simulator / Sender

- Runs DICOM Workstation Inspector.
- Selects an existing DICOM file or creates one using Image Factory.
- Uses Storage SCU to send an image or Print SCU to send a print job.

### Device B: DICOM Receiver / Virtual Printer

Runs one of two independent services:

**Storage SCP**
- Receives DICOM objects using C-STORE.
- Stores incoming files.
- Validates received objects.
- Displays received images.
- Maintains reception logs.

**Virtual Printer SCP**
- Receives Print Management operations.
- Handles film sessions and film boxes.
- Composes virtual film sheets.
- Displays print previews.
- Reports printer status.

Example configuration (illustrative only):

| Setting | Device B |
|---|---|
| IP | `192.168.1.102` |
| Port | `11112` |
| AE Title | `VIRTUAL_PRINTER` |

Two independent demonstrations:

1. Device A sends a DICOM image using C-STORE to Device B's Storage SCP.
2. Device A sends a print job using Print Management to Device B's Virtual Printer SCP.

These demonstrate two different DICOM workflows, not simply file copying over a network.

## 10. Security and Privacy Requirements

Networking introduces risks that do not exist when simply opening a local file.

Mandatory safeguards:

- No unrestricted network listening by default.
- Configurable interface binding.
- Optional remote-peer allowlist.
- File-size limits.
- Storage quotas.
- Connection timeouts.
- Safe filenames and path handling.
- No trusting incoming metadata as filesystem paths.
- No automatic execution of incoming content.
- Clear separation between accepted objects and validation results.
- No patient identifiers in ordinary application logs.
- Synthetic data for demonstrations and automated tests.

A successful C-STORE response should indicate that the object was accepted and safely stored according to the service's acceptance policy. It must not imply that every optional validation rule passed.

## 11. Open Decisions

The following decisions remain relevant:

1. **Lock file:** Commit `uv.lock` for reproducible builds. Recommended default: yes.
2. **Qt package:** Prefer `PySide6-Essentials` unless a required component needs the full package.
3. **Development dependencies:** Use one authoritative dependency source.
4. **File-path persistence:** Keep absolute path persistence disabled by default; use hash-addressed history.
5. **Networking dependency:** Keep `pynetdicom` optional until Phase 8.
6. **Print Management scope:** Start with Basic Grayscale Print Management before adding color.
7. **Network exposure:** Start with local-network testing and synthetic datasets.
8. **HIS/RIS integration:** Defer HL7, FHIR and workflow integration until the DICOM core is stable.

### HIS/RIS integration clarification

DICOM Storage is the natural first integration target for imaging modalities and PACS.

HIS/RIS workflow integration is a separate concern and may involve HL7, FHIR and DICOM Modality Worklist. It should not be treated as an automatic extension of C-STORE.

## 12. Definition of Done Per Phase

Every phase must satisfy the following:

- Implementation follows the existing architecture.
- Type hints are present.
- Ruff checks and formatting pass.
- Strict mypy checks pass.
- New behaviour has tests, including failure paths.
- The full test suite is executed.
- Actual test results are reported.
- Documentation is updated in the same change.
- No planned feature is described as implemented.
- Limitations and unsupported cases are documented.

A concise phase report must include:

1. Implemented functionality.
2. Design decisions.
3. Files created, modified and removed.
4. Test results.
5. Known limitations.
6. Outstanding issues.
7. Proposed next phase.

No major new phase begins without approval.

Git safety:

- Never commit automatically.
- Never push automatically.
- Never create tags automatically.
- Never execute the release script automatically.

## 13. Current Development Priorities

The immediate priority is **Phase 4: Imaging Engine**.

The project must not begin Phase 5 until Phase 4 has been completed, tested, documented and approved.

Recommended immediate work:

1. Complete the pure NumPy imaging implementation.
2. Establish explicit transfer-syntax support.
3. Verify pixel-data decoding and representation.
4. Implement and test rescale and windowing semantics.
5. Implement frame indexing.
6. Add comprehensive tests, including malformed and incomplete pixel data.
7. Run the complete test suite and quality checks.
8. Update README, CHANGELOG and relevant architecture documentation.
9. Produce the Phase 4 completion report.
10. Request approval before beginning Phase 5.

The long-term networking and virtual printer direction must not distract from the current imaging work.

**Architectural recommendation:** Keep Storage SCP and Print Management SCP as separate services, while reusing shared imaging, validation and rendering components. This gives the project a coherent medical-imaging engineering identity without turning it into an unnecessarily complicated imitation of a PACS.

