# Development Roadmap — DICOM Workstation Inspector

Status legend: **Done** · **Next** (awaits approval to start) · **Planned** · **Optional**.

| Phase | Theme | Status |
|---|---|---|
| 0 | Repository inspection and planning | Done (this document set) |
| 1 | Foundation | Done — see the Phase 1 report |
| 2 | Core DICOM processing | Done |
| 3 | Validation engine | Done |
| 4 | Image processing | Planned |
| 5 | Database and reporting | Planned |
| 6 | GUI | Planned |
| 7 | Networking simulation | Optional, deferred |
| 8 | Release preparation | Planned (no publishing) |

Each phase ends with the report format in `PROJECT_PLAN.md` §9 and a stop for approval
where the next step introduces substantial functionality. Phases are sequential because
each builds on tested interfaces from the previous one; small, clearly separable pieces
may overlap only with explicit approval.

---

## Phase 0 — Repository inspection and planning — DONE

Deliverables: `docs/PROJECT_PLAN.md`, `docs/ARCHITECTURE.md`, this roadmap. Source,
configuration and Git untouched.

---

## Phase 1 — Foundation — DONE

Goal: a clean, installable, tested skeleton named `dicom_inspector` with the template's
tooling working end to end.

Work items:
1. Rename `src/my_project` → `src/dicom_inspector`; update `__init__.py`, `main.py`.
2. `pyproject.toml`: real metadata, `dicom-inspector` entry point(s), runtime deps,
   dev dependency groups, coverage/hatch targets, mypy config adjustments only if needed.
3. Create project `.venv` with Python 3.12 (supported in CI matrix) via `uv`; install
   project + dev; regenerate `requirements.txt` / `requirements-dev.txt` pins.
4. Logging configuration (`utils`/`logging_config.py`) with scrubbing rules; exception
   hierarchy in `core/errors.py`.
5. CLI entry skeleton that is honest: `--version` and help work; unimplemented commands
   are not advertised as working.
6. pytest config (markers incl. `gui`, environments), first synthetic dataset factory
   module (`tests/factories`) used by a smoke test.
7. Adapt Makefile and all three scripts to the new package name; add a `make check`
   path that works; fix pre-commit hook pins and mypy hook deps.
8. Rewrite README for the real project (status = foundation, no claimed features yet);
   update CHANGELOG `[Unreleased]`; refresh `.env.example`; adapt Docker/devcontainer
   references; update CI to install real dependencies and run.
9. Add `docs/SECURITY_AND_PRIVACY.md` and `docs/TEST_STRATEGY.md`.

Exit criteria: fresh `make install-dev`, `make check`, `make test` succeed locally;
existing greeting tests replaced by real entry-point tests; no template identifiers in
package code; `.github` actions kept valid (not executed unless you ask).

Files: see `PROJECT_PLAN.md` §7. Nothing removed.

---

## Phase 2 — Core DICOM processing — DONE

Goal: safely turn files on disk into typed, privacy-classified domain data.

Work items:
- `core/loader.py`: pydicom-based open with explicit outcomes: valid, not DICOM, unreadable,
  parse error, too large; handle missing extensions, preamble-less files only if pydicom
  accepts them with Part-10 meta; never read pixel data for metadata pass.
- `core/models.py`: `DicomFile`, `FileStatus`, `DicomElement` (name, tag, VR, VM, value,
  description, nested children), `StudyInfo` etc. — immutable where practical.
- `core/metadata.py`: flatten dataset including nested sequences, group into Patient /
  Study / Series / Equipment / Image / Acquisition / Technical; VR + VM + dictionary
  description extraction; search by tag name/keyword/number; filtering.
- `core/privacy.py`: tag sensitivity classes; masking helper.
- `core/importer.py`: deterministic recursive scan, extension-agnostic, per-file results,
  SHA-256 hashing, duplicate detection by content hash, progress callback + cancellation.
- Tests: synthetic valid files (several modalities, Explicit/Implicit Little Endian,
  Big Endian, no extension), non-DICOM with `.dcm`, truncated/garbage, nested sequences,
  multi-valued elements, search and grouping, duplicates, cancellation, size limit.

Exit criteria: core importable without GUI packages installed; unit tests green; mypy
strict clean on core.

Outcome: implemented in `src/dicom_inspector/core/` (`models`, `loader`, `metadata`,
`privacy`, `importer`); `core` imports without PySide6; 119 tests pass with branch
coverage above 95%; Ruff and mypy strict are clean. The loader intentionally accepts
only DICOM Part 10 files (preamble + File Meta Information) and never reads deferred
pixel data during the metadata pass. Privacy masking passes only `STANDARD` values
through; direct, quasi and private values become `[masked]`.

---

## Phase 3 — Validation engine — DONE

Goal: independent, configurable, standards-traceable validation.

Work items:
- Establish authoritative sources: DICOM PS3.3 (IOD attribute types), PS3.6 (data
  dictionary, UID registry), PS3.5 (value encodings), PS3.10 (file format). Record the
  standard edition used in a `standards.py` provenance module. Verify each rule's
  attribution before coding it; no invented requirements.
- `validation/models.py`: `Severity`, `RequirementType`, `RuleDefinition`, `Finding`,
  `ValidationReport`, `Profile`.
- `validation/engine.py` + `registry.py`: profile-driven execution, isolated rule errors
  become internal-error findings rather than crashing a run; deterministic ordering.
- Base rules: required File Meta information (as a group-level check where the standard
  requires it), Transfer Syntax presence/consistency with meta group length/version,
  UID syntax (digits/dots, components, length ≤ 64), DA/TM/DT lexical validity,
  suspicious inconsistent values (e.g., negative/zero dimensions, Bits Stored > Bits
  Allocated, High Bit out of range, Samples per Pixel vs Photometric Interpretation),
  VR conformance for checked attributes.
- IOD profiles: begin with SOP Classes whose attribute tables can be carefully verified:
  Secondary Capture Image Storage and CT/MR Image Storage as candidates; each mandatory
  (Type 1), required-but-empty-allowed (Type 2), conditional (Type 1C/2C), optional
  (Type 3) treated distinctly. Conditional predicates documented with source.
- Provenance and explanations on every rule; suggested corrective action where clear.
- Tests per rule: pass, fail, boundary, condition true/false; multi-finding datasets;
  profiles/config selection; never report Type 3 absence as an error.

Exit criteria: engine runs headless; test matrix covers each rule both ways; coverage
report reviewed for validation package; docs list implemented rules and limitations.

Outcome: implemented in `src/dicom_inspector/validation/` (models, standards provenance,
registry/profiles, isolated engine, base and SC/CT/MR rules); 33 rules in the registry
(19 base; profile totals 26 CT, 26 MR, 25 SC). `validate_dataset`/`validate_file`
return deterministic findings with rule ID, severity, requirement type, correction and
PS3.3/3.5/3.6/3.10 2026e references. 140 validation tests plus the existing suite pass,
with Ruff, mypy strict and branch coverage above 90% total. See
`docs/VALIDATION_RULES.md` for the exact implemented rules and honest limitations.

---

## Phase 4 — Image processing

Goal: technically honest technical preview.

Work items:
- `imaging/decoder.py`: inspect transfer syntax; support native uncompressed
  (Explicit/Implicit VR Little Endian, Explicit VR Big Endian) via pydicom + NumPy;
  return typed errors naming unsupported syntax/codec; pixel decode size guard.
- `imaging/models.py`/`windowing.py`: Bits Allocated/Stored/High Bit, Pixel
  Representation signed/unsigned, Rescale Slope/Intercept honouring, MONOCHROME1/2,
  RGB (Planar Configuration), Window Width/Centre application, auto-range fallback
  reported to caller; multi-frame indexing and Number of Frames consistency.
- `histogram.py`: histogram over selected frame's displayed range.
- Tests with synthetic pixel arrays: exact expected arrays for signed/unsigned, slope
  and intercept, photometric inversion, window edges, RGB, multi-frame, malformed
  dimensions, unsupported syntax error messages.

Exit criteria: pure functions verified numerically; no Qt in tests; failures explicit.

---

## Phase 5 — Database and reporting

Goal: local history and privacy-preserving exports.

Work items:
- `database/connection.py`: open/create DB, foreign keys on, WAL optional, error
  translation, thread affinity documented (per-thread connections or serialized access).
- `schema.py` + `migrations.py`: versioned schema, transactional migrations, newer-schema
  rejection, tests for fresh create, upgrade from each prior version, rollback on failure.
- `repository.py`: sessions, file registration, validation result storage and retrieval,
  report references, settings. Parameterised queries only.
- `reports/`: privacy-minimised report model; JSON, CSV, HTML exporters; taxonomy of
  severities; HTML auto-escaped, self-contained; deterministic ordering.
- Tests: CRUD, persistence across reopen, DB errors (locked/corrupt path), schema
  versioning, each exporter, severity counts, absence of identifiers in output.

Exit criteria: all exporters round-trip/parse in tests; HTML escaping test with hostile
values; no patient identifiers in stored/report fixtures.

---

## Phase 6 — GUI

Goal: professional desktop experience over the tested services.

Work items:
- Add `pytest-qt` and GUI test setup. `gui/app.py`, `main_window.py` with sidebar
  navigation (Dashboard, Import, Metadata, Validation, Image Preview, Reports, History,
  Settings), status bar, light/dark themes.
- Worker infrastructure (QThreadPool/QRunnable or QThread) for import, validation,
  decoding and export with progress + cancel; UI thread never blocks.
- Import page: file/folder chooser, background results table, invalid/duplicate states.
- Metadata page: grouped expandable tree, search by name/tag, filter, sequences, privacy
  masking.
- Validation page: profile choice, run, findings table coloured by severity, details pane,
  summary.
- Image Preview: zoom, frame selector, histogram, windowing controls or informational
  display of W/L, clear decode-error panel.
- Reports page: format selection, preview, save dialog; History page; Settings page.
- Tests (`pytest-qt`, offscreen): navigation between pages, import via temp dir, metadata
  rendering, validation display, error dialog path, worker completion.

Exit criteria: GUI tests pass offscreen locally; manual smoke run documented; no business
logic in event handlers (review).

---

## Phase 7 — Networking simulation (OPTIONAL — only with explicit approval)

Preconditions: core stable; verify current APIs against official pynetdicom docs first.

- Localhost-only Storage SCP, C-ECHO and C-STORE test client using synthetic datasets.
- Explicit configuration to start/connect, no auto-connect, never real PACS or real data.
- Clear simulation labelling; tests on localhost ephemeral port with synthetic data.
- Optional dependency extra; not imported by other packages.

Not started unless you approve it after Phase 6.

---

## Phase 8 — Release preparation (no publishing)

- Review code quality, type coverage, test coverage, docs accuracy, privacy review,
  packaging (fresh wheel/sdist build, install-from-wheel smoke test), usability pass.
- Finalise README (features implemented, screenshots from synthetic data only, limits),
  CHANGELOG, version decision. No commits, tags, pushes or releases without your explicit
  permission.
