"""Profile-independent checks for Part 10 structure and encoded values."""

from __future__ import annotations

import calendar
import re
from collections.abc import Callable, Iterable, Iterator

from pydicom.datadict import dictionary_VR
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.filebase import DicomBytesIO
from pydicom.filewriter import write_dataset
from pydicom.uid import UID

from ._encoding import (
    EncodedElement,
    element_is_empty,
    get_int,
    int_list,
    iter_encoded_elements,
    raw_text,
    tag_present,
)
from .models import (
    Finding,
    RequirementType,
    RuleDefinition,
    Severity,
    ValidationContext,
)
from .standards import (
    DATA_DICTIONARY,
    FILE_META,
    IMAGE_PIXEL_MACRO,
    PS3_3,
    UID_ENCODING,
    VR_ENCODING,
    reference,
)

_FILE_META_GROUP_LENGTH = 0x00020000
_FILE_META_VERSION = 0x00020001
_MEDIA_STORAGE_SOP_CLASS = 0x00020002
_MEDIA_STORAGE_SOP_INSTANCE = 0x00020003
_TRANSFER_SYNTAX = 0x00020010
_IMPLEMENTATION_CLASS = 0x00020012
_PRIVATE_CREATOR = 0x00020100
_PRIVATE_INFO = 0x00020102
_SOP_CLASS = 0x00080016
_SOP_INSTANCE = 0x00080018

_UID_RE = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*))*")
_DA_RE = re.compile(r"[0-9]{8}")
_TM_RE = re.compile(r"([0-9]{2})(?:([0-9]{2})(?:([0-9]{2})(?:\.([0-9]{1,6}))?)?)?")
_DT_RE = re.compile(
    r"([0-9]{4})([0-9]{2})?([0-9]{2})?([0-9]{2})?([0-9]{2})?([0-9]{2})?"
    r"(?:\.([0-9]{1,6}))?"
)

_PHOTOMETRIC_ONE = {"MONOCHROME1", "MONOCHROME2", "PALETTE COLOR", "PALETTE_COLOR"}
_PHOTOMETRIC_THREE = {
    "RGB",
    "YBR_FULL",
    "YBR_FULL_422",
    "YBR_PARTIAL_420",
    "YBR_ICT",
    "YBR_RCT",
}
_PLANAR_ZERO = {"YBR_FULL_422", "YBR_PARTIAL_420", "YBR_ICT", "YBR_RCT"}

IMAGE_PIXEL_DESCRIPTION = reference(
    PS3_3,
    "C.7.6.3.1.2",
    "Image Pixel Description Macro - Photometric Interpretation",
    "https://dicom.nema.org/medical/dicom/current/output/chtml/part03/"
    "sect_C.7.6.3.html#sect_C.7.6.3.1.2",
)
PLANAR_CONFIGURATION = reference(
    PS3_3,
    "C.7.6.3.1.3",
    "Planar Configuration",
    "https://dicom.nema.org/medical/dicom/current/output/chtml/part03/"
    "sect_C.7.6.3.html#sect_C.7.6.3.1.3",
)
_PIXEL_REPRESENTATION = reference(
    PS3_3,
    "C.7.6.3.3, Table C.7-11c",
    "Pixel Representation",
    "https://dicom.nema.org/medical/dicom/current/output/chtml/part03/"
    "sect_C.7.6.3.3.html",
)


def _all_elements(dataset: Dataset) -> Iterator[EncodedElement]:
    yield from iter_encoded_elements(dataset)
    meta = getattr(dataset, "file_meta", None)
    if isinstance(meta, FileMetaDataset):
        yield from iter_encoded_elements(meta)


def _meta(dataset: Dataset) -> FileMetaDataset | None:
    meta = getattr(dataset, "file_meta", None)
    return meta if isinstance(meta, FileMetaDataset) else None


def _text_from_element(element: EncodedElement) -> str | None:
    return raw_text(element)


def _meta_text(meta: FileMetaDataset, tag: int) -> str | None:
    if tag not in meta:
        return None
    value = meta[tag].value
    if isinstance(value, bytes):
        try:
            return value.decode("ascii").strip("\x00")
        except UnicodeDecodeError:
            return None
    if isinstance(value, str):
        return value
    return None


def _check_file_meta_required(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return [
            ctx.issue(
                rule,
                "DICOM File Meta Information is absent; a Part 10 file requires it.",
            )
        ]
    required = {
        _FILE_META_GROUP_LENGTH: "File Meta Information Group Length",
        _FILE_META_VERSION: "File Meta Information Version",
        _MEDIA_STORAGE_SOP_CLASS: "Media Storage SOP Class UID",
        _MEDIA_STORAGE_SOP_INSTANCE: "Media Storage SOP Instance UID",
        _TRANSFER_SYNTAX: "Transfer Syntax UID",
        _IMPLEMENTATION_CLASS: "Implementation Class UID",
    }
    findings = []
    for tag, name in required.items():
        if element_is_empty(meta, tag):
            findings.append(
                ctx.issue(
                    rule,
                    f"Type 1 File Meta attribute {name} is missing or empty.",
                    tag=tag,
                )
            )
    return findings


def _check_file_meta_version(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None or _FILE_META_VERSION not in meta:
        return []
    value = meta[_FILE_META_VERSION].value
    if (
        not isinstance(value, (bytes, bytearray))
        or len(value) != 2
        or value[0] != 0
        or value[1] & 1 != 1
    ):
        return [
            ctx.issue(
                rule,
                "File Meta Information Version must be the two-byte version field "
                "with first byte 00H and bit 0 of the second byte set.",
                tag=_FILE_META_VERSION,
            )
        ]
    return []


def _check_file_meta_encoding(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return []
    findings = []
    encoding = getattr(meta, "original_encoding", None)
    # pydicom reports (None, None) for file meta created in memory: there is
    # no original encoding to compare until the dataset is written and reloaded.
    if encoding is not None and tuple(encoding) not in {(None, None), (False, True)}:
        findings.append(
            ctx.issue(
                rule,
                "File Meta Information must be encoded as Explicit VR Little Endian.",
            )
        )
    for element in iter_encoded_elements(meta):
        if element.vr.upper() == "UN":
            findings.append(
                ctx.issue(
                    rule,
                    "The UN Value Representation is not permitted in File Meta Information.",  # noqa: E501
                    tag=element.tag,
                )
            )
    return findings


def _encoded_meta_body_length(meta: FileMetaDataset) -> int:
    """Re-encode non-Group-Length meta elements in the mandated encoding."""
    body = FileMetaDataset()
    for element in meta:
        if element.tag != _FILE_META_GROUP_LENGTH:
            body.add(element)
    buffer = DicomBytesIO()
    buffer.is_implicit_VR = False
    buffer.is_little_endian = True
    write_dataset(buffer, body, parent_encoding="iso8859")
    return len(buffer.getvalue())


def _check_file_meta_group_length(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None or _FILE_META_GROUP_LENGTH not in meta:
        return []
    try:
        stated = get_int(meta, _FILE_META_GROUP_LENGTH)
    except (TypeError, ValueError, OverflowError):
        stated = None
    if stated is None:
        return [
            ctx.issue(rule, "File Meta Information Group Length is not an integer.")
        ]
    actual = _encoded_meta_body_length(meta)
    if stated != actual:
        return [
            ctx.issue(
                rule,
                "File Meta Information Group Length does not equal the number of "
                "encoded bytes in the remaining Group 2 elements (expected "
                f"{actual}).",
                tag=_FILE_META_GROUP_LENGTH,
            )
        ]
    return []


def _check_file_meta_private(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return []
    creator_present = tag_present(meta, _PRIVATE_CREATOR)
    info_present = tag_present(meta, _PRIVATE_INFO)
    if creator_present and not info_present:
        return [
            ctx.issue(
                rule,
                "Private Information is required when its Private Information Creator UID is present.",  # noqa: E501
                tag=_PRIVATE_INFO,
            )
        ]
    if info_present and not creator_present:
        return [
            ctx.issue(
                rule,
                "Private Information requires Private Information Creator UID to identify its creator.",  # noqa: E501
                tag=_PRIVATE_CREATOR,
            )
        ]
    return []


def _check_file_meta_sop_consistency(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return []
    findings = []
    for meta_tag, data_tag, label in (
        (_MEDIA_STORAGE_SOP_CLASS, _SOP_CLASS, "SOP Class UID"),
        (_MEDIA_STORAGE_SOP_INSTANCE, _SOP_INSTANCE, "SOP Instance UID"),
    ):
        meta_value = _meta_text(meta, meta_tag)
        data_value = ctx.dataset.get(data_tag)
        text = (
            str(data_value.value).strip("\x00 ")
            if data_value is not None and data_value.value is not None
            else None
        )
        if meta_value and text and meta_value != text:
            findings.append(
                ctx.issue(
                    rule,
                    f"The Media Storage {label} does not match the Data Set {label}.",
                    tag=meta_tag,
                )
            )
    return findings


def _check_transfer_syntax(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None or _TRANSFER_SYNTAX not in meta:
        return []
    text = _meta_text(meta, _TRANSFER_SYNTAX)
    if not text:
        # Type 1 presence is reported by the required-attributes rule.
        return []
    try:
        UID(text)
    except (ValueError, TypeError):  # pragma: no cover - defensive for odd types
        return [
            ctx.issue(
                rule,
                "Transfer Syntax UID cannot be interpreted as a UID.",
                tag=_TRANSFER_SYNTAX,
            )
        ]
    return []


def _check_transfer_syntax_known(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return []
    text = _meta_text(meta, _TRANSFER_SYNTAX)
    if not text or not UID(text).is_transfer_syntax:
        return [
            ctx.issue(
                rule,
                "Transfer Syntax UID is not a Transfer Syntax registered in the DICOM Standard.",  # noqa: E501
                tag=_TRANSFER_SYNTAX,
            )
        ]
    return []


def _check_transfer_syntax_encoding(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    meta = _meta(ctx.dataset)
    if meta is None:
        return []
    text = _meta_text(meta, _TRANSFER_SYNTAX)
    if not text:
        return []
    uid = UID(text)
    if not uid.is_transfer_syntax:
        return []
    meta_encoding = getattr(meta, "original_encoding", None)
    dataset_encoding = getattr(ctx.dataset, "original_encoding", None)
    if (
        meta_encoding is None
        or dataset_encoding is None
        or tuple(meta_encoding) == (None, None)
        or tuple(dataset_encoding) == (None, None)
    ):
        # Programmatically constructed datasets have no original file encoding
        # to compare. Encoding is checked on the written file instead.
        return []
    if tuple(meta_encoding) != (False, True):
        return [
            ctx.issue(
                rule,
                "File Meta Information is not encoded as Explicit VR Little Endian.",
            )
        ]
    expected = (bool(uid.is_implicit_VR), bool(uid.is_little_endian))
    if tuple(dataset_encoding) != expected:
        return [
            ctx.issue(
                rule,
                "The Data Set's byte ordering or VR encoding does not match the Transfer Syntax UID.",  # noqa: E501
                tag=_TRANSFER_SYNTAX,
            )
        ]
    return []


def _check_group_two_outside_meta(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    return [
        ctx.issue(
            rule,
            "Group 0002 elements must only appear inside File Meta Information.",
            tag=int(tag),
        )
        for tag in sorted(ctx.dataset.keys())
        if (int(tag) >> 16) == 0x0002
    ]


def _check_vr_conformance(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    findings = []
    for element in _all_elements(ctx.dataset):
        if element.original_vr is None:
            # Implicit VR carries no encoded VR; pydicom obtains it from the dictionary.
            continue
        if element.vr == "":
            continue
        try:
            expected_text = dictionary_VR(element.tag)
        except KeyError:
            continue
        expected = [part.strip() for part in expected_text.split(" or ")]
        if element.original_vr not in expected:
            findings.append(
                ctx.issue(
                    rule,
                    f"Encoded Value Representation '{element.original_vr}' does not "
                    f"match the permitted VR {'/'.join(expected)} for this attribute.",
                    tag=element.tag,
                )
            )
    return findings


def _check_uid_syntax(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    findings = []
    for element in _all_elements(ctx.dataset):
        if element.vr != "UI":
            continue
        text = _text_from_element(element)
        if text is None:
            findings.append(
                ctx.issue(
                    rule, "UID Value contains non-ASCII characters.", tag=element.tag
                )
            )
            continue
        if text == "":
            continue
        if text.endswith("\x00"):
            text = text[:-1]
        encoded_length = element.encoded_length
        if encoded_length is not None:
            if encoded_length > 64:
                findings.append(
                    ctx.issue(rule, "UID Value exceeds 64 bytes.", tag=element.tag)
                )
                continue
        elif len(text.encode("ascii", errors="ignore")) > 64:
            findings.append(
                ctx.issue(rule, "UID Value exceeds 64 bytes.", tag=element.tag)
            )
            continue
        if "\x00" in text or any(not _UID_RE.fullmatch(v) for v in text.split("\\")):
            findings.append(
                ctx.issue(
                    rule,
                    "UID Value is not a dot-separated series of numeric components "
                    "without leading zeros.",
                    tag=element.tag,
                )
            )
    return findings


def _check_da_syntax(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    findings = []
    for element in iter_encoded_elements(ctx.dataset):
        if element.vr != "DA":
            continue
        text = raw_text(element)
        if text == "":
            continue
        valid = text is not None and _DA_RE.fullmatch(text) is not None
        if valid and text is not None:
            year, month, day = int(text[:4]), int(text[4:6]), int(text[6:8])
            valid = (
                year != 0
                and 1 <= month <= 12
                and 1 <= day <= calendar.monthrange(max(year, 1), month)[1]
            )
            if year == 0:
                valid = False
        if not valid:
            findings.append(
                ctx.issue(
                    rule,
                    "DA Value does not follow the stored YYYYMMDD Gregorian date format.",  # noqa: E501
                    tag=element.tag,
                )
            )
    return findings


def _check_tm_syntax(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    findings = []
    for element in iter_encoded_elements(ctx.dataset):
        if element.vr != "TM":
            continue
        text = raw_text(element)
        if text is None:
            findings.append(
                ctx.issue(
                    rule, "TM Value contains non-ASCII characters.", tag=element.tag
                )
            )
            continue
        if text == "":
            continue
        encoded_length = element.encoded_length or len(text.encode("ascii", "ignore"))
        stripped = text.rstrip(" ")
        if (
            encoded_length > 14
            or not stripped
            or (text != stripped and len(text) - len(stripped) > 1)
        ):
            findings.append(
                ctx.issue(
                    rule, "TM Value exceeds the allowed encoding.", tag=element.tag
                )
            )
            continue
        match = _TM_RE.fullmatch(stripped)
        if match is None:
            findings.append(
                ctx.issue(
                    rule,
                    "TM Value must be HH, HHMM, or HHMMSS with optional 1-6 fractional digits.",  # noqa: E501
                    tag=element.tag,
                )
            )
            continue
        hour, minute, second = match.groups()[:3]
        if (
            int(hour) > 23
            or (minute is not None and int(minute) > 59)
            or (second is not None and int(second) > 60)
        ):
            findings.append(
                ctx.issue(
                    rule,
                    "TM Value contains an out-of-range time component.",
                    tag=element.tag,
                )
            )
    return findings


def _check_dt_syntax(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    findings = []
    for element in iter_encoded_elements(ctx.dataset):
        if element.vr != "DT":
            continue
        text = raw_text(element)
        if text is None:
            findings.append(
                ctx.issue(
                    rule, "DT Value contains non-ASCII characters.", tag=element.tag
                )
            )
            continue
        if text == "":
            continue
        encoded_length = element.encoded_length or len(text.encode("ascii", "ignore"))
        stripped = text.rstrip(" ")
        if encoded_length > 26 or len(text) - len(stripped) > 1:
            findings.append(
                ctx.issue(
                    rule, "DT Value exceeds the allowed encoding.", tag=element.tag
                )
            )
            continue
        offset_text = ""
        offset_match = re.search(r"([+-])([0-9]{4})$", stripped)
        if offset_match is not None:
            offset_text = offset_match.group(0)
            stripped = stripped[: offset_match.start()]
        valid = True
        if offset_text:
            sign = offset_text[0]
            hours, minutes = int(offset_text[1:3]), int(offset_text[3:5])
            total = hours * 60 + minutes
            if minutes > 59:
                valid = False
            if sign == "+":
                valid = valid and total <= 840
            else:
                valid = valid and 0 < total <= 720
        fraction = None
        if "." in stripped:
            base, fraction = stripped.split(".", 1)
            if not base or not fraction.isdigit() or not 1 <= len(fraction) <= 6:
                valid = False
        else:
            base = stripped
        if (
            not base
            or len(base) % 2 != 0
            or not 4 <= len(base) <= 14
            or not base.isdigit()
        ):
            valid = False
        if fraction is not None and (not valid or len(base) != 14):
            valid = False
        match = _DT_RE.fullmatch(base) if valid else None
        if match is None:
            valid = False
        if valid and match is not None:
            year_s, month_s, day_s, hour_s, minute_s, second_s, _frac_s = match.groups()
            year = int(year_s)
            if year == 0:
                valid = False
            month = int(month_s) if month_s else None
            day = int(day_s) if day_s else None
            if month is not None and not 1 <= month <= 12:
                valid = False
            if day is not None:
                if month is None or day < 1 or year == 0:
                    valid = False
                elif day > calendar.monthrange(year, month)[1]:
                    valid = False
            if hour_s is not None and int(hour_s) > 23:
                valid = False
            if minute_s is not None and int(minute_s) > 59:
                valid = False
            if second_s is not None and int(second_s) > 60:
                valid = False
        if not valid:
            findings.append(
                ctx.issue(
                    rule,
                    "DT Value is not a valid YYYYMMDDHHMMSS.FFFFFF[+/-ZZXX] value "
                    "with only trailing components omitted.",
                    tag=element.tag,
                )
            )
    return findings


def _pixel_int(
    ctx: ValidationContext, rule: RuleDefinition, tag: int, label: str
) -> int | None:
    try:
        return get_int(ctx.dataset, tag)
    except (TypeError, ValueError, OverflowError):
        return None


def _check_pixel_dimensions(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    findings = []
    for tag, name in ((0x00280010, "Rows"), (0x00280011, "Columns")):
        if not tag_present(ctx.dataset, tag) or element_is_empty(ctx.dataset, tag):
            continue
        value = _pixel_int(ctx, rule, tag, name)
        if value is None or value <= 0:
            findings.append(
                ctx.issue(
                    rule,
                    f"{name} must be a positive integer.",
                    tag=tag,
                )
            )
    return findings


def _check_pixel_bits(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    tags = {
        "Bits Allocated": 0x00280100,
        "Bits Stored": 0x00280101,
        "High Bit": 0x00280102,
    }
    values: dict[str, int | None] = {}
    findings = []
    for name, tag in tags.items():
        if not tag_present(ctx.dataset, tag) or element_is_empty(ctx.dataset, tag):
            values[name] = None
            continue
        value = _pixel_int(ctx, rule, tag, name)
        values[name] = value
        if value is None:
            findings.append(ctx.issue(rule, f"{name} is not an integer.", tag=tag))
    allocated = values["Bits Allocated"]
    stored = values["Bits Stored"]
    high = values["High Bit"]
    if (
        allocated is not None
        and allocated > 0
        and not (allocated == 1 or allocated % 8 == 0)
    ):
        findings.append(
            ctx.issue(
                rule,
                "Bits Allocated must be 1 or a multiple of 8.",
                tag=tags["Bits Allocated"],
            )
        )
    if allocated is not None and stored is not None and not 1 <= stored <= allocated:
        findings.append(
            ctx.issue(
                rule,
                "Bits Stored must be at least 1 and no greater than Bits Allocated.",
                tag=tags["Bits Stored"],
            )
        )
    if stored is not None and high is not None and high != stored - 1:
        findings.append(
            ctx.issue(
                rule,
                "High Bit must be exactly one less than Bits Stored.",
                tag=tags["High Bit"],
            )
        )
    return findings


def _check_pixel_representation(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    tag = 0x00280103
    if not tag_present(ctx.dataset, tag) or element_is_empty(ctx.dataset, tag):
        return []
    value = _pixel_int(ctx, rule, tag, "Pixel Representation")
    if value not in (0, 1):
        return [
            ctx.issue(
                rule,
                "Pixel Representation must be 0 (unsigned) or 1 (two's complement).",
                tag=tag,
            )
        ]
    return []


def _check_pixel_photometric(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    spp_tag = 0x00280002
    photo_tag = 0x00280004
    if not tag_present(ctx.dataset, spp_tag) or not tag_present(ctx.dataset, photo_tag):
        return []
    try:
        spp_values = int_list(ctx.dataset, spp_tag)
    except (TypeError, ValueError, OverflowError):
        return [ctx.issue(rule, "Samples per Pixel is not an integer.", tag=spp_tag)]
    if not spp_values:
        return []
    samples = spp_values[0]
    photometric = ctx.dataset[photo_tag].value
    if isinstance(photometric, (list, tuple)):  # defensively take first Value
        photometric = photometric[0] if photometric else ""
    photometric = str(photometric).strip()
    findings = []
    if samples < 1:
        findings.append(
            ctx.issue(rule, "Samples per Pixel must be at least 1.", tag=spp_tag)
        )
    expected = (
        1
        if photometric in _PHOTOMETRIC_ONE
        else 3
        if photometric in _PHOTOMETRIC_THREE
        else None
    )
    if expected is not None and samples != expected:
        findings.append(
            ctx.issue(
                rule,
                f"Photometric Interpretation {photometric} requires Samples per Pixel "
                f"of {expected}.",
                tag=spp_tag,
            )
        )
    return findings


def _check_planar_configuration(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    spp_tag = 0x00280002
    planar_tag = 0x00280006
    photo_tag = 0x00280004
    presenter = tag_present(ctx.dataset, planar_tag) and not element_is_empty(
        ctx.dataset, planar_tag
    )
    try:
        spp_values = int_list(ctx.dataset, spp_tag)
    except (TypeError, ValueError, OverflowError):
        return []
    samples = spp_values[0] if spp_values else None
    findings = []
    if samples is not None and samples > 1 and not presenter:
        findings.append(
            ctx.issue(
                rule,
                "Planar Configuration is required when Samples per Pixel is greater than 1.",  # noqa: E501
                tag=planar_tag,
            )
        )
    if samples is not None and samples == 1 and presenter:
        findings.append(
            ctx.issue(
                rule,
                "Planar Configuration shall not be present when Samples per Pixel is 1.",  # noqa: E501
                tag=planar_tag,
            )
        )
    if presenter:
        try:
            values = int_list(ctx.dataset, planar_tag)
        except (TypeError, ValueError, OverflowError):
            values = None
        if values is not None and any(v not in (0, 1) for v in values):
            findings.append(
                ctx.issue(
                    rule,
                    "Planar Configuration must be 0 (interleaved) or 1 (by plane).",
                    tag=planar_tag,
                )
            )
        if values is not None and tag_present(ctx.dataset, photo_tag):
            photometric = str(ctx.dataset[photo_tag].value).strip()
            if photometric in _PLANAR_ZERO and values != [0]:
                findings.append(
                    ctx.issue(
                        rule,
                        f"Photometric Interpretation {photometric} requires Planar Configuration 0.",  # noqa: E501
                        tag=planar_tag,
                    )
                )
    return findings


RuleCheck = Callable[[ValidationContext, RuleDefinition], Iterable[Finding]]
RulePair = tuple[RuleDefinition, RuleCheck]
BASE_RULES: tuple[RulePair, ...] = (
    (
        RuleDefinition(
            "BASE-FILE-META-001",
            "Required File Meta attributes",
            "Every DICOM Part 10 file needs the Type 1 File Meta Information attributes.",  # noqa: E501
            RequirementType.TYPE_1,
            (FILE_META,),
            correction="Write the required File Meta Information group before the Data Set.",  # noqa: E501
        ),
        _check_file_meta_required,
    ),
    (
        RuleDefinition(
            "BASE-FILE-META-002",
            "File Meta version",
            "File Meta Information Version is a two-byte version field.",
            RequirementType.TYPE_1,
            (FILE_META,),
            correction="Encode version 1 as first byte 00H and second byte with bit 0 set.",  # noqa: E501
        ),
        _check_file_meta_version,
    ),
    (
        RuleDefinition(
            "BASE-FILE-META-003",
            "File Meta encoding",
            "File Meta is encoded as Explicit VR Little Endian and shall not use UN.",
            RequirementType.ENCODING,
            (FILE_META, VR_ENCODING),
            correction="Re-encode File Meta Information as Explicit VR Little Endian without UN.",  # noqa: E501
        ),
        _check_file_meta_encoding,
    ),
    (
        RuleDefinition(
            "BASE-FILE-META-004",
            "File Meta group length",
            "Group Length counts encoded bytes from after its Value through the last Group 2 element.",  # noqa: E501
            RequirementType.VALUE,
            (FILE_META,),
            correction="Set (0002,0000) to the encoded length of the remaining Group 2 elements.",  # noqa: E501
        ),
        _check_file_meta_group_length,
    ),
    (
        RuleDefinition(
            "BASE-FILE-META-005",
            "Private File Meta information",
            "Private Information requires a creator UID, and a creator UID requires Private Information.",  # noqa: E501
            RequirementType.TYPE_1C,
            (FILE_META,),
            correction="Use (0002,0100) and (0002,0102) as a matching pair.",
        ),
        _check_file_meta_private,
    ),
    (
        RuleDefinition(
            "BASE-FILE-META-006",
            "Media Storage and Data Set identity",
            "Media Storage SOP Class/Instance UIDs identify the associated Data Set.",
            RequirementType.CONSISTENCY,
            (FILE_META,),
            correction="Make the Media Storage UIDs match the Data Set's SOP Class and SOP Instance UIDs.",  # noqa: E501
        ),
        _check_file_meta_sop_consistency,
    ),
    (
        RuleDefinition(
            "BASE-TRANSFER-SYNTAX-001",
            "Registered Transfer Syntax",
            "The Transfer Syntax identifies a registered DICOM transfer syntax.",
            RequirementType.ENCODING,
            (FILE_META,),
            Severity.WARNING,
            correction="Use a Transfer Syntax registered in PS3.6.",
        ),
        _check_transfer_syntax_known,
    ),
    (
        RuleDefinition(
            "BASE-TRANSFER-SYNTAX-002",
            "Transfer Syntax and dataset encoding",
            "The Data Set's encoding must agree with the Transfer Syntax UID.",
            RequirementType.CONSISTENCY,
            (FILE_META,),
            correction="Encode with the byte ordering and VR mode declared by Transfer Syntax UID.",  # noqa: E501
        ),
        _check_transfer_syntax_encoding,
    ),
    (
        RuleDefinition(
            "BASE-GROUP-0002-001",
            "Group 0002 outside File Meta",
            "Group 0002 Data Elements are reserved for File Meta Information.",
            RequirementType.ENCODING,
            (FILE_META,),
            correction="Move Group 0002 elements into File Meta Information.",
        ),
        _check_group_two_outside_meta,
    ),
    (
        RuleDefinition(
            "BASE-VR-001",
            "Value Representation conformance",
            "An encoded explicit VR must match the Value Representation permitted in PS3.6.",  # noqa: E501
            RequirementType.ENCODING,
            (DATA_DICTIONARY, VR_ENCODING),
            correction="Encode the attribute with the Value Representation from the DICOM Data Dictionary.",  # noqa: E501
        ),
        _check_vr_conformance,
    ),
    (
        RuleDefinition(
            "BASE-UID-001",
            "UID syntax",
            "A UID is dot-separated numeric components with no leading zero, at most 64 bytes.",  # noqa: E501
            RequirementType.VALUE,
            (UID_ENCODING, VR_ENCODING),
            correction="Use a syntactically valid UID of at most 64 bytes.",
        ),
        _check_uid_syntax,
    ),
    (
        RuleDefinition(
            "BASE-DA-001",
            "DA lexical validity",
            "Stored DA values are exactly eight ASCII digits forming a Gregorian date.",
            RequirementType.VALUE,
            (VR_ENCODING,),
            correction="Encode DA as YYYYMMDD using a valid calendar date.",
        ),
        _check_da_syntax,
    ),
    (
        RuleDefinition(
            "BASE-TM-001",
            "TM lexical validity",
            "TM is HH, HHMM or HHMMSS with optional 1-6 fractional digits and valid ranges.",  # noqa: E501
            RequirementType.VALUE,
            (VR_ENCODING,),
            correction="Use a valid TM value without leading, embedded or excess padding characters.",  # noqa: E501
        ),
        _check_tm_syntax,
    ),
    (
        RuleDefinition(
            "BASE-DT-001",
            "DT lexical validity",
            "DT must be a valid date-time with only trailing components omitted and a valid optional UTC offset.",  # noqa: E501
            RequirementType.VALUE,
            (VR_ENCODING,),
            correction="Use a valid DT value with only trailing components omitted and an in-range offset.",  # noqa: E501
        ),
        _check_dt_syntax,
    ),
    (
        RuleDefinition(
            "BASE-PIXEL-001",
            "Positive image dimensions",
            "Rows and Columns, when present, describe a positive number of pixels.",
            RequirementType.VALUE,
            (IMAGE_PIXEL_MACRO,),
            correction="Set Rows and Columns to positive integers.",
        ),
        _check_pixel_dimensions,
    ),
    (
        RuleDefinition(
            "BASE-PIXEL-002",
            "Pixel bit field consistency",
            "Bits Allocated is 1 or a multiple of 8; 1 <= Bits Stored <= Bits Allocated; High Bit = Bits Stored - 1.",  # noqa: E501
            RequirementType.VALUE,
            (IMAGE_PIXEL_MACRO,),
            correction="Make Bits Stored, Bits Allocated and High Bit internally consistent.",  # noqa: E501
        ),
        _check_pixel_bits,
    ),
    (
        RuleDefinition(
            "BASE-PIXEL-003",
            "Pixel Representation values",
            "Pixel Representation must be 0 (unsigned) or 1 (two's complement).",
            RequirementType.VALUE,
            (_PIXEL_REPRESENTATION,),
            correction="Set Pixel Representation to 0 or 1.",
        ),
        _check_pixel_representation,
    ),
    (
        RuleDefinition(
            "BASE-PIXEL-004",
            "Samples per Pixel and Photometric Interpretation",
            "Defined monochrome/palette interpretations require one sample; defined colour interpretations require three.",  # noqa: E501
            RequirementType.VALUE,
            (IMAGE_PIXEL_DESCRIPTION, IMAGE_PIXEL_MACRO),
            correction="Make Samples per Pixel agree with Photometric Interpretation.",
        ),
        _check_pixel_photometric,
    ),
    (
        RuleDefinition(
            "BASE-PIXEL-005",
            "Planar Configuration consistency",
            "Planar Configuration is required when Samples per Pixel > 1, absent for one sample, and 0 or 1 when present.",  # noqa: E501
            RequirementType.TYPE_1C,
            (PLANAR_CONFIGURATION, IMAGE_PIXEL_MACRO),
            correction="Set Planar Configuration to 0 or 1 for multi-sample images and omit it otherwise.",  # noqa: E501
        ),
        _check_planar_configuration,
    ),
)

__all__ = ["BASE_RULES"]
