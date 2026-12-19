"""IOD-aware attribute profiles for the supported image SOP Classes.

Only the plain Secondary Capture, CT and MR Image Storage IODs are covered.
Optional modules and Type 3 absence never create findings.  The profiles are a
carefully scoped subset, not a claim of complete IOD conformance.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from pydicom.dataset import Dataset

from ._encoding import element_is_empty, int_list, tag_present
from .models import (
    Finding,
    RequirementType,
    RuleDefinition,
    Severity,
    ValidationContext,
)
from .rules_base import RulePair
from .standards import PS3_3, reference

_T = int

# Attribute tags used below.
_PATIENT_NAME = 0x00100010
_PATIENT_ID = 0x00100020
_PATIENT_BIRTH_DATE = 0x00100030
_PATIENT_SEX = 0x00100040
_SOP_CLASS = 0x00080016
_SOP_INSTANCE = 0x00080018
_STUDY_INSTANCE = 0x0020000D
_SERIES_INSTANCE = 0x0020000E
_STUDY_DATE = 0x00080020
_STUDY_TIME = 0x00080030
_REFERRING_PHYSICIAN = 0x00080090
_STUDY_ID = 0x00200010
_ACCESSION = 0x00080050
_SERIES_NUMBER = 0x00200011
_INSTANCE_NUMBER = 0x00200013
_MODALITY = 0x00080060
_SAMPLES_PER_PIXEL = 0x00280002
_PHOTOMETRIC = 0x00280004
_ROWS = 0x00280010
_COLUMNS = 0x00280011
_BITS_ALLOCATED = 0x00280100
_BITS_STORED = 0x00280101
_HIGH_BIT = 0x00280102
_PIXEL_REPRESENTATION = 0x00280103
_PIXEL_DATA = 0x7FE00010
_PIXEL_DATA_PROVIDER_URL = 0x00287FE0
_IMAGE_TYPE = 0x00080008
_FRAME_OF_REFERENCE_UID = 0x00200052
_POSITION_REFERENCE_INDICATOR = 0x00201040
_PIXEL_SPACING = 0x00280030
_IMAGE_ORIENTATION_PATIENT = 0x00200037
_IMAGE_POSITION_PATIENT = 0x00200032
_SLICE_THICKNESS = 0x00180050
_MANUFACTURER = 0x00080070
_CONVERSION_TYPE = 0x00080064
_KVP = 0x00180060
_ACQUISITION_NUMBER = 0x00200012
_RESCALE_INTERCEPT = 0x00281052
_RESCALE_SLOPE = 0x00281053
_SCANNING_SEQUENCE = 0x00180020
_SEQUENCE_VARIANT = 0x00180021
_SCAN_OPTIONS = 0x00180022
_MR_ACQUISITION_TYPE = 0x00180023
_REPETITION_TIME = 0x00180080
_ECHO_TIME = 0x00180081
_INVERSION_TIME = 0x00180082
_ECHO_TRAIN_LENGTH = 0x00180091
_TRIGGER_TIME = 0x00181060
_MULTI_ENERGY_CT = 0x00189361

CT_UID = "1.2.840.10008.5.1.4.1.1.2"
MR_UID = "1.2.840.10008.5.1.4.1.1.4"
SC_UID = "1.2.840.10008.5.1.4.1.1.7"

_URL3 = "https://dicom.nema.org/medical/dicom/current/output/chtml/part03/"
PATIENT_MODULE = reference(
    PS3_3, "C.7.1.1", "Patient Module", f"{_URL3}sect_C.7.html#sect_C.7.1.1"
)
GENERAL_STUDY = reference(
    PS3_3, "C.7.2.1", "General Study Module", f"{_URL3}sect_C.7.2.html#sect_C.7.2.1"
)
GENERAL_SERIES = reference(
    PS3_3, "C.7.3.1", "General Series Module", f"{_URL3}sect_C.7.3.html#sect_C.7.3.1"
)
FRAME_OF_REFERENCE = reference(
    PS3_3,
    "C.7.4.1",
    "Frame of Reference Module",
    f"{_URL3}sect_C.7.4.html#sect_C.7.4.1",
)
GENERAL_EQUIPMENT = reference(
    PS3_3,
    "C.7.5.1",
    "General Equipment Module",
    f"{_URL3}sect_C.7.5.html#sect_C.7.5.1",
)
GENERAL_IMAGE = reference(
    PS3_3, "C.7.6.1", "General Image Module", f"{_URL3}sect_C.7.6.html#sect_C.7.6.1"
)
IMAGE_PLANE = reference(
    PS3_3, "C.7.6.2", "Image Plane Module", f"{_URL3}sect_C.7.6.2.html"
)
IMAGE_PIXEL = reference(
    PS3_3,
    "C.7.6.3",
    "Image Pixel Module",
    f"{_URL3}sect_C.7.6.3.html#sect_C.7.6.3",
)
SOP_COMMON = reference(
    PS3_3, "C.12.1", "SOP Common Module", f"{_URL3}sect_C.12.html#sect_C.12.1"
)
CT_IOD = reference(
    PS3_3,
    "A.3.3, Table A.3-1",
    "CT Image IOD Module Table",
    f"{_URL3}sect_A.3.3.html",
)
CT_IMAGE = reference(
    PS3_3,
    "C.8.2.1, Table C.8-3",
    "CT Image Module",
    f"{_URL3}sect_C.8.2.html#sect_C.8.2.1",
)
MR_IOD = reference(
    PS3_3,
    "A.4.3, Table A.4-1",
    "MR Image IOD Module Table",
    f"{_URL3}sect_A.4.3.html",
)
MR_IMAGE = reference(
    PS3_3,
    "C.8.3.1, Table C.8-4",
    "MR Image Module",
    f"{_URL3}sect_C.8.3.html#sect_C.8.3.1",
)
SC_IOD = reference(
    PS3_3,
    "A.8.1.3, Table A.8-1",
    "Secondary Capture Image IOD Module Table",
    f"{_URL3}sect_A.8.html#sect_A.8.1.3",
)
SC_EQUIPMENT = reference(
    PS3_3,
    "C.8.6.1, Table C.8-24",
    "SC Equipment Module",
    f"{_URL3}sect_C.8.6.html#sect_C.8.6.1",
)
SC_IMAGE = reference(
    PS3_3,
    "C.8.6.2, Table C.8-25",
    "SC Image Module",
    f"{_URL3}sect_C.8.6.2.html",
)
CT_IMAGE_TYPE = reference(
    PS3_3,
    "C.8.2.1.1.1",
    "CT Image Type specialization",
    f"{_URL3}sect_C.8.2.html#sect_C.8.2.1.1.1",
)
CT_IMAGE_ENUMERATIONS = reference(
    PS3_3,
    "C.8.2.1.1.2 to C.8.2.1.1.6",
    "CT Image pixel enumerations",
    f"{_URL3}sect_C.8.2.html#sect_C.8.2.1.1.2",
)
MR_ENUMERATIONS = reference(
    PS3_3,
    "C.8.3.1.1.2 to C.8.3.1.1.4",
    "MR Image pixel enumerations",
    f"{_URL3}sect_C.8.3.html#sect_C.8.3.1.1.2",
)
MR_IMAGE_TYPE = reference(
    PS3_3,
    "C.8.3.1.1.1",
    "MR Image Type specialization",
    f"{_URL3}sect_C.8.3.html#sect_C.8.3.1.1.1",
)
IMAGE_PIXEL_PIXEL_DATA = reference(
    PS3_3,
    "C.7.6.3.2, Table C.7-11b",
    "Image Pixel Macro - Pixel Data",
    f"{_URL3}sect_C.7.6.3.html#sect_C.7.6.3.2",
)

_SEVERITY = Severity.ERROR


def _required_missing(
    ctx: ValidationContext,
    rule: RuleDefinition,
    attributes: Iterable[tuple[int, str]],
    *,
    allow_empty: bool,
) -> list[Finding]:
    findings: list[Finding] = []
    for tag, name in attributes:
        if tag not in ctx.dataset:
            findings.append(
                ctx.issue(
                    rule,
                    f"{rule.requirement.value} attribute {name} is missing.",
                    tag=tag,
                )
            )
        elif not allow_empty and element_is_empty(ctx.dataset, tag):
            findings.append(
                ctx.issue(
                    rule,
                    f"{rule.requirement.value} attribute {name} is present but empty.",
                    tag=tag,
                )
            )
    return findings


_COMMON_TYPE_1 = (
    (_SOP_CLASS, "SOP Class UID"),
    (_SOP_INSTANCE, "SOP Instance UID"),
    (_STUDY_INSTANCE, "Study Instance UID"),
    (_SERIES_INSTANCE, "Series Instance UID"),
    (_MODALITY, "Modality"),
    (_SAMPLES_PER_PIXEL, "Samples per Pixel"),
    (_PHOTOMETRIC, "Photometric Interpretation"),
    (_ROWS, "Rows"),
    (_COLUMNS, "Columns"),
    (_BITS_ALLOCATED, "Bits Allocated"),
    (_BITS_STORED, "Bits Stored"),
    (_HIGH_BIT, "High Bit"),
    (_PIXEL_REPRESENTATION, "Pixel Representation"),
)
_COMMON_TYPE_2 = (
    (_PATIENT_NAME, "Patient's Name"),
    (_PATIENT_ID, "Patient ID"),
    (_PATIENT_BIRTH_DATE, "Patient's Birth Date"),
    (_PATIENT_SEX, "Patient's Sex"),
    (_STUDY_DATE, "Study Date"),
    (_STUDY_TIME, "Study Time"),
    (_REFERRING_PHYSICIAN, "Referring Physician's Name"),
    (_STUDY_ID, "Study ID"),
    (_ACCESSION, "Accession Number"),
    (_SERIES_NUMBER, "Series Number"),
    (_INSTANCE_NUMBER, "Instance Number"),
)

_COMMON_TYPE_1_REFS = (
    SOP_COMMON,
    GENERAL_STUDY,
    GENERAL_SERIES,
    IMAGE_PIXEL,
)
_COMMON_TYPE_2_REFS = (
    PATIENT_MODULE,
    GENERAL_STUDY,
    GENERAL_SERIES,
    GENERAL_IMAGE,
)

_COMMON_RULES: tuple[RulePair, ...] = (
    (
        RuleDefinition(
            "IOD-COMMON-001",
            "Type 1 attributes common to supported image IODs",
            "The supported image IODs require these Type 1 attributes to be present and non-empty.",  # noqa: E501
            RequirementType.TYPE_1,
            _COMMON_TYPE_1_REFS,
            correction="Populate every required Type 1 attribute before writing the instance.",  # noqa: E501
        ),
        lambda ctx, rule: _required_missing(
            ctx, rule, _COMMON_TYPE_1, allow_empty=False
        ),
    ),
    (
        RuleDefinition(
            "IOD-COMMON-002",
            "Type 2 attributes common to supported image IODs",
            "Type 2 attributes shall be present but their Value may be zero length.",
            RequirementType.TYPE_2,
            _COMMON_TYPE_2_REFS,
            correction="Include each Type 2 attribute; use a zero-length Value when unknown.",  # noqa: E501
        ),
        lambda ctx, rule: _required_missing(
            ctx, rule, _COMMON_TYPE_2, allow_empty=True
        ),
    ),
    (
        RuleDefinition(
            "IOD-COMMON-003",
            "Pixel Data presence",
            "Pixel Data is required unless a Pixel Data Provider URL is supplied in the supported image IODs.",  # noqa: E501
            RequirementType.TYPE_1C,
            (IMAGE_PIXEL, IMAGE_PIXEL_PIXEL_DATA),
            correction="Include Pixel Data or a permitted Pixel Data Provider URL.",
        ),
        lambda ctx, rule: (
            []
            if tag_present(ctx.dataset, _PIXEL_DATA_PROVIDER_URL)
            else _required_missing(
                ctx, rule, ((_PIXEL_DATA, "Pixel Data"),), allow_empty=False
            )
        ),
    ),
)

_CT_TYPE_1 = (
    (_IMAGE_TYPE, "Image Type"),
    (_FRAME_OF_REFERENCE_UID, "Frame of Reference UID"),
    (_PIXEL_SPACING, "Pixel Spacing"),
    (_IMAGE_ORIENTATION_PATIENT, "Image Orientation (Patient)"),
    (_IMAGE_POSITION_PATIENT, "Image Position (Patient)"),
    (_RESCALE_INTERCEPT, "Rescale Intercept"),
    (_RESCALE_SLOPE, "Rescale Slope"),
)
_CT_TYPE_2 = (
    (_MANUFACTURER, "Manufacturer"),
    (_POSITION_REFERENCE_INDICATOR, "Position Reference Indicator"),
    (_SLICE_THICKNESS, "Slice Thickness"),
    (_KVP, "KVP"),
    (_ACQUISITION_NUMBER, "Acquisition Number"),
)
_CT_TYPE_1_REFS = (
    CT_IMAGE,
    CT_IOD,
    IMAGE_PLANE,
    FRAME_OF_REFERENCE,
)
_CT_TYPE_2_REFS = (
    CT_IMAGE,
    GENERAL_EQUIPMENT,
    FRAME_OF_REFERENCE,
    IMAGE_PLANE,
)


def _ct_values_check(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    findings: list[Finding] = []
    # Samples per Pixel
    if tag_present(ctx.dataset, _SAMPLES_PER_PIXEL):
        try:
            values = int_list(ctx.dataset, _SAMPLES_PER_PIXEL)
        except (TypeError, ValueError, OverflowError):
            values = None
        if values != [1]:
            findings.append(
                ctx.issue(
                    rule,
                    "Samples per Pixel must be 1 for CT Images.",
                    tag=_SAMPLES_PER_PIXEL,
                )
            )
    if tag_present(ctx.dataset, _PHOTOMETRIC) and not element_is_empty(
        ctx.dataset, _PHOTOMETRIC
    ):
        if str(ctx.dataset[_PHOTOMETRIC].value).strip() not in {
            "MONOCHROME1",
            "MONOCHROME2",
        }:
            findings.append(
                ctx.issue(
                    rule,
                    "Photometric Interpretation must be MONOCHROME1 or MONOCHROME2 for CT Images.",  # noqa: E501
                    tag=_PHOTOMETRIC,
                )
            )
    for tag, allowed, label in (
        (_BITS_ALLOCATED, {16}, "16"),
        (_BITS_STORED, {12, 13, 14, 15, 16}, "12, 13, 14, 15 or 16"),
    ):
        if not tag_present(ctx.dataset, tag):
            continue
        try:
            values = int_list(ctx.dataset, tag)
        except (TypeError, ValueError, OverflowError):
            values = None
        if values is None or any(value not in allowed for value in values):
            findings.append(
                ctx.issue(
                    rule,
                    f"{'Bits Allocated' if tag == _BITS_ALLOCATED else 'Bits Stored'} "
                    f"must be {label} for CT Images.",
                    tag=tag,
                )
            )
    return findings


def _ct_type_value4(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    if not tag_present(ctx.dataset, _MULTI_ENERGY_CT) or not tag_present(
        ctx.dataset, _IMAGE_TYPE
    ):
        return []
    multi_energy = ctx.dataset[_MULTI_ENERGY_CT].value
    if str(multi_energy).strip() != "YES":
        return []
    image_type = ctx.dataset[_IMAGE_TYPE].value
    if isinstance(image_type, str):
        values = [v for v in image_type.split("\\") if v != ""]
    elif isinstance(image_type, Sequence) and not isinstance(
        image_type, (str, bytes, bytearray)
    ):
        values = [str(v) for v in image_type]
    else:
        values = []
    if len(values) < 4 or not str(values[3]).strip():
        return [
            ctx.issue(
                rule,
                "Image Type Value 4 must be present when Multi-energy CT Acquisition is YES.",  # noqa: E501
                tag=_IMAGE_TYPE,
            )
        ]
    return []


_CT_RULES: tuple[RulePair, ...] = (
    (
        RuleDefinition(
            "CT-IMAGE-001",
            "CT Image Type 1 attributes",
            "CT Image Module and mandatory image-related modules require these Type 1 attributes to be non-empty.",  # noqa: E501
            RequirementType.TYPE_1,
            _CT_TYPE_1_REFS,
            correction="Populate the CT Image and image plane Type 1 attributes.",
        ),
        lambda ctx, rule: _required_missing(ctx, rule, _CT_TYPE_1, allow_empty=False),
    ),
    (
        RuleDefinition(
            "CT-IMAGE-002",
            "CT Image Type 2 attributes",
            "Type 2 acquisition and equipment attributes shall be present and may be empty.",  # noqa: E501
            RequirementType.TYPE_2,
            _CT_TYPE_2_REFS,
            correction="Include the required Type 2 CT attributes, with zero-length Values if unknown.",  # noqa: E501
        ),
        lambda ctx, rule: _required_missing(ctx, rule, _CT_TYPE_2, allow_empty=True),
    ),
    (
        RuleDefinition(
            "CT-IMAGE-003",
            "CT Image enumerated pixel attributes",
            "CT Samples per Pixel is 1, Photometric Interpretation is MONOCHROME1/2, Bits Allocated is 16 and Bits Stored is 12-16.",  # noqa: E501
            RequirementType.VALUE,
            (CT_IMAGE_ENUMERATIONS,),
            correction="Use the CT Image enumerated pixel values.",
        ),
        _ct_values_check,
    ),
    (
        RuleDefinition(
            "CT-IMAGE-004",
            "CT Image Type Value 4 for multi-energy acquisition",
            "Image Type Value 4 shall be present when Multi-energy CT Acquisition is YES.",  # noqa: E501
            RequirementType.TYPE_1,
            (CT_IMAGE_TYPE,),
            correction="Supply at least four Image Type Values when Multi-energy CT Acquisition is YES.",  # noqa: E501
        ),
        _ct_type_value4,
    ),
)

_MR_TYPE_1 = (
    (_IMAGE_TYPE, "Image Type"),
    (_FRAME_OF_REFERENCE_UID, "Frame of Reference UID"),
    (_PIXEL_SPACING, "Pixel Spacing"),
    (_IMAGE_ORIENTATION_PATIENT, "Image Orientation (Patient)"),
    (_IMAGE_POSITION_PATIENT, "Image Position (Patient)"),
    (_SCANNING_SEQUENCE, "Scanning Sequence"),
    (_SEQUENCE_VARIANT, "Sequence Variant"),
)
_MR_TYPE_2 = (
    (_MANUFACTURER, "Manufacturer"),
    (_POSITION_REFERENCE_INDICATOR, "Position Reference Indicator"),
    (_SLICE_THICKNESS, "Slice Thickness"),
    (_SCAN_OPTIONS, "Scan Options"),
    (_MR_ACQUISITION_TYPE, "MR Acquisition Type"),
    (_ECHO_TIME, "Echo Time"),
    (_ECHO_TRAIN_LENGTH, "Echo Train Length"),
)
_MR_TYPE_1_REFS = (MR_IMAGE, MR_IOD, IMAGE_PLANE, FRAME_OF_REFERENCE)
_MR_TYPE_2_REFS = (MR_IMAGE, GENERAL_EQUIPMENT, FRAME_OF_REFERENCE, IMAGE_PLANE)


def _mr_string_values(dataset: Dataset, tag: int) -> list[str]:
    value = dataset[tag].value
    if isinstance(value, str):
        return [part.strip() for part in value.split("\\") if part.strip()]
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [str(part).strip() for part in value if str(part).strip()]
    return []


def _mr_conditional(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    dataset = ctx.dataset
    findings: list[Finding] = []
    scanning = (
        _mr_string_values(dataset, _SCANNING_SEQUENCE)
        if tag_present(dataset, _SCANNING_SEQUENCE)
        else []
    )
    variant = (
        _mr_string_values(dataset, _SEQUENCE_VARIANT)
        if tag_present(dataset, _SEQUENCE_VARIANT)
        else []
    )
    options = (
        _mr_string_values(dataset, _SCAN_OPTIONS)
        if tag_present(dataset, _SCAN_OPTIONS)
        else []
    )
    repetition_required = "SK" in variant or (
        tag_present(dataset, _SCANNING_SEQUENCE) and scanning != ["EP"]
    )
    if repetition_required and _REPETITION_TIME not in dataset:
        findings.append(
            ctx.issue(
                rule,
                "Repetition Time is required when Sequence Variant is SK or Scanning Sequence is not EP.",  # noqa: E501
                tag=_REPETITION_TIME,
            )
        )
    if "IR" in scanning and _INVERSION_TIME not in dataset:
        findings.append(
            ctx.issue(
                rule,
                "Inversion Time is required when Scanning Sequence has a Value of IR.",
                tag=_INVERSION_TIME,
            )
        )
    if (
        any(option in {"CG", "PPG"} for option in options)
        and _TRIGGER_TIME not in dataset
    ):
        findings.append(
            ctx.issue(
                rule,
                "Trigger Time is required when Scan Options include heart gating (CG or PPG).",  # noqa: E501
                tag=_TRIGGER_TIME,
            )
        )
    return findings


def _mr_enum_check(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    dataset = ctx.dataset
    findings: list[Finding] = []
    if tag_present(dataset, _SAMPLES_PER_PIXEL):
        try:
            spp = int_list(dataset, _SAMPLES_PER_PIXEL)
        except (TypeError, ValueError, OverflowError):
            spp = None
        if spp != [1]:
            findings.append(
                ctx.issue(
                    rule,
                    "Samples per Pixel must be 1 for MR Images.",
                    tag=_SAMPLES_PER_PIXEL,
                )
            )
    if tag_present(dataset, _PHOTOMETRIC) and not element_is_empty(
        dataset, _PHOTOMETRIC
    ):
        if str(dataset[_PHOTOMETRIC].value).strip() not in {
            "MONOCHROME1",
            "MONOCHROME2",
        }:
            findings.append(
                ctx.issue(
                    rule,
                    "Photometric Interpretation must be MONOCHROME1 or MONOCHROME2 for MR Images.",  # noqa: E501
                    tag=_PHOTOMETRIC,
                )
            )
    if tag_present(dataset, _BITS_ALLOCATED):
        try:
            allocated = int_list(dataset, _BITS_ALLOCATED)
        except (TypeError, ValueError, OverflowError):
            allocated = None
        if allocated != [16]:
            findings.append(
                ctx.issue(
                    rule,
                    "Bits Allocated must be 16 for MR Images.",
                    tag=_BITS_ALLOCATED,
                )
            )
    if tag_present(dataset, _SCANNING_SEQUENCE) and not element_is_empty(
        dataset, _SCANNING_SEQUENCE
    ):
        sequences = _mr_string_values(dataset, _SCANNING_SEQUENCE)
        if any(value not in {"SE", "IR", "GR", "EP", "RM"} for value in sequences):
            findings.append(
                ctx.issue(
                    rule,
                    "Scanning Sequence must contain only SE, IR, GR, EP or RM Values.",
                    tag=_SCANNING_SEQUENCE,
                )
            )
    if tag_present(dataset, _MR_ACQUISITION_TYPE) and not element_is_empty(
        dataset, _MR_ACQUISITION_TYPE
    ):
        acquisition_type = str(dataset[_MR_ACQUISITION_TYPE].value).strip()
        if acquisition_type not in {"2D", "3D"}:
            findings.append(
                ctx.issue(
                    rule,
                    "MR Acquisition Type must be 2D or 3D.",
                    tag=_MR_ACQUISITION_TYPE,
                )
            )
    return findings


_MR_RULES: tuple[RulePair, ...] = (
    (
        RuleDefinition(
            "MR-IMAGE-001",
            "MR Image Type 1 attributes",
            "MR Image Module and mandatory image-related modules require these Type 1 attributes to be non-empty.",  # noqa: E501
            RequirementType.TYPE_1,
            _MR_TYPE_1_REFS,
            correction="Populate the MR Image and image plane Type 1 attributes.",
        ),
        lambda ctx, rule: _required_missing(ctx, rule, _MR_TYPE_1, allow_empty=False),
    ),
    (
        RuleDefinition(
            "MR-IMAGE-002",
            "MR Image Type 2 attributes",
            "Type 2 MR acquisition, equipment and image plane attributes shall be present and may be empty.",  # noqa: E501
            RequirementType.TYPE_2,
            _MR_TYPE_2_REFS,
            correction="Include the required Type 2 MR attributes, with zero-length Values if unknown.",  # noqa: E501
        ),
        lambda ctx, rule: _required_missing(ctx, rule, _MR_TYPE_2, allow_empty=True),
    ),
    (
        RuleDefinition(
            "MR-IMAGE-003",
            "MR Image enumerated values",
            "MR pixel enumerations and Scanning Sequence/MR Acquisition Type values must use the defined terms.",  # noqa: E501
            RequirementType.VALUE,
            (MR_ENUMERATIONS, MR_IMAGE),
            correction="Use the enumerated MR image Values.",
        ),
        _mr_enum_check,
    ),
    (
        RuleDefinition(
            "MR-IMAGE-004",
            "MR conditional timing attributes",
            "Repetition Time, Inversion Time and Trigger Time are Type 2C attributes with sequence-dependent predicates.",  # noqa: E501
            RequirementType.TYPE_2C,
            (MR_IMAGE,),
            correction="Include the conditionally required timing attributes for the sequence and options used.",  # noqa: E501
        ),
        _mr_conditional,
    ),
)


def _sc_type1(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    return _required_missing(
        ctx,
        rule,
        ((_CONVERSION_TYPE, "Conversion Type"),),
        allow_empty=False,
    )


def _sc_frame_uid(ctx: ValidationContext, rule: RuleDefinition) -> list[Finding]:
    if not (
        tag_present(ctx.dataset, _IMAGE_POSITION_PATIENT)
        or tag_present(ctx.dataset, _IMAGE_ORIENTATION_PATIENT)
    ):
        return []
    return _required_missing(
        ctx,
        rule,
        ((_FRAME_OF_REFERENCE_UID, "Frame of Reference UID"),),
        allow_empty=False,
    )


def _sc_position_reference(
    ctx: ValidationContext, rule: RuleDefinition
) -> list[Finding]:
    if not (
        tag_present(ctx.dataset, _IMAGE_POSITION_PATIENT)
        or tag_present(ctx.dataset, _IMAGE_ORIENTATION_PATIENT)
    ):
        return []
    return _required_missing(
        ctx,
        rule,
        ((_POSITION_REFERENCE_INDICATOR, "Position Reference Indicator"),),
        allow_empty=True,
    )


_SC_RULES: tuple[RulePair, ...] = (
    (
        RuleDefinition(
            "SC-IMAGE-001",
            "SC Equipment Conversion Type",
            "Conversion Type is a Type 1 attribute of the SC Equipment Module.",
            RequirementType.TYPE_1,
            (SC_EQUIPMENT, SC_IOD),
            correction="Populate Conversion Type with a suitable defined term.",
        ),
        _sc_type1,
    ),
    (
        RuleDefinition(
            "SC-IMAGE-002",
            "Secondary Capture Frame of Reference UID",
            "Frame of Reference UID is required when Image Position (Patient) or Image Orientation (Patient) is present.",  # noqa: E501
            RequirementType.TYPE_1C,
            (SC_IOD, FRAME_OF_REFERENCE),
            correction="Supply Frame of Reference UID when using spatial image plane attributes, or remove those optional attributes.",  # noqa: E501
        ),
        _sc_frame_uid,
    ),
    (
        RuleDefinition(
            "SC-IMAGE-003",
            "Secondary Capture Position Reference Indicator",
            "Position Reference Indicator is Type 2 when the conditional Frame of Reference Module applies.",  # noqa: E501
            RequirementType.TYPE_2C,
            (SC_IOD, FRAME_OF_REFERENCE),
            correction="Supply Position Reference Indicator (which may be empty) when the Frame of Reference Module applies.",  # noqa: E501
        ),
        _sc_position_reference,
    ),
)


def _common_rule_ids() -> tuple[str, ...]:
    return tuple(rule.rule_id for rule, _ in _COMMON_RULES)


COMMON_RULES: tuple[RulePair, ...] = _COMMON_RULES
CT_RULES: tuple[RulePair, ...] = _CT_RULES
MR_RULES: tuple[RulePair, ...] = _MR_RULES
SC_RULES: tuple[RulePair, ...] = _SC_RULES

CT_PROFILE_RULES = tuple(rule for rule, _ in (*_COMMON_RULES, *_CT_RULES))
MR_PROFILE_RULES = tuple(rule for rule, _ in (*_COMMON_RULES, *_MR_RULES))
SC_PROFILE_RULES = tuple(rule for rule, _ in (*_COMMON_RULES, *_SC_RULES))

__all__ = [
    "COMMON_RULES",
    "CT_RULES",
    "MR_RULES",
    "SC_RULES",
    "CT_UID",
    "MR_UID",
    "SC_UID",
]
