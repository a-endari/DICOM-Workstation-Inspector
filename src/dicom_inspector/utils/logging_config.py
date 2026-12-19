"""Logging configuration for DICOM Workstation Inspector.

Privacy contract
----------------
Log records created by this application carry event names, error categories,
counts and hashes only. DICOM element values, patient identifiers and full
file paths must never be passed to a logger. As a second line of defence,
:class:`SensitiveValueFilter` redacts records that look like they contain a
file-system path, a DICOM UID or a patient identifier pattern, on every record
emitted under the ``dicom_inspector`` logger namespace.

The filter is a safety net, not a licence to log sensitive values: patterns
cannot recognise every identifier (for example a free-text patient name).

Standard library only: this module must remain importable without Qt or
pydicom so it can be used from the CLI, the GUI and tests alike.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Final

__all__ = [
    "LOG_LEVEL_ENV_VAR",
    "SensitiveValueFilter",
    "configure_logging",
    "get_log_level",
]

LOG_LEVEL_ENV_VAR: Final = "DICOM_INSPECTOR_LOG_LEVEL"
_FORMAT: Final = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
_DEFAULT_LOG_LEVEL: Final = logging.INFO

# Patterns that should never reach a log sink. They are deliberately broad:
# redacting a harmless string is acceptable, leaking an identifier is not.
_PATH_PATTERN: Final = re.compile(
    r"""(?x)
    (?:[A-Za-z]:\\[^\s'"]+)          # Windows drive path
    | (?:~?/(?:[^\s'"]+/)*[^\s'"]+)  # POSIX absolute or home-rooted path
    """
)
_UID_PATTERN: Final = re.compile(r"\b\d+(?:\.\d+){3,}\b")
_PATIENT_FIELD_PATTERN: Final = re.compile(
    r"(?i)\b(?:patient[_ ]?(?:name|id|birth(?:date|date)?))\s*[=:]\s*\S+"
)
_REDACTED: Final = "[redacted]"


def _redact(value: str) -> str:
    """Return ``value`` with path-like, UID-like and identifier-like text redacted."""
    redacted = _PATH_PATTERN.sub(_REDACTED, value)
    redacted = _UID_PATTERN.sub(_REDACTED, redacted)
    return _PATIENT_FIELD_PATTERN.sub(_REDACTED, redacted)


class SensitiveValueFilter(logging.Filter):
    """Redact accidental sensitive values from fully formatted log records.

    The filter runs after formatting so every argument has been rendered. It
    never raises for ordinary records; records that cannot be formatted are
    passed through untouched for logging's own error handling.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact sensitive patterns in the record message in place."""
        try:
            message = record.getMessage()
        except (TypeError, ValueError):
            return True
        redacted = _redact(message)
        if redacted != message:
            record.msg = redacted
            record.args = None
        return True


def get_log_level(default: int = _DEFAULT_LOG_LEVEL) -> int:
    """Return the configured log level from the environment.

    Reads ``DICOM_INSPECTOR_LOG_LEVEL``. An unset or unrecognised value falls
    back to ``default`` (INFO) so a typo can never silence the logs.
    """
    raw = os.environ.get(LOG_LEVEL_ENV_VAR)
    if raw is None:
        return default
    level = logging.getLevelName(raw.strip().upper())
    return level if isinstance(level, int) else default


def configure_logging(level: int | None = None) -> None:
    """Configure logging for the application.

    Idempotent: calling it repeatedly does not add duplicate handlers. The
    handler writes to ``stderr`` and applies :class:`SensitiveValueFilter`.
    The handler is attached to the ``dicom_inspector`` logger (not the root
    logger) with ``propagate = False`` so host configuration cannot duplicate
    or drop application records.

    Args:
        level: Explicit log level. When ``None`` the level is read from the
            environment via :func:`get_log_level`.
    """
    app_logger = logging.getLogger("dicom_inspector")
    app_logger.setLevel(level if level is not None else get_log_level())
    app_logger.propagate = False

    if any(getattr(h, "name", None) == __name__ for h in app_logger.handlers):
        return

    handler = logging.StreamHandler()  # writes to stderr
    handler.name = __name__
    handler.setFormatter(logging.Formatter(_FORMAT))
    handler.addFilter(SensitiveValueFilter())
    app_logger.addHandler(handler)
