"""Deterministic directory import with hashing, duplicates, progress and cancel.

The importer is synchronous and UI-agnostic. Callers may pass a
``threading.Event`` as ``cancel`` and a progress callback ``(done, total)``.
Every candidate file produces exactly one result; expected per-file failures
never raise. Duplicate detection compares SHA-256 content hashes among valid
files, keeping the first path in sorted order as canonical.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

from .loader import DEFAULT_MAX_FILE_SIZE, hash_file, load_dicom_file
from .models import DicomFile, FileStatus

__all__ = ["ImportResult", "ImportSummary", "import_paths", "summarize"]

logger = logging.getLogger("dicom_inspector.importer")

ProgressCallback = Callable[[int, int], None]
_CANCELLED_ERROR: Final = "cancelled before processing"


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Outcome of importing a batch of paths."""

    files: tuple[DicomFile, ...]
    cancelled: bool
    scanned_entries: int

    @property
    def valid_count(self) -> int:
        """Number of successfully parsed files, including duplicates."""
        return sum(1 for f in self.files if f.status == FileStatus.VALID)

    @property
    def duplicate_count(self) -> int:
        """Number of valid files whose content repeats an earlier file."""
        return sum(1 for f in self.files if f.duplicate)

    @property
    def unique_valid_count(self) -> int:
        """Number of distinct valid contents."""
        return self.valid_count - self.duplicate_count


@dataclass(frozen=True, slots=True)
class ImportSummary:
    """Privacy-safe aggregate counts for logging and display."""

    total: int
    valid: int
    duplicates: int
    invalid: int
    cancelled: bool


def summarize(result: ImportResult) -> ImportSummary:
    """Return aggregate counts without paths, hashes or values."""
    return ImportSummary(
        total=len(result.files),
        valid=result.valid_count,
        duplicates=result.duplicate_count,
        invalid=len(result.files) - result.valid_count,
        cancelled=result.cancelled,
    )


def _walk_directory(root: Path, found: list[Path]) -> None:
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(filenames):
            found.append(Path(current) / name)


def _expand_inputs(inputs: Iterable[str | os.PathLike[str]]) -> list[Path]:
    found: list[Path] = []
    for item in inputs:
        path = Path(item)
        if path.is_dir() and not path.is_symlink():
            _walk_directory(path, found)
        else:
            found.append(path)
    # Deterministic order regardless of directory listing order or input order.
    return sorted(found, key=lambda p: str(p))


def import_paths(
    inputs: Iterable[str | os.PathLike[str]] | str | os.PathLike[str],
    *,
    max_file_size: int = DEFAULT_MAX_FILE_SIZE,
    progress: ProgressCallback | None = None,
    cancel: threading.Event | None = None,
) -> ImportResult:
    """Import files and directories; each candidate yields one result.

    Directory traversal is recursive, sorted and does not follow directory
    symlinks. File extensions are ignored. The first valid file for a hash is
    canonical; later identical files are marked ``duplicate``.
    """
    source: Iterable[str | os.PathLike[str]]
    if isinstance(inputs, (str, os.PathLike)):
        source = [inputs]
    else:
        source = inputs
    candidates = _expand_inputs(source)
    total = len(candidates)
    seen_hashes: dict[str, Path] = {}
    results: list[DicomFile] = []
    cancelled = False
    for index, path in enumerate(candidates):
        if cancel is not None and cancel.is_set():
            cancelled = True
            break
        loaded = load_dicom_file(path, max_file_size=max_file_size)
        digest = loaded.sha256
        if loaded.status == FileStatus.VALID and digest is not None:
            canonical = seen_hashes.get(digest)
            if canonical is not None:
                loaded = replace(loaded, duplicate=True, duplicate_of=str(canonical))
            else:
                seen_hashes[digest] = path
        results.append(loaded)
        if progress is not None:
            progress(index + 1, total)
    summary = summarize(ImportResult(tuple(results), cancelled, total))
    logger.info(
        "import finished: total=%d valid=%d duplicates=%d invalid=%d cancelled=%s",
        summary.total,
        summary.valid,
        summary.duplicates,
        summary.invalid,
        summary.cancelled,
    )
    return ImportResult(tuple(results), cancelled, total)


def hash_path(path: str | os.PathLike[str]) -> str:
    """Hash any file for content identity; raises ``FileAccessError`` on I/O errors."""
    from .errors import FileAccessError

    try:
        return hash_file(Path(path))
    except OSError as exc:
        raise FileAccessError(
            "file could not be hashed", public_message="file could not be read"
        ) from exc
