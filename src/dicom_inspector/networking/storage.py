"""Safe file handling for received DICOM objects."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ..core.errors import FileAccessError
from .config import NetworkConfig


def store_object(payload: bytes, config: NetworkConfig) -> Path:
    if len(payload) > config.max_file_size:
        raise FileAccessError(
            "Incoming DICOM object exceeds the configured size limit."
        )
    config.storage_directory.mkdir(parents=True, exist_ok=True)
    used = sum(
        path.stat().st_size
        for path in config.storage_directory.iterdir()
        if path.is_file()
    )
    if used + len(payload) > config.storage_quota:
        raise FileAccessError("Incoming DICOM object would exceed the storage quota.")
    digest = hashlib.sha256(payload).hexdigest()
    target = config.storage_directory / f"{digest}.dcm"
    try:
        target.write_bytes(payload)
    except OSError as exc:
        raise FileAccessError("Could not store the received DICOM object.") from exc
    return target
