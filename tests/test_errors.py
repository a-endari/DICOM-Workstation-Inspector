"""Tests for the application exception hierarchy."""

from __future__ import annotations

import pytest

from dicom_inspector.core import errors
from dicom_inspector.core.errors import (
    ConfigurationError,
    DatabaseError,
    DicomInspectorError,
    DicomParseError,
    FileAccessError,
    MigrationError,
    NotADicomError,
    PixelDecodeError,
    ReportExportError,
    UnsupportedTransferSyntaxError,
    ValidationError,
)

ALL_ERRORS = [
    ConfigurationError,
    DatabaseError,
    DicomParseError,
    FileAccessError,
    MigrationError,
    NotADicomError,
    PixelDecodeError,
    ReportExportError,
    UnsupportedTransferSyntaxError,
    ValidationError,
]


@pytest.mark.parametrize("error_type", ALL_ERRORS)
def test_every_error_derives_from_base(error_type: type[DicomInspectorError]) -> None:
    assert issubclass(error_type, DicomInspectorError)
    assert issubclass(error_type, Exception)


def test_migration_error_is_a_database_error() -> None:
    assert issubclass(MigrationError, DatabaseError)


def test_public_message_defaults_to_message() -> None:
    err = NotADicomError("missing DICM prefix at offset 128")
    assert err.public_message == "missing DICM prefix at offset 128"
    assert str(err) == "missing DICM prefix at offset 128"


def test_explicit_public_message_is_separate_from_technical_message() -> None:
    cause = ValueError("raw patient value LEAKY")
    err = DicomParseError(
        "failed parsing element (0010,0010): LEAKY",
        public_message="The file could not be parsed.",
    )
    err.__cause__ = cause
    assert err.public_message == "The file could not be parsed."
    assert "LEAKY" not in err.public_message
    assert "LEAKY" in str(err)
    assert err.__cause__ is cause


def test_raise_from_chains_original_error() -> None:
    with pytest.raises(FileAccessError) as excinfo:
        try:
            raise PermissionError("permission denied")
        except PermissionError as exc:
            raise FileAccessError("cannot open file") from exc
    assert isinstance(excinfo.value.__cause__, PermissionError)


def test_public_exports_match_defined_errors() -> None:
    exported = set(errors.__all__)
    expected = {cls.__name__ for cls in ALL_ERRORS} | {"DicomInspectorError"}
    assert exported == expected
