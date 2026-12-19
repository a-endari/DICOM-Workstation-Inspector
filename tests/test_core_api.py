"""Public core API, metadata search/grouping, privacy and failure-path tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pydicom
import pytest
from pydicom.dataset import Dataset, FileDataset
from pydicom.sequence import Sequence

import dicom_inspector.core as core
from dicom_inspector.core import privacy
from dicom_inspector.core.loader import load_dicom_file
from dicom_inspector.core.metadata import (
    flatten_dataset,
    format_tag,
    group_elements,
    iter_elements,
    search_elements,
)
from dicom_inspector.core.models import FileStatus, MetadataGroup
from tests.factories import make_basic_dataset, make_sequence_dataset, write_dicom


def test_core_import_has_no_gui_dependency() -> None:
    for name in ("PySide6", "PyQt6", "PyQt5", "qtpy"):
        assert name not in sys.modules, f"{name} should never be imported by core"
    assert core.load_dicom_file is load_dicom_file


def test_format_tag_variants() -> None:
    assert format_tag(0x00100010) == "(0010,0010)"
    assert format_tag(0x7FE00010) == "(7FE0,0010)"
    assert format_tag(0) == "(0000,0000)"


def test_search_matches_name_keyword_and_tag_numbers() -> None:
    elements = flatten_dataset(make_basic_dataset())
    for query in (
        "PatientName",
        "Patient's Name",
        "patientname",
        "(0010,0010)",
        "00100010",
        "  0010,0010 ",
        "00100010",
    ):
        matches = search_elements(elements, query)
        assert any(e.keyword == "PatientName" for e in matches), query
    assert (
        search_elements(elements, "") == tuple(flatten_dataset(make_basic_dataset()))
        or len(search_elements(elements, "")) > 0
    )
    assert search_elements(elements, "does-not-exist") == ()


def test_search_recurses_nested_sequences_by_keyword_and_tag() -> None:
    elements = flatten_dataset(make_sequence_dataset())
    by_keyword = search_elements(elements, "CodeValue")
    by_number = search_elements(elements, "00080100")
    assert len(by_keyword) == 1
    assert by_keyword == by_number
    assert by_keyword[0].value == "SYNTH-CODE"
    assert any(e.keyword == "RequestAttributesSequence" for e in elements)


def test_groups_keep_known_groups_and_keep_order() -> None:
    elements = flatten_dataset(make_basic_dataset())
    groups = group_elements(elements)
    assert list(groups) == list(dict.fromkeys(e.group for e in elements))
    assert all(isinstance(g, MetadataGroup) for g in groups)
    by_kw = {e.keyword: e.group for e in elements}
    assert by_kw["PatientName"] is MetadataGroup.PATIENT
    assert by_kw["PatientID"] is MetadataGroup.PATIENT
    assert by_kw["StudyInstanceUID"] is MetadataGroup.STUDY
    assert by_kw["SeriesInstanceUID"] is MetadataGroup.SERIES
    assert by_kw["SOPClassUID"] is MetadataGroup.TECHNICAL
    assert by_kw["Modality"] is MetadataGroup.ACQUISITION
    assert by_kw["PixelData"] is MetadataGroup.IMAGE


def test_private_group_is_classified_private() -> None:
    ds = make_basic_dataset()
    ds.add_new((0x0019, 0x0010), "LO", "PRIVATE CREATOR")
    ds.add_new((0x0019, 0x1001), "LO", "PRIVATE VALUE")
    elements = flatten_dataset(ds)
    assert all(e.sensitivity is privacy.Sensitivity.PRIVATE for e in elements[-2:])
    default_value = privacy.classify_tag(0x00190010, "")
    assert default_value is privacy.Sensitivity.PRIVATE


def test_multivalued_elements_report_vm_and_safe_rendering() -> None:
    ds = make_basic_dataset()
    ds.ImageType = ["ORIGINAL", "PRIMARY", "AXIAL"]
    ds.add_new((0x0008, 0x1150), "UI", "1.2.3")
    ds.add_new((0x0010, 0x1000), "LO", "")
    ds.add_new((0x0008, 0x1030), "LO", ["ORIGINAL", "SECONDARY"] * 3)
    elements = {e.keyword: e for e in flatten_dataset(ds)}
    assert elements["ImageType"].value == "ORIGINAL\\PRIMARY\\AXIAL"
    assert (
        elements["StudyDescription"].value
        == "ORIGINAL\\SECONDARY\\ORIGINAL\\SECONDARY\\ORIGINAL\\SECONDARY"
    )
    assert elements["ReferencedSOPClassUID"].value == "1.2.3"
    assert elements["OtherPatientIDs"].value == ""
    assert elements["OtherPatientIDs"].vm == "0"
    assert elements["ImageType"].vm == "3"
    assert (
        elements["StudyDescription"].sensitivity is privacy.Sensitivity.QUASI_IDENTIFIER
    )


def test_sequence_of_multiple_items_and_empty_sequence() -> None:
    one, two = Dataset(), Dataset()
    one.RequestedProcedureID = "A"
    two.RequestedProcedureID = "B"
    ds = make_basic_dataset()
    ds.RequestAttributesSequence = Sequence([one, two])
    ds.OtherPatientIDsSequence = Sequence([])
    elements = {e.keyword: e for e in flatten_dataset(ds)}
    assert elements["OtherPatientIDsSequence"].children == ()
    rows = [
        e
        for e in iter_elements(flatten_dataset(ds))
        if e.keyword == "RequestedProcedureID"
    ]
    assert [e.value for e in rows] == ["A", "B"]
    # Order identifiers nested in sequence items retain direct classification.
    assert all(e.sensitivity is privacy.Sensitivity.DIRECT_IDENTIFIER for e in rows)


def test_loader_reports_missing_file_and_directory(tmp_path: Path) -> None:
    missing = load_dicom_file(tmp_path / "nope.dcm")
    assert missing.status is FileStatus.UNREADABLE
    directory = load_dicom_file(tmp_path)
    assert directory.status is FileStatus.UNREADABLE
    assert directory.dataset is None


def test_loader_reports_parse_errors_for_bad_headers(tmp_path: Path) -> None:
    path = write_dicom(make_basic_dataset(), tmp_path / "header.dcm")
    raw = bytearray(path.read_bytes())
    raw[132:180] = b"\xff" * 48
    path.write_bytes(raw)
    result = load_dicom_file(path)
    assert result.status in (FileStatus.PARSE_ERROR, FileStatus.NOT_DICOM)
    assert not result.is_valid


def test_loader_handles_pydicom_exceptions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = write_dicom(make_basic_dataset(), tmp_path / "x.dcm")

    def boom(*_a: object, **_k: object) -> object:
        raise ValueError("bad value")

    monkeypatch.setattr("dicom_inspector.core.loader.dcmread", boom)
    assert load_dicom_file(path).status is FileStatus.PARSE_ERROR

    def unexpected(*_a: object, **_k: object) -> object:
        raise RuntimeError("unexpected codec failure")

    monkeypatch.setattr("dicom_inspector.core.loader.dcmread", unexpected)
    result = load_dicom_file(path)
    assert result.status is FileStatus.PARSE_ERROR
    assert result.error == "DICOM could not be parsed safely"

    def not_a_dataset(*_a: object, **_k: object) -> object:
        return object()

    monkeypatch.setattr("dicom_inspector.core.loader.dcmread", not_a_dataset)
    assert load_dicom_file(path).status is FileStatus.NOT_DICOM


def test_loader_validates_transfer_syntax_and_elements(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = write_dicom(make_basic_dataset(), tmp_path / "x.dcm")
    original = pydicom.dcmread

    def no_syntax(*a: object, **k: object) -> FileDataset:
        ds = original(*a, **k)
        ds.file_meta.TransferSyntaxUID = ""
        return ds

    monkeypatch.setattr("dicom_inspector.core.loader.dcmread", no_syntax)
    error = load_dicom_file(path)
    assert error.status is FileStatus.PARSE_ERROR
    assert "file meta or transfer syntax is missing" in (error.error or "")

    def empty(*a: object, **k: object) -> FileDataset:
        ds = original(*a, **k)
        for tag in list(ds.keys()):
            del ds[tag]
        return ds

    monkeypatch.setattr("dicom_inspector.core.loader.dcmread", empty)
    empty_result = load_dicom_file(path)
    assert empty_result.status is FileStatus.PARSE_ERROR
    assert "no data elements" in (empty_result.error or "")
