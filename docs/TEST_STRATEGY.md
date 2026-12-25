# Test Strategy — DICOM Workstation Inspector

Status: **historical test strategy, with the Phase 1 results preserved in section 6.**
Later phases added headless tests for core validation, imaging, SQLite/report
export, CLI and localhost synthetic C-ECHO/C-STORE. Optional extras and GUI tests
are environment-dependent; absence of an optional dependency can skip its tests.
The phase plans below are not proof of full coverage, current version pins or
external interoperability. The [README](../README.md) and
[CHANGELOG](../CHANGELOG.md) are the current implementation references; see
[SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) for limits.

## 1. Principles

- **Synthetic data only.** Every test dataset is generated in code with reserved
  UIDs and fictional values. No real patient files are stored, requested or
  downloaded by the suite.
- **Behaviour and failure paths.** A feature is covered by passing cases, boundary
  values and explicit failure outcomes, not only by the happy path.
- **Fast and headless by default.** The core, CLI, database and report layers are
  importable and testable without Qt. Optional GUI tests require PySide6 and a
  display configured for offscreen use when applicable.
- **Optional extras where needed.** Networking remains an optional install extra,
  but in an environment with `pynetdicom` installed the default collection includes
  synthetic loopback tests. Where the extra is absent, optional capabilities report
  that it is missing. `imaging` tests likewise require Pillow; neither extra is
  required for the base metadata and validation tests.

## 2. Tools and configuration

| Tool | Phase 1 actual version | Role |
|---|---|---|
| Python | 3.12.4 in `.venv` | Local runtime; CI matrix targets 3.12 and 3.13 |
| pytest | 9.2.0 | Test runner, strict markers, `tb=short` |
| pytest-cov | 7.1.0 | Branch coverage over `src/`, `fail_under = 80` |
| Ruff | 0.17.8 | Linter (including `S`, bandit-style checks) and formatter |
| mypy | 2.5.0 | Strict typing on `src/` |
| pydicom / numpy | 3.0.2 / 2.5.5 | Runtime libraries exercised by the factory smoke tests |

The table records Phase 1 versions; consult `pyproject.toml` and the lock for later
constraints. The current shell's smoke test is gated by `DICOM_RUN_GUI_TESTS=1` and
does not imply full GUI functionality. Markers `slow` and `gui` are registered in
`pyproject.toml`; unknown markers are errors.

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src
.venv/bin/pytest
.venv/bin/pytest --cov=dicom_inspector --cov-report=term-missing
```

Equivalent Make targets: `make check`, `make test`, `make test-cov`.

## 3. Synthetic dataset factories (`tests/factories`)

The factory builds `pydicom` datasets in memory and writes Part 10 files to temporary
locations on request:

- `make_basic_dataset(rows=8, columns=8, transfer_syntax=...)` — CT image with a
  deterministic `uint16` pixel ramp, valid generated UIDs and a file meta header.
  Explicit VR Little Endian is the default; Implicit VR Little Endian is also
  supported.
- `make_sequence_dataset()` — adds a nested `RequestAttributesSequence` containing
  further items and values.
- `make_multiframe_dataset(number_of_frames=3)` — Secondary Capture with frames.
- `make_rgb_dataset(rows=4, columns=4)` — Secondary Capture, 8-bit RGB.
- `make_conforming_ct_dataset()`, `make_conforming_mr_dataset()` and
  `make_conforming_sc_dataset()` — deliberately enriched synthetic fixtures that pass
  the implemented Phase 3 profile checks. They are fixtures for that documented
  subset, not claims of complete IOD conformance.
- `write_dicom(dataset, path)` — writes the file for pydicom to read back.

The factory deliberately raises `ValueError` for any other transfer syntax. Explicit
VR Big Endian and compressed syntaxes are not produced yet; adding them belongs to
the phases that test their handling (core transfer-syntax support in Phase 2 and
pixel codec handling in Phase 4). UIDs come from the reserved synthetic root
`1.2.826.0.1.3680043.8.498.1` and each call generates a fresh SOP Instance UID.

## 4. Test layers by phase

### Phase 1 — implemented now

| Area | Test file | What is checked |
|---|---|---|
| CLI | `tests/test_main.py` | `--version` and `--help` exit 0 and show only honest content; no arguments and unimplemented commands exit 2; `check` exits 0 and reports each dependency; missing import or missing distribution metadata produces exit 1 and a `NOT AVAILABLE` line on stderr; source version fallback; module execution through a subprocess. |
| Error hierarchy | `tests/test_errors.py` | Every exported exception derives from `DicomInspectorError`; `MigrationError` is a `DatabaseError`; `public_message` defaults to the technical message and can be overridden independently; exception chaining; `__all__` matches definitions. |
| Logging | `tests/test_logging_config.py` | Environment level parsing, defaults and invalid values; single idempotent handler; propagation disabled; stderr output; redaction of paths, UIDs and patient fields in literal and argument messages; ordinary messages unchanged; unformattable records do not raise. |
| Synthetic factory | `tests/test_factories.py` | Explicit and implicit little endian round trips through pydicom; pixel values and dtype; nested sequences survive; multi-frame shape; RGB shape and photometric interpretation; synthetic UID prefixes and lengths; unsupported syntax rejected. |

`tests/conftest.py` isolates the process-global `dicom_inspector` logger around each
test so captured streams and handlers cannot leak between tests.

### Phase 2 — core DICOM processing (implemented)

- Valid files in several modalities, Explicit/Implicit Little Endian, Big Endian and
  files without a `.dcm` extension.
- Non-DICOM content carrying a `.dcm` extension, truncated and garbage files,
  preamble-less files, missing and oversized files: each gives a structured outcome.
- Nested sequences, multi-valued elements, character sets, search/grouping behaviour.
- Deterministic directory import, duplicate detection by content hash, the progress
  callback and cancellation; file-size limit reported explicitly.
- Architecture test: `core` imports no Qt, SQL or pydicom-only leakage past its adapter.

### Phase 3 — validation engine (implemented)

- Engine and registry: profile selection, deterministic finding order, isolation of a
  failing rule as an internal-error finding rather than a crashed run.
- Every rule tested for pass, fail, boundary and condition-true / condition-false
  branches, with provenance references checked against authoritative DICOM sources.
- Type 2 required-but-empty attributes are not reported as missing; optional Type 3
  absence is not an error.
- Rule tests assert never reporting a global "compliant" verdict.

Implemented in `tests/test_validation.py` (140 cases). Clean synthetic CT, MR and
Secondary Capture instances evaluate every rule in their profile with no findings.
Parameterised cases delete every grouped Type 1/Type 2 attribute, set Type 1 empty,
leave Type 2 empty, omit Type 3, exercise conditional predicates true and false,
probe UID/DA/TM/DT boundaries, malformed File Meta and pixel values, test profile
auto-selection and allow/deny configuration, and inject a throwing custom rule to
confirm isolation and absence of raw exception values from findings.

### Phase 4 — image processing (historical plan; later implemented)

- Exact expected arrays for signed and unsigned pixels, Bits Stored/High Bit,
  rescale slope and intercept, MONOCHROME1/2, window edges, RGB planar configuration
  and multi-frame selection.
- Unsupported syntaxes name the syntax and missing codec; malformed dimensions and
  decoded-size limits fail explicitly.

### Phase 5 — database and reporting (historical plan; later implemented)

- CRUD and persistence across reopen, parameterised queries, locked/corrupt path
  errors, foreign keys enabled.
- Versioned schema: fresh create, upgrade from each prior version, rollback on
  failure, rejection of a newer database version.
- Each exporter: deterministic output, severity counts, parsing or round-trip.
- Privacy tests: hostile values are escaped in HTML; outputs contain no identifiers;
  optional history is off unless enabled.

### Phase 6 — GUI (historical plan; placeholder shell only)

`pytest-qt` under `QT_QPA_PLATFORM=offscreen`: navigation, importing a synthetic
temporary folder, metadata masking, findings display, error dialog path, worker
completion and cancellation. Manual smoke runs use synthetic files only and are
documented in the phase report.

### Phase 7 — networking simulation (historical plan; optional extras)

Localhost and ephemeral ports only, synthetic data only, explicit configuration to
start or connect, labelled as simulation. Not part of default dependency installs.

## 5. CI and optional tests

- `.github/workflows/ci.yml` runs Ruff lint, Ruff format check and strict mypy, then
  the suite on Python 3.12 and 3.13 from the locked environment, uploads coverage
  from one matrix entry, and smoke-tests the installed console script. Workflows were
  updated but **not executed** during Phase 1; no remote is configured and nothing
  was pushed or triggered.
- Original Phase 1 note: markers such as `gui` or `slow` allow later optional tests
  to be deselected when their tools are absent; no such tests existed in Phase 1.
  Later work added an optional `gui` smoke test and optional-extra CLI tests.

## 6. Actual Phase 1 results (recorded from local runs on 2026-12-19)

Environment: macOS arm64, Python 3.12.4 `.venv`.

| Check | Result |
|---|---|
| `.venv/bin/ruff check src tests` | Pass — no findings |
| `.venv/bin/ruff format --check src tests` | Pass |
| `.venv/bin/mypy src` | Pass — no issues in 6 source files (strict) |
| `.venv/bin/pytest --cov=dicom_inspector --cov-report=term-missing` | **67 passed**, 0 failed; total branch coverage **96%** (threshold 80) |
| `uv lock --check` | Pass — lock consistent |
| Console scripts and `python -m dicom_inspector.main` | `--version` prints `dicom-inspector 0.1.0`; `check` reports `numpy 2.5.5: available` and `pydicom 3.0.2: available` |
| Packaging | sdist and wheel built; see the phase report for the fresh-install smoke result |

Coverage detail: `core/errors.py`, `utils/logging_config.py` and the package
`__init__.py` are at 100%; `main.py` is at 92% with only the defensive fallback and
direct-script lines uncovered. Docker image builds, pre-commit remote hook installs
and GitHub workflows were not run in this environment.
