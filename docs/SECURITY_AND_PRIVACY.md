# Security and Privacy — DICOM Workstation Inspector

Status: **working-tree implementation; no release published.** This document
describes controls that exist and their limits. It is not a security audit,
certification, or a promise of compliance. The [README](../README.md) and
[CHANGELOG](../CHANGELOG.md) are the current capability references;
[ARCHITECTURE.md](ARCHITECTURE.md) records the original design intent.

## 1. Scope and responsible use

DICOM Workstation Inspector is an educational and technical quality-assurance
toolkit. It is **not** a medical device, is not cleared or certified for
clinical use, and must not be used for diagnosis or patient care. Passing
implemented checks never means that a file, study or network is "DICOM
compliant"; findings describe specific implemented rules. It is not a device
scanner, patient-record browser or substitute for vendor/PACS support.

Use only systems and data you are authorised to test. Local loopback labs with
synthetic objects are the recommended starting point. Testing a known external
endpoint requires its owner's approval and real network settings.

## 2. Current controls and their limits

### 2.1 Network, persistence and telemetry

- The package contains no analytics, telemetry, accounts or API-key handling.
  Importing it, opening a local file and `check` do not initiate a network
  connection. Starting a listener is an explicit action. `echo` and `send`
  make outbound connections only when called; there is no automatic discovery,
  scanning, retry loop or background connection to devices.
- The library `NetworkConfig` defaults to `127.0.0.1`, port `11112`, with size
  and quota limits. The **CLI `receive` defaults to `0.0.0.0`**, meaning all
  interfaces, and an empty directory scan is not a filtering mechanism. Pass
  `--host 127.0.0.1` to restrict it to loopback. Starting a listener does not
  require a firewall prompt on every platform.
- There is no DICOM TLS, source-address allowlist, requestor authentication or
  AE-title ownership verification. Plain DICOM associations are not encrypted
  or authenticated by this tool. Whoever can reach the listener may attempt the
  advertised services; an AE title is not a credential. Limit exposure at the
  host/network layer and stop the listener when finished.
- The experimental printer scaffold uses the same network transport. Its
  success replies do not establish that a film was composed, rendered or
  printed; do not expose it as a production print service. See the README.
- `send` transmits actual local DICOM content and `echo` is only a Verification
  request. `send --dry-run` opens no association. Timeouts and per-input checks
  are useful safeguards, not proof that a receiver will accept anything.
- Accepted receiver objects are encoded and written in full under the chosen
  storage directory. The filename is the SHA-256 of the stored bytes, not
  metadata-controlled text. Stored objects can contain full PHI, pixel data
  and embedded content; hashing the filename is not de-identification or
  encryption. Use a dedicated directory and protect it accordingly.
- The receiver checks an encoded object's size and a quota calculated from
  existing regular files in the storage directory before writing. These
  checks are not a secure sandbox or an atomic guarantee against file-system
  failures. Validation display happens after storage; it never erases an
  object that fails a rule. `--no-validate` only skips display.
- Validation is read-only over the in-memory dataset. Findings carry rule IDs,
  severity, technical explanations and tags, not copied DICOM element values.
  That does not mean a validation report proves anonymity or correctness.
- The optional SQLite library stores inspection records, object SHA-256
  hashes, sizes, load statuses, validation finding text/tags and settings.
  It does not store raw DICOM files or pixel data and has no dedicated patient
  identifier columns or absolute-path column in its current schema. Finding
  text and caller-supplied setting values still require care; SQLite is not
  encrypted by this project. The CLI `inspect` command does not create this
  history. The current SQLite migration support is schema version 1 only.
- JSON, CSV and HTML validation reports are built from a separate
  privacy-minimised `Report` model containing profile ID and findings, not
  DICOM element values. The HTML exporter escapes its fields and emits a
  self-contained table with no scripts or remote resources. CSV is not
  automatically safe for every spreadsheet application; do not open untrusted
  exports with macros enabled. Treat all reports as potentially sensitive.

### 2.2 Local inputs and deliberately minimal environment input

- The application code directly reads one environment variable:
  `DICOM_INSPECTOR_LOG_LEVEL` (`utils/logging_config.py`). It accepts a standard
  level name; an unset or unrecognised value falls back to `INFO`. The project
  does not load `.env` files automatically.
- `dicom-inspector check` imports `numpy` and `pydicom`, prints their names and
  versions, and opens no DICOM file. It does not check optional extras.
- `inspect` reads the requested local file, masks identifier values in its
  optional metadata display unless `--no-mask` is explicit, and can write a
  chosen export with `--out`. Display and export are separate: a report export
  uses the findings model, not the unmasked display.
- `load_dicom_file` opens local input for metadata with a default 512 MiB
  limit and defers large values. It does not read Pixel Data at that stage.
  The pixel decoder supports only native uncompressed syntaxes and applies an
  explicit decoded-size limit; it is not a general codec sandbox.
- `send` reads the inputs or directories explicitly named. `convert` reads one
  explicitly named PNG/JPEG and writes the chosen output (a sibling `.dcm` by
  default) using a temporary file and replacement. The image can contain
  identifying details, and `convert` defaults are not anonymization.
- `receive --storage-dir DIR` creates/writes `DIR`, and `send --dir DIR`
  recursively enumerates regular files under the directory you choose. These
  are explicit file-system actions, not background indexing.
- Optional extras are separate: `networking` provides `pynetdicom`,
  `imaging` provides Pillow for `convert`, and `gui` provides the desktop shell.
  The GUI currently has labelled placeholder tabs, not working privacy or
  inspection controls; it must not be relied on for redaction.

### 2.3 Error model and diagnostic output

Deliberate application exceptions derive from `DicomInspectorError`
(`core/errors.py`) and carry technical and public messages where implemented.
That does not make every printed error value-free. Some network and CLI paths
return or print a library exception string, file path, endpoint or other
diagnostic detail; `send` isolates unexpected per-file transport exceptions so
one failure need not abort a batch. The validation/report models deliberately
exclude copied element values, but terminal errors and logs are still
potentially sensitive. Do not paste unfiltered output into tickets, reports or
shared chat. This is a boundary limitation, not a claim of exhaustive
exception sanitisation.

### 2.4 Logging and redaction safety net

`utils.logging_config.configure_logging()` attaches a single `stderr` handler to
the `dicom_inspector` logger with `propagate = False`. It is idempotent. The
handler's `SensitiveValueFilter` redacts the *formatted message* of a record
when it matches:

- Windows drive paths, POSIX absolute or `~/` home-rooted paths;
- dot-separated numeric identifiers with at least four components (DICOM UIDs);
- `patient id/name/birthdate` style `key=value` or `key: value` fields.

If redaction changes the message, its message and arguments are replaced with
the redacted text. Normal messages are unchanged.

**These patterns are a last-resort safety net, not a guarantee.** Important
limits:

- The filter cannot recognise free-text names, institutions, accession numbers,
  dates or pixel content that do not match its patterns.
- It only inspects the fully formatted record message. Exception tracebacks and
  stack information are rendered later by a logging formatter and are **not**
  scrubbed.
- It does not apply to ordinary `print()` output, exported reports, SQLite
  records, received files or DICOM traffic.
- It cannot stop code from explicitly logging a sensitive value.

Therefore log events, counts, error categories and rule IDs only. **Never pass
DICOM element values, patient identifiers, raw headers, pixel data or full
file paths to a logger**, and do not log exception tracebacks whose messages
may embed such values. Tests check both redaction and ordinary messages
passing through unchanged. Treat network terminal logs, paths, reports and
database files as potentially sensitive even though the filter exists.

### 2.5 Data in the repository and tests

- Only **synthetic** data is used by the suite: the test factory builds
  datasets in memory with a reserved synthetic UID root, `SYNTHETIC^TEST` as the
  patient name and `SYNTHETIC-0001` as the ID. No real patient data is included.
- `.gitignore` excludes `*.dcm`, `*.dicom`, `*.dcm.*` and `*.ima` while allowing
  explicitly reviewed fixtures under `tests/**/fixtures/`. Do not weaken this
  to add real data. Do not attach real DICOM files to issues or discussions.
- Automated loopback networking tests use generated objects and ephemeral
  ports. They do not establish PACS interoperability, hospital-network safety
  or clinical suitability. The CLI's default wide bind is a real exposure risk
  outside a controlled lab.

### 2.6 Supply chain

- Runtime (`pydicom 3.0.2`, `numpy 2.5.5`) and development tools are pinned in
  `uv.lock`; `requirements.txt` and `requirements-dev.txt` are hashed exports.
  `pyproject.toml` remains the source for supported ranges and optional extras.
- `.pre-commit-config.yaml` includes `detect-private-key` and
  `check-added-large-files` in addition to Ruff and mypy. Pre-commit hooks are
  not mandatory for every commit and were not activated remotely here.
- No secrets are required by the project or its tests. CI and publishing
  workflows are not triggered by this documentation change; no remote was
  configured or push made as part of it.

## 3. Not implemented or not guaranteed

Do not infer these protections from the historical roadmap:

| Area | Current limit |
|---|---|
| Discovery and interrogation | No device discovery, address/host scanning, node enumeration, C-FIND, C-MOVE, C-GET or Modality Worklist. `echo` tests only the supplied configured endpoint. |
| Transport security and access | No DICOM TLS, mutual authentication, per-requestor authorisation or source allowlist. TLS-only endpoints are not handled. DICOM traffic is not encrypted by this tool. |
| Network diagnosis | Statuses and timeouts describe this attempt. The tool does not inspect packet loss, DNS internals, certificates, firewall policy or PACS database state. C-ECHO success does not prove storage, query or clinical workflow acceptance. |
| File and image handling | No complete conformance or malware verdict. Limited validation profiles and native uncompressed decoding only; compressed pixel transfer syntaxes are rejected explicitly. Conversion is not anonymization. |
| Received data and history | Received bytes are stored full fidelity, not quarantined or encrypted. SQLite history is not a complete audit log or access-controlled PHI vault; reports and logs require their own privacy review. |
| GUI and printer | GUI tabs are placeholders. Printer handlers acknowledge limited requests but do not store a complete film job or render/print film, and there is no Print SCU. No production PACS/printer deployment should rely on either. |

## 4. Handling a suspected problem

There is no public security contact or issue tracker URL configured for this
repository yet, and no released version. Report suspected vulnerabilities or
accidental patient-data exposure privately to the repository owner through the
channel you already use, and include only the minimum information needed to
reproduce the issue. Do not send real patient data. If real data was accidentally
committed to a copy of this repository, treat it as a privacy incident for that
copy and remove it according to your organisation's policy; this project cannot
revoke copies others have made.
