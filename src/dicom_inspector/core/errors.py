"""Exception hierarchy for DICOM Workstation Inspector.

All errors raised deliberately by the application derive from
:class:`DicomInspectorError`. Third-party exceptions (``pydicom``, ``sqlite3``,
OS file errors) are translated into this hierarchy at the module boundary that
calls them, chained with ``raise ... from exc`` so the original cause is kept
for debugging. Errors that wrap a sensitive third-party cause should use
``from None`` when surfaced to users so the original message is not displayed.

Messages written to :attr:`DicomInspectorError.public_message` are safe to
show to a user or write to a log: they must never contain DICOM element values
or patient identifiers. The default is the raw message, so callers that handle
sensitive data must pass an explicit, value-free ``public_message``.
"""

from __future__ import annotations

__all__ = [
    "ConfigurationError",
    "DatabaseError",
    "DicomInspectorError",
    "DicomParseError",
    "FileAccessError",
    "MigrationError",
    "NotADicomError",
    "PixelDecodeError",
    "ReportExportError",
    "UnsupportedTransferSyntaxError",
    "ValidationError",
]


class DicomInspectorError(Exception):
    """Base class for all deliberate application errors.

    Args:
        message: Technical diagnostic for developers. Kept on the exception for
            debugging and never displayed verbatim to users.
        public_message: Optional value-free message suitable for user-facing
            display and logs. Defaults to ``message`` for errors that carry no
            sensitive data.
    """

    def __init__(self, message: str, *, public_message: str | None = None) -> None:
        super().__init__(message)
        self.public_message = public_message if public_message is not None else message


class ConfigurationError(DicomInspectorError):
    """The application or a component was configured with invalid values."""


class FileAccessError(DicomInspectorError):
    """A file could not be accessed due to missing permissions or I/O failure."""


class NotADicomError(DicomInspectorError):
    """The input does not look like a DICOM Part 10 file."""


class DicomParseError(DicomInspectorError):
    """The input looks like DICOM but could not be parsed safely."""


class UnsupportedTransferSyntaxError(DicomInspectorError):
    """Pixel data uses a transfer syntax this build cannot decode."""


class PixelDecodeError(DicomInspectorError):
    """Pixel data is present but could not be decoded into a pixel array."""


class DatabaseError(DicomInspectorError):
    """A local database operation failed."""


class MigrationError(DatabaseError):
    """A database schema migration could not be applied."""


class ReportExportError(DicomInspectorError):
    """A report could not be generated or written."""


class ValidationError(DicomInspectorError):
    """Validation was requested for input that could not be loaded as valid DICOM."""
