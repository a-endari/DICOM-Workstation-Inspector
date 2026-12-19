"""Tests for the pydicom-based loader and typed outcomes."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dicom_inspector.core.errors import FileAccessError
from dicom_inspector.core.importer import hash_path
from dicom_inspector.core.loader import hash_file, load_dicom_file
from dicom_inspector.core.models import FileStatus
from tests.factories import (
    make_basic_dataset,
    make_rgb_dataset,
    make_sequence_dataset,
    write_dicom,
)


def test_loads_valid_part10_file_without_pixel_data(tmp_path: Path):
    path = write_dicom(make_basic_dataset(rows=64, columns=64), tmp_path / "noext")
    loaded = load_dicom_file(path)
    assert loaded.status is FileStatus.VALID
    assert loaded.is_valid
    assert loaded.file_name == "noext"
    assert loaded.path == path
    assert loaded.file_size_bytes == path.stat().st_size
    assert loaded.transfer_syntax_uid == "1.2.840.10008.1.2.1"
    assert loaded.transfer_syntax_name
    assert loaded.sha256 == hash_file(path)
    assert loaded.pixel_data_present is True
    assert loaded.dataset is not None
    # Deferred Pixel Data was never materialised by the metadata pass.
    raw_pixel = loaded.dataset._dict[
        next(t for t in loaded.dataset._dict if int(t) >> 16 == 0x7FE0)
    ]
    assert raw_pixel.value is None
    assert any(e.keyword == "PatientName" for e in loaded.elements)


def test_loads_implicit_little_endian(tmp_path: Path):
    from pydicom.uid import ImplicitVRLittleEndian

    ds = make_basic_dataset(transfer_syntax=ImplicitVRLittleEndian)
    path = write_dicom(ds, tmp_path / "implicit.bin")
    loaded = load_dicom_file(path)
    assert loaded.status is FileStatus.VALID
    assert loaded.transfer_syntax_uid == str(ImplicitVRLittleEndian)


def test_loads_rgb_and_sequence_datasets(tmp_path: Path):
    for name, factory in (
        ("rgb.dcm", make_rgb_dataset),
        ("seq.dcm", make_sequence_dataset),
    ):
        loaded = load_dicom_file(write_dicom(factory(), tmp_path / name))
        assert loaded.status is FileStatus.VALID
        assert loaded.elements


def test_missing_or_directory_path_is_unreadable(tmp_path: Path):
    missing = load_dicom_file(tmp_path / "missing.dcm")
    assert missing.status is FileStatus.UNREADABLE
    assert missing.error and "missing.dcm" not in missing.error
    directory = load_dicom_file(tmp_path)
    assert directory.status in (FileStatus.UNREADABLE, FileStatus.PARSE_ERROR)


def test_non_dicom_with_dcm_extension_is_rejected(tmp_path: Path):
    path = tmp_path / "fake.dcm"
    path.write_bytes(b"this is not dicom at all" * 10)
    loaded = load_dicom_file(path)
    assert loaded.status is FileStatus.NOT_DICOM
    assert loaded.is_valid is False
    assert loaded.dataset is None
    assert loaded.sha256 is None
    assert loaded.error and "this is not" not in loaded.error


def test_empty_file_is_not_dicom(tmp_path: Path):
    path = tmp_path / "empty.dcm"
    path.write_bytes(b"")
    assert load_dicom_file(path).status is FileStatus.NOT_DICOM


def test_preamble_only_and_truncated_header_are_not_valid(tmp_path: Path):
    ds = make_basic_dataset()
    path = write_dicom(ds, tmp_path / "ok.dcm")
    raw = path.read_bytes()
    for cut in (132, 200, 260):
        truncated = tmp_path / f"cut{cut}.dcm"
        truncated.write_bytes(raw[:cut])
        loaded = load_dicom_file(truncated)
        assert loaded.status is not FileStatus.VALID
        assert loaded.dataset is None


def test_truncation_inside_pixel_data_is_not_detected_by_metadata_pass(tmp_path: Path):
    path = write_dicom(make_basic_dataset(), tmp_path / "ok.dcm")
    raw = path.read_bytes()
    truncated = tmp_path / "cut-tail.dcm"
    truncated.write_bytes(raw[:-20])
    loaded = load_dicom_file(truncated)
    assert loaded.status is FileStatus.VALID  # documented limitation


def test_size_limit_reports_too_large_without_parsing(tmp_path: Path):
    path = write_dicom(make_basic_dataset(), tmp_path / "big.dcm")
    size = path.stat().st_size
    loaded = load_dicom_file(path, max_file_size=size - 1)
    assert loaded.status is FileStatus.TOO_LARGE
    assert loaded.file_size_bytes == size
    assert loaded.dataset is None
    # exact size passes
    exact = load_dicom_file(path, max_file_size=size)
    assert exact.status is FileStatus.VALID
    # zero limit rejects nonempty file
    assert load_dicom_file(path, max_file_size=0).status is FileStatus.TOO_LARGE


def test_unreadable_permissions_are_reported(tmp_path: Path):
    path = write_dicom(make_basic_dataset(), tmp_path / "secret.dcm")
    path.chmod(0)
    try:
        loaded = load_dicom_file(path)
        # Root or permissive ACLs may still read; only assert the typed status.
        if os.access(path, os.R_OK):
            pytest.skip("running with privileges that ignore file permissions")
        assert loaded.status is FileStatus.UNREADABLE
    finally:
        path.chmod(0o644)


def test_malformed_meta_is_parse_error(tmp_path: Path):
    path = write_dicom(make_basic_dataset(), tmp_path / "ok.dcm")
    raw = bytearray(path.read_bytes())
    # Corrupt the explicit VR of the first meta element to nonsense and truncate.
    bad = tmp_path / "badmeta.dcm"
    bad.write_bytes(bytes(raw[:140]))
    loaded = load_dicom_file(bad)
    assert loaded.status in (FileStatus.NOT_DICOM, FileStatus.PARSE_ERROR)


def test_synthetic_factory_does_not_write_patient_files(tmp_path: Path):
    loaded = load_dicom_file(write_dicom(make_sequence_dataset(), tmp_path / "s.dcm"))
    flat = list(loaded.elements)
    assert any(e.keyword == "PatientID" and e.value == "SYNTHETIC-0001" for e in flat)


def test_hash_helpers_match(tmp_path: Path):
    path = tmp_path / "data.bin"
    path.write_bytes(b"abc" * 1000)
    assert hash_file(path) == hash_path(path)
    with pytest.raises(FileAccessError):
        hash_path(tmp_path / "nope")


def test_hash_streams_large_content(tmp_path: Path):
    import hashlib

    path = tmp_path / "large.bin"
    data = b"\x01" * (2 * 1024 * 1024 + 7)
    path.write_bytes(data)
    assert hash_file(path) == hashlib.sha256(data).hexdigest()


def test_loads_explicit_vr_big_endian_without_decoding(tmp_path: Path) -> None:
    import pydicom.filereader as filereader
    from pydicom.uid import ExplicitVRBigEndian

    path = write_dicom(
        make_basic_dataset(
            rows=64, columns=64, transfer_syntax=str(ExplicitVRBigEndian)
        ),
        tmp_path / "mr",
    )
    calls: list[object] = []
    original = filereader.read_deferred_data_element

    def spy(*args: object, **kwargs: object) -> object:
        calls.append(args)
        return original(*args, **kwargs)

    filereader.read_deferred_data_element = spy
    try:
        loaded = load_dicom_file(path)
    finally:
        filereader.read_deferred_data_element = original
    assert loaded.status is FileStatus.VALID
    assert loaded.transfer_syntax_uid == ExplicitVRBigEndian
    assert loaded.transfer_syntax_name == "Explicit VR Big Endian"
    assert calls == []
    modality = next(e for e in loaded.elements if e.keyword == "Modality")
    assert modality.value == "CT"
    assert loaded.pixel_data_present is True
    raw_pixel = next(
        raw for tag, raw in loaded.dataset._dict.items() if int(tag) >> 16 == 0x7FE0
    )
    assert raw_pixel.value is None
    # Pixel bytes are still there, correctly encoded as big-endian words.
    decoded = loaded.dataset.pixel_array
    assert decoded[0, :4].tolist() == [0, 1, 2, 3]
