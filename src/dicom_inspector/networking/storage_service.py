"""DICOM Storage SCU/SCP helpers with bounded safe storage."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from pydicom import dcmread, dcmwrite
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError
from pydicom.uid import (
    UID,
    ExplicitVRBigEndian,
    ExplicitVRLittleEndian,
    ImplicitVRLittleEndian,
)
from pynetdicom import AE, AllStoragePresentationContexts, evt

from .config import NetworkConfig, validate_ae_title
from .storage import store_object


@dataclass(frozen=True, slots=True)
class StoreResult:
    success: bool
    status: int | None
    path: Path | None
    message: str


def encode_received(dataset: Dataset) -> bytes:
    """Serialize a received dataset as a Part 10 object in its negotiated syntax.

    pydicom carries the negotiated encoding on the dataset, not just on its
    file meta information. Let it choose the dataset encoding while enforcing
    the Part 10 preamble, prefix and file meta information.
    """
    transfer_syntax = str(dataset.file_meta.TransferSyntaxUID)
    try:
        output = BytesIO()
        dcmwrite(output, dataset, enforce_file_format=True)
    except (AttributeError, TypeError, ValueError, OSError) as exc:
        raise ValueError(
            f"Could not encode the received dataset ({transfer_syntax})."
        ) from exc
    return output.getvalue()


def start_storage_scp(config: NetworkConfig) -> Any:
    def handle_store(event: evt.Event) -> int:
        dataset = event.dataset
        dataset.file_meta = event.file_meta
        try:
            payload = encode_received(dataset)
        except ValueError:
            return 0xA700
        store_object(payload, config)
        return 0x0000

    ae = AE(ae_title=config.ae_title)
    for context in AllStoragePresentationContexts:
        if context.abstract_syntax is not None:
            ae.add_supported_context(context.abstract_syntax, context.transfer_syntax)
    return ae.start_server(
        (config.host, config.port),
        block=False,
        evt_handlers=[(evt.EVT_C_STORE, handle_store)],
    )


def send_file(
    config: NetworkConfig, path: str | Path, remote_ae_title: str
) -> StoreResult:
    """Send one Part 10 object, translating I/O and association failures to a result.

    ``config.timeout`` bounds connection, association negotiation, DIMSE and
    network inactivity through pynetdicom's corresponding AE timeout settings.
    """
    try:
        validate_ae_title(remote_ae_title)
        source = Path(path)
        if source.stat().st_size > config.max_file_size:
            return StoreResult(
                False, None, None, "DICOM object exceeds the configured size limit."
            )
        dataset = dcmread(source, force=False)
        sop_class = str(dataset.SOPClassUID)
    except (OSError, InvalidDicomError, AttributeError, ValueError) as exc:
        return StoreResult(False, None, None, f"Could not read DICOM object: {exc}")

    try:
        ae = AE(ae_title=config.ae_title)
        ae.acse_timeout = config.timeout
        ae.connection_timeout = config.timeout
        ae.dimse_timeout = config.timeout
        ae.network_timeout = config.timeout
        # Offer each syntax separately: pynetdicom's SCU requires an accepted
        # context matching the source encoding and cannot transcode the dataset.
        # Keep the source first, then other native syntaxes where possible.
        source_syntax = getattr(dataset.file_meta, "TransferSyntaxUID", None)
        syntaxes: list[UID] = []
        if source_syntax is not None:
            syntaxes.append(UID(str(source_syntax)))
        for syntax in (
            ExplicitVRLittleEndian,
            ImplicitVRLittleEndian,
            ExplicitVRBigEndian,
        ):
            if syntax not in syntaxes:
                syntaxes.append(syntax)
        # pynetdicom permits at most 128 proposed presentation contexts; four
        # syntaxes per object always stays within that limit.
        for syntax in syntaxes:
            ae.add_requested_context(sop_class, syntax)
        association = ae.associate(config.host, config.port, ae_title=remote_ae_title)
    except (OSError, RuntimeError, ValueError) as exc:
        return StoreResult(False, None, None, f"Could not establish association: {exc}")
    if not association.is_established:
        return StoreResult(
            False, None, None, "DICOM association could not be established."
        )
    try:
        status = association.send_c_store(dataset)
        code = getattr(status, "Status", None)
        return StoreResult(
            code == 0x0000,
            code,
            None,
            "C-STORE completed."
            if code == 0x0000
            else f"C-STORE returned a failure status ({code}).",
        )
    except (RuntimeError, OSError, ValueError, AttributeError) as exc:
        return StoreResult(False, None, None, f"C-STORE failed: {exc}")
    finally:
        association.release()
