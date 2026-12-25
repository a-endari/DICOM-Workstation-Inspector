
# Project Plan — DICOM Workstation Inspector

**Status:** Phases 1–10 historically recorded complete. Phase 11 (CLI Toolkit) is
implemented in the working tree, including its four subcommands; this is not a
release or independent approval. Phase 12 (full GUI wiring and cross-platform
work) has not started and requires explicit approval.

Section 2 preserves the original Phase 0 baseline as a historical record. It does not describe the current project state. The README and CHANGELOG are the authoritative sources for implemented functionality and project history.

---

## 1. Purpose

A desktop application and CLI toolkit for inspecting, validating, visualising and
reporting on DICOM medical imaging files, serving education, technical QA and
development.

The current toolkit provides a network receiver simulator, a storage sender, an
image-to-DICOM converter, a file inspector and Python networking helpers. The
virtual printer is an experimental scaffold only, and the optional desktop GUI is
a placeholder tabbed shell rather than a working workstation. See the
[README](../README.md) for current capabilities and limits.

It is **not** a diagnostic workstation, certified clinical software or a
compliance-certification tool.

The long-term vision is a practical DICOM engineering toolkit combining five
capabilities:

1. **Inspector:** Examine DICOM files and their contents from the CLI or GUI.
2. **Validator:** Identify structural, metadata and pixel-data problems.
3. **Network Simulator:** Simulate DICOM communication, storage receivers and printers.
4. **Image Factory:** Generate and convert images into valid DICOM test objects.
5. **CLI Toolkit:** Drive all of the above from a single, intuitive command-line interface.

The intended audience includes medical imaging engineers, biomedical technicians,
DICOM developers and technical QA personnel.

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
| 7. GUI | Sidebar navigation; modern styling; light/dark themes; background workers; progress and error reporting; keyboard accessibility. | Desktop only; full wiring deferred to Phase 12. |
| 8. DICOM networking | Verification SCU/SCP; Storage SCU/SCP; C-ECHO and C-STORE communication; configurable network settings. | No uncontrolled public listener or clinical deployment. |
| 9. Virtual DICOM printer | Print Management SCP/SCU simulation; film sessions; film boxes; image boxes; virtual print preview. | No physical printer driver or clinical hard-copy certification. |
| 10. Image Factory | PNG/JPEG import via Pillow; DICOM Secondary Capture generation; synthetic test patterns; print-size scaling. | Not a replacement for modality acquisition software. |
| 11. CLI Toolkit | `receive`, `send`, `convert`, `inspect` subcommands; live terminal output; validation on receipt; intuitive help with examples. | No TUI or interactive shell; plain terminal output only. |

## 6. Proposed Dependency Set

Versions below represent proposed constraints, not verified compatibility guarantees. Actual versions must be tested and recorded in the lock file.

| Dependency | Role | Proposed constraint |
|---|---|---|
| `pydicom` | Runtime: DICOM parsing and writing | `>=3.0.2,<4` |
| `numpy` | Runtime: pixel-data processing | `>=2.0,<3` |
| `PySide6-Essentials` | Optional `gui` extra: desktop GUI | `>=6.10,<7` |
| `pynetdicom` | Optional `networking` extra: C-ECHO, C-STORE, Print Management | `>=3.0.4,<4` |
| `Pillow` | Optional `imaging` extra: PNG/JPEG import for `convert` command | `>=11,<14` (pin at implementation time was `>=11,<13`) |
| `pytest` | Development testing | `>=9.1.1` |
| `pytest-cov` | Development coverage | `>=7.1.0` |
| `mypy` | Development typing | `>=2.3.0` |
| `ruff` | Development linting and formatting | `>=0.16.0` |
| `pre-commit` | Development hooks | `>=4.6.1` |
| `build` | Development package building | `>=1.2` |
| `pytest-qt` | GUI testing | `>=4.5` |

Deliberately not included:

- SQLAlchemy: standard-library `sqlite3` is sufficient.
- pandas/matplotlib: not required for the initial tables and histograms.
- Cloud and telemetry SDKs.
- Additional image-processing libraries without a concrete requirement.

The `imaging` optional extra now carries Pillow in the working tree, and is required
only for the `convert` command. It is not a hard runtime dependency.

## 7. Implementation Roadmap

Phases 1–10 are recorded as complete. Phase 11 is implemented in the working tree;
Phase 12 remains planned and needs explicit approval before work begins.

### Phase 1: Foundation — COMPLETE

### Phase 2: Core DICOM Handling — COMPLETE

### Phase 3: Validation Engine — COMPLETE

### Phase 4: Imaging Engine — COMPLETE

### Phase 5: Database and Reporting — COMPLETE

### Phase 6: GUI — COMPLETE

PySide6 shell with tab-page navigation skeleton and Qt-free `AppState` model.
Full page wiring deferred to Phase 12.

### Phase 7: DICOM Networking — COMPLETE

`pynetdicom` Verification SCU/SCP and Storage SCU/SCP with localhost C-ECHO and
C-STORE interoperability tests, content-hash storage, size limits and conservative
defaults.

### Phase 8: Virtual DICOM Printer — COMPLETE

`VirtualPrinter` SCP with N-CREATE/N-SET/N-ACTION for `Printer`, `BasicFilmSession`,
`BasicFilmBox` and `BasicGrayscaleImageBox` SOP Classes. Qt-free state models.
Full film rendering and Print SCU remain future work.

### Phase 9: Image Factory — COMPLETE

`make_secondary_capture(pixels)` produces Part 10 Secondary Capture objects from
NumPy `uint8` arrays (grayscale and RGB) using synthetic patient defaults.

**Current implementation note:** the later working-tree CLI adds Pillow-backed
PNG/JPEG import (`convert`) and synthetic brightness-ramp generation
(`send --size WxH`). These are test-image tools, not anonymization or a complete
production image conversion pipeline. Driver/hardware print rendering remains a
future proposal, separate from the experimental printer scaffold.

### Phase 10: Release Preparation — COMPLETE

README and CHANGELOG updated; documentation reviewed.

### Phase 11: CLI Toolkit — IMPLEMENTED IN WORKING TREE

The four commands are available in the working tree: `inspect`, `convert`, `send`
and `receive`. Optional extras are required where noted below. The original
objective and overview are retained here; actual behavior and limits are defined
by the [README](../README.md) and command help, not by the aspirational examples
in the roadmap. No release has been published.

**Objective:** Expose all library capabilities through a complete, intuitive CLI.

Four new subcommands:

- `receive` — Storage SCP or Printer SCP with live terminal output and per-object
  validation display.
- `send` — Storage SCU supporting real files, folder batches and synthetic
  print-size objects.
- `convert` — PNG/JPEG to DICOM Secondary Capture with optional print-size scaling
  (requires `imaging` extra / Pillow).
- `inspect` — structured metadata, pixel summary and validation findings for a
  single DICOM file.

All commands have comprehensive `--help` with examples. Missing optional
dependencies produce clear, actionable error messages.

See `docs/DEVELOPMENT_ROADMAP.md` Phase 11 for the full specification.

### Phase 12: Full GUI Wiring and Cross-Platform — PLANNED

**Objective:** Replace the Phase 6 placeholder pages with real, working views and
verify the application on macOS, Windows and Linux.

All Phase 11 capabilities surfaced in the GUI. Background workers for all
long-running operations. CI matrix extended to Windows and Linux.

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
5. **Networking dependency:** Keep `pynetdicom` optional as the working-tree `networking` extra (originally proposed until Phase 8); core inspection does not require it.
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

**Phase 11: CLI Toolkit** is implemented in the working tree, not released. The
original implementation checklist below is retained as history rather than as a
current to-do list:

1. Add the optional `imaging` extra (originally proposed `Pillow>=11,<13`; current
   project configuration is `Pillow>=11,<14`).
2. Implement `inspect` (no new dependencies required).
3. Implement `convert` (requires `imaging`).
4. Implement `receive` (requires `networking`).
5. Implement `send` (requires `networking`).
6. Write `--help` with examples for every command.
7. Add CLI tests covering commands, failure paths and missing-extra errors.
8. Run the full test suite and quality checks.
9. Rewrite the README as a usage and troubleshooting guide.
10. Update CHANGELOG.
11. Request approval before beginning Phase 12.

This documentation update verified the earlier baseline of `351 passed, 1 skipped`
(optional GUI skipped); it did not rerun the suite after rewriting documentation.
Passing that baseline is not certification for external PACS use. Before Phase 12,
obtain explicit review/approval for the expanded scope; do not begin it merely
because the Phase 11 source is present.

Phase 12 (Full GUI Wiring and Cross-Platform) must not begin until Phase 11 is
complete, documented, reviewed and approved.
