"""Tests for core models, metadata extraction and privacy classification."""

from __future__ import annotations

from pathlib import Path

from pydicom.dataset import Dataset
from pydicom.sequence import Sequence

from dicom_inspector.core.metadata import (
    flatten_dataset,
    format_tag,
    group_elements,
    iter_elements,
    matches_query,
    search_elements,
)
from dicom_inspector.core.models import DicomFile, FileStatus, MetadataGroup
from dicom_inspector.core.privacy import MASK, Sensitivity, classify_tag, mask_value
from tests.factories import make_basic_dataset, make_sequence_dataset


def test_valid_dicom_flag_requires_dataset():
    path = Path("x")
    without = DicomFile(path=path, file_name="x", status=FileStatus.VALID)
    assert without.is_valid is False
    with_ds = DicomFile(
        path=path, file_name="x", status=FileStatus.VALID, dataset=make_basic_dataset()
    )
    assert with_ds.is_valid
    failed = DicomFile(path=path, file_name="x", status=FileStatus.PARSE_ERROR)
    assert failed.is_valid is False


def test_format_tag():
    assert format_tag(0x00100010) == "(0010,0010)"
    assert format_tag(0x7FE00010) == "(7FE0,0010)"


def test_flatten_basic_dataset_preserves_order_and_fields():
    elements = flatten_dataset(make_basic_dataset())
    keywords = [e.keyword for e in elements]
    assert keywords[0] == "SOPClassUID"
    assert "PatientName" in keywords
    patient = next(e for e in elements if e.keyword == "PatientName")
    assert patient.tag == "(0010,0010)"
    assert patient.tag_number == 0x00100010
    assert patient.name == "Patient's Name"
    assert patient.vr == "PN"
    assert patient.vm == "1"
    assert patient.value == "SYNTHETIC^TEST"
    assert patient.group == MetadataGroup.PATIENT
    assert patient.sensitivity == Sensitivity.DIRECT_IDENTIFIER
    spacing = next(e for e in elements if e.keyword == "PixelSpacing")
    assert spacing.value == "0.5\\0.5"
    assert spacing.vm == "2"


def test_groups_and_search():
    elements = flatten_dataset(make_sequence_dataset())
    grouped = group_elements(elements)
    assert MetadataGroup.PATIENT in grouped
    assert MetadataGroup.STUDY in grouped
    assert "SOPClassUID" in [e.keyword for e in grouped[MetadataGroup.TECHNICAL]]
    assert "Rows" in [e.keyword for e in grouped[MetadataGroup.IMAGE]]
    assert any(
        e.keyword == "PatientName" for e in search_elements(elements, "patientname")
    )
    assert any(
        e.keyword == "PatientName" for e in search_elements(elements, "Patient's Name")
    )
    assert any(
        e.keyword == "PatientName" for e in search_elements(elements, "00100010")
    )
    assert any(
        e.keyword == "PatientName" for e in search_elements(elements, "(0010,0010)")
    )
    assert search_elements(elements, "") == tuple(iter_elements(elements))
    assert matches_query(elements[0], "   ") is True
    assert search_elements(elements, "zzzznotfound") == ()


def test_nested_sequence_flattened_recursively():
    elements = flatten_dataset(make_sequence_dataset())
    request = next(e for e in elements if e.keyword == "RequestAttributesSequence")
    assert request.vr == "SQ"
    assert len(request.children) == 1
    item = request.children[0]
    assert {e.keyword for e in item} == {
        "ScheduledProtocolCodeSequence",
        "ScheduledProcedureStepID",
        "RequestedProcedureID",
    }
    nested_protocol = next(
        e for e in item if e.keyword == "ScheduledProtocolCodeSequence"
    )
    assert nested_protocol.children[0][0].keyword == "CodeValue"
    flat = list(iter_elements(elements))
    assert any(e.keyword == "CodeValue" for e in flat)
    assert any(
        e.keyword == "RequestedProcedureID"
        for e in search_elements(elements, "RequestedProcedure")
    )


def test_nesting_depth_limit_is_enforced():
    ds = Dataset()
    current = ds
    for index in range(40):
        child = Dataset()
        child.CodeValue = f"V-{index}"
        current.ReferencedStudySequence = Sequence([child])
        current = child
    elements = flatten_dataset(ds)
    flat = list(iter_elements(elements))
    assert any("nesting limit reached" in e.value for e in flat)


def test_pixel_data_shows_placeholder_in_metadata_without_value_access(tmp_path: Path):
    from pydicom import dcmread

    from dicom_inspector.core.loader import load_dicom_file
    from tests.factories import write_dicom

    path = write_dicom(make_basic_dataset(rows=64, columns=64), tmp_path / "p.dcm")
    ds = dcmread(path, defer_size=1024)
    raw_element = ds._dict[next(t for t in ds._dict if int(t) >> 16 == 0x7FE0)]
    assert raw_element.value is None  # deferred and not loaded
    elements = flatten_dataset(ds)
    assert raw_element.value is None  # flattening must not trigger deferred read
    pixel = next(e for e in elements if e.tag_number == 0x7FE00010)
    assert pixel.value == "<pixel data not loaded>"
    assert pixel.name == "Pixel Data"
    loaded = load_dicom_file(path)
    assert loaded.status is FileStatus.VALID
    assert loaded.dataset is not None
    assert (
        "PixelData" not in list(loaded.dataset.keys())
        or loaded.dataset["PixelData"].file_tell is not None
    )


def test_many_values_are_truncated_with_marker_but_vm_is_accurate():
    ds = Dataset()
    ds.ImageType = ["A"] * 100
    ds.PixelSpacing = ["0.5"] * 80
    elements = flatten_dataset(ds)
    image_type = next(e for e in elements if e.keyword == "ImageType")
    assert image_type.value.endswith("…")
    assert len(image_type.value) < 2000
    assert image_type.vm == "100"


def test_many_sequence_items_are_capped():
    ds = Dataset()
    ds.ProcedureCodeSequence = Sequence([Dataset() for _ in range(510)])
    seq = flatten_dataset(ds)[0]
    assert seq.vm == "510"
    assert len(seq.children) == 500


def test_binary_and_empty_values():
    ds = Dataset()
    ds.add_new((0x6000, 0x3000), "OW", b"\x00\x01\x02")
    ds.PatientComments = ""
    ds.EchoNumbers = None
    elements = flatten_dataset(ds)
    overlay = next(e for e in elements if e.keyword == "OverlayData")
    assert overlay.vr == "OW"
    comments = next(e for e in elements if e.keyword == "PatientComments")
    assert comments.value == ""
    echoes = next(e for e in elements if e.keyword == "EchoNumbers")
    assert echoes.value == ""


def test_private_and_unknown_tags_are_classified_private():
    ds = Dataset()
    ds.add_new((0x0009, 0x0010), "LO", "VENDOR SECRET")
    ds.add_new((0x7FE1, 0x0010), "US", 7)
    elements = flatten_dataset(ds)
    assert all(element.sensitivity == Sensitivity.PRIVATE for element in elements)
    assert all(element.keyword == "" for element in elements)
    creator = next(e for e in elements if e.tag == "(0009,0010)")
    assert creator.name == "Private Creator"  # pydicom dictionary name, no keyword
    assert creator.value == "VENDOR SECRET"
    assert classify_tag(0x00110010, "UnknownName") == Sensitivity.PRIVATE
    assert classify_tag(0x00100010, "PatientName") == Sensitivity.DIRECT_IDENTIFIER
    assert classify_tag(0x00080020, "StudyDate") == Sensitivity.QUASI_IDENTIFIER
    assert classify_tag(0x00280010, "Rows") == Sensitivity.STANDARD


def test_masking_hides_identifiers_and_quasi_identifiers():
    assert mask_value("SYNTHETIC^TEST", Sensitivity.DIRECT_IDENTIFIER) == MASK
    assert mask_value("20260101", Sensitivity.QUASI_IDENTIFIER) == MASK
    assert mask_value("8", Sensitivity.STANDARD) == "8"
    assert mask_value("VENDOR", Sensitivity.PRIVATE) == MASK
    assert all(
        mask_value(e.value, e.sensitivity) == MASK
        for e in flatten_dataset(make_basic_dataset())
        if e.keyword in {"PatientName", "PatientID", "StudyDate"}
    )


def test_groups_cover_modality_and_acquisition():
    ds = make_basic_dataset()
    ds.Modality = "MR"
    ds.SliceThickness = "5.0"
    ds.SequenceName = "test"
    elements = flatten_dataset(ds)
    by_kw = {e.keyword: e for e in elements}
    assert by_kw["Modality"].group == MetadataGroup.ACQUISITION
    assert by_kw["SliceThickness"].group == MetadataGroup.ACQUISITION
    assert by_kw["SequenceName"].group == MetadataGroup.ACQUISITION
    assert by_kw["SOPInstanceUID"].group == MetadataGroup.TECHNICAL
    assert by_kw["StudyInstanceUID"].group == MetadataGroup.STUDY
    # PatientName is a PersonName instance, not iterated character by character.
    assert by_kw["PatientName"].value == "SYNTHETIC^TEST"


def test_values_with_newlines_are_normalised():
    ds = Dataset()
    ds.add_new((0x0040, 0xA160), "UT", "line1\r\nline2\rline3")
    elements = flatten_dataset(ds)
    text = next(e for e in elements if e.keyword == "TextValue")
    assert text.value == "line1\nline2\nline3"


def test_sequence_of_items_with_non_dataset_does_not_raise():
    from dicom_inspector.core.metadata import _flatten_children

    item = Dataset()
    item.CodeValue = "X"
    assert _flatten_children(item, 0)[0].keyword == "CodeValue"
    assert _flatten_children("not-a-dataset", 0) == ()
    assert _flatten_children(None, 0) == ()
