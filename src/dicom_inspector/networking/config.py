"""Conservative networking configuration and validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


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
        if not self.host:
            raise ValueError("host must not be empty")
        if not 1 <= self.port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        if not 1 <= len(self.ae_title) <= 16:
            raise ValueError("AE title must be between 1 and 16 characters")
        if self.max_file_size <= 0 or self.storage_quota <= 0 or self.timeout <= 0:
            raise ValueError("limits and timeout must be positive")
