"""DICOM Verification SCU/SCP helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pynetdicom import AE
from pynetdicom.sop_class import Verification  # type: ignore[attr-defined]

from .config import NetworkConfig


@dataclass(frozen=True, slots=True)
class EchoResult:
    success: bool
    status: int | None
    message: str


def start_echo_scp(config: NetworkConfig) -> Any:
    ae = AE(ae_title=config.ae_title)
    ae.add_supported_context(Verification)
    return ae.start_server((config.host, config.port), block=False)


def echo(config: NetworkConfig, remote_ae_title: str | None = None) -> EchoResult:
    ae = AE(ae_title=config.ae_title)
    ae.add_requested_context(Verification)
    association = ae.associate(
        config.host, config.port, ae_title=remote_ae_title or "DICOM_INSPECTOR"
    )
    if not association.is_established:
        return EchoResult(False, None, "DICOM association could not be established.")
    try:
        status = association.send_c_echo()
        code = getattr(status, "Status", None)
        return EchoResult(
            code == 0x0000,
            code,
            "C-ECHO completed."
            if code == 0x0000
            else "C-ECHO returned a failure status.",
        )
    finally:
        association.release()
