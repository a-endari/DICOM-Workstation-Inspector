# DICOM Workstation Inspector

A desktop application for inspecting, validating and reporting on DICOM
medical imaging files for **educational, technical, development and
quality-assurance** purposes.

> **Status: Phase 1 — Foundation only.**
> The package has been renamed to `dicom_inspector` and the tooling now works,
> but **no DICOM inspection, validation, image viewing, reporting or GUI
> features exist yet**. The only working CLI command is `check`, which reports
> whether the runtime dependencies are importable.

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
| Coded character set helpers | No — planned Phase 3 |
| Structure & metadata inspection | No — planned Phase 2 |
| IOD-aware validation rules | No — planned Phase 4 |
| Pixel data viewing | No — planned Phase 5 |
| Desktop GUI | No — planned Phase 6 |
| Local history database, reports, optional networking | No — planned Phases 4, 7, 8 |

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
| `pydicom` | `>=3.0.2,<4` | Parsing and writing DICOM files; pixel array decoding |
| `numpy` | `>=2.0,<3` | Pixel arrays (declared now, first used in Phase 4/5) |

Development group (PEP 735 `[dependency-groups].dev`, installed by `uv sync`):
`pytest`, `pytest-cov`, `mypy`, `ruff`, `pre-commit`, `build`.

- `PySide6-Essentials` is **not** installed in Phase 1. The GUI is planned for
  Phase 6 and will be an optional extra (Qt imports always stay inside
  `dicom_inspector/gui/`).
- `pynetdicom` is **not** installed. Networking is optional and planned for
  Phase 8; if added it will be an extra and localhost-only by default.
- `pytest-qt` is **not** installed; it arrives with the GUI phase.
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
│   ├── __init__.py
│   └── errors.py          # DicomInspectorError hierarchy
└── utils/
    ├── __init__.py
    └── logging_config.py  # logging setup + SensitiveValueFilter
tests/
├── conftest.py            # per-test isolation of the application logger
├── factories/__init__.py  # synthetic DICOM dataset builders (test-only)
├── test_errors.py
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

- No telemetry, no network access and no external services are used in
  Phase 1.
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
.venv/bin/pytest                          # 67 tests, strict markers
.venv/bin/pytest --cov=dicom_inspector    # branch coverage, threshold 80%
```

Phase 1 covers the CLI entry point, error hierarchy, logging/redaction filter
and synthetic DICOM dataset round trips through pydicom. See
[docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md) for the full planned test
approach.

---

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — target layered design
- [Project plan](docs/PROJECT_PLAN.md) — baseline findings and phase scope
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md) — Phases 0–8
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
