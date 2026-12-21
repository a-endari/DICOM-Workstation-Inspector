# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Expanded Phase 7 networking: real localhost C-ECHO and C-STORE SCU/SCP services with synthetic interoperability tests and bounded content-hash storage.
- Optional networking configuration/storage foundation, virtual printer state models, and synthetic Secondary Capture generation.
- Phase 6 optional PySide6 GUI shell with dashboard/import/metadata/validation/image/report/history/settings navigation and offscreen smoke coverage.
- Phase 5 persistence and reporting: SQLite inspection history/settings, validation finding storage, and deterministic JSON, CSV and escaped self-contained HTML exporters.
- Phase 4 imaging engine: native uncompressed pixel decoding, signed/unsigned and planar RGB handling, rescale/windowing, MONOCHROME inversion, multi-frame extraction, histograms, size guards and explicit pixel decoding errors; covered by 11 imaging tests.
- Phase 3 standards-traceable validation: immutable rule/finding/report models, DICOM 2026e provenance, profile registry, isolated deterministic engine, base Part 10/lexical/pixel-consistency rules, and scoped CT/MR/Secondary Capture Image Storage profiles. Validation reports findings only, never a blanket compliance verdict.
- `ValidationError` for validation of input that cannot be loaded; `docs/VALIDATION_RULES.md` records the implemented rule set, sources and limitations.
- Phase 2 core DICOM processing: frozen domain models (`DicomFile`, `DicomElement`, `FileStatus`, `MetadataGroup`), metadata-only Part 10 loader with typed outcomes, recursive metadata flattening/grouping/search, privacy sensitivity taxonomy and masking helper, and a deterministic SHA-256 deduplicating importer with progress and cancellation.
- Loader keeps large values deferred and never reads pixel data; Explicit/Implicit Little Endian and Explicit VR Big Endian synthetic files are covered by tests, including no-extension files and mixed-folder imports.
- Application exception hierarchy rooted at `DicomInspectorError`.
- Logging configuration with sensitive-value redaction safety net.
- Synthetic DICOM dataset factories for tests and pydicom round-trip smoke tests.
- `dicom-inspector check` command reporting runtime dependency availability.
- `docs/SECURITY_AND_PRIVACY.md` and `docs/TEST_STRATEGY.md`.
- Architecture decision records for the target design in `docs/`.

### Changed
- Renamed package `my_project` to `dicom_inspector`; project metadata, scripts, Docker, dev container and CI now use the real project names.
- Rewrote the README as project documentation; template quick-start material removed.
- Development dependencies declared once in a PEP 735 `dev` group; `uv.lock` tracked and hashed pins exported to `requirements*.txt`.
- Docker runtime switched to Python 3.12 and installs from the lock; runtime image is headless only.

### Removed
- Template greeting demo and its tests.

## 0.1.0 — template baseline

The repository started from a private Python project template by Abbas Endari
(modern Python project template with uv, Ruff, mypy, pytest, Docker/GHCR,
CodeQL, dev container and pre-commit). No feature release of DICOM
Workstation Inspector has been made yet; version numbers in packaging files
remain at the template's `0.1.0` until the first release.
