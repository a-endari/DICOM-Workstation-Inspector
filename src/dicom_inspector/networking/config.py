"""Conservative networking configuration and validation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path


def validate_ae_title(ae_title: str) -> str:
    """Validate the printable ASCII application-entity titles accepted here."""
    if not isinstance(ae_title, str) or not 1 <= len(ae_title) <= 16:
        raise ValueError("AE title must be between 1 and 16 characters")
    if not ae_title.strip() or any(
        not 0x20 <= ord(char) <= 0x7E or char == "\\" for char in ae_title
    ):
        raise ValueError(
            "AE title must contain at least one non-space printable ASCII "
            "character and no backslashes"
        )
    return ae_title


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


@dataclass(frozen=True, slots=True)
class NetworkConfig:
    host: str = "127.0.0.1"
    port: int = 11112
    ae_title: str = "DICOM_INSPECTOR"
    max_file_size: int = 256 * 1024 * 1024
    storage_quota: int = 1024 * 1024 * 1024
    storage_directory: Path = Path("received")
    timeout: float = 10.0

    def __post_init__(self) -> None:
        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError("host must not be empty")
        if (
            not isinstance(self.port, int)
            or isinstance(self.port, bool)
            or not 1 <= self.port <= 65535
        ):
            raise ValueError("port must be between 1 and 65535")
        validate_ae_title(self.ae_title)
        if not _is_positive_int(self.max_file_size) or not _is_positive_int(
            self.storage_quota
        ):
            raise ValueError(
                "file size and storage quota limits must be positive integers"
            )
        if (
            isinstance(self.timeout, bool)
            or not isinstance(self.timeout, (int, float))
            or not math.isfinite(self.timeout)
            or self.timeout <= 0
        ):
            raise ValueError("timeout must be a finite positive number")
        if not isinstance(self.storage_directory, (str, Path)):
            raise ValueError("storage directory must be a path")
        if not str(self.storage_directory):
            raise ValueError("storage directory must not be empty")
