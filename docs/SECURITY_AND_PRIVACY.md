# Security and Privacy — DICOM Workstation Inspector

Status: **All phases 1–10 implemented.** This document states what the software actually does and the limits of the implemented controls. See
[ARCHITECTURE.md](ARCHITECTURE.md) for the target design.

## 1. Scope and responsible use

DICOM Workstation Inspector is an offline, educational and quality-assurance tool
for people who already understand DICOM files. It is **not** a medical device, is not
cleared or certified for clinical use, and must not be used for diagnosis or patient
care. Passing its future checks will never mean that a file or study is "DICOM
compliant"; findings will describe specific rules from named profiles.

## 2. Current implementation (Phases 1–10)

### 2.1 Network, persistence and telemetry

- The package makes no outbound network connections by default, contains no analytics or
  telemetry, and requires no accounts, API keys or secrets.
- Phase 3 validation is read-only over the in-memory pydicom dataset. Findings
  contain rule IDs, severity, requirement type, tag names, explanations and
  provenance, never copied identifier values.
- The optional local SQLite history database (Phase 5) stores hashes, sizes, technical
  attributes, findings and settings; never DICOM content or pixel data. No
  PatientName/ID/BirthDate/AccessionNumber. Parameterised SQL only.
- Report exporters (Phase 5) generate JSON, CSV and HTML from a privacy-minimised model
  with no identifier-typed fields. HTML is self-contained and auto-escaped.
- The optional networking layer (Phase 7) binds `127.0.0.1` by default, requires
  explicit configuration to start, and never auto-connects.
- The virtual printer SCP (Phase 8) also requires explicit start and binds only the
  configured interface.

### 2.2 Deliberately minimal environment input

- The only environment variable read at runtime is `DICOM_INSPECTOR_LOG_LEVEL`
  (`utils/logging_config.py`). It accepts a standard level name; unrecognised
  values fall back to `INFO`. `.env` files are **not** loaded automatically.
- `dicom-inspector check` imports `numpy` and `pydicom` and prints only their names
  and versions. `check` opens no DICOM file. Phase 2 adds library functions
  (`core.loader`, `core.importer`) that open files read-only when called by code
  or tests; no CLI command exposes them yet.

### 2.3 Error model

All deliberate application exceptions derive from `DicomInspectorError`
(`core/errors.py`). Each error carries a technical message and a `public_message`
for presentation to users. Later adapters around pydicom, sqlite and the file system
are required to translate low-level exceptions with `raise ... from exc` and to
supply a value-free public message. In Phase 1 only the hierarchy and this convention
exist; no third-party boundary is wired up yet.

### 2.4 Logging and redaction safety net

`utils.logging_config.configure_logging()` attaches a single `stderr` handler to the
`dicom_inspector` logger with `propagate = False`. It is idempotent. The handler's
`SensitiveValueFilter` redacts the *formatted message* of a record when it matches:

- Windows drive paths, POSIX absolute or `~/` home-rooted paths;
- dot-separated numeric identifiers with at least four components (DICOM UIDs);
- `patient id/name/birthdate` style `key=value` or `key: value` fields.

If redaction changes the message, the record's message and arguments are replaced
with the redacted text. Normal messages are unchanged.

**These patterns are a last-resort safety net, not a guarantee.** Important limits:

- The filter cannot recognise free-text names, institutions, accession numbers,
  dates or pixel content that do not match its patterns.
- It only inspects the formatted record message. Exception tracebacks and stack
  information are rendered later by the logging formatter and are **not** scrubbed.
- It cannot stop a developer from explicitly logging a sensitive value.

Therefore the rule for all code is: log events, counts, error categories and rule
IDs only. **Never pass DICOM element values, patient identifiers, raw headers, pixel
data or full file paths to a logger**, and do not log exception tracebacks whose
messages may embed such values. The filter exists only to catch accidents; tests
check both redaction and that ordinary messages pass through unchanged.

### 2.5 Data in the repository and tests

- Only **synthetic** data is used: the test factory builds datasets in memory with
  a reserved synthetic UID root, `SYNTHETIC^TEST` as the patient name and
  `SYNTHETIC-0001` as the ID. No real patient data is included.
- `.gitignore` excludes `*.dcm`, `*.dicom`, `*.dcm.*` and `*.ima` while allowing
  explicitly reviewed fixtures under `tests/**/fixtures/`. Do not weaken this to
  add real data. Do not attach real DICOM files to issues or discussions.

### 2.6 Supply chain

- Runtime (`pydicom 3.0.2`, `numpy 2.5.5`) and development tools are pinned in
  `uv.lock`; `requirements.txt` and `requirements-dev.txt` are hashed exports.
- `.pre-commit-config.yaml` includes `detect-private-key` and `check-added-large-files`
  in addition to Ruff and mypy. Pre-commit hooks are not mandatory for a commit in
  this session and were not activated remotely.
- No secrets are required by the project or by its CI tests. Publishing workflows
  remain in the repository but were not triggered, and this repository has no
  configured remote.

## 3. Planned controls (not yet implemented)

These are requirements for the phases that introduce the relevant capability. They
must not be described as present behaviour until implemented and tested. The Phase 3
validation row is now implemented (see `docs/VALIDATION_RULES.md`); later rows remain
planned or optional.

| Phase | Capability | Planned security/privacy control |
|---|---|---|
| 2 | Core DICOM processing | Treat every file as untrusted input. Extension-agnostic parsing through pydicom with explicit outcomes for non-DICOM, unreadable, malformed and oversize files. Configurable maximum file size; exceeding limits is an explicit error/finding, never silent truncation. Hashing for identity/dedupe. Identifier classification lives in the data model (`core/privacy.py`). |
| 3 | Validation engine | Read-only rule evaluation; findings carry rule IDs, explanations and provenance, never copied identifier values. Passing a profile is reported as "no findings for profile X", not a global compliance verdict. |
| 4 | Image processing | Explicit unsupported transfer-syntax and decode errors; guards against malformed dimensions and decompression bombs (maximum decoded size). No Qt dependency; decoded arrays are not logged or persisted by default. |
| 5 | Local history database | Optional and off by default. Stores hashes, sizes, technical attributes, findings and settings; never DICOM content or pixel data. No PatientName/ID/BirthDate/AccessionNumber. Absolute paths stored only if the user opts into location memory; history is hash-addressed otherwise. Parameterised SQL only; schema version checked. |
| 5 | Reports | Reports are generated from a privacy-minimised model with no identifier-typed fields by default. Export only on explicit user action after preview. HTML is self-contained and auto-escaped, with no remote resources or scripts. |
| 6 | GUI | Qt messages routed into `logging`. Identifier values are revealed only by explicit, session-scoped user action and are never exportable into reports. User-facing errors carry a display name and category, not raw tracebacks. |
| 7 (optional) | Networking simulation | Only if separately approved. Entirely inside `networking/`; binds `127.0.0.1` by default, requires explicit configuration, never auto-connects, accepts only synthetic test data, clearly labelled as a simulator. Never a real PACS. |

## 4. Handling a suspected problem

There is no public security contact or issue tracker URL configured for this
repository yet, and no released version. Report suspected vulnerabilities or
accidental patient-data exposure privately to the repository owner through the
channel you already use, and include only the minimum information needed to
reproduce the issue. Do not send real patient data. If real data was accidentally
committed to a copy of this repository, treat it as a privacy incident for that
copy and remove it according to your organisation's policy; this project cannot
revoke copies others have made.
