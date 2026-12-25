# Development Roadmap — DICOM Workstation Inspector

**Current status:** Phases 0–10 have recorded completion reports. Phase 11 (CLI
Toolkit) is implemented in the working tree; it has not been released. Phase 12
(full GUI wiring and cross-platform work) is planned and has not started.

**Reading this roadmap:** Most of this file is the original phase-by-phase proposal
and its exit criteria, retained as a historical record. Phase specifications,
sample output, command syntax, defaults and exit codes below are design intent and
are not present-tense guarantees. Some details changed during implementation
(notably the CLI receiver's default `0.0.0.0` bind, the experimental printer
handlers, and Pillow's current optional `imaging` constraint `>=11,<14`). The
[README](../README.md), [CHANGELOG](../CHANGELOG.md) and
[security and privacy notes](SECURITY_AND_PRIVACY.md) are authoritative for what
the working tree does and does not do. "Done" in the historical table records a
past phase completion report; it does not mean every original vision item exists.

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
| 7     | DICOM networking                   | Done        |
| 8     | Virtual DICOM printer              | Done (scaffold only; see Phase 8 note) |
| 9     | Image Factory                      | Done        |
| 10    | Release preparation                | Done        |
| 11    | CLI Toolkit                        | In Progress (working tree, unreleased) |
| 12    | Full GUI wiring and cross-platform | Planned     |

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

**Phase 7 completion report:** Implemented `pynetdicom`-based Verification SCU/SCP (`networking/verification.py`) and Storage SCU/SCP (`networking/storage_service.py`) with content-hash-addressed safe storage (`networking/storage.py`) and a `NetworkConfig` dataclass defaulting to `127.0.0.1`. Localhost C-ECHO and C-STORE interoperability tests pass (`test_networking.py`). Size limits, conservative defaults and no auto-start are enforced. Full public-network deployment hardening remains outside this desktop tool's scope.

**Current implementation note:** the library `NetworkConfig` default remains
loopback, but the CLI `receive` subcommand defaults to `--host 0.0.0.0` and has no
allowlist or TLS. "Safe" storage means the selected filename is a content hash, not
encryption or de-identification. The CLI sends caller-selected files, not only
synthetic fixtures. Use an explicitly chosen interface and authorized endpoints.

---

## Phase 8 — Virtual DICOM Printer — DONE

**Goal:** Simulate a DICOM printer that can receive print jobs from compatible modalities or workstations.

**Phase 8 completion report:** Implemented `VirtualPrinter` SCP (`printer/service.py`) handling N-CREATE, N-SET and N-ACTION for `Printer`, `BasicFilmSession`, `BasicFilmBox` and `BasicGrayscaleImageBox` SOP Classes via `pynetdicom`. Qt-free `FilmSession`/`FilmBox`/`ImageBox` state models live in `printer/models.py`. `start_printer_scp` starts a non-blocking server on a `NetworkConfig` address. Unsupported N-ACTION types return `0x0123`. Tests in `test_printer.py` verify film-session and film-box construction. Full localhost print-job interoperability and film rendering remain future work.

**Current implementation correction:** "implemented" here means a protocol
scaffold, not a functional virtual film printer. N-CREATE returns UIDs and retains
limited session/state objects. N-SET unconditionally acknowledges without storing or
validating the supplied values. N-ACTION acknowledges only ActionTypeID `1` and has
no rendering effect. There is no image compositing, film rendering, stored print job
or Print SCU. The current `receive --mode printer` is an experimental listener for
exercising these replies, not a product to diagnose production printing.

---

## Phase 9 — Image Factory — DONE

**Goal:** Generate valid DICOM test objects from ordinary images and synthetic test patterns.

**Phase 9 completion report:** Implemented `make_secondary_capture(pixels)` in `factory/secondary_capture.py`, accepting a NumPy `uint8` array of shape `(rows, columns)` for grayscale or `(rows, columns, 3)` for RGB and returning a valid `FileDataset` with correct File Meta Information, SOP Class UID, pixel attributes and synthetic patient identifiers. Tests in `test_factory.py` verify grayscale and RGB photometric interpretation. PNG/JPEG import via Pillow, synthetic test patterns and integration with Storage SCU remain future work.

**Current implementation note:** the later working-tree CLI and factory cover
grayscale/RGB synthetic Secondary Capture, Pillow-backed PNG/JPEG `convert` to
8-bit grayscale/RGB (with synthetic defaults and optional scaling), and a
`send --size WxH` grayscale ramp. They do not add compressed transfer-syntax
support, anonymization or a complete rendering/print pipeline. User-selected test
images can still be identifiable.

---

## Phase 10 — Release Preparation — DONE

**Goal:** Prepare a stable, documented release without publishing automatically.

**Phase 10 completion report:** README updated to reflect all implemented phases; CHANGELOG updated; documentation reviewed for accuracy. No commits, tags, pushes or releases were made automatically.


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

Phases 0–10 have historical completion reports. **Phase 11 (CLI Toolkit) is
implemented in the working tree, unreleased; Phase 12 is planned and has not
started.** Approval is still required before starting subsequent major work.

See the Phase 11 section below for the full scope and exit criteria.

---

## Phase 11 — CLI Toolkit — IMPLEMENTED IN WORKING TREE

The detailed specification below is the original plan for Phase 11, not a complete
description of the delivered implementation. The working tree provides `inspect`,
`convert`, `send` and `receive`, with optional `imaging` and `networking` extras.
Actual options, outputs, failure behavior and limits are documented by command help
and the [README](../README.md). In particular, `send --dry-run` does not transmit
or prove receiver acceptance, and the printer receiver is only an experimental
scaffold. This documentation update did not change any code or make a release.

**Goal:** Give the `dicom-inspector` command a complete, intuitive set of subcommands
covering the four core workflows: receive, send, convert and inspect. Every command
must have comprehensive, self-contained help text. No GUI is required to use any
feature introduced in this phase.

This phase wires the existing library services—networking, validation, imaging,
factory and reports—into a polished command-line interface. No new library
functionality is introduced here; the CLI is the only deliverable.

### 11.1 Command surface

All subcommands live under the single `dicom-inspector` entry point. The existing
`check` command is preserved unchanged.

```
dicom-inspector --help
dicom-inspector --version
dicom-inspector check

dicom-inspector receive  [OPTIONS]
dicom-inspector send     [OPTIONS] TARGET FILE_OR_PATTERN
dicom-inspector convert  [OPTIONS] IMAGE_FILE
dicom-inspector inspect  [OPTIONS] DICOM_FILE
```

### 11.2 `receive` — DICOM Storage / Printer SCP

Start a local DICOM receiver (Storage SCP or Print Management SCP) and display
live status on the terminal.

**Behaviour:**

- On startup, print a clear connection summary:
  ```
  DICOM Receiver active
    Listening on : 0.0.0.0:11112   (or the configured interface)
    AE Title     : DICOM_INSPECTOR
    Mode         : storage          (or: printer)
    Storage dir  : ./received/
    Max file size: 256 MB
    Storage quota: 1 GB
  Press Ctrl-C to stop.
  ```
- For each received object, print a one-line summary immediately on arrival:
  ```
  [14:03:22]  RECEIVED  CT Image Storage  1.2.840...  512x512  16-bit  from 192.168.1.5
  ```
- Then print a compact validation summary (profile auto-selected from SOP Class UID):
  ```
               Validation: ct profile — 2 warnings, 0 errors
               WARNING  CT-IMAGE-002  Missing Slice Thickness (0050,0088)
               WARNING  BASE-DA-001   Study Date empty (0008,0020)
  ```
- If the file is not valid DICOM, print an explicit error line instead.
- On Ctrl-C, print a session summary (files received, errors, total bytes).

**Options:**

| Option | Default | Description |
|---|---|---|
| `--port PORT` | `11112` | TCP port to listen on |
| `--host HOST` | `0.0.0.0` | Interface to bind (use `127.0.0.1` for localhost-only) |
| `--ae-title AE` | `DICOM_INSPECTOR` | Local AE Title (1–16 chars) |
| `--storage-dir DIR` | `./received` | Directory for stored objects |
| `--max-file-size MB` | `256` | Reject objects larger than this |
| `--quota GB` | `1` | Stop accepting when storage exceeds this |
| `--mode MODE` | `storage` | `storage` or `printer` |
| `--no-validate` | off | Skip validation display on receipt |
| `--profile PROFILE` | auto | Force a validation profile (`base`/`ct`/`mr`/`sc`) |

**Exit codes:** 0 on clean Ctrl-C shutdown; 1 on startup failure (port in use, bad
configuration).

### 11.3 `send` — DICOM Storage SCU

Send one or more DICOM objects to a remote Storage SCP.

**Usage:**
```
dicom-inspector send [OPTIONS] HOST:PORT FILE [FILE ...]
dicom-inspector send [OPTIONS] HOST:PORT --dir FOLDER
dicom-inspector send [OPTIONS] HOST:PORT --size 8x10   # synthetic test object
```

**Behaviour:**

- Resolve the target as `HOST:PORT`; `--ae-title` sets the remote AE Title.
- For each file, print a one-line result:
  ```
  SENT      scan_001.dcm  →  192.168.1.5:11112  status 0x0000  OK
  FAILED    scan_002.dcm  →  192.168.1.5:11112  association refused
  SKIPPED   not_dicom.txt  not a DICOM Part 10 file
  ```
- Print a session summary on completion.
- `--size WxH` generates a synthetic Secondary Capture of the given dimensions
  (e.g. `8x10` inches at 150 dpi) using the image factory and sends it without
  writing a file to disk. Useful for testing a receiver without a real DICOM file.
- `--dir FOLDER` recursively finds all DICOM files in the folder and sends them.

**Options:**

| Option | Default | Description |
|---|---|---|
| `--ae-title AE` | `DICOM_INSPECTOR` | Remote AE Title |
| `--local-ae AE` | `DICOM_INSPECTOR` | Local AE Title |
| `--dir DIR` | — | Recursively send all DICOM files in DIR |
| `--size WxH` | — | Send a synthetic object of this print size (inches) |
| `--dpi DPI` | `150` | Resolution for `--size` synthetic objects |
| `--timeout SEC` | `10` | Association timeout |
| `--dry-run` | off | Validate files and report what would be sent, without sending |

**Exit codes:** 0 if all files sent successfully; 1 if any file failed; 2 on
configuration or connection error.

### 11.4 `convert` — Image to DICOM

Convert a raster image file (PNG, JPEG) to a valid DICOM Secondary Capture Part 10
file.

**Usage:**
```
dicom-inspector convert [OPTIONS] IMAGE_FILE
dicom-inspector convert photo.png --out scan.dcm
dicom-inspector convert photo.jpg --size 8x10 --out print_job.dcm
```

**Behaviour:**

- Read the source image with Pillow.
- Normalise to 8-bit grayscale or 8-bit RGB depending on the source mode and
  `--grayscale` flag.
- If `--size WxH` is given, scale the image to fit the specified print dimensions
  at `--dpi` resolution (default 150 dpi), preserving aspect ratio with white padding.
- Populate all required Secondary Capture DICOM attributes.
- Write a valid Part 10 file with Explicit VR Little Endian transfer syntax.
- Print a one-line confirmation:
  ```
  CONVERTED  photo.png  →  scan.dcm  (512x640, MONOCHROME2, 8-bit, 327 KB)
  ```
- Optionally validate the output and print findings.

**Options:**

| Option | Default | Description |
|---|---|---|
| `--out FILE` | `<source>.dcm` | Output DICOM file path |
| `--size WxH` | — | Scale to print size in inches (e.g. `8x10`) |
| `--dpi DPI` | `150` | Resolution for `--size` scaling |
| `--grayscale` | off | Force grayscale output even for colour sources |
| `--validate` | off | Validate the output and print findings |
| `--patient-name NAME` | `SYNTHETIC^TEST` | Patient Name attribute |
| `--patient-id ID` | `SYNTHETIC-0001` | Patient ID attribute |

**Exit codes:** 0 on success; 1 on read or write error; 2 on unsupported input format.

This command requires the `imaging` extra (`uv sync --extra imaging`) which adds
`Pillow`. It must fail with a clear message if Pillow is not installed.

### 11.5 `inspect` — File inspection and validation

Open a DICOM file and display its metadata, pixel summary and validation findings.

**Usage:**
```
dicom-inspector inspect [OPTIONS] DICOM_FILE
```

**Behaviour:**

- Print a structured summary:
  ```
  File       : scan.dcm  (1.2 MB)
  SOP Class  : CT Image Storage (1.2.840.10008.5.1.4.1.1.2)
  Transfer   : Explicit VR Little Endian
  Patient    : [masked]
  Study Date : 20240315
  Modality   : CT
  Dimensions : 512 x 512  × 1 frame
  Pixel data : 16-bit signed, MONOCHROME2, window 40/400

  Validation (ct profile): 0 errors, 1 warning
    WARNING  CT-IMAGE-002  Missing Slice Thickness
  ```
- `--tags` prints the full flattened metadata table.
- `--group GROUP` limits output to one metadata group (`patient`, `study`, `series`,
  `image`, `equipment`, `acquisition`, `technical`).
- `--no-mask` shows identifier values (opt-in; not exportable).
- `--profile PROFILE` overrides the auto-selected validation profile.
- `--export FORMAT FILE` writes a JSON, CSV or HTML report to FILE.

**Options:**

| Option | Default | Description |
|---|---|---|
| `--tags` | off | Print full metadata table |
| `--group GROUP` | all | Limit metadata to one group |
| `--no-mask` | off | Show identifier values (session-scoped) |
| `--profile PROFILE` | auto | Validation profile (`base`/`ct`/`mr`/`sc`) |
| `--no-validate` | off | Skip validation |
| `--export FORMAT` | — | Export report: `json`, `csv` or `html` |
| `--out FILE` | stdout | Output file for `--export` |

**Exit codes:** 0 if the file is valid DICOM with no errors; 1 if validation errors
are found; 2 if the file cannot be opened as DICOM.

### 11.6 Help design requirements

- Every subcommand must have a `--help` that explains what it does, lists all
  options with defaults, and includes at least two concrete usage examples.
- The top-level `--help` must list all subcommands with a one-line description each.
- Error messages must name the offending option and suggest the correct form.
- No jargon without explanation (e.g. "AE Title" must be followed by a brief
  parenthetical on first use in help text).

### 11.7 New dependency: `imaging` extra

Add a new optional extra `imaging` that pulls in `Pillow>=11,<13`. This is required
only for `convert`. The `networking` extra is required for `receive` and `send`.
The base install (no extras) must still support `inspect` and `check`.

```toml
[project.optional-dependencies]
imaging    = ["Pillow>=11,<13"]
gui        = ["PySide6-Essentials>=6.10,<7"]
networking = ["pynetdicom>=3.0.4,<4"]
```

Update at documentation alignment: the current `pyproject.toml` uses
`imaging = ["Pillow>=11,<14"]`. The original proposed pin above is retained as
historical specification; `pyproject.toml` remains authoritative.

### 11.8 CLI architecture

- All subcommands are implemented as functions in `main.py` or thin modules under
  a new `cli/` package, calling existing library services.
- No business logic lives in the CLI layer. The CLI translates arguments into
  service calls and formats results for the terminal.
- Long-running commands (`receive`, `send` with many files) must handle
  `KeyboardInterrupt` cleanly and print a summary before exiting.
- All terminal output uses `sys.stdout`; errors and warnings use `sys.stderr`.
- Colour output is optional and must degrade gracefully when the terminal does
  not support it (check `sys.stdout.isatty()`).

### 11.9 Testing requirements

- `receive`: start a localhost SCP, send a synthetic object with `send`, verify
  the printed output contains the expected summary lines, verify validation output.
- `send`: send a real file, a `--dir` folder, a `--size` synthetic object; verify
  per-file result lines and session summary; test `--dry-run`.
- `convert`: PNG and JPEG inputs, grayscale and RGB, `--size` scaling, output
  round-trips through the loader and passes the `sc` validation profile.
- `inspect`: valid CT/MR/SC files, a non-DICOM file, `--tags`, `--group`,
  `--export json/csv/html`.
- All commands: missing required arguments, bad option values, missing optional
  dependency (Pillow absent for `convert`, pynetdicom absent for `receive`/`send`).

### 11.10 Exit criteria

- All four subcommands implemented and tested.
- `--help` for every command is accurate and includes examples.
- `convert` fails clearly when Pillow is absent.
- `receive` and `send` fail clearly when pynetdicom is absent.
- Full test suite passes (existing 281 + new CLI tests).
- Ruff and strict mypy pass.
- README updated with CLI usage examples.
- CHANGELOG updated.
- No GUI changes in this phase.

---

## Phase 12 — Full GUI Wiring and Cross-Platform — PLANNED

**Goal:** Wire all Phase 11 CLI capabilities into the PySide6 GUI and ensure the
application runs correctly on macOS, Windows and Linux.

The GUI shell from Phase 6 provides the navigation skeleton. This phase replaces
the placeholder tab pages with real, working views backed by the same library
services used by the CLI.

### 12.1 GUI pages to implement

**Receive page**
- Start/stop Storage SCP or Printer SCP from the GUI.
- Display the same connection summary shown by `receive` in a status panel.
- Live log of received objects with validation summary per object.
- Configurable host, port, AE Title, storage directory, limits.

**Send page**
- File picker and folder picker for source DICOM files.
- Remote host, port and AE Title fields.
- `--size` synthetic object option with dimension picker.
- Per-file progress and result table.
- Session summary.

**Convert page**
- Image file picker (PNG, JPEG).
- Output path picker.
- Size and DPI controls.
- Grayscale toggle.
- Validate-after-convert toggle.
- One-click send after conversion.

**Inspect page**
- File picker.
- Structured metadata tree (grouped, searchable, privacy-masked by default).
- Pixel summary panel.
- Validation findings table with severity colouring.
- Export button (JSON, CSV, HTML).

**Image Preview page**
- Display decoded pixel data for the currently inspected file.
- Window/level sliders.
- Frame selector for multi-frame objects.
- Histogram panel.

**History page**
- Table of past inspection sessions from the SQLite database.
- Per-session findings summary.

**Settings page**
- Default host, port, AE Title, storage directory.
- Default validation profile.
- Privacy masking toggle.
- Log level selector.

### 12.2 Background workers

All long-running operations (receive loop, send batch, convert, validate) must run
in `QThreadPool`/`QRunnable` workers. The UI thread must never block. Workers emit
progress signals; the GUI updates incrementally.

### 12.3 Cross-platform requirements

- macOS (arm64 and x86_64), Windows 10/11, Ubuntu 22.04 LTS.
- File paths use `pathlib.Path` throughout; no hardcoded separators.
- The `networking` and `imaging` extras must install cleanly on all three platforms.
- CI matrix extended to include Windows and Linux runners.
- PySide6 wheel availability confirmed for all target platforms before implementation.

### 12.4 Exit criteria

- All eight GUI pages functional with real data.
- Background workers tested offscreen with pytest-qt.
- No business logic in event handlers.
- Manual smoke test on macOS, Windows and Linux documented in the phase report.
- Full test suite passes on all three platforms.
- Ruff and strict mypy pass.
- README updated with GUI screenshots (synthetic data only).
- CHANGELOG updated.
