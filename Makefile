# =============================================================================
# Makefile — common development tasks for DICOM Workstation Inspector
# =============================================================================
# Tools resolve from the project virtual environment when present.
#   make install-dev   creates .venv (Python 3.12) and installs everything
#   make check         lint + format check + strict type check
#   make test-cov      tests with branch coverage report (fails under 80 %)
# =============================================================================
.PHONY: help install install-dev run check-cli lint format format-check \
        type-check check test test-cov build clean docker-build docker-run \
        docker-compose-up pre-commit-install docs

UV             ?= uv
PYTHON_VERSION ?= 3.12
VENV_DIR       ?= .venv
VENV_PYTHON    := $(VENV_DIR)/bin/python
VENV_BIN       := $(VENV_DIR)/bin
SRC            := src
TESTS          := tests
PYTHONPATH_SRC := PYTHONPATH=$(SRC)
IMAGE          ?= dicom-inspector:local

# Default target — show help
help:
	@echo ""
	@echo "  DICOM Workstation Inspector — available commands:"
	@echo ""
	@echo "  Setup"
	@echo "    make install             Sync runtime dependencies into .venv"
	@echo "    make install-dev         Create .venv (Python $(PYTHON_VERSION)) and install dev tools"
	@echo "    make pre-commit-install  Install pre-commit hooks"
	@echo ""
	@echo "  Run"
	@echo "    make check-cli           Run the CLI environment check (no DICOM features yet)"
	@echo ""
	@echo "  Quality"
	@echo "    make lint                Run Ruff linter"
	@echo "    make format              Run Ruff formatter"
	@echo "    make format-check        Verify formatting without changes"
	@echo "    make type-check          Run Mypy (strict) on src"
	@echo "    make check               Lint + format check + type check"
	@echo ""
	@echo "  Testing"
	@echo "    make test                Run tests"
	@echo "    make test-cov            Run tests with branch coverage (fails < 80%)"
	@echo ""
	@echo "  Build"
	@echo "    make build               Build sdist and wheel"
	@echo "    make clean               Remove build and cache artifacts"
	@echo ""
	@echo "  Docker (headless CLI only; the GUI is not available in the container)"
	@echo "    make docker-build        Build the runtime image ($(IMAGE))"
	@echo "    make docker-run          Run the container entry point"
	@echo "    make docker-compose-up   Start the compose stack"
	@echo ""

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
# Runtime only: no optional extras. The GUI extra (planned) is installed with
# `uv sync --extra gui` once it exists.
install:
	$(UV) sync --locked --no-dev

# Development: runtime + dev group (pytest, ruff, mypy, build, pre-commit).
install-dev:
	$(UV) sync --locked --python $(PYTHON_VERSION)

pre-commit-install:
	$(VENV_BIN)/pre-commit install

# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
check-cli:
	$(VENV_PYTHON) -m dicom_inspector.main check

# ---------------------------------------------------------------------------
# Quality
# ---------------------------------------------------------------------------
lint:
	$(VENV_BIN)/ruff check $(SRC) $(TESTS)

format:
	$(VENV_BIN)/ruff format $(SRC) $(TESTS)

format-check:
	$(VENV_BIN)/ruff format --check $(SRC) $(TESTS)

type-check:
	$(VENV_BIN)/mypy $(SRC)

check: lint format-check type-check

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------
test:
	$(VENV_BIN)/pytest $(TESTS)

test-cov:
	$(VENV_BIN)/pytest --cov=dicom_inspector --cov-report=term-missing --cov-report=html $(TESTS)

# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
build:
	$(VENV_PYTHON) -m build

clean:
	rm -rf dist/ build/ *.egg-info/ .pytest_cache/ .mypy_cache/ .ruff_cache/
	find . -path ./.venv -prune -o -type d -name __pycache__ -exec rm -rf {} +
	find . -path ./.venv -prune -o -type f -name "*.pyc" -delete
	rm -rf htmlcov/ .coverage coverage.xml

# ---------------------------------------------------------------------------
# Docker
# ---------------------------------------------------------------------------
docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm $(IMAGE)

docker-compose-up:
	docker compose up --build

# ---------------------------------------------------------------------------
# Docs (MkDocs is not part of the Phase 1 dependency set)
# ---------------------------------------------------------------------------
docs:
	@echo "Documentation lives in docs/ (Markdown). No docs site generator is configured yet."
