# Dockerfile — headless runtime for DICOM Workstation Inspector
#
# The image runs the same CLI as a local install. It does NOT include Qt, so
# the planned GUI cannot run inside the container; use it for automation, CI
# smoke checks and future headless validation workflows only.
# =============================================================================
# Stage 1: builder — installs dependencies into an isolated venv
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /app

# Copy uv binary from the official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Create a virtual environment and put it on PATH for subsequent steps
RUN uv venv .venv
ENV PATH="/app/.venv/bin:$PATH"

# Copy project metadata files required by Hatchling build backend
COPY pyproject.toml uv.lock LICENSE README.md ./
COPY src/ ./src/

# Install locked runtime dependencies and this project (no dev tools, no GUI
# extra). --no-editable avoids relying on the source tree at runtime.
RUN uv sync --locked --no-dev --no-install-project \
    && uv pip install --no-cache-dir --no-deps .

# =============================================================================
# Stage 2: runtime — lean final image, no build tools
# =============================================================================
FROM python:3.12-slim AS runtime

WORKDIR /app

# Create a non-root user — running as root inside a container is a bad idea
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup --no-create-home appuser

# Copy only the virtual environment built in stage 1
COPY --from=builder /app/.venv .venv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER appuser

ENTRYPOINT ["dicom-inspector"]
CMD ["check"]
