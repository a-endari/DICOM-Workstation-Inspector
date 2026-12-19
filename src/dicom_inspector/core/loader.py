"""Safe pydicom-based loader. The metadata pass never loads pixel values.

Every failure is translated into a typed status or a value-free error; the
original pydicom/OS exception is chained for debugging but never put into
``public_message``.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Final

from pydicom import dcmread
from pydicom.dataset import FileDataset
from pydicom.errors import InvalidDicomError
from pydicom.uid import UID

from .metadata import flatten_dataset
from .models import DicomFile, FileStatus

__all__ = ["DEFAULT_MAX_FILE_SIZE", "hash_file", "load_dicom_file"]

DEFAULT_MAX_FILE_SIZE: Final = 512 * 1024 * 1024  # 512 MiB metadata-pass default
_HASH_CHUNK: Final = 1024 * 1024
_DEFERRED_READ_THRESHOLD: Final = 1024  # defer PixelData and other large values


def hash_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file, reading in fixed chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _failed(path: Path, status: FileStatus, size: int, message: str) -> DicomFile:
    return DicomFile(
        path=path,
        file_name=path.name,
        status=status,
        file_size_bytes=size,
        error=message,
    )


def load_dicom_file(
    path: str | os.PathLike[str], *, max_file_size: int = DEFAULT_MAX_FILE_SIZE
) -> DicomFile:
    """Open one file and return a structured result without decoding pixels.

    Files larger than ``max_file_size`` bytes are reported as ``TOO_LARGE``
    without parsing. A valid Part 10 file must have the ``DICM`` preamble, a
    readable File Meta Information group with a Transfer Syntax UID and at
    least one data element. Files without a Part 10 header are ``NOT_DICOM``.

    Values larger than a small threshold (including Pixel Data) are left
    deferred by pydicom and are only loaded on explicit access. Metadata
    extraction never accesses pixel values. Truncation inside a pixel value is
    not detected at this stage; it surfaces when pixels are decoded.
    """
    target = Path(path)
    try:
        if not target.is_file():
            return _failed(
                target, FileStatus.UNREADABLE, 0, "path is not a readable file"
            )
        size = os.stat(target).st_size
    except OSError:
        return _failed(target, FileStatus.UNREADABLE, 0, "file could not be read")
    if size > max_file_size:
        return _failed(
            target, FileStatus.TOO_LARGE, size, "file exceeds the size limit"
        )
    try:
        dataset = dcmread(target, defer_size=_DEFERRED_READ_THRESHOLD)
    except InvalidDicomError:
        return _failed(target, FileStatus.NOT_DICOM, size, "not a DICOM Part 10 file")
    except OSError:
        return _failed(target, FileStatus.UNREADABLE, size, "file could not be read")
    except (EOFError, KeyError, ValueError, AttributeError, TypeError):
        return _failed(
            target, FileStatus.PARSE_ERROR, size, "DICOM could not be parsed safely"
        )
    except Exception:  # noqa: BLE001 - pydicom raises decoder-specific exceptions
        return _failed(
            target, FileStatus.PARSE_ERROR, size, "DICOM could not be parsed safely"
        )
    if not isinstance(dataset, FileDataset):
        return _failed(target, FileStatus.NOT_DICOM, size, "not a DICOM Part 10 file")
    file_meta = getattr(dataset, "file_meta", None)
    syntax_uid = str(file_meta.get("TransferSyntaxUID", "")) if file_meta else ""
    if not syntax_uid:
        return _failed(
            target,
            FileStatus.PARSE_ERROR,
            size,
            "file meta or transfer syntax is missing",
        )
    if len(dataset) == 0:
        return _failed(
            target, FileStatus.PARSE_ERROR, size, "DICOM file contains no data elements"
        )
    try:
        digest = hash_file(target)
    except OSError:
        return _failed(target, FileStatus.UNREADABLE, size, "file could not be read")
    syntax_obj = UID(syntax_uid)
    pixel_present = any(int(tag) >> 16 == 0x7FE0 for tag in dataset.keys())
    return DicomFile(
        path=target,
        file_name=target.name,
        status=FileStatus.VALID,
        file_size_bytes=size,
        transfer_syntax_uid=syntax_uid,
        transfer_syntax_name=str(syntax_obj.name) if syntax_obj.name else syntax_uid,
        elements=flatten_dataset(dataset),
        sha256=digest,
        dataset=dataset,
        pixel_data_present=pixel_present,
    )
