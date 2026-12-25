"""DICOM Verification SCU/SCP helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pynetdicom import AE
from pynetdicom.sop_class import Verification  # type: ignore[attr-defined]

from .config import NetworkConfig, validate_ae_title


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
    """Send C-ECHO using the configured local title and response timeouts."""
    called = remote_ae_title or "DICOM_INSPECTOR"
    try:
        validate_ae_title(called)
        ae = AE(ae_title=config.ae_title)
        ae.acse_timeout = config.timeout
        ae.connection_timeout = config.timeout
        ae.dimse_timeout = config.timeout
        ae.network_timeout = config.timeout
        ae.add_requested_context(Verification)
        association = ae.associate(config.host, config.port, ae_title=called)
    except (OSError, RuntimeError, ValueError) as exc:
        return EchoResult(False, None, f"Could not establish association: {exc}")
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
            else f"C-ECHO returned a failure status ({code}).",
        )
    except (RuntimeError, OSError, ValueError, AttributeError) as exc:
        return EchoResult(False, None, f"C-ECHO failed: {exc}")
    finally:
        association.release()
