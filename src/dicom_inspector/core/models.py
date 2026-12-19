"""Immutable domain models shared by the application layers.

The raw pydicom ``Dataset`` is kept on :class:`DicomFile` for validation and
image decoding. Display code should use the extracted :class:`DicomElement`
tree. Logs and reports must use identifiers, counts and statuses, never values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from pydicom.dataset import Dataset

from .privacy import Sensitivity

__all__ = [
    "DicomElement",
    "DicomFile",
    "FileStatus",
    "MetadataGroup",
]


class FileStatus(StrEnum):
    """Outcome of opening one path as a DICOM file."""

    VALID = "valid"
    NOT_DICOM = "not_dicom"
    UNREADABLE = "unreadable"
    PARSE_ERROR = "parse_error"
    TOO_LARGE = "too_large"


class MetadataGroup(StrEnum):
    """Display grouping for metadata elements."""

    PATIENT = "Patient"
    STUDY = "Study"
    SERIES = "Series"
    EQUIPMENT = "Equipment"
    IMAGE = "Image"
    ACQUISITION = "Acquisition"
    TECHNICAL = "Technical"
    OTHER = "Other"


@dataclass(frozen=True, slots=True)
class DicomElement:
    """One display-ready metadata element, with recursive sequence children.

    ``children`` holds one tuple of elements per sequence item. For non-sequence
    elements it is empty. ``value`` is a printable rendering for display only.
    """

    tag: str
    tag_number: int
    name: str
    keyword: str
    vr: str
    vm: str
    value: str
    group: MetadataGroup
    sensitivity: Sensitivity
    children: tuple[tuple[DicomElement, ...], ...] = ()


@dataclass(frozen=True, slots=True)
class DicomFile:
    """Result of loading one file. The wrapped pydicom dataset is not copied."""

    path: Path
    file_name: str
    status: FileStatus
    file_size_bytes: int = 0
    transfer_syntax_uid: str | None = None
    transfer_syntax_name: str | None = None
    elements: tuple[DicomElement, ...] = ()
    error: str | None = None
    sha256: str | None = None
    dataset: Dataset | None = field(default=None, repr=False, compare=False)
    pixel_data_present: bool = False
    duplicate: bool = False
    duplicate_of: str | None = None

    @property
    def is_valid(self) -> bool:
        """Return whether the file was opened successfully."""
        return self.status == FileStatus.VALID and self.dataset is not None
