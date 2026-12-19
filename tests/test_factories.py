"""Smoke tests for the synthetic DICOM factory and pydicom round trip.

These tests use only generated, non-clinical data and confirm that the pinned
pydicom/numpy runtime works for writing and reading Part 10 files.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from pydicom import dcmread
from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian

from tests.factories import (
    make_basic_dataset,
    make_modality_dataset,
    make_multiframe_dataset,
    make_rgb_dataset,
    make_sequence_dataset,
    write_dicom,
)


def test_basic_dataset_round_trips(tmp_path: Path) -> None:
    ds = make_basic_dataset(rows=8, columns=8)
    path = write_dicom(ds, tmp_path / "basic.dcm")
    assert path.exists()
    read = dcmread(path)
    assert read.file_meta.TransferSyntaxUID == ExplicitVRLittleEndian
    assert read.Modality == "CT"
    assert read.PatientID == "SYNTHETIC-0001"
    assert read.Rows == 8
    assert read.Columns == 8
    pixels = read.pixel_array
    assert pixels.shape == (8, 8)
    assert pixels.dtype == np.uint16
    np.testing.assert_array_equal(pixels, np.arange(64, dtype=np.uint16).reshape(8, 8))


def test_implicit_vr_dataset_round_trips(tmp_path: Path) -> None:
    ds = make_basic_dataset(rows=4, columns=6, transfer_syntax=ImplicitVRLittleEndian)
    read = dcmread(write_dicom(ds, tmp_path / "implicit.dcm"))
    assert read.file_meta.TransferSyntaxUID == ImplicitVRLittleEndian
    assert read.pixel_array.shape == (4, 6)


def test_uncompressed_other_syntax_is_rejected_by_factory() -> None:
    with pytest.raises(ValueError, match="only supports"):
        make_basic_dataset(transfer_syntax="1.2.840.10008.1.2.1.99")


def test_sequence_dataset_preserves_nested_items(tmp_path: Path) -> None:
    read = dcmread(write_dicom(make_sequence_dataset(), tmp_path / "seq.dcm"))
    item = read.RequestAttributesSequence[0]
    assert item.RequestedProcedureID == "SYNTHETIC-PROC-1"
    assert item.ScheduledProtocolCodeSequence[0].CodeValue == "SYNTH-CODE"


def test_multiframe_dataset_round_trips(tmp_path: Path) -> None:
    read = dcmread(
        write_dicom(make_multiframe_dataset(number_of_frames=3), tmp_path / "mf.dcm")
    )
    assert int(read.NumberOfFrames) == 3
    assert read.pixel_array.shape == (3, 4, 4)


def test_rgb_dataset_round_trips(tmp_path: Path) -> None:
    read = dcmread(write_dicom(make_rgb_dataset(), tmp_path / "rgb.dcm"))
    assert read.SamplesPerPixel == 3
    assert read.PhotometricInterpretation == "RGB"
    assert read.pixel_array.shape == (4, 4, 3)


def test_factory_uids_are_synthetic_and_valid() -> None:
    ds = make_basic_dataset()
    assert str(ds.StudyInstanceUID).startswith("1.2.826.0.1.3680043.8.498.")
    assert ds.PatientName == "SYNTHETIC^TEST"
    assert len(str(ds.SOPInstanceUID)) <= 64
    assert len(str(ds.file_meta.ImplementationClassUID)) <= 64
    assert len(str(ds.SeriesInstanceUID)) <= 64
    # Each call produces a fresh SOP Instance UID.
    assert make_basic_dataset().SOPInstanceUID != ds.SOPInstanceUID


def test_big_endian_factory_encodes_words_correctly(tmp_path: Path) -> None:
    from pydicom import dcmread
    from pydicom.uid import ExplicitVRBigEndian

    from dicom_inspector.core.loader import load_dicom_file

    ds = make_modality_dataset(modality="MR", transfer_syntax=str(ExplicitVRBigEndian))
    path = write_dicom(ds, tmp_path / "be")
    assert str(ds.file_meta.TransferSyntaxUID) == ExplicitVRBigEndian
    read_back = dcmread(path)
    assert read_back.Modality == "MR"
    assert read_back.pixel_array[0, :4].tolist() == [0, 1, 2, 3]
    loaded = load_dicom_file(path)
    assert {e.keyword: e.value for e in loaded.elements}[
        "StudyInstanceUID"
    ] == ds.StudyInstanceUID
