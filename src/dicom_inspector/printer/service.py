"""Basic Grayscale Print Management SCP/SCU over pynetdicom."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydicom.dataset import Dataset
from pydicom.uid import generate_uid
from pynetdicom import AE, evt
from pynetdicom.sop_class import (
    BasicFilmBox,
    BasicFilmSession,
    BasicGrayscaleImageBox,
    Printer,
)

from ..networking.config import NetworkConfig


@dataclass(slots=True)
class PrintJob:
    film_session_uid: str
    film_box_uid: str
    image_boxes: dict[str, Dataset] = field(default_factory=dict)
    printed: bool = False


class VirtualPrinter:
    """Stateful Basic Grayscale Print Management SCP."""

    def __init__(self) -> None:
        self.jobs: dict[str, PrintJob] = {}

    def handle_create(self, event: evt.Event) -> tuple[int, Dataset]:
        instance_uid = str(event.request.AffectedSOPInstanceUID or generate_uid())
        if str(event.request.AffectedSOPClassUID) == str(BasicFilmSession):
            response = Dataset()
            response.SOPInstanceUID = instance_uid
            self.jobs[instance_uid] = PrintJob(instance_uid, "")
            return 0x0000, response
        if str(event.request.AffectedSOPClassUID) == str(BasicFilmBox):
            parent = str(getattr(event.attribute_list, "ReferencedFilmSessionSequence", ""))
            del parent
            response = Dataset()
            response.SOPInstanceUID = instance_uid
            return 0x0000, response
        if str(event.request.AffectedSOPClassUID) == str(BasicGrayscaleImageBox):
            response = Dataset()
            response.SOPInstanceUID = instance_uid
            return 0x0000, response
        return 0x0122, Dataset()

    def handle_set(self, event: evt.Event) -> tuple[int, None]:
        return 0x0000, None

    def handle_action(self, event: evt.Event) -> tuple[int, None]:
        if event.request.ActionTypeID != 1:
            return 0x0123, None
        return 0x0000, None


def start_printer_scp(config: NetworkConfig, printer: VirtualPrinter | None = None) -> Any:
    service = printer or VirtualPrinter()
    ae = AE(ae_title=config.ae_title)
    for sop_class in (Printer, BasicFilmSession, BasicFilmBox, BasicGrayscaleImageBox):
        ae.add_supported_context(sop_class)
    handlers = [
        (evt.EVT_N_CREATE, service.handle_create),
        (evt.EVT_N_SET, service.handle_set),
        (evt.EVT_N_ACTION, service.handle_action),
    ]
    return ae.start_server((config.host, config.port), block=False, evt_handlers=handlers)
