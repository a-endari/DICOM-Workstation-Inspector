"""Safely inspect encoded pydicom values without decoding pixel data.

pydicom converts many strings (notably UID, DS and DA) to Python values and
normalises padding on access.  To validate the characters actually encoded in
a file we inspect the raw element when pydicom kept one, falling back to the
typed value for programmatically-built datasets.  Private pydicom storage is
isolated here; no rule reaches into ``_dict`` directly.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, cast

from pydicom.datadict import dictionary_VR
from pydicom.dataelem import DataElement, RawDataElement
from pydicom.dataset import Dataset
from pydicom.tag import Tag

_MAX_DEPTH = 32
_MAX_ITEMS = 500
_SKIP_BINARY = {"OB", "OD", "OF", "OL", "OV", "OW", "UN"}
_STRING_VRS = {
    "AE",
    "AS",
    "CS",
    "DA",
    "DS",
    "DT",
    "IS",
    "LO",
    "LT",
    "PN",
    "SH",
    "ST",
    "TM",
    "UC",
    "UI",
    "UR",
    "UT",
}

__all__ = [
    "EncodedElement",
    "as_text",
    "raw_text",
    "element_is_empty",
    "get_int",
    "int_list",
    "iter_encoded_elements",
    "tag_present",
]


@dataclass(frozen=True, slots=True)
class EncodedElement:
    """One encoded leaf or sequence header, in deterministic dataset order."""

    tag: int
    vr: str
    value: object
    path: tuple[int, ...]
    encoded_length: int | None = None
    original_vr: str | None = None


def _expected_vr(tag: int) -> str | None:
    try:
        return cast("str | None", dictionary_VR(tag))
    except KeyError:
        return None


def iter_encoded_elements(dataset: Dataset) -> Iterator[EncodedElement]:
    """Yield top-level and sequence elements without touching deferred pixels."""
    yield from _walk(dataset, (), 0)


def _walk(
    dataset: Dataset, path: tuple[int, ...], depth: int
) -> Iterator[EncodedElement]:
    if depth > _MAX_DEPTH:
        return
    # Dataset.keys() gives tags from the internal dict without touching values.
    for tag in sorted(dataset.keys()):
        raw = dataset._dict.get(Tag(tag))
        expected = _expected_vr(int(tag))
        if isinstance(raw, RawDataElement):
            actual_vr = raw.VR or expected or ""
            value: object = raw.value
            length: int | None = raw.length
            original_vr = raw.VR
        else:
            element = cast("DataElement", raw)
            actual_vr = element.VR
            value = element.value
            length = None
            original_vr = element.VR
        if actual_vr == "SQ":
            # Conversion is required to reach sequence items. PixelData is a
            # non-SQ element and is never converted here.
            element = dataset[tag]
            items = cast("object", element.value)
            if actual_vr == "SQ":
                yield EncodedElement(
                    tag=int(tag),
                    vr=actual_vr,
                    value=None,
                    path=path,
                    encoded_length=length,
                    original_vr=original_vr,
                )
            for index, item in enumerate(cast("list[Dataset]", items)[:_MAX_ITEMS]):
                item_path = (*path, int(tag), index)
                yield from _walk(item, item_path, depth + 1)
            continue
        yield EncodedElement(
            tag=int(tag),
            vr=actual_vr,
            value=value,
            path=path,
            encoded_length=length,
            original_vr=original_vr,
        )


def raw_text(element: EncodedElement) -> str | None:
    """Return decoded raw text without stripping padding or separators."""
    value = element.value
    if isinstance(value, bytes):
        try:
            return value.decode("ascii")
        except UnicodeDecodeError:
            return None
    if isinstance(value, str):
        return value
    return None


def as_text(element: EncodedElement) -> str | None:
    """Return the unpadded text of a character element, or None if not text."""
    value = element.value
    if isinstance(value, bytes):
        try:
            text = value.decode("ascii")
        except UnicodeDecodeError:
            return None
    elif isinstance(value, str):
        text = value
    else:
        return None
    text = text.rstrip("\x00 ")
    return text


def element_is_empty(dataset: Dataset, tag: int) -> bool:
    """Whether an attribute is absent or has no meaningful encoded value."""
    if tag not in dataset:
        return True
    raw = dataset._dict.get(Tag(tag))
    if isinstance(raw, RawDataElement):
        if raw.length == 0:
            return True
        if raw.value is None:
            # Deferred value with non-zero encoded length: present.
            return False
        if raw.VR in _STRING_VRS and isinstance(raw.value, bytes):
            return not raw.value.rstrip(b"\x00 ").strip()
        return raw.value in (None, b"", "")
    element = dataset[tag]
    value = element.value
    if value is None:
        return True
    if isinstance(value, bytes):
        # Binary values may legitimately consist entirely of zero bytes (for
        # example Pixel Data for a black image). Only an empty value is empty.
        return len(value) == 0
    if isinstance(value, str):
        return not value.strip("\x00 ")
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return len(value) == 0
    return False


def tag_present(dataset: Dataset, tag: int) -> bool:
    """Presence check that does not read a deferred value."""
    return tag in dataset


def _first_value(value: object) -> object:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return value[0] if value else None
    return value


def get_int(dataset: Dataset, tag: int) -> int | None:
    """Return a single integer value; ValueError if it cannot be interpreted."""
    if tag not in dataset:
        return None
    value = _first_value(dataset[tag].value)
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    return int(cast(Any, value))


def int_list(dataset: Dataset, tag: int) -> list[int] | None:
    """Return integer Values (IS/US/SS etc.) or None when absent."""
    if tag not in dataset:
        return None
    value = dataset[tag].value
    values = (
        value
        if isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray))
        else [value]
    )
    result: list[int] = []
    for item in values:
        if item is None:
            continue
        result.append(int(cast(Any, item)))
    return result
