"""Core DICOM processing services — pure Python with no GUI dependencies.

Submodules are intentionally importable independently; the convenience names
below are the stable public surface for the rest of the application.
"""

from .importer import ImportResult, ImportSummary, import_paths, summarize
from .loader import DEFAULT_MAX_FILE_SIZE, hash_file, load_dicom_file
from .metadata import (
    flatten_dataset,
    format_tag,
    group_elements,
    iter_elements,
    matches_query,
    search_elements,
)
from .models import DicomElement, DicomFile, FileStatus, MetadataGroup
from .privacy import MASK, Sensitivity, classify_tag, mask_value

__all__ = [
    "DEFAULT_MAX_FILE_SIZE",
    "MASK",
    "DicomElement",
    "DicomFile",
    "FileStatus",
    "ImportResult",
    "ImportSummary",
    "MetadataGroup",
    "Sensitivity",
    "classify_tag",
    "flatten_dataset",
    "format_tag",
    "group_elements",
    "hash_file",
    "import_paths",
    "iter_elements",
    "load_dicom_file",
    "mask_value",
    "matches_query",
    "search_elements",
    "summarize",
]
