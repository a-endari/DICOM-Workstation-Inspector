# Project Plan — DICOM Workstation Inspector

Status: **Phase 1 (Foundation) complete; Phase 2 awaits approval.** Section 2 is the
Phase 0 baseline snapshot retained as a historical record; current state is in the
README and CHANGELOG. Later-phase content remains planned.

## 1. Purpose

A desktop application for inspecting, validating and reporting on DICOM medical imaging
files, serving education, technical QA and development. It is **not** a diagnostic
workstation, not certified clinical software and not a compliance-certification tool.

## 2. Baseline: what exists today

Inspected on 2026-12-19. Git repository initialised on `main` with **no commits**; every
file is untracked and constitutes the baseline. Nothing has been modified or removed.

| Area | Baseline finding |
|---|---|
| Package | `src/my_project` with `__init__.py` (`__version__ = "0.1.0"`) and `main.py` (`greet` + `main` printing a greeting). |
| Tests | `tests/test_main.py` — 4 trivial tests for `greet`/`main`. |
| Packaging | Hatchling; project name/URLs/keywords still template (`python-template`); script `python-template = my_project.main:main`; `dependencies = []`. |
| Dev deps | `pytest`, `pytest-cov`, `mypy`, `ruff`, `pre-commit` declared twice: `[project.optional-dependencies].dev` and deprecated `[tool.uv].dev-dependencies`. `build` is missing although the build script uses `python -m build`. |
| Persisted installs | `requirements.txt` is comments only; `requirements-dev.txt` has unpinned `>=` ranges, not compiled pins. |
| Quality config | Ruff (E, W, F, I, B, C4, UP, N, S, ANN; line 88), mypy strict on `src`, coverage `source = ["src"]`, `fail_under = 80`, pytest strict markers, per-file test ignores. |
| Tooling drift | `.pre-commit-config.yaml` pins older Ruff (v0.4.10) and mypy (v1.10.0) than declared minimums; pre-commit mypy hook has no `additional_dependencies`, so it cannot see pydicom/numpy types. `Makefile` `load` uses `python3`; help text still says "Modern Python Project". |
| Scripts | `lint.sh` (ruff check, ruff format --check, mypy), `build.sh` (`python -m build`), `release.sh` (version bump in `pyproject.toml` and hardcoded `src/my_project/__init__.py`, commit, tag, push). |
| Docs | `README.md` is the full template manual; `CHANGELOG.md` template history; `docs/` empty (`.gitkeep`); `LICENSE` MIT. |
| Infra | `Dockerfile` multi-stage on `python:3.14-slim`, non-root `appuser`, `CMD python -m my_project.main`. `docker-compose.yml` app + test profile, image name `python-template:local`. `.devcontainer/` Python 3.13 image with name `python-template`. |
| CI | `ci.yml`: lint job (ruff, mypy) + test matrix Python 3.12/3.13 with `uv pip install --system -e ".[dev]"` and coverage. Other workflows: `docker.yml` (build; pushes GHCR on main/tags), `release.yml` (on tags, creates GitHub release), `codeql.yml` (Python analysis on push/PR/schedule). Dependabot and issue/PR templates. |
| Local environment | macOS arm64. `python3` on PATH is Homebrew **3.15.0**; 3.12.4 and 3.14.7 also installed. `uv 0.13.8` present. No `.venv`. None of pydicom, PySide6, NumPy, Pillow, pynetdicom, pytest, ruff, mypy installed for the system interpreter. |

## 3. What is preserved and reused

- `src/` layout, `tests/`, `scripts/`, `docs/`, `.github/`, `.devcontainer/`, Docker files.
- Hatchling build backend, Ruff + mypy strict + pytest + coverage settings, Makefile
  command surface, lint/build/release scripts (adapted, not rewritten from scratch).
- MIT licence, README as the single project overview (replaced with real project content
  in Phase 1), CHANGELOG updated per phase. Issue/PR templates kept as-is.

## 4. Identified problems to fix during implementation

1. Template identifiers everywhere (`python-template`, `my_project`, greetings).
2. Deprecated uv config and duplicated dev-dependency declarations.
3. Unpinned requirements files inconsistent with `pyproject.toml`.
4. Missing `build` tool for `scripts/build.sh`; missing `pytest-qt` when GUI phase starts.
5. Coverage `source = ["src"]` and `--cov=src` should target the renamed package.
6. Pre-commit hook versions/deps drift from project tool versions.
7. `release.sh` hardcodes old package path and would push if run — must never be run in
   this engagement; adapt paths only, do not execute.
8. `.gitignore` ignores `uv.lock`; reproducibility decision requested (Section 8).
9. Local default Python (3.15) differs from CI/target versions; explicit venv needed.
10. Docker assets assume a console app; they need an explicit, documented role.

## 5. Scope by module (realistic, phased)

| Module | In scope (phased) | Explicit non-goals / limits |
|---|---|---|
| 1 File management | Open single files; recursive folder import with worker thread; extension-agnostic detection by preamble/DICM; SHA-256 dedupe; per-file status; session grouping; size/safety limits. | No cloud, no DICOMDIR media import in initial release, no auto-organisation of files on disk. |
| 2 Metadata inspector | Structured grouped tree/table; name/tag search; filter; nested sequences; VR, VM, name, description, value; privacy masking. | Not a full dictionary browser for private tags (shown as "Private" with raw tag). |
| 3 Validation engine | Rule/profile registry; base structural + lexical rules from PS3.5/PS3.6/PS3.10; IOD profiles for a small verified set (starting with Secondary Capture and CT/MR Image); provenance; explicit requirement types. | No claim of complete conformance; no IHE profiles; no automatic correction of files. |
| 4 Image preview | Decoded native uncompressed grayscale/RGB, MONOCHROME1/2, signed/unsigned, rescale, window width/centre, zoom, histogram, multi-frame navigation, metadata panel. | Compressed syntaxes only as far as installed decoders support, otherwise explicit limitation message. Not for diagnosis. |
| 5 Database/history | SQLite with versioned migrations; sessions, imported-file records, hashes, validation summaries/findings, settings, report references. | No storage of pixel data or raw DICOM; identifiers not persisted. |
| 6 Reports | JSON, CSV, HTML from privacy-minimised model; preview before export; severity distinction. | No PDF in first release; no signatures. |
| 7 GUI | Sidebar navigation, modern styling, light/dark, background workers, progress/errors, keyboard accessible. | Desktop only. |
| 8 Networking (optional) | Maybe localhost-only Storage SCP + C-ECHO/C-STORE simulation with synthetic data. | Never real PACS, never real patient data, never automatic. Deferred until core stable and explicitly approved. |

## 6. Proposed dependency set

Versions are latest on PyPI at planning time; final pins are recorded in the lock file
when the environment is created and tested.

| Dependency | Section | Version constraint (proposed) | Rationale |
|---|---|---|---|
| `pydicom` | runtime | `>=3.0.2,<4` | DICOM parse/write; ships type hints (`py.typed`). |
| `numpy` | runtime | `>=2.0,<3` | Pixel array processing. |
| `PySide6` | runtime | `>=6.10,<7` (latest 6.12.1) | Desktop GUI. Large wheels; `PySide6-Essentials` is the fallback if Addons size is a problem. |
| `pynetdicom` | optional extra `networking` (Phase 7) | `>=3.0.4,<4` | Only if simulation is approved; requires `pydicom>=3,<4`. |
| `pytest` | dev | `>=9.1.1` (existing) | Tests. |
| `pytest-cov` | dev | `>=7.1.0` (existing) | Coverage. |
| `mypy` | dev | `>=2.3.0` (existing; latest 2.5.0) | Types. |
| `ruff` | dev | `>=0.16.0` (existing; latest 0.17.8) | Lint/format. |
| `pre-commit` | dev | `>=4.6.1` (existing) | Hooks. |
| `build` | dev (new) | `>=1.2` | Required by `scripts/build.sh` / `python -m build`. |
| `pytest-qt` | dev, added in GUI phase | `>=4.5` | Qt fixtures. |

Deliberately **not** added: Pillow (Qt renders NumPy arrays), SQLAlchemy (stdlib `sqlite3`
suffices), pandas/matplotlib (not needed for tables/histograms), any cloud/telemetry SDK.

## 7. Files: planned modifications and additions (by phase)

Modified in Phase 1 unless noted:

- `pyproject.toml` — name, description, keywords, URLs, script entry, dependencies, dev
  groups, coverage source, hatch wheel packages, mypy overrides if needed.
- `src/my_project/` → renamed `src/dicom_inspector/` (renamed files, not new design).
- `src/dicom_inspector/__init__.py`, `main.py` — real package docstring/version and entry.
- `tests/test_main.py` — rewritten for the real entry point.
- `requirements.txt`, `requirements-dev.txt` — regenerated consistently.
- `Makefile`, `scripts/lint.sh`, `scripts/build.sh`, `scripts/release.sh` — package paths,
  names, coverage target, help text; same script roles.
- `.pre-commit-config.yaml`, `.env.example`, `CHANGELOG.md`, `README.md`.
- `Dockerfile`, `docker-compose.yml`, `.devcontainer/*` — rename package references and
  document headless role (no forced GUI-in-Docker).
- `.github/workflows/ci.yml` — align with real install/test commands and dependencies.
  Other workflows only touched to fix renamed references; publishing remains untouched.
- `.gitignore` — only if lock-file decision is approved.

New files/directories, introduced when their phase starts:

- `docs/SECURITY_AND_PRIVACY.md` (Phase 1), `docs/TEST_STRATEGY.md` (Phase 1).
- `tests/factories/` synthetic DICOM builders (Phase 1).
- `src/dicom_inspector/{core,validation,imaging,database,reports,gui}` with their modules
  and mirrored tests phase by phase (see `ARCHITECTURE.md` §2).
- `src/dicom_inspector/networking/` only if Phase 7 is approved.

Nothing is planned for removal. `docs/.gitkeep` becomes redundant once docs exist; it can
stay harmlessly or be removed with your consent.

## 8. Open decisions for you (non-blocking, sensible defaults proposed)

1. **Lock file**: commit `uv.lock` for reproducible builds (recommended for an application)
   and remove it from `.gitignore`? Default: yes.
2. **Qt package**: full `PySide6` meta-package (simplest, large) vs `PySide6-Essentials`
   (smaller, contains QtCore/QtGui/QtWidgets used here)? Default: `PySide6-Essentials`,
   while still importing the `PySide6` namespace.
3. **Dev dependencies source**: single PEP 735 `[dependency-groups]` + `uv sync`, or keep
   `[project.optional-dependencies].dev` for pip compatibility? Default: `dependency-groups`
   as the one source; scripts/CI use `uv sync --extra networking` style only when needed.
4. **FileName/location persistence**: should history remember absolute paths by default
   (needed to reopen files from history) or only when a setting is enabled? Default:
   location memory off by default; history hash-addressed.

## 9. Definition of done per phase

- Feature merged into the working tree with type hints, Ruff clean, mypy strict clean.
- New behaviour covered by tests including failure paths; full suite run and actual result
  reported. No claim of passing tests without executing them.
- Docs/config updated in the same change; no planned feature described as implemented.
- Concise phase report: implemented, decisions, files created/modified/removed, test
  results, limitations, outstanding issues, proposed next step. Stop for approval before
  any new major phase that introduces substantial functionality.
- Git: never commit, push, tag or release automatically.
