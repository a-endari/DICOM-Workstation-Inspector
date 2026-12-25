from pathlib import Path

import numpy as np
import pytest
from pydicom import dcmread
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage

from dicom_inspector.factory import make_secondary_capture
from dicom_inspector.validation import validate_dataset, validate_file
from tests.factories import write_dicom


def test_secondary_capture_factory_creates_grayscale_and_rgb_objects() -> None:
    grayscale = make_secondary_capture(np.zeros((2, 3), dtype=np.uint8))
    rgb = make_secondary_capture(np.zeros((2, 3, 3), dtype=np.uint8))
    assert grayscale.PhotometricInterpretation == "MONOCHROME2"
    assert rgb.PhotometricInterpretation == "RGB"


@pytest.mark.parametrize(
    ("shape", "samples", "photometric"),
    [((2, 3), 1, "MONOCHROME2"), ((2, 3, 3), 3, "RGB")],
)
def test_secondary_capture_has_complete_part10_metadata(
    shape: tuple[int, ...], samples: int, photometric: str
) -> None:
    ds = make_secondary_capture(np.zeros(shape, dtype=np.uint8))

    assert ds.SOPClassUID == SecondaryCaptureImageStorage
    assert ds.Modality == "OT"
    assert ds.ConversionType == "WSD"
    assert (ds.Rows, ds.Columns) == shape[:2]
    assert ds.SamplesPerPixel == samples
    assert ds.PhotometricInterpretation == photometric
    assert (ds.BitsAllocated, ds.BitsStored, ds.HighBit) == (8, 8, 7)
    assert ds.PixelRepresentation == 0
    if samples == 3:
        assert ds.PlanarConfiguration == 0
    else:
        assert "PlanarConfiguration" not in ds
    assert (ds.PatientName, ds.PatientID, ds.PatientSex) == (
        "SYNTHETIC^TEST",
        "SYNTHETIC-0001",
        "O",
    )

    meta = ds.file_meta
    assert meta.MediaStorageSOPClassUID == SecondaryCaptureImageStorage
    assert meta.MediaStorageSOPInstanceUID == ds.SOPInstanceUID
    assert meta.MediaStorageSOPInstanceUID
    assert meta.TransferSyntaxUID == ExplicitVRLittleEndian
    assert meta.FileMetaInformationVersion == b"\x00\x01"
    assert meta.ImplementationClassUID
    assert "ImplementationVersionName" in meta
    # Group length and version name must already be present before writing.
    assert "(0002,0000)" in [str(tag) for tag in meta.keys()]


def test_secondary_capture_uses_fresh_uids_for_every_call() -> None:
    first = make_secondary_capture(np.zeros((2, 2), dtype=np.uint8))
    second = make_secondary_capture(np.zeros((2, 2), dtype=np.uint8))
    for keyword in ("SOPInstanceUID", "StudyInstanceUID", "SeriesInstanceUID"):
        assert getattr(first, keyword) != getattr(second, keyword)
    assert (
        first.file_meta.ImplementationClassUID
        != second.file_meta.ImplementationClassUID
    )
    assert first.SOPInstanceUID == first.file_meta.MediaStorageSOPInstanceUID
    assert second.SOPInstanceUID == second.file_meta.MediaStorageSOPInstanceUID


@pytest.mark.parametrize(
    "pixels",
    [
        np.zeros((3, 5), dtype=np.uint8),
        np.arange(15, dtype=np.uint8).reshape(3, 5),
        np.zeros((3, 5, 3), dtype=np.uint8),
        np.arange(45, dtype=np.uint8).reshape(3, 5, 3),
        np.array([[0, 255]], dtype=np.uint8),
    ],
)
def test_secondary_capture_writes_valid_part10_and_roundtrips_pixels(
    tmp_path: Path, pixels: np.ndarray
) -> None:
    ds = make_secondary_capture(pixels)
    path = tmp_path / "captured.dcm"
    write_dicom(ds, path)

    raw = path.read_bytes()
    assert raw[128:132] == b"DICM"
    loaded = dcmread(path)
    assert loaded.file_meta.TransferSyntaxUID == ExplicitVRLittleEndian
    assert loaded[0x7FE00010].VR == "OB"
    assert np.array_equal(loaded.pixel_array, pixels)
    assert validate_dataset(ds, profile="sc").findings == ()
    assert validate_file(path, profile="sc").findings == ()


def test_secondary_capture_keeps_black_pixels_and_explicit_ob_vr() -> None:
    ds = make_secondary_capture(np.zeros((3, 5), dtype=np.uint8))
    assert ds[0x7FE00010].VR == "OB"
    assert ds.PixelData == b"\x00" * 15
    assert validate_dataset(ds, profile="sc").findings == ()


@pytest.mark.parametrize(
    "shape", [(0, 3), (3, 0), (0, 3, 3), (2, 0, 3), (), (3,), (2, 3, 4), (2, 3, 2)]
)
def test_secondary_capture_rejects_unsupported_shapes(shape: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="pixels must have"):
        make_secondary_capture(np.zeros(shape, dtype=np.uint8))
