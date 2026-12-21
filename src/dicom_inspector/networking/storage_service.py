"""DICOM Storage SCU/SCP helpers with bounded safe storage."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from pydicom import dcmread, dcmwrite
from pynetdicom import AE, AllStoragePresentationContexts, evt

from .config import NetworkConfig
from .storage import store_object


@dataclass(frozen=True, slots=True)
class StoreResult:
    success: bool
    status: int | None
    path: Path | None
    message: str


def start_storage_scp(config: NetworkConfig) -> Any:
    def handle_store(event: evt.Event) -> int:
        dataset = event.dataset
        dataset.file_meta = event.file_meta
        output = BytesIO()
        dcmwrite(output, dataset, write_like_original=False)
        store_object(output.getvalue(), config)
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
    source = Path(path)
    if source.stat().st_size > config.max_file_size:
        return StoreResult(
            False, None, None, "DICOM object exceeds the configured size limit."
        )
    dataset = dcmread(source, force=False)
    ae = AE(ae_title=config.ae_title)
    ae.add_requested_context(str(dataset.SOPClassUID))
    association = ae.associate(config.host, config.port, ae_title=remote_ae_title)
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
            else "C-STORE returned a failure status.",
        )
    finally:
        association.release()
