# Architecture — DICOM Workstation Inspector

Status: **Phase 0 target design, partially realised.** Phase 1 implemented only the
package rename, CLI skeleton, error hierarchy, logging configuration, synthetic test
factory and tooling. Everything else below is the target the implementation will grow
into; components are introduced only when a phase needs them.

## 1. Goals and constraints

- Keep DICOM parsing, validation, image interpretation, persistence and reporting
  independent of Qt so they can be tested headlessly and reused from a CLI.
- Treat every imported file as untrusted input: malformed files and decompression bombs
  must fail safely and visibly.
- Treat every DICOM file as potentially containing patient identifiers: privacy is a
  property of the data model, not a formatting step added later.
- Stay a modular monolith. No plugin framework, no service layer framework, no async
  runtime. Plain Python objects and explicit interfaces.

## 2. Repository layout (target)

The existing template layout (`src/` + `tests/` + `scripts/` + `docs/` + root config) is
preserved. The package `src/my_project` is renamed to `src/dicom_inspector` in Phase 1.

```text
src/dicom_inspector/
├── __init__.py            # __version__ only (single runtime source of truth)
├── main.py                # CLI entry point: `dicom-inspector` -> dicom_inspector.main:main
├── core/                  # DICOM I/O and domain model (no Qt, no SQL, no HTML)
│   ├── errors.py          # exception hierarchy
│   ├── models.py          # immutable dataclasses: DicomFile, DicomElement, ...
│   ├── loader.py          # safe open/parse of one file with pydicom
│   ├── metadata.py        # flattening, grouping, search index, descriptions
│   ├── importer.py        # recursive directory scan -> import results (sync, cancellable)
│   └── privacy.py         # tag classification (identifier / indirect identifier / safe)
├── validation/            # standards-based rule engine (depends on core models only)
│   ├── models.py          # Severity, Requirement, RuleDefinition, Finding, ValidationReport
│   ├── engine.py          # runs a profile against a parsed dataset, collects findings
│   ├── registry.py        # rule/profile lookup, version pinning
│   └── rules/             # one module per rule family; declarative where possible
├── imaging/               # pixel interpretation (NumPy, no Qt)
│   ├── models.py          # PixelInfo, PixelData (decoded array), WindowSettings
│   ├── decoder.py         # transfer-syntax aware decoding, explicit failure modes
│   ├── windowing.py       # rescale slope/intercept, MONOCHROME1/2, windowing
│   └── histogram.py       # histogram computation on decoded pixels
├── database/              # SQLite persistence (stdlib sqlite3, parameterised SQL)
│   ├── connection.py      # connection factory, PRAGMAs, error translation
│   ├── schema.py          # current DDL + version constant
│   ├── migrations.py      # ordered, transactional migrations keyed by user_version
│   └── repository.py      # sessions, files, validation runs, findings, settings
├── reports/               # export formats; consumes report models, never Qt models
│   ├── models.py          # privacy-minimised report model (no identifiers by default)
│   ├── builder.py         # validation result + technical summary -> report model
│   └── exporters/         # json_exporter.py, csv_exporter.py, html_exporter.py
├── networking/            # OPTIONAL, Phase 7 only; pynetdicom lives here exclusively
└── gui/                   # PySide6 only; thin views over core services
    ├── app.py             # QApplication bootstrap, theme, logging wiring
    ├── main_window.py     # sidebar + stacked pages + status bar
    ├── workers.py         # QThreadPool tasks bridging signals to sync core services
    ├── theme.py           # light/dark palettes
    └── pages/             # one widget per navigation entry
tests/
├── conftest.py
├── factories/             # synthetic DICOM dataset builders (pydicom, synthetic values)
├── test_core_*.py ...     # unit/integration tests mirroring package modules
└── test_gui_*.py          # pytest-qt, run with QT_QPA_PLATFORM=offscreen
```

Directory names are targets, not commitments to create empty packages now.

## 3. Layering and dependency rule

```text
            gui (PySide6, Qt models, workers)
                         │ calls plain Python services
                         ▼
   ┌─────────────┬───────────────┬──────────────┬──────────────┐
   │ validation  │   imaging     │   reports    │   database   │
   └──────┬──────┴───────┬───────┴──────┬───────┴──────┬───────┘
          └──────────────┴──────────────┴──────────────┘
                         ▼
                 core (models, loader, privacy)
                 networking (optional, isolated)
```

- Imports only point downward or sideways within the same layer. `core` imports nothing
  from the other subpackages. `validation` and `imaging` import only `core` (+ NumPy).
- `gui` never contains a rule, a pixel formula or a SQL string. Event handlers translate
  UI intent into a service call dispatched to a worker and render the result/error.
- No module imports `PySide6` except `gui`. No module imports `pynetdicom` except
  `networking`. Enforced by tests that scan imports.

## 4. Error handling policy

- One hierarchy rooted at `DicomInspectorError` in `core/errors.py`, e.g.
  `FileAccessError`, `NotADicomError`, `DicomParseError`, `UnsupportedTransferSyntaxError`,
  `PixelDecodeError`, `DatabaseError`, `MigrationError`, `ReportExportError`.
- Third-party exceptions are translated at the boundary where they occur
  (`pydicom`, `sqlite3`, file system) and chained with `raise ... from exc`.
- Expected per-file failures (one bad file in a folder) are results, not crashes:
  import and validation return structured outcomes per file.
- No bare `except:` and no silent swallowing. Unexpected exceptions surface as errors.
- GUI shows a user-facing message with the file display name and error category, never a
  raw traceback; the traceback goes to the debug log with sensitive values scrubbed.

## 5. Cross-cutting interfaces (conceptual, to be finalised with each phase)

| Concern | Decision |
|---|---|
| Long-running work | Core stays synchronous and pure. GUI runs it with `QThreadPool`/`QRunnable` (or `QThread` worker), passing a `progress` callback and a `cancel` event. No Qt types cross into core. |
| Large collections | Directory imports stream file-by-file; UI receives throttled progress and appends results incrementally. No unbounded full-dataset retention in memory. |
| Metadata-only pass | Load headers with pixel data deferred/not read; full pixel decoding only on explicit image preview. |
| File size safety | Configurable maximum file size for full parse and for pixel decoding; exceeding it is an explicit finding/error, never a silent truncation. |
| Validation rule identity | Stable string IDs namespaced by source, e.g. `BASE-ATTR-REQUIRED`, `IOD-SC-...`; each rule carries requirement type, severity, attribution and provenance (standard part/section or "application rule"). |
| Validation result | `Finding`: rule ID, severity (Error/Warning/Info), requirement type (Mandatory/Conditional/Optional/Recommended/Application), description, affected attribute (tag + keyword, if any), explanation, suggested action (optional). `ValidationReport`: profile ID/version, rule-set edition, findings, counts. No global "DICOM compliant" verdict. |
| Privacy boundary | Identifier values are classified in `core/privacy.py`. Logging, database persistence and report models accept only non-identifier fields by default. Revealing identifiers in the GUI is an explicit, session-scoped user action and is never exportable into reports. |
| Configuration | Defaults in code; user settings stored in SQLite `settings` table and/or env vars (e.g. `DICOM_INSPECTOR_DB_PATH`, `DICOM_INSPECTOR_LOG_LEVEL`). No secrets required. |

## 6. Key design decisions and rationale

### 6.1 Validation is data-driven and IOD-aware

DICOM requirements depend on the Information Object Definition (PS3.3) and on Type 1/1C/2/2C/3
semantics: Type 2 attributes are required but may be zero-length, Type 3 are optional and
must not be reported as missing. A single "required tag list" would be wrong. Therefore:

- Rules are declarative definitions (target attributes, requirement type, condition,
  severity, citation) executed by a small generic engine.
- Profiles select rules. A universal `base` profile checks file-level integrity (parse
  status, meta header, transfer syntax consistency, UID/date/time lexical validity, pixel
  attribute coherence). IOD profiles (e.g. Secondary Capture, CT Image, MR Image) list
  Type 1/2/1C/2C attributes with the standard edition they were taken from.
- Conditional rules are explicit predicates over the dataset and are unit-tested for the
  condition-true and condition-false branches.
- Every rule carries provenance. Passing the checks is reported as "no findings for
  profile X", never "DICOM compliant".

### 6.2 Image interpretation is explicit about capability

- Decoding is attempted only for transfer syntaxes the installed decoder stack supports;
  otherwise `UnsupportedTransferSyntaxError` names the syntax and the missing codec.
- Native uncompressed syntaxes come first. Optional pydicom pixel-data handlers are added
  only if justified and are reported in the UI as active decoders.
- Rescale slope/intercept, Pixel Representation (signed vs unsigned), Bits Allocated/Stored,
  High Bit, MONOCHROME1 inversion, Samples per Pixel and multi-frame layout are handled in
  one tested module. Never guess a bit layout.
- NumPy is the canonical decoded representation; Qt renders it. Pillow is not needed for
  display and is not planned as a dependency.
- Explicit pixel-decoded size limits guard against decompression bombs.

### 6.3 Persistence uses stdlib SQLite

- `sqlite3` directly via a repository; SQLAlchemy would add a dependency for no benefit at
  this scale (pynetdicom's optional SQLAlchemy is not required by the core package).
- Schema version tracked with `PRAGMA user_version`; migrations are an ordered list of
  callables applied in a transaction. Opening a DB with a newer version than the app
  supports fails cleanly.
- Planned tables: `inspections`, `imported_files`, `validation_runs`, `findings`,
  `reports` (reference only), `settings`. File content and pixel data are never stored.
- Persistence minimises identifiers: hashes, sizes, technical attributes and finding text
  only. No PatientName/ID/BirthDate/AccessionNumber. Absolute paths are stored only if
  the user enables location memory; otherwise history is hash-addressed.

### 6.4 Reports are privacy-preserving by construction

- The report model has no identifier-typed fields; builders cannot pass raw identifiers in.
- JSON/CSV are generated from the same model; HTML is rendered with auto-escaping of every
  value and no remote resources, scripts or file references.
- Reports are exported only on explicit user action after preview.

### 6.5 Networking (optional, last)

- Entirely contained in `networking/`, shipped as an optional dependency extra.
- Binds to `127.0.0.1` only by default, requires explicit configuration to start, never
  auto-connects, refuses to transmit data from files not explicitly marked as synthetic
  test data. Clearly labelled as a simulator. Not started before Phase 7 approval.

## 7. Logging

- Standard library `logging`, configured in one place; no logging import inside core logic
  that would tempt logging values.
- Logs record events, file IDs/hashes, rule IDs and error categories — never DICOM element
  values, patient identifiers or raw headers. Paths are shortened to basenames or hashed.
- Qt messages are routed into `logging` rather than printed to stderr.

## 8. Tooling and test architecture

- Ruff (lint + format) and mypy `--strict` as already configured. Typing pressure points
  will be isolated at library boundaries (pydicom dynamic `Dataset` access, PySide6
  signals) rather than weakening global strictness.
- pytest with synthetic `Dataset` factories only. A shared `dicom_factory` fixture set
  builds valid/unusual/broken datasets programmatically; no binary DICOM fixtures from
  real patients are ever committed.
- Coverage target 80% (existing `fail_under = 80`) kept; module-specific expectations for
  the validation engine and image math are higher.
- GUI tests use `pytest-qt` with `QT_QPA_PLATFORM=offscreen` locally and in CI; networked
  tests (Phase 7 only) bind ephemeral ports on localhost.

## 9. Packaging and environment

- Hatchling wheel target points at `src/dicom_inspector`.
- Runtime dependencies declared with compatible ranges in `pyproject.toml`; a committed
  lock file pins exact versions for reproducible installs (proposal: stop ignoring
  `uv.lock`; the existing `.gitignore` currently excludes it — needs your decision).
- Optional extras: `networking` (Phase 7). `dev` stays for contributors.
- Python support: `requires-python >= 3.12`; CI matrix aligned with tested versions
  (currently 3.12 and 3.13). Local default interpreter is 3.15, so the project venv must
  be created explicitly with a supported interpreter.

## 10. Docker's intended role

The existing Docker assets are preserved but are not part of the desktop runtime:
containers lack a desktop display and PySide6 wheels are large. Proposed use is a
**headless CLI/QA image** (inspect/validate/report on mounted synthetic data, run tests)
once the CLI exists. Until then the Dockerfile keeps building a non-root image whose
command is updated with the rename; its limitation (no GUI) is documented in the README.
GHCR publishing and release workflows already trigger on pushes/tags in the template and
will not be activated or pushed by this project work without your explicit instruction.
