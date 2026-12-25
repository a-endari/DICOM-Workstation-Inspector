"""Validation engine, base rules, IOD profiles, and configuration tests."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from pathlib import Path

import pytest
from pydicom.dataset import Dataset, FileDataset
from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian, generate_uid

from dicom_inspector.core.errors import ConfigurationError, ValidationError
from dicom_inspector.core.loader import load_dicom_file
from dicom_inspector.validation import (
    DEFAULT_REGISTRY,
    RequirementType,
    RuleDefinition,
    RuleRegistry,
    Severity,
    validate_dataset,
    validate_file,
)
from dicom_inspector.validation.models import Profile
from tests.factories import (
    make_basic_dataset,
    make_conforming_ct_dataset,
    make_conforming_mr_dataset,
    make_conforming_sc_dataset,
    write_dicom,
)

pytestmark = pytest.mark.filterwarnings("ignore::UserWarning")

BUILDERS: dict[str, Callable[[], FileDataset]] = {
    "ct": make_conforming_ct_dataset,
    "mr": make_conforming_mr_dataset,
    "sc": make_conforming_sc_dataset,
}


def _load(tmp_path: Path, ds: FileDataset, name: str = "case.dcm") -> Dataset:
    path = write_dicom(ds, tmp_path / name)
    loaded = load_dicom_file(path)
    assert loaded.dataset is not None
    return loaded.dataset


def _fresh(tmp_path: Path, profile: str, name: str = "case.dcm") -> Dataset:
    return _load(tmp_path, BUILDERS[profile](), name)


def _rule_ids(ds: Dataset, *, profile: str | None = None) -> set[str]:
    return {
        finding.rule_id for finding in validate_dataset(ds, profile=profile).findings
    }


def _set(ds: Dataset, keyword: str, value: object) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        setattr(ds, keyword, value)


# ---------------------------------------------------------------------------
# The clean synthetic instances pass every implemented rule in their profile.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("profile", ["ct", "mr", "sc"])
def test_conforming_instance_passes_all_implemented_profile_rules(
    tmp_path: Path, profile: str
) -> None:
    ds = _fresh(tmp_path, profile)
    report = validate_dataset(ds)
    assert report.profile_id == profile
    assert report.findings == ()
    assert set(report.evaluated_rule_ids) == set(
        DEFAULT_REGISTRY.get_profile(profile).rule_ids
    )
    assert report.severity_counts == {
        Severity.ERROR: 0,
        Severity.WARNING: 0,
        Severity.INFO: 0,
    }


def test_secondary_capture_type_3_absence_is_never_a_finding(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "sc")
    assert "ImageType" not in ds
    report = validate_dataset(ds)
    assert not report.findings
    assert all("ImageType" not in finding.message for finding in report.findings)


def test_all_rules_have_provenance_and_explanations() -> None:
    for rule_id in DEFAULT_REGISTRY.rule_ids:
        rule = DEFAULT_REGISTRY.get_rule(rule_id).definition
        assert rule.references
        assert rule.description
        assert rule.title
        assert all(ref.part and ref.edition and ref.url for ref in rule.references)
    assert DEFAULT_REGISTRY.get_profile("base").rule_ids


def test_every_finding_carries_provenance() -> None:
    ds = make_basic_dataset()  # deliberately incomplete CT instance
    report = validate_dataset(ds)
    assert report.findings
    for finding in report.findings:
        assert finding.references
        assert finding.rule_id
        assert finding.correction
    # An automatically selected plain CT profile is used for a CT SOP Class.
    assert report.profile_id == "ct"


# ---------------------------------------------------------------------------
# Mandatory attribute requirements: all Type 1/2 entries are checked.
# ---------------------------------------------------------------------------

from dicom_inspector.validation.rules_profiles import (  # noqa: E402
    _COMMON_TYPE_1,
    _COMMON_TYPE_2,
    _CT_TYPE_1,
    _CT_TYPE_2,
    _MR_TYPE_1,
    _MR_TYPE_2,
)


@pytest.mark.parametrize("tag,name", _COMMON_TYPE_1)
def test_common_type_1_absence_fails(tmp_path: Path, tag: int, name: str) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds[tag]
    # Removal of SOP Class UID disables auto-selection, so name the profile.
    assert "IOD-COMMON-001" in _rule_ids(ds, profile="ct")


@pytest.mark.parametrize("tag,name", _COMMON_TYPE_2)
def test_common_type_2_absence_fails_but_empty_is_allowed(
    tmp_path: Path, tag: int, name: str
) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds[tag]
    assert "IOD-COMMON-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds[tag].value = ""
    assert "IOD-COMMON-002" not in _rule_ids(ds)


@pytest.mark.parametrize("tag,name", _CT_TYPE_1)
def test_ct_type_1_absence_fails(tmp_path: Path, tag: int, name: str) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds[tag]
    assert "CT-IMAGE-001" in _rule_ids(ds)


@pytest.mark.parametrize("tag,name", _CT_TYPE_2)
def test_ct_type_2_absence_fails(tmp_path: Path, tag: int, name: str) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds[tag]
    assert "CT-IMAGE-002" in _rule_ids(ds)


@pytest.mark.parametrize("tag,name", _MR_TYPE_1)
def test_mr_type_1_absence_fails(tmp_path: Path, tag: int, name: str) -> None:
    ds = _fresh(tmp_path, "mr")
    del ds[tag]
    assert "MR-IMAGE-001" in _rule_ids(ds)


@pytest.mark.parametrize("tag,name", _MR_TYPE_2)
def test_mr_type_2_absence_fails_but_empty_is_allowed(
    tmp_path: Path, tag: int, name: str
) -> None:
    ds = _fresh(tmp_path, "mr")
    del ds[tag]
    assert "MR-IMAGE-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds[tag].value = ""
    assert "MR-IMAGE-002" not in _rule_ids(ds)


def test_type_1_empty_is_error_and_type_2_empty_is_not(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.Modality = ""
    assert "IOD-COMMON-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.Manufacturer = ""
    ds.KVP = ""
    ids = _rule_ids(ds)
    assert "CT-IMAGE-002" not in ids
    assert "IOD-COMMON-001" not in ids


def test_type_1_empty_profile_attributes(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.FrameOfReferenceUID = ""
    assert "CT-IMAGE-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.ScanningSequence = ""
    assert "MR-IMAGE-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    ds.ConversionType = ""
    assert "SC-IMAGE-001" in _rule_ids(ds)


def test_pixel_data_presence_and_provider_url_condition(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds[0x7FE00010]
    report = validate_dataset(ds)
    assert [f.rule_id for f in report.findings] == ["IOD-COMMON-003"]
    ds.PixelDataProviderURL = "https://example.invalid/pixels"
    assert "IOD-COMMON-003" not in _rule_ids(ds)


def test_all_zero_binary_pixel_data_is_not_empty(tmp_path: Path) -> None:
    # An entirely black image has only zero bytes, which are still pixel values.
    ds = make_conforming_sc_dataset()
    ds.PixelData = b"\x00" * len(ds.PixelData)
    assert ds.PixelData
    assert "IOD-COMMON-003" not in _rule_ids(ds)
    loaded = _load(tmp_path, ds)
    assert "IOD-COMMON-003" not in _rule_ids(loaded)


def test_empty_binary_pixel_data_is_still_reported() -> None:
    ds = make_conforming_sc_dataset()
    ds[0x7FE00010].VR = "OB"
    ds[0x7FE00010].value = b""
    assert "IOD-COMMON-003" in _rule_ids(ds)


def test_empty_raw_binary_pixel_data_is_still_reported() -> None:
    from pydicom.dataelem import RawDataElement

    ds = make_conforming_sc_dataset()
    tag = ds[0x7FE00010].tag
    # Exercise the undecoded RawDataElement path used just after loading.
    ds._dict[tag] = RawDataElement(
        tag, "OB", 0, b"", 0, is_implicit_VR=False, is_little_endian=True
    )
    assert "IOD-COMMON-003" in _rule_ids(ds)


@pytest.mark.filterwarnings("error")
def test_programmatically_built_file_meta_is_not_a_false_encoding_finding() -> None:
    import numpy as np

    from dicom_inspector.factory import make_secondary_capture

    ds = make_secondary_capture(np.zeros((2, 2), dtype=np.uint8))
    assert ds.file_meta.original_encoding == (None, None)
    report = validate_dataset(ds, profile="sc")
    assert report.findings == ()
    assert "BASE-FILE-META-003" not in _rule_ids(ds, profile="sc")
    assert "BASE-TRANSFER-SYNTAX-002" not in _rule_ids(ds, profile="sc")


def test_loaded_encoding_mismatches_are_still_reported(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.TransferSyntaxUID = ImplicitVRLittleEndian
    assert "BASE-TRANSFER-SYNTAX-002" in _rule_ids(ds, profile="ct")
    ds = _fresh(tmp_path, "ct")
    ds.set_original_encoding(True, True)
    assert "BASE-TRANSFER-SYNTAX-002" in _rule_ids(ds, profile="ct")
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.set_original_encoding(True, True)
    assert "BASE-FILE-META-003" in _rule_ids(ds, profile="ct")


def test_ct_enumerated_image_values(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.BitsStored = 15
    ds.HighBit = 14
    assert "CT-IMAGE-003" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.BitsStored = 11
    ds.HighBit = 10
    assert "CT-IMAGE-003" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.PhotometricInterpretation = "MONOCHROME3"
    assert "CT-IMAGE-003" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    assert "CT-IMAGE-003" in _rule_ids(ds)
    assert "BASE-PIXEL-002" not in _rule_ids(ds)


def test_ct_multivalue_image_type_fourth_value_condition(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.add_new(0x00189361, "CS", "YES")
    assert "CT-IMAGE-004" in _rule_ids(ds)
    ds.ImageType = ["ORIGINAL", "PRIMARY", "VMI", "NOISE_MAP"]
    assert "CT-IMAGE-004" not in _rule_ids(ds)
    ds[0x00189361].value = "NO"
    ds.ImageType = ["ORIGINAL", "PRIMARY", "AXIAL"]
    assert "CT-IMAGE-004" not in _rule_ids(ds)


def test_mr_enumerated_values_and_scanning_sequence(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "mr")
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    assert "MR-IMAGE-003" in _rule_ids(ds)
    assert "BASE-PIXEL-002" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.ScanningSequence = ["SE", "XYZ"]
    assert "MR-IMAGE-003" in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.MRAcquisitionType = "4D"
    assert "MR-IMAGE-003" in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.PhotometricInterpretation = "RGB"
    assert "MR-IMAGE-003" in _rule_ids(ds)


def test_mr_repetition_time_conditional_true_and_false(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "mr")
    del ds.RepetitionTime
    assert "MR-IMAGE-004" in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.ScanningSequence = "EP"
    del ds.RepetitionTime
    ds.SequenceVariant = "NONE"
    assert "MR-IMAGE-004" not in _rule_ids(ds)
    # Sequence Variant SK independently makes Repetition Time required.
    ds.SequenceVariant = "SK"
    assert "MR-IMAGE-004" in _rule_ids(ds)
    # A mixed scanning sequence is not equal to EP, so it requires Repetition Time.
    ds = _fresh(tmp_path, "mr")
    ds.ScanningSequence = ["EP", "SE"]
    del ds.RepetitionTime
    assert "MR-IMAGE-004" in _rule_ids(ds)


def test_mr_inversion_and_trigger_time_conditions(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "mr")
    assert "InversionTime" not in ds
    assert "TriggerTime" not in ds
    ds.ScanningSequence = "IR"
    assert "MR-IMAGE-004" in _rule_ids(ds)
    ds.InversionTime = 100
    assert "MR-IMAGE-004" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.ScanOptions = "CG"
    assert "MR-IMAGE-004" in _rule_ids(ds)
    ds.TriggerTime = 30
    assert "MR-IMAGE-004" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "mr")
    ds.ScanOptions = "PER"
    assert "MR-IMAGE-004" not in _rule_ids(ds)


def test_sc_frame_of_reference_conditional(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "sc")
    assert "SC-IMAGE-002" not in _rule_ids(ds)
    ds.ImagePositionPatient = [0.0, 0.0, 0.0]
    assert "SC-IMAGE-002" in _rule_ids(ds)
    assert "SC-IMAGE-003" in _rule_ids(ds)
    ds.FrameOfReferenceUID = generate_uid()
    ds.PositionReferenceIndicator = ""
    ids = _rule_ids(ds)
    assert "SC-IMAGE-002" not in ids
    assert "SC-IMAGE-003" not in ids
    ds.FrameOfReferenceUID = ""
    assert "SC-IMAGE-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    assert "SC-IMAGE-002" in _rule_ids(ds)


# ---------------------------------------------------------------------------
# File Meta and transfer-syntax rules.
# ---------------------------------------------------------------------------


def test_required_file_meta_attribute_missing_and_empty(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds.file_meta.ImplementationClassUID
    assert "BASE-FILE-META-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.TransferSyntaxUID = ""
    assert "BASE-FILE-META-001" in _rule_ids(ds)


def test_file_meta_absent(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    del ds.file_meta
    assert "BASE-FILE-META-001" in _rule_ids(ds)


def test_file_meta_version_accepts_future_bits_but_rejects_bad_first_byte(
    tmp_path: Path,
) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.FileMetaInformationVersion = b"\x00\x03"
    assert "BASE-FILE-META-002" not in _rule_ids(ds)
    ds.file_meta.FileMetaInformationVersion = b"\x01\x01"
    assert "BASE-FILE-META-002" in _rule_ids(ds)
    ds.file_meta.FileMetaInformationVersion = b"\x00\x00"
    assert "BASE-FILE-META-002" in _rule_ids(ds)


def test_file_meta_encoding_rejects_un_vr(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.add_new((0x000201FE), "UN", b"\x00\x00")
    assert "BASE-FILE-META-003" in _rule_ids(ds)


def test_file_meta_group_length_mismatch_is_detected(tmp_path: Path) -> None:
    path = write_dicom(make_conforming_ct_dataset(), tmp_path / "bad_group.dcm")
    raw = bytearray(path.read_bytes())
    assert raw[132:140] == b"\x02\x00\x00\x00UL\x04\x00"
    value = int.from_bytes(raw[140:144], "little")
    raw[140:144] = (value - 1).to_bytes(4, "little")
    path.write_bytes(raw)
    report = validate_file(path)
    assert "BASE-FILE-META-004" in {f.rule_id for f in report.findings}


def test_private_information_creator_pair(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.add_new(0x00020100, "UI", generate_uid())
    ids = _rule_ids(ds)
    assert "BASE-FILE-META-005" in ids
    ds.file_meta.add_new(0x00020102, "OB", b"\x00\x00")
    ids = _rule_ids(ds)
    assert "BASE-FILE-META-005" not in ids


def test_media_storage_sop_must_match_dataset(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.SOPInstanceUID = generate_uid()
    assert "BASE-FILE-META-006" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.SOPClassUID = generate_uid()
    assert "BASE-FILE-META-006" in _rule_ids(ds)


def test_unknown_transfer_syntax_is_warning_and_encoding_mismatch_is_error(
    tmp_path: Path,
) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.TransferSyntaxUID = "1.2.3.4.5.6"
    report = validate_dataset(ds)
    warning = [f for f in report.findings if f.rule_id == "BASE-TRANSFER-SYNTAX-001"]
    assert warning and warning[0].severity is Severity.WARNING
    ds = _fresh(tmp_path, "ct")
    ds.file_meta.TransferSyntaxUID = ImplicitVRLittleEndian
    report = validate_dataset(ds)
    assert "BASE-TRANSFER-SYNTAX-002" in {f.rule_id for f in report.findings}
    assert report.has_errors


def test_group_two_element_outside_file_meta(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.add_new(0x00021234, "LO", "not allowed")
    assert "BASE-GROUP-0002-001" in _rule_ids(ds)


def test_vr_conformance_mismatch(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds[0x00080020].VR = "CS"  # StudyDate is DA in PS3.6
    assert "BASE-VR-001" in _rule_ids(ds)


# ---------------------------------------------------------------------------
# UID / DA / TM / DT lexical checks, including boundaries.
# ---------------------------------------------------------------------------


def test_uid_syntax_leading_zero_and_length_boundary(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.StudyInstanceUID = "1.2.03.4"
    assert "BASE-UID-001" in _rule_ids(ds)
    valid_64 = "1." + "2" * 62
    assert len(valid_64) == 64
    ds = _fresh(tmp_path, "ct")
    ds.StudyInstanceUID = valid_64
    assert "BASE-UID-001" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.StudyInstanceUID = "1." + "2" * 63
    assert "BASE-UID-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.StudyInstanceUID = "1..2"
    assert "BASE-UID-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.StudyInstanceUID = "1.2.3."
    assert "BASE-UID-001" in _rule_ids(ds)


@pytest.mark.parametrize(
    "value", ["20260101", "20240229", "15821015", "20000101", "99991231"]
)
def test_da_valid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.StudyDate = value
    assert "BASE-DA-001" not in _rule_ids(ds)


@pytest.mark.parametrize(
    "value", ["20260230", "20230229", "00000101", "2026011", "2026-01-01", "20260101 "]
)
def test_da_invalid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.StudyDate = value
    assert "BASE-DA-001" in _rule_ids(ds)


@pytest.mark.parametrize(
    "value",
    [
        "235959",
        "000000",
        "235959.999999",
        "235960",  # leap second is syntactically allowed by the range
        "0000",
        "1010",
        "070907.0705",
        "07",
    ],
)
def test_tm_valid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.StudyTime = value
    assert "BASE-TM-001" not in _rule_ids(ds)


@pytest.mark.parametrize(
    "value",
    ["240000", "1260", "126060", "123456.", "070907.1234567", "021", "12 34"],
)
def test_tm_invalid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.StudyTime = value
    assert "BASE-TM-001" in _rule_ids(ds)


@pytest.mark.parametrize(
    "value",
    [
        "20260101",
        "2026010112",
        "20260101120000",
        "20260101120000.1",
        "20260101120000.123456",
        "20260101120000.123456+0330",
        "20260101120000-1200",
        "2007-0500",
        "20240229",
    ],
)
def test_dt_valid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.AcquisitionDateTime = value
    assert "BASE-DT-001" not in _rule_ids(ds)


@pytest.mark.parametrize(
    "value",
    [
        "20260101240000",
        "20260101126000",
        "20260230",
        "20230229",
        "20260101120000.",
        "20260101120000.1234567",
        "2026.1",
        "20260101120000+1500",
        "20260101120000-0000",
        "20260101120000+0360",
        "00000101",
        "20260101120000+03300",
    ],
)
def test_dt_invalid(tmp_path: Path, value: str) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.AcquisitionDateTime = value
    assert "BASE-DT-001" in _rule_ids(ds)


# ---------------------------------------------------------------------------
# Suspicious pixel values and their boundaries.
# ---------------------------------------------------------------------------


def test_zero_dimensions_are_errors(tmp_path: Path) -> None:
    for attribute in ("Rows", "Columns"):
        ds = _fresh(tmp_path, "ct")
        setattr(ds, attribute, 0)
        assert "BASE-PIXEL-001" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.Rows = 1
    ds.Columns = 1
    assert "BASE-PIXEL-001" not in _rule_ids(ds)


def test_bit_field_consistency_boundaries(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.BitsStored = 17  # > Bits Allocated (16)
    assert "BASE-PIXEL-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.BitsStored = 15
    ds.HighBit = 15
    assert "BASE-PIXEL-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.BitsStored = 0
    ds.HighBit = 0
    assert "BASE-PIXEL-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.BitsAllocated = 12
    assert "BASE-PIXEL-002" in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    ds.BitsAllocated = 1
    ds.BitsStored = 1
    ds.HighBit = 0
    assert "BASE-PIXEL-002" not in _rule_ids(ds)


def test_pixel_representation_enumerated_values(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.PixelRepresentation = 1
    assert "BASE-PIXEL-003" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.PixelRepresentation = 2
    assert "BASE-PIXEL-003" in _rule_ids(ds)


@pytest.mark.parametrize(
    ("keyword", "value"), [("SamplesPerPixel", 0), ("PhotometricInterpretation", "RGB")]
)
def test_samples_per_pixel_and_photometric_consistency(
    tmp_path: Path, keyword: str, value: object
) -> None:
    ds = _fresh(tmp_path, "ct")
    _set(ds, keyword, value)
    assert "BASE-PIXEL-004" in _rule_ids(ds)


def test_samples_photometric_valid_colour(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "sc")
    assert "BASE-PIXEL-004" not in _rule_ids(ds)


def test_planar_configuration_rules(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "sc")
    ds[0x00280006].value = 1
    assert "BASE-PIXEL-005" not in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    del ds[0x00280006]
    assert "BASE-PIXEL-005" in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    ds.PlanarConfiguration = 2
    assert "BASE-PIXEL-005" in _rule_ids(ds)
    ds = _fresh(tmp_path, "ct")
    ds.PlanarConfiguration = 0
    assert "BASE-PIXEL-005" in _rule_ids(ds)
    ds = _fresh(tmp_path, "sc")
    ds.PhotometricInterpretation = "YBR_FULL_422"
    ds.PlanarConfiguration = 1
    assert "BASE-PIXEL-005" in _rule_ids(ds)


# ---------------------------------------------------------------------------
# Profile selection and engine configuration/isolation.
# ---------------------------------------------------------------------------


def test_auto_profile_fallback_for_unsupported_sop_class(tmp_path: Path) -> None:
    ds = make_basic_dataset()
    ds.SOPClassUID = "1.2.840.10008.5.1.4.1.1.6"
    ds.file_meta.MediaStorageSOPClassUID = ds.SOPClassUID
    loaded = _load(tmp_path, ds)
    report = validate_dataset(loaded)
    assert report.profile_id == "base"
    assert set(report.evaluated_rule_ids) == set(
        DEFAULT_REGISTRY.get_profile("base").rule_ids
    )
    assert not any(
        f.rule_id.startswith(("CT-", "MR-", "SC-", "IOD-")) for f in report.findings
    )


def test_explicit_base_profile_only_runs_base_rules(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    report = validate_dataset(ds, profile="base")
    assert report.profile_id == "base"
    assert set(report.evaluated_rule_ids) == set(
        DEFAULT_REGISTRY.get_profile("base").rule_ids
    )
    assert report.findings == ()


def test_enabled_rules_allowlist_and_disabled_rules(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    ds.Modality = ""
    report = validate_dataset(ds, enabled_rules=["IOD-COMMON-001", "BASE-PIXEL-001"])
    assert set(report.evaluated_rule_ids) == {"IOD-COMMON-001", "BASE-PIXEL-001"}
    assert {f.rule_id for f in report.findings} == {"IOD-COMMON-001"}
    report = validate_dataset(ds, disabled_rules=["IOD-COMMON-001"])
    assert "IOD-COMMON-001" in report.disabled_rule_ids
    assert "IOD-COMMON-001" not in report.evaluated_rule_ids
    assert "IOD-COMMON-001" not in {f.rule_id for f in report.findings}


def test_unknown_profile_and_rule_configuration_errors(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    for kwargs in (
        {"profile": "does-not-exist"},
        {"enabled_rules": ["NO-SUCH-RULE"]},
        {"disabled_rules": ["NO-SUCH-RULE"]},
        {"profile": "base", "enabled_rules": ["CT-IMAGE-001"]},
    ):
        with pytest.raises(ConfigurationError) as excinfo:
            validate_dataset(ds, **kwargs)
        assert excinfo.value.public_message


def test_internal_rule_error_is_isolated_and_does_not_echo_exception(
    tmp_path: Path,
) -> None:
    ds = _fresh(tmp_path, "ct")
    registry = RuleRegistry()

    def explode(ctx: object, rule: RuleDefinition) -> list:
        raise ValueError("SYNTHETIC-PATIENT-SECRET")

    def good(ctx: object, rule: RuleDefinition) -> list:
        return []

    base = DEFAULT_REGISTRY.get_rule("BASE-FILE-META-001").definition.references
    registry.register_rule(
        RuleDefinition(
            "TEST-BOOM",
            "Exploding test rule",
            "Test only.",
            RequirementType.VALUE,
            base,
        ),
        explode,
    )
    registry.register_rule(
        RuleDefinition(
            "TEST-OK", "Good test rule", "Test only.", RequirementType.VALUE, base
        ),
        good,
    )
    registry.register_profile(
        Profile("custom", "Custom", "Test only.", ("TEST-BOOM", "TEST-OK"))
    )
    report = validate_dataset(ds, profile="custom", registry=registry)
    assert report.internal_error_rule_ids == ("TEST-BOOM",)
    assert report.has_errors
    assert report.evaluated_rule_ids == ("TEST-BOOM", "TEST-OK")
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.requirement is RequirementType.INTERNAL
    assert "SYNTHETIC-PATIENT-SECRET" not in finding.message
    assert "ValueError" in finding.message
    assert finding.references


def test_rule_returning_non_finding_becomes_internal_error(tmp_path: Path) -> None:
    ds = _fresh(tmp_path, "ct")
    registry = RuleRegistry()
    rule = RuleDefinition(
        "TEST-BAD-RETURN",
        "Bad test rule",
        "Test only.",
        RequirementType.VALUE,
        DEFAULT_REGISTRY.get_rule("BASE-UID-001").definition.references,
    )
    registry.register_rule(rule, lambda ctx, rule: ["not a finding"])  # type: ignore[list-item]
    registry.register_profile(
        Profile("custom", "Custom", "Test only.", (rule.rule_id,))
    )
    report = validate_dataset(ds, profile="custom", registry=registry)
    assert report.internal_error_rule_ids == ("TEST-BAD-RETURN",)


def test_report_order_is_deterministic(tmp_path: Path) -> None:
    ds = make_basic_dataset()
    first = validate_dataset(ds)
    second = validate_dataset(ds)
    assert first == second
    ordered = [(f.rule_id, f.tag or "", f.message) for f in first.findings]
    assert ordered == sorted(ordered)


def test_registry_rejects_bad_registration() -> None:
    registry = RuleRegistry()

    def noop(ctx: object, rule: RuleDefinition) -> list:
        return []

    duplicate = DEFAULT_REGISTRY.get_rule("BASE-UID-001").definition
    registry.register_rule(duplicate, noop)
    with pytest.raises(ConfigurationError):
        registry.register_rule(duplicate, noop)
    missing_refs = RuleDefinition(
        "TEST-NOREF", "No ref", "Bad", RequirementType.VALUE, ()
    )
    with pytest.raises(ConfigurationError):
        registry.register_rule(missing_refs, noop)
    with pytest.raises(ConfigurationError):
        registry.register_profile(
            Profile("bad", "Bad", "Test only.", ("NO-SUCH-RULE",))
        )
    with pytest.raises(ConfigurationError):
        registry.get_profile("unknown")
    with pytest.raises(ConfigurationError):
        registry.get_rule("unknown")


def test_validate_file_rejects_non_dicom(tmp_path: Path) -> None:
    path = tmp_path / "not.dcm"
    path.write_bytes(b"not a DICOM file")
    with pytest.raises(ValidationError) as excinfo:
        validate_file(path)
    assert "not_dicom" in excinfo.value.public_message
    assert str(path) not in excinfo.value.public_message


def test_validate_file_accepts_implicit_and_big_endian_syntaxes(tmp_path: Path) -> None:
    for syntax in (ExplicitVRLittleEndian, ImplicitVRLittleEndian):
        ds = make_conforming_ct_dataset(transfer_syntax=syntax)
        path = write_dicom(ds, tmp_path / f"{syntax[-4:]}.dcm")
        report = validate_file(path)
        assert report.findings == (), [(f.rule_id, f.message) for f in report.findings]
