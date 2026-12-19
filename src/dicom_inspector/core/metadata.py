"""Flatten pydicom datasets into immutable, groupable metadata elements.

Element values are rendered for display only. Nothing here logs values.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

from pydicom.datadict import dictionary_description, keyword_for_tag
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence
from pydicom.valuerep import PersonName

from .models import DicomElement, MetadataGroup
from .privacy import classify_tag

__all__ = [
    "flatten_dataset",
    "format_tag",
    "group_elements",
    "iter_elements",
    "matches_query",
    "search_elements",
]

_MAX_DEPTH = 32
_MAX_SEQUENCE_ITEMS = 500
_MAX_VALUE_CHARACTERS = 2000
_MAX_VM_ITEMS = 64

_GROUP_BY_PREFIX: tuple[tuple[str, MetadataGroup], ...] = (
    ("IssuerOfPatient", MetadataGroup.PATIENT),
    ("OtherPatient", MetadataGroup.PATIENT),
    ("Patient", MetadataGroup.PATIENT),
    ("Study", MetadataGroup.STUDY),
    ("ReferencedStudy", MetadataGroup.STUDY),
    ("Accession", MetadataGroup.STUDY),
    ("Series", MetadataGroup.SERIES),
    ("ReferencedSeries", MetadataGroup.SERIES),
    ("Station", MetadataGroup.EQUIPMENT),
    ("Manufacturer", MetadataGroup.EQUIPMENT),
    ("Institution", MetadataGroup.EQUIPMENT),
    ("Device", MetadataGroup.EQUIPMENT),
    ("Detector", MetadataGroup.EQUIPMENT),
    ("SoftwareVersion", MetadataGroup.EQUIPMENT),
    ("InstitutionalDepartment", MetadataGroup.EQUIPMENT),
    ("Pixel", MetadataGroup.IMAGE),
    ("Rows", MetadataGroup.IMAGE),
    ("Columns", MetadataGroup.IMAGE),
    ("Bits", MetadataGroup.IMAGE),
    ("HighBit", MetadataGroup.IMAGE),
    ("Photometric", MetadataGroup.IMAGE),
    ("SamplesPerPixel", MetadataGroup.IMAGE),
    ("PlanarConfiguration", MetadataGroup.IMAGE),
    ("NumberOfFrames", MetadataGroup.IMAGE),
    ("Window", MetadataGroup.IMAGE),
    ("Rescale", MetadataGroup.IMAGE),
)

_ACQUISITION_KEYWORDS: frozenset[str] = frozenset(
    {
        "Modality",
        "AcquisitionDate",
        "AcquisitionTime",
        "AcquisitionDateTime",
        "AcquisitionDuration",
        "AcquisitionNumber",
        "SequenceName",
        "ScanningSequence",
        "SequenceVariant",
        "ScanOptions",
        "MRAcquisitionType",
        "KVP",
        "ExposureTime",
        "Exposure",
        "RepetitionTime",
        "EchoTime",
        "InversionTime",
        "FlipAngle",
        "SliceThickness",
        "SpacingBetweenSlices",
        "MagneticFieldStrength",
        "ImagingFrequency",
        "ProtocolName",
        "BodyPartExamined",
        "PatientPosition",
        "ConvolutionKernel",
        "FilterType",
        "XRayTubeCurrent",
        "FrameOfReferenceUID",
    }
)

_TECHNICAL_KEYWORDS: frozenset[str] = frozenset(
    {
        "SpecificCharacterSet",
        "InstanceCreationDate",
        "InstanceCreationTime",
        "InstanceCreationDateTime",
        "TimezoneOffsetFromUTC",
        "SOPClassUID",
        "SOPInstanceUID",
        "MediaStorageSOPClassUID",
        "MediaStorageSOPInstanceUID",
        "TransferSyntaxUID",
        "ImplementationClassUID",
        "ImplementationVersionName",
        "SourceApplicationEntityTitle",
        "FileMetaInformationVersion",
        "FileMetaInformationGroupLength",
        "SOPInstanceStatus",
        "SOPAuthorizationDateTime",
        "SOPAuthorizationComment",
    }
)


def format_tag(tag_number: int) -> str:
    """Return a numeric tag formatted as ``(GGGG,EEEE)``."""
    return f"({tag_number >> 16:04X},{tag_number & 0xFFFF:04X})"


def _group_for(keyword: str, vr: str) -> MetadataGroup:
    if keyword in _ACQUISITION_KEYWORDS:
        return MetadataGroup.ACQUISITION
    if keyword in _TECHNICAL_KEYWORDS:
        return MetadataGroup.TECHNICAL
    if vr == "SQ":
        return MetadataGroup.ACQUISITION
    for prefix, group in _GROUP_BY_PREFIX:
        if keyword.startswith(prefix):
            return group
    return MetadataGroup.OTHER


def _safe_text(value: object) -> str:
    """Render any pydicom value to a bounded display string without raising."""
    if isinstance(value, bytes | bytearray):
        return f"<{len(value)} bytes>" if value else ""
    if isinstance(value, Dataset):
        return "<dataset>"
    try:
        text = str(value)
    except Exception:  # noqa: BLE001 - display rendering must never crash
        return "<unprintable>"
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > _MAX_VALUE_CHARACTERS:
        return text[: _MAX_VALUE_CHARACTERS - 1] + "…"
    return text


def _format_value(value: object) -> tuple[str, str]:
    """Return ``(display_value, computed_vm)`` for a non-sequence value."""
    if isinstance(value, bytes | bytearray):
        return _safe_text(value), "1"
    if value is None or value == "":
        return "", "0"
    if isinstance(value, Iterable) and not isinstance(value, str | PersonName):
        items = list(value)
    else:
        items = [value]
    rendered: list[str] = []
    for item in items:
        if len(rendered) >= _MAX_VM_ITEMS:
            rendered.append("…")
            break
        rendered.append(_safe_text(item))
    joined = "\\".join(rendered)
    if len(joined) > _MAX_VALUE_CHARACTERS:
        joined = joined[: _MAX_VALUE_CHARACTERS - 1] + "…"
    return joined, str(len(items))


def _read_attribute(element: object, name: str, default: Any = None) -> Any:
    """Read a pydicom DataElement attribute without letting odd values crash."""
    try:
        return getattr(element, name, default)
    except Exception:  # noqa: BLE001 - malformed values may raise on property access
        return default


def _one_element(element: object, depth: int) -> DicomElement:
    tag = _read_attribute(element, "tag")
    tag_number = int(tag) if tag is not None else 0
    vr = str(_read_attribute(element, "VR") or "UN")
    keyword = keyword_for_tag(tag_number) or ""
    declared_name = _read_attribute(element, "name")
    name = str(declared_name or keyword or format_tag(tag_number))
    children: tuple[tuple[DicomElement, ...], ...] = ()
    try:
        value = _read_attribute(element, "value")
    except Exception:  # noqa: BLE001 - corrupt values are shown as unreadable
        value = None
        name = f"{name} (unreadable value)"
    if vr == "SQ" or isinstance(value, Sequence):
        items = list(value) if isinstance(value, Sequence) else []
        vm = str(len(items))
        if depth >= _MAX_DEPTH:
            shown = "(nesting limit reached)"
        else:
            shown = ""
            children = tuple(
                _flatten_children(item, depth + 1)
                for item in items[:_MAX_SEQUENCE_ITEMS]
            )
    else:
        shown, computed_vm = _format_value(value)
        reported_vm = _read_attribute(element, "VM")
        vm = str(reported_vm) if reported_vm not in (None, "") else computed_vm
    return DicomElement(
        tag=format_tag(tag_number),
        tag_number=tag_number,
        name=name,
        keyword=keyword,
        vr=vr,
        vm=vm,
        value=shown,
        group=_group_for(keyword, vr),
        sensitivity=classify_tag(tag_number, keyword),
        children=children,
    )


def _pixel_placeholder(element: object) -> DicomElement:
    """Describe a Pixel Data element without touching its bytes.

    pydicom's ``Dataset.__iter__`` resolves deferred values, which would read
    Pixel Data back into memory. Build the placeholder straight from raw tag
    metadata instead.
    """
    tag = _read_attribute(element, "tag")
    tag_number = int(tag) if tag is not None else 0x7FE00010
    vr = str(_read_attribute(element, "VR") or "OB or OW")
    keyword = keyword_for_tag(tag_number) or ""
    name = dictionary_description(tag_number) if keyword else format_tag(tag_number)
    return DicomElement(
        tag=format_tag(tag_number),
        tag_number=tag_number,
        name=name,
        keyword=keyword,
        vr=vr,
        vm="1",
        value="<pixel data not loaded>",
        group=MetadataGroup.IMAGE,
        sensitivity=classify_tag(tag_number, keyword),
        children=(),
    )


def _flatten_children(item: object, depth: int) -> tuple[DicomElement, ...]:
    if not isinstance(item, Dataset):
        return ()
    elements: list[DicomElement] = []
    for tag in item.keys():
        tag_number = int(tag)
        if tag_number >> 16 == 0x7FE0:
            # Read the raw entry directly: item.get(tag) would resolve the
            # deferred value eagerly, defeating the no-pixel-read guarantee.
            raw = item._dict.get(tag)
            elements.append(_pixel_placeholder(raw if raw is not None else tag))
        else:
            elements.append(_one_element(item[tag], depth))
    return tuple(elements)


def flatten_dataset(dataset: Dataset) -> tuple[DicomElement, ...]:
    """Return all top-level elements with nested sequence items expanded."""
    return _flatten_children(dataset, 0)


def iter_elements(elements: Iterable[DicomElement]) -> Iterator[DicomElement]:
    """Yield each element and its descendants depth-first."""
    for element in elements:
        yield element
        for item in element.children:
            yield from iter_elements(item)


def group_elements(
    elements: Iterable[DicomElement],
) -> dict[MetadataGroup, tuple[DicomElement, ...]]:
    """Group top-level elements by display category, preserving order."""
    grouped: dict[MetadataGroup, list[DicomElement]] = {}
    for element in elements:
        grouped.setdefault(element.group, []).append(element)
    return {group: tuple(items) for group, items in grouped.items()}


def matches_query(element: DicomElement, query: str) -> bool:
    """Case-insensitive match on name, keyword or hexadecimal tag."""
    needle = query.strip().casefold()
    if not needle:
        return True
    if any(
        needle in candidate.casefold()
        for candidate in (element.name, element.keyword, element.tag)
    ):
        return True
    compact = needle.replace(",", "").replace(" ", "").strip("()")
    hex_tag = f"{element.tag_number:08X}"
    return (
        len(compact) == 8
        and all(c in "0123456789abcdef" for c in compact)
        and compact in hex_tag
    )


def search_elements(
    elements: Iterable[DicomElement], query: str
) -> tuple[DicomElement, ...]:
    """Return elements (recursively) whose name, keyword or tag matches."""
    return tuple(
        element for element in iter_elements(elements) if matches_query(element, query)
    )
