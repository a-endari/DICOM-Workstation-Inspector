# DICOM Workstation Inspector

A desktop application for inspecting, validating and reporting on DICOM
medical imaging files for **educational, technical, development and
quality-assurance** purposes.

> **Status: Phases 1–9 implemented as a technical toolkit.**
> `dicom_inspector.core` loads DICOM Part 10 files, flattens/search/group metadata,
> classifies privacy, and imports folders with hashing and duplicate detection.
> `dicom_inspector.validation` adds a standards-traceable, configurable, headless
> validation engine with base rules plus scoped CT, MR and Secondary Capture
> profiles (findings only, never a blanket compliance verdict). Imaging, reports,
> history, the optional GUI, safe storage networking, virtual-printer state and
> synthetic Secondary Capture generation are implemented as library components.
> The only CLI command remains `check`.

> **Not a medical device.** This software is not a diagnostic workstation, is
> not cleared or certified for clinical use, and must not be used for
> diagnosis, treatment decisions or patient care. It is an educational and
> engineering tool for working with DICOM files and the DICOM standard.

---

## What works today

| Thing | State |
|---|---|
| Installable package `dicom_inspector` with the `dicom-inspector` command | Yes |
| `dicom-inspector --version`, `--help` | Yes |
| `dicom-inspector check` — are `pydicom` and `numpy` importable? | Yes |
| `python -m dicom_inspector.main check` | Yes |
| Application error hierarchy (`core/errors.py`) | Yes |
| Logging with redaction safety-net (`utils/logging_config.py`) | Yes |
| Synthetic DICOM dataset factories for tests | Yes (test-only code) |
| Core loader with typed file outcomes (`core/loader.py`) | Yes |
| Immutable models (`core/models.py`) | Yes |
| Metadata flattening, grouping, search, masking taxonomy (`core/metadata.py`, `core/privacy.py`) | Yes |
| Deterministic folder importer with SHA-256 duplicates, progress, cancel | Yes |
| A CLI to inspect, import or validate files | No — planned for a later phase |
| Coded character set helpers | No — planned Phase 3/4 |
| Standards-traceable validation engine with CT/MR/SC profiles | Yes — library only; see [validation rules](docs/VALIDATION_RULES.md) |
| Pixel data viewing | Yes — headless imaging library; GUI preview remains limited |
| Desktop GUI | Yes — optional PySide6 shell |
| Local history database and reports | Yes |
| Optional networking, printer models and image factory | Yes — technical foundations; full network interoperability remains future work |

Planned scope is described in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md). Those documents
describe the target architecture; only the items marked "Yes" above are
implemented.

---

## Quick start

Requires **Python 3.12 or 3.13** (the versions exercised by CI) and
[`uv`](https://docs.astral.sh/uv/).

```bash
# Create .venv and install runtime + development dependencies from uv.lock
make install-dev

# Check everything is wired up
.venv/bin/dicom-inspector --version        # dicom-inspector 0.1.0
.venv/bin/dicom-inspector check            # reports numpy and pydicom availability
.venv/bin/dicom-inspector --help           # CLI help; only `check` exists
```

Equivalent commands without `make`:

```bash
uv sync --python 3.12        # uses the locked dependency versions
uv run dicom-inspector check
```

On Windows without `make`, run `.venv/Scripts/dicom-inspector.exe check`.

`make install` syncs runtime dependencies only (`uv sync --locked --no-dev`).

---

## Dependencies

Runtime (`pip install -e .`):

| Package | Range | Used for |
|---|---|---|
| `pydicom` | `>=3.0.2,<4` | Parsing DICOM Part 10 files (metadata pass); pixel array decoding later |
| `numpy` | `>=2.0,<3` | Test factories now; pixel arrays from Phase 4 onward |

Development group (PEP 735 `[dependency-groups].dev`, installed by `uv sync`):
`pytest`, `pytest-cov`, `mypy`, `ruff`, `pre-commit`, `build`.

- `PySide6-Essentials` is optional: install with `uv sync --extra gui`.
- `pynetdicom` is optional: install with `uv sync --extra networking`.
- Qt is deliberately absent from Docker and from the base runtime install.

`uv.lock` is committed to the repository (tracked despite the template's
previous `.gitignore` entry) for reproducible installs. `requirements.txt`
and `requirements-dev.txt` are pinned, hashed exports of that lock for users
who do not use `uv`.

---

## Development workflow

```bash
make help               # list targets
make lint               # Ruff check
make format             # Ruff format (writes)
make format-check       # Ruff format --check
make type-check         # Mypy strict on src/
make check              # lint + format-check + type-check
make test               # pytest
make test-cov           # pytest with branch coverage (threshold 80%)
make build              # sdist + wheel via python -m build (uses .venv)
make check-cli          # python -m dicom_inspector.main check
```

Make targets resolve tools from `.venv/bin`. `make install-dev` runs
`uv sync --locked --python 3.12`, which creates `.venv` with Python 3.12 if
needed. `make lint` and the other quality targets require `.venv` to exist.
To use the same tools from a shell: `source .venv/bin/activate`.

`scripts/lint.sh`, `scripts/build.sh` and `scripts/release.sh` exist for CI
and release automation. Run the scripts with the virtual environment on
`PATH` (or activated). Never run `scripts/release.sh` locally without
understanding that it commits, tags and pushes to a configured remote; this
repository currently has no remote.

### Project layout

```text
src/dicom_inspector/
├── __init__.py            # package metadata / __version__
├── main.py                # CLI entry point (argparse; `--version`, `check`)
├── core/
│   ├── __init__.py        # public core exports
│   ├── errors.py          # DicomInspectorError hierarchy
│   ├── models.py          # frozen DicomFile, DicomElement, enums
│   ├── loader.py          # safe metadata-only Part 10 loader
│   ├── metadata.py        # flatten, group, search, format
│   ├── privacy.py         # sensitivity classes and masking helper
│   └── importer.py        # deterministic scan, hashes, progress, cancel
├── validation/
│   ├── models.py          # Finding, RuleDefinition, ValidationReport, Profile
│   ├── standards.py       # DICOM 2026e provenance
│   ├── registry.py        # rules and profile selection
│   ├── engine.py          # isolated deterministic execution
│   ├── rules_base.py      # Part 10, lexical, pixel consistency
│   ├── rules_profiles.py  # CT, MR, Secondary Capture profiles
│   └── __init__.py        # validate_dataset, validate_file
└── utils/
    ├── __init__.py
    └── logging_config.py  # logging setup + SensitiveValueFilter
tests/
├── conftest.py            # per-test isolation of the application logger
├── factories/__init__.py  # synthetic DICOM dataset builders (test-only)
├── test_errors.py
├── test_core_api.py       # public core API and failure paths
├── test_core_importer.py
├── test_core_loader.py
├── test_core_metadata.py
├── test_factories.py
├── test_logging_config.py
└── test_main.py
docs/                      # architecture, plan, roadmap, security, test strategy
```

---

## Error handling and logging

All deliberate application errors derive from `DicomInspectorError` in
`dicom_inspector.core.errors`. Each carries a technical message and a
`public_message` intended for users; the default equals the technical message
for errors that hold no sensitive data. Future adapters around pydicom and
sqlite will translate third-party exceptions into this hierarchy and must
supply value-free public messages.

Logging is standard-library `logging`, configured once through
`dicom_inspector.utils.logging_config.configure_logging()`. The
`dicom_inspector` logger writes to `stderr` and does not propagate. Its handler
applies `SensitiveValueFilter`, which redacts strings that look like file
paths, DICOM UIDs or patient-identifier fields. **The filter is a last-resort
safety net, not a guarantee**: free-text patient names cannot be recognised,
so application code must never pass DICOM values or identifiers to a logger.
Log level is controlled by `DICOM_INSPECTOR_LOG_LEVEL` (default `INFO`).

---

## Privacy and safety

- No telemetry, no network access and no external services are used so far.
- Development and tests use **synthetic data only**. No real patient data is
  included in this repository, and none should be committed.
- The application is not intended to store or manage medical records.
- An optional local SQLite history and optional report export are planned for
  later phases; both are designed to be identifier-free by default and will
  be documented here when implemented.

See [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) for the full
policy.

---

## Docker and dev container (headless only)

The `Dockerfile` builds a headless CLI image on `python:3.12-slim` from the
locked dependencies. Qt is not installed and the GUI cannot run in the
container; Docker is for headless automation and CI smoke checks.

```bash
make docker-build          # docker build -t dicom-inspector:local .
make docker-run            # runs the default `check` command
docker run --rm dicom-inspector:local --version
docker compose run --rm app check
```

The Docker and dev container definitions were adapted in Phase 1 but **have
not been built or run** in this environment (no Docker verification was
performed). Treat the first container build as untested until CI has built it.

---

## Testing

```bash
.venv/bin/pytest                          # 260 tests at the Phase 3 checkpoint, strict markers
.venv/bin/pytest --cov=dicom_inspector    # branch coverage, threshold 80%
```

Phase 3 adds `tests/test_validation.py` (140 cases): every grouped mandatory attribute, Type 2 empty handling, Type 3 absence, conditional predicates, lexical boundaries, profile/rule configuration, deterministic ordering and isolated rule errors. Phase 2 adds tests for loader outcomes (valid/not DICOM/unreadable/parse
error/too large), Explicit and Implicit VR Little Endian and Explicit VR Big
Endian synthetic files, extension-agnostic imports, metadata flattening with
nested sequences, multivalues, search/grouping, privacy classification,
SHA-256 deduplication, progress, cancellation and size limits. See
[docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md) for the planned test approach.

### Phase 2 behaviour and limits

- **Part 10 only.** A DICOM file must have the 128-byte preamble, `DICM` magic
  and a File Meta Information group with a transfer syntax. Legacy files
  without a preamble are rejected as `NOT_DICOM` (they are never parsed with
  `force=True`). Compressed transfer syntaxes can be opened for metadata; pixel
  decoding support is addressed in Phase 4.
- **Metadata pass does not load pixels.** Values larger than 1 KiB (including
  Pixel Data in typical images) stay deferred in pydicom. The flattened
  metadata shows `PixelData` as `<pixel data not loaded>` and never triggers
  that read. A file truncated inside its pixel value is accepted by the
  metadata pass; the error surfaces if pixel data is later decoded. For very
  small pixel values (< 1 KiB) the bytes are present from the initial read but
  are never decoded or displayed by the metadata pass. Metadata extraction
  also bounds recursion depth (32), sequence items per level (500), rendered
  values (2000 characters) and rendered multivalue items (64).
- **Privacy classification is heuristic.** `classify_tag` marks known direct
  identifiers, quasi-identifiers, private tags and standard attributes.
  `mask_value` passes only `Sensitivity.STANDARD` values through; direct,
  quasi and private values become `[masked]`. Free text, burned-in pixel
  annotations and unrecognised private tags cannot be guaranteed safe. The
  `DicomElement.value` is a raw display rendering and is not automatically
  masked for display; callers must apply the mask according to the UI's policy.
- **Errors are values for expected file problems.** `load_dicom_file` and
  `import_paths` return statuses instead of raising for bad paths, non-DICOM
  content, malformed headers, size violations and decode/parse exceptions.
  `hash_path` raises `FileAccessError` when a file cannot be read for hashing.
- **Import is read-only.** `import_paths` copies nothing; it scans paths in
  deterministic sorted order and records SHA-256 content hashes, marking later
  identical valid files as duplicates of the first. Cancellation is checked
  between files; no filesystem writes or deletion occur.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — target layered design
- [Project plan](docs/PROJECT_PLAN.md) — baseline findings and phase scope
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md) — Phases 0–8
- [Validation rules and limitations](docs/VALIDATION_RULES.md)
- [Security and privacy](docs/SECURITY_AND_PRIVACY.md)
- [Test strategy](docs/TEST_STRATEGY.md)
- [Changelog](CHANGELOG.md)

---

## Disclaimer

The DICOM standard is maintained by NEMA; see
[dicomstandard.org](https://www.dicomstandard.org/) and
[NEMA DICOM publications](https://www.dicomstandard.org/current). DICOM is the
registered trademark of the National Electrical Manufacturers Association for
its Digital Imaging and Communications in Medicine standard. This project is
not affiliated with or endorsed by NEMA, pydicom or the Qt Company.

This software is provided under the MIT License (see [LICENSE](LICENSE)),
without warranty of any kind. Use it at your own risk.
