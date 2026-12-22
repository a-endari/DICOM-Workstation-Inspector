# DICOM Workstation Inspector

A desktop application for inspecting, validating and reporting on DICOM
medical imaging files for **educational, technical, development and
quality-assurance** purposes.

> **Status: All phases 0–10 complete. Phase 11 (CLI Toolkit) is next.**
> The full library stack is implemented: core DICOM loading and metadata,
> privacy classification, standards-traceable validation, pixel-data imaging,
> SQLite history, JSON/CSV/HTML reports, an optional PySide6 GUI shell,
> optional `pynetdicom` networking (C-ECHO and C-STORE SCU/SCP), a virtual
> Basic Grayscale Print Management SCP, and a Secondary Capture image factory.
> The only CLI command remains `check`; the full `receive`, `send`, `convert`
> and `inspect` commands are the subject of Phase 11.

> **Not a medical device.** This software is not a diagnostic workstation, is
> not cleared or certified for clinical use, and must not be used for
> diagnosis, treatment decisions or patient care. It is an educational and
> engineering tool for working with DICOM files and the DICOM standard.

---

## What works today

| Component | Module | State |
|---|---|---|
| Installable package with `dicom-inspector` command | `__init__.py`, `main.py` | Yes |
| `dicom-inspector --version`, `--help`, `check` | `main.py` | Yes |
| Application error hierarchy | `core/errors.py` | Yes |
| Logging with redaction safety-net | `utils/logging_config.py` | Yes |
| Safe Part 10 loader with typed outcomes | `core/loader.py` | Yes |
| Immutable domain models | `core/models.py` | Yes |
| Metadata flattening, grouping, search, masking | `core/metadata.py`, `core/privacy.py` | Yes |
| Deterministic folder importer, SHA-256 dedup, progress, cancel | `core/importer.py` | Yes |
| Standards-traceable validation engine (CT/MR/SC profiles) | `validation/` | Yes — library only |
| Pixel-data decoder, windowing, histogram, multi-frame | `imaging/` | Yes — headless |
| SQLite inspection history and settings | `database/` | Yes |
| JSON, CSV and HTML report exporters | `reports/` | Yes |
| Optional PySide6 desktop shell | `gui/` | Yes — shell with tab pages |
| DICOM Verification SCU/SCP (C-ECHO) | `networking/verification.py` | Yes — localhost tested |
| DICOM Storage SCU/SCP (C-STORE) | `networking/storage_service.py` | Yes — localhost tested |
| Virtual Basic Grayscale Print Management SCP | `printer/service.py` | Yes — N-CREATE/N-SET/N-ACTION |
| Secondary Capture image factory | `factory/secondary_capture.py` | Yes — grayscale and RGB |
| Full inspection/validation CLI | — | No — Phase 11 |
| Compressed transfer-syntax pixel decoding | — | No — planned |
| PNG/JPEG import via Pillow (`convert` command) | — | No — Phase 11 |
| Full GUI wiring (workers, real data flow) | — | No — Phase 12 |

See [docs/VALIDATION_RULES.md](docs/VALIDATION_RULES.md) for the implemented
validation rules and their explicit limitations.

---

## Quick start

Requires **Python 3.12 or 3.13** and [`uv`](https://docs.astral.sh/uv/).

```bash
# Create .venv and install runtime + development dependencies from uv.lock
make install-dev

# Verify the environment
.venv/bin/dicom-inspector --version        # dicom-inspector 0.1.0
.venv/bin/dicom-inspector check            # reports numpy and pydicom availability
.venv/bin/dicom-inspector --help
```

Without `make`:

```bash
uv sync --python 3.12
uv run dicom-inspector check
```

On Windows: `.venv/Scripts/dicom-inspector.exe check`.

`make install` syncs runtime dependencies only (`uv sync --locked --no-dev`).

### Optional extras

```bash
uv sync --extra gui          # adds PySide6-Essentials
uv sync --extra networking   # adds pynetdicom  (required for receive / send)
uv sync --extra imaging      # adds Pillow       (required for convert)
uv sync --extra gui --extra networking --extra imaging   # everything
```

---

## Dependencies

Runtime:

| Package | Range | Used for |
|---|---|---|
| `pydicom` | `>=3.0.2,<4` | DICOM Part 10 parsing and pixel-data access |
| `numpy` | `>=2.0,<3` | Pixel arrays, imaging engine, image factory |

Optional extras:

| Extra | Package | Range | Required for |
|---|---|---|---|
| `gui` | `PySide6-Essentials` | `>=6.10,<7` | Desktop GUI (Phase 12) |
| `networking` | `pynetdicom` | `>=3.0.4,<4` | `receive`, `send` commands |
| `imaging` | `Pillow` | `>=11,<13` | `convert` command |

Development group (`uv sync`): `pytest`, `pytest-cov`, `pytest-qt`, `mypy`,
`ruff`, `pre-commit`, `build`.

Qt is absent from Docker and from the base runtime install. `uv.lock` is
committed for reproducible installs. `requirements.txt` and
`requirements-dev.txt` are pinned, hashed exports of that lock.

## Planned CLI (Phase 11)

The next phase adds four subcommands. The library services backing them are
already implemented; Phase 11 wires them into the CLI.

```
# Start a DICOM receiver — shows IP, port, AE Title and live per-object results
dicom-inspector receive --port 11112 --ae-title MY_SCP --storage-dir ./received

# Send a DICOM file to a remote receiver
dicom-inspector send 192.168.1.5:11112 scan.dcm

# Send a synthetic 8×10 inch test object (no real file needed)
dicom-inspector send 192.168.1.5:11112 --size 8x10

# Convert a PNG to DICOM Secondary Capture  (requires --extra imaging)
dicom-inspector convert photo.png --out scan.dcm --size 8x10

# Inspect a DICOM file — metadata summary, pixel info, validation findings
dicom-inspector inspect scan.dcm
dicom-inspector inspect scan.dcm --tags          # full metadata table
dicom-inspector inspect scan.dcm --export html --out report.html
```

See [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md) Phase 11 for the
full command specification, options and exit codes.

---

### Load and inspect a file

```python
from dicom_inspector.core import load_dicom_file, flatten_metadata, LoadStatus

result = load_dicom_file("scan.dcm")
if result.status == LoadStatus.VALID:
    elements = flatten_metadata(result.dataset)
    for el in elements:
        print(el.tag, el.keyword, el.value)
```

### Validate a file

```python
from dicom_inspector.validation import validate_file

report = validate_file("scan.dcm")   # auto-selects ct/mr/sc profile by SOP Class UID
print(report.profile_id, report.severity_counts)
for finding in report.findings:
    print(finding.rule_id, finding.severity, finding.message)
```

### Decode pixel data

```python
from dicom_inspector.imaging import decode_pixels, apply_windowing
import pydicom

ds = pydicom.dcmread("scan.dcm")
pixel_info = decode_pixels(ds)
display_array = apply_windowing(pixel_info, window_centre=40, window_width=400)
```

### Store inspection history

```python
import sqlite3
from dicom_inspector.database import Repository

conn = sqlite3.connect("history.db")
repo = Repository(conn)
inspection = repo.create_inspection()
repo.add_finding(inspection.id, "BASE-UID-001", "error", "Invalid UID syntax", "(0020,000D)")
```

### Export a report

```python
from dicom_inspector.reports import Report, ReportFinding, export_json, export_html

report = Report(profile_id="ct", findings=[
    ReportFinding(rule_id="CT-IMAGE-001", severity="error", message="Missing Rescale Slope", tag="(0028,1053)")
])
print(export_json(report))
with open("report.html", "w") as f:
    f.write(export_html(report))
```

### DICOM networking (requires `networking` extra)

```python
from dicom_inspector.networking import NetworkConfig, start_echo_scp, echo, start_storage_scp, send_file

config = NetworkConfig(host="127.0.0.1", port=11112)
server = start_echo_scp(config)
result = echo(config)
print(result.success, result.status)   # True, 0
server.shutdown()
```

### Virtual printer (requires `networking` extra)

```python
from dicom_inspector.networking import NetworkConfig
from dicom_inspector.printer import start_printer_scp, VirtualPrinter

config = NetworkConfig(port=11113)
printer = VirtualPrinter()
server = start_printer_scp(config, printer)
# ... send N-CREATE/N-SET/N-ACTION from a Print SCU ...
server.shutdown()
```

### Generate a Secondary Capture object

```python
import numpy as np
from dicom_inspector.factory import make_secondary_capture

pixels = np.zeros((256, 256), dtype=np.uint8)
dataset = make_secondary_capture(pixels)   # valid Part 10 FileDataset
```

---

## Development workflow

```bash
make help               # list targets
make lint               # Ruff check
make format             # Ruff format (writes)
make format-check       # Ruff format --check
make type-check         # Mypy strict on src/
make check              # lint + format-check + type-check
make test               # pytest (281 passed, 1 skipped)
make test-cov           # pytest with branch coverage (threshold 80 %)
make build              # sdist + wheel via python -m build
make check-cli          # python -m dicom_inspector.main check
```

Make targets resolve tools from `.venv/bin`. `make install-dev` runs
`uv sync --locked --python 3.12`. To activate the environment:
`source .venv/bin/activate`.

`scripts/lint.sh`, `scripts/build.sh` and `scripts/release.sh` exist for CI
and release automation. Never run `scripts/release.sh` without understanding
that it commits, tags and pushes; this repository currently has no remote.

### Project layout

```text
src/dicom_inspector/
├── __init__.py            # __version__ = "0.1.0"
├── main.py                # CLI entry point (argparse; --version, check)
├── core/                  # DICOM I/O and domain model — no Qt, no SQL
│   ├── errors.py          # DicomInspectorError hierarchy
│   ├── models.py          # frozen DicomFile, DicomElement, enums
│   ├── loader.py          # safe metadata-only Part 10 loader
│   ├── metadata.py        # flatten, group, search, format
│   ├── privacy.py         # sensitivity classes and masking helper
│   └── importer.py        # deterministic scan, SHA-256 hashes, progress, cancel
├── validation/            # standards-traceable rule engine
│   ├── models.py          # Finding, RuleDefinition, ValidationReport, Profile
│   ├── standards.py       # DICOM 2026e provenance (PS3.3/5/6/10)
│   ├── registry.py        # rule and profile selection
│   ├── engine.py          # isolated deterministic execution
│   ├── rules_base.py      # 19 base rules: Part 10, lexical, pixel consistency
│   ├── rules_profiles.py  # CT, MR, Secondary Capture IOD profiles
│   └── __init__.py        # validate_dataset, validate_file
├── imaging/               # pixel-data engine — no Qt
│   ├── models.py          # PixelInfo, WindowSettings
│   ├── decoder.py         # transfer-syntax-aware decoding, size guards
│   ├── windowing.py       # rescale, window width/centre, MONOCHROME inversion
│   └── histogram.py       # histogram over decoded pixel range
├── database/              # SQLite persistence (stdlib sqlite3)
│   ├── connection.py      # connection factory, PRAGMAs, error translation
│   ├── schema.py          # DDL + SCHEMA_VERSION
│   └── repository.py      # inspections, files, findings, settings
├── reports/               # privacy-minimised exporters
│   ├── models.py          # Report, ReportFinding
│   └── exporters.py       # export_json, export_csv, export_html
├── gui/                   # optional PySide6 shell
│   ├── app.py             # QApplication + MainWindow with tab pages
│   └── state.py           # Qt-free AppState / Page models
├── networking/            # optional pynetdicom services
│   ├── config.py          # NetworkConfig (defaults to 127.0.0.1:11112)
│   ├── storage.py         # content-hash safe file storage
│   ├── verification.py    # Verification SCU/SCP (C-ECHO)
│   └── storage_service.py # Storage SCU/SCP (C-STORE)
├── printer/               # optional virtual print management
│   ├── models.py          # FilmSession, FilmBox, ImageBox
│   └── service.py         # VirtualPrinter SCP, start_printer_scp
├── factory/               # DICOM object generation
│   └── secondary_capture.py  # make_secondary_capture(pixels)
└── utils/
    └── logging_config.py  # configure_logging, SensitiveValueFilter
tests/
├── conftest.py
├── factories/             # synthetic DICOM dataset builders (test-only)
├── test_core_*.py         # loader, metadata, importer, privacy, models
├── test_validation.py     # 140 cases — every rule, profile, condition branch
├── test_imaging.py        # numerical pixel, windowing, histogram tests
├── test_database_reports.py
├── test_gui_app.py / test_gui_state.py
├── test_networking.py     # localhost C-ECHO and C-STORE
├── test_printer.py
├── test_factory.py
└── test_*.py
docs/
```

---

## Behaviour and known limits

### Core loader

- **Part 10 only.** Files must have the 128-byte preamble, `DICM` magic and a
  File Meta Information group. Legacy preamble-less files are rejected as
  `NOT_DICOM` and never parsed with `force=True`.
- **Metadata pass does not load pixels.** Values larger than 1 KiB stay
  deferred. `PixelData` appears as `<pixel data not loaded>` in flattened
  metadata. Metadata extraction bounds recursion depth (32), sequence items
  per level (500), rendered values (2000 chars) and multivalue items (64).
- **Errors are values.** `load_dicom_file` and `import_paths` return typed
  outcomes for bad paths, non-DICOM content, malformed headers, size
  violations and parse errors rather than raising.
- **Import is read-only.** `import_paths` copies nothing; it scans in
  deterministic sorted order, records SHA-256 hashes and marks duplicates.

### Privacy classification

`classify_tag` marks known direct identifiers, quasi-identifiers, private tags
and standard attributes. `mask_value` passes only `Sensitivity.STANDARD`
values through; others become `[masked]`. Free text, burned-in pixel
annotations and unrecognised private tags cannot be guaranteed safe.

### Validation

- 19 base rules + CT, MR and Secondary Capture IOD profiles (26 rules each).
- Type 3 absence is never a finding. Type 2 present-but-empty is allowed.
- Findings carry rule ID, severity, requirement type, explanation, correction
  and PS3.3/5/6/10 2026e provenance — never copied attribute values.
- No global "DICOM compliant" verdict is ever produced.
- See [docs/VALIDATION_RULES.md](docs/VALIDATION_RULES.md) for the full rule
  list and explicit scope limitations.

### Imaging

- Supported natively: Explicit VR Little Endian, Implicit VR Little Endian,
  Explicit VR Big Endian.
- Compressed transfer syntaxes are not decoded (explicit error returned).
- 1-bit packed pixel data is not supported.
- Decoded-size guards prevent decompression-bomb allocations.

### Networking

- `NetworkConfig` defaults to `host="127.0.0.1"`, `port=11112`,
  `max_file_size=256 MiB`, `storage_quota=1 GiB`.
- No service starts automatically; all require explicit construction and
  `start_*` calls.
- Received objects are stored by SHA-256 content hash, not by metadata-derived
  paths.

### Virtual printer

- Implements N-CREATE, N-SET and N-ACTION for `Printer`, `BasicFilmSession`,
  `BasicFilmBox` and `BasicGrayscaleImageBox` SOP Classes.
- Film rendering and a Print SCU test client are not yet implemented.

### Image factory

- `make_secondary_capture(pixels)` accepts `(rows, columns)` uint8 for
  grayscale or `(rows, columns, 3)` uint8 for RGB.
- PNG/JPEG import via Pillow and synthetic test patterns are not yet
  implemented.

---

## Error handling and logging

All deliberate application errors derive from `DicomInspectorError` in
`core/errors.py`. Each carries a technical `message` and a `public_message`
for user-facing display; the default is the same string for errors that hold
no sensitive data. Third-party boundaries (`pydicom`, `sqlite3`, filesystem)
translate exceptions with `raise ... from exc` and supply value-free public
messages.

Logging is configured once via `configure_logging()`. The `dicom_inspector`
logger writes to `stderr` and does not propagate. `SensitiveValueFilter`
redacts formatted messages that match file paths, DICOM UIDs or
`patient id/name/birthdate` key-value patterns. **This is a last-resort
safety net, not a guarantee.** Application code must never pass DICOM element
values or patient identifiers to a logger. Log level is controlled by
`DICOM_INSPECTOR_LOG_LEVEL` (default `INFO`).

---

## Privacy and safety

- No telemetry, no outbound network connections by default, no external
  services, no accounts or API keys required.
- Development and tests use **synthetic data only** (`SYNTHETIC^TEST` /
  `SYNTHETIC-0001`, reserved UID root `1.2.826.0.1.3680043.8.498.1`). No real
  patient data is included in this repository and none should be committed.
- The SQLite history database stores hashes, sizes, technical attributes,
  findings and settings — never DICOM content, pixel data or patient
  identifiers.
- Report exporters produce output from a privacy-minimised model with no
  identifier-typed fields. HTML output is auto-escaped with no remote
  resources or scripts.
- The networking layer binds `127.0.0.1` by default and requires explicit
  configuration to start.

See [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md) for the full
policy.

---

## Testing

```bash
.venv/bin/pytest                          # 281 passed, 1 skipped
.venv/bin/pytest --cov=dicom_inspector    # branch coverage 86.72 % (threshold 80 %)
```

Key test files:

| File | Coverage |
|---|---|
| `test_validation.py` | 140 cases — every rule, profile, condition branch, rule isolation |
| `test_imaging.py` | numerical pixel arrays, windowing, histogram, size guards |
| `test_core_*.py` | loader outcomes, metadata, importer, privacy |
| `test_database_reports.py` | CRUD, migrations, JSON/CSV/HTML exporters, HTML escaping |
| `test_networking.py` | localhost C-ECHO and C-STORE interoperability |
| `test_gui_*.py` | offscreen Qt smoke tests (requires `gui` extra) |
| `test_printer.py` | film-session and film-box construction |
| `test_factory.py` | grayscale and RGB Secondary Capture generation |

---

## Docker and dev container (headless only)

The `Dockerfile` builds a headless CLI image on `python:3.12-slim`. Qt is not
installed; Docker is for headless automation and CI smoke checks only.

```bash
make docker-build          # docker build -t dicom-inspector:local .
make docker-run            # runs the default `check` command
docker run --rm dicom-inspector:local --version
docker compose run --rm app check
```

The Docker and dev container definitions have not been built or run in this
environment. Treat the first container build as untested until CI has built it.

---

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — layered design and dependency rules
- [Project plan](docs/PROJECT_PLAN.md) — baseline findings and phase scope
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md) — Phases 0–10 complete; Phase 11 spec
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
