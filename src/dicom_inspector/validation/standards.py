"""Authoritative DICOM Standard provenance for validation rules.

The text was checked against the official current DICOM Standard (2026e) on
2026-12-19.  Each rule carries immutable references back to this module so a
finding can always be traced to a part, clause/table, and public URL.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "ACCESS_DATE",
    "EDITION",
    "PS3_3",
    "PS3_5",
    "PS3_6",
    "PS3_10",
    "StandardReference",
    "reference",
]

EDITION = "2026e"
ACCESS_DATE = "2026-12-19"

_PS3_3_URL = "https://dicom.nema.org/medical/dicom/current/output/chtml/part03/"
_PS3_5_URL = "https://dicom.nema.org/medical/dicom/current/output/chtml/part05/"
_PS3_6_URL = "https://dicom.nema.org/medical/dicom/current/output/chtml/part06/"
_PS3_10_URL = "https://dicom.nema.org/medical/dicom/current/output/chtml/part10/"

PS3_3 = "PS3.3"
PS3_5 = "PS3.5"
PS3_6 = "PS3.6"
PS3_10 = "PS3.10"


@dataclass(frozen=True, slots=True)
class StandardReference:
    """One immutable citation in the DICOM Standard."""

    part: str
    edition: str
    section: str
    title: str
    url: str


def reference(part: str, section: str, title: str, url: str) -> StandardReference:
    """Build a reference using the verified 2026e edition."""
    return StandardReference(
        part=part, edition=EDITION, section=section, title=title, url=url
    )


# Frequently used clauses, kept together so rule definitions stay readable.
FILE_FORMAT = reference(
    PS3_10,
    "7",
    "DICOM File Format",
    f"{_PS3_10_URL}chapter_7.html",
)
FILE_META = reference(
    PS3_10,
    "7.1, Table 7.1-1",
    "DICOM File Meta Information",
    f"{_PS3_10_URL}chapter_7.html#sect_7.1",
)
VR_ENCODING = reference(
    PS3_5,
    "6.2, Table 6.2-1",
    "Value Representation (VR)",
    f"{_PS3_5_URL}sect_6.2.html",
)
ELEMENT_ENCODING = reference(
    PS3_5,
    "7",
    "Value Encoding",
    f"{_PS3_5_URL}chapter_7.html",
)
UID_ENCODING = reference(
    PS3_5,
    "9.1",
    "UID Encoding Rules",
    f"{_PS3_5_URL}chapter_9.html#sect_9.1",
)
DATA_DICTIONARY = reference(
    PS3_6,
    "6",
    "Data Dictionary",
    f"{_PS3_6_URL}chapter_6.html",
)
IMAGE_PIXEL_MACRO = reference(
    PS3_3,
    "C.7.6.3, Table C.7-11c",
    "Image Pixel Description Macro",
    f"{_PS3_3_URL}sect_C.7.6.3.html#sect_C.7.6.3.3",
)
