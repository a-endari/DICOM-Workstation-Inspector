"""Programmatic builders for synthetic DICOM datasets used in tests.

Everything produced here contains invented values only: example names such as
``SYNTHETIC^TEST`` and generated UIDs. No real patient data is ever used.

These builders rely on pydicom and are intended for test code, not for the
application runtime. Native uncompressed transfer syntaxes Explicit VR Little
Endian, Implicit VR Little Endian and Explicit VR Big Endian are produced.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import (
    CTImageStorage,
    ExplicitVRBigEndian,
    ExplicitVRLittleEndian,
    ImplicitVRLittleEndian,
    MRImageStorage,
    SecondaryCaptureImageStorage,
    generate_uid,
)

__all__ = [
    "make_basic_dataset",
    "make_conforming_ct_dataset",
    "make_conforming_mr_dataset",
    "make_conforming_sc_dataset",
    "make_multiframe_dataset",
    "make_rgb_dataset",
    "make_modality_dataset",
    "make_sequence_dataset",
    "write_dicom",
]

# Fixed, synthetically generated root UID. It is deterministic so tests are
# reproducible; it does not belong to any real organisation.
_SYNTHETIC_ROOT = "1.2.826.0.1.3680043.8.498.1"
_SYNTHETIC_STUDY_UID = f"{_SYNTHETIC_ROOT}.1.10"
_SYNTHETIC_SERIES_UID = f"{_SYNTHETIC_ROOT}.1.20"
_SYNTHETIC_PATIENT_ID = "SYNTHETIC-0001"
_SYNTHETIC_PATIENT_NAME = "SYNTHETIC^TEST"
_SUPPORTED_SYNTAXES = (
    ExplicitVRLittleEndian,
    ImplicitVRLittleEndian,
    ExplicitVRBigEndian,
)


def _new_dataset(
    *,
    sop_class_uid: str = CTImageStorage,
    rows: int = 8,
    columns: int = 8,
    bits_allocated: int = 16,
    samples_per_pixel: int = 1,
    photometric: str = "MONOCHROME2",
    transfer_syntax: str = ExplicitVRLittleEndian,
    modality: str = "CT",
    study_uid: str = _SYNTHETIC_STUDY_UID,
    series_uid: str = _SYNTHETIC_SERIES_UID,
) -> FileDataset:
    if transfer_syntax not in _SUPPORTED_SYNTAXES:
        msg = f"Factory only supports {_SUPPORTED_SYNTAXES}, got {transfer_syntax}"
        raise ValueError(msg)
    sop_instance_uid = generate_uid(prefix=f"{_SYNTHETIC_ROOT}.2.")
    meta = FileMetaDataset()
    meta.FileMetaInformationVersion = b"\x00\x01"
    meta.MediaStorageSOPClassUID = sop_class_uid
    meta.MediaStorageSOPInstanceUID = sop_instance_uid
    meta.TransferSyntaxUID = transfer_syntax
    meta.ImplementationClassUID = generate_uid(prefix=f"{_SYNTHETIC_ROOT}.99.")
    ds = FileDataset(None, {}, file_meta=meta, preamble=b"\x00" * 128)
    ds.SOPClassUID = sop_class_uid
    ds.SOPInstanceUID = sop_instance_uid
    ds.StudyInstanceUID = study_uid
    ds.SeriesInstanceUID = series_uid
    ds.PatientID = _SYNTHETIC_PATIENT_ID
    ds.PatientName = _SYNTHETIC_PATIENT_NAME
    ds.Modality = modality if sop_class_uid == CTImageStorage else "OT"
    ds.StudyDate = "20260101"
    ds.Rows = rows
    ds.Columns = columns
    ds.SamplesPerPixel = samples_per_pixel
    ds.PhotometricInterpretation = photometric
    ds.BitsAllocated = bits_allocated
    ds.BitsStored = bits_allocated
    ds.HighBit = bits_allocated - 1
    ds.PixelRepresentation = 0
    ds.PixelSpacing = [0.5, 0.5]
    ds.InstanceNumber = 1
    return ds


def _add_common_type2(ds: FileDataset) -> None:
    """Fill the Type 2 values common to the plain CT/MR/SC image IODs."""
    ds.PatientBirthDate = ""
    ds.PatientSex = "O"
    ds.StudyTime = "120000"
    ds.ReferringPhysicianName = ""
    ds.StudyID = ""
    ds.AccessionNumber = ""
    ds.SeriesNumber = 1


def make_conforming_ct_dataset(
    *, transfer_syntax: str = ExplicitVRLittleEndian
) -> FileDataset:
    """Return a synthetic dataset satisfying the implemented plain CT profile.

    These are test fixtures for the documented validation subset, not a claim
    that every optional or conditional DICOM requirement is represented.
    """
    ds = make_basic_dataset(modality="CT", transfer_syntax=transfer_syntax)
    _add_common_type2(ds)
    ds.ImageType = ["ORIGINAL", "PRIMARY", "AXIAL"]
    ds.FrameOfReferenceUID = generate_uid(prefix=f"{_SYNTHETIC_ROOT}.3.")
    ds.PositionReferenceIndicator = ""
    ds.ImagePositionPatient = [0.0, 0.0, 0.0]
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    ds.SliceThickness = 1.0
    ds.Manufacturer = "SYNTHETIC^MANUFACTURER"
    ds.RescaleIntercept = 0.0
    ds.RescaleSlope = 1.0
    ds.KVP = 120.0
    ds.AcquisitionNumber = 1
    return ds


def make_conforming_mr_dataset(
    *, transfer_syntax: str = ExplicitVRLittleEndian
) -> FileDataset:
    """Return a synthetic dataset satisfying the implemented plain MR profile."""
    ds = make_basic_dataset(modality="MR", transfer_syntax=transfer_syntax)
    ds.SOPClassUID = MRImageStorage
    ds.file_meta.MediaStorageSOPClassUID = MRImageStorage
    ds.Modality = "MR"
    _add_common_type2(ds)
    ds.ImageType = ["ORIGINAL", "PRIMARY", "OTHER"]
    ds.FrameOfReferenceUID = generate_uid(prefix=f"{_SYNTHETIC_ROOT}.3.")
    ds.PositionReferenceIndicator = ""
    ds.ImagePositionPatient = [0.0, 0.0, 0.0]
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    ds.SliceThickness = 1.0
    ds.Manufacturer = "SYNTHETIC^MANUFACTURER"
    ds.ScanningSequence = "SE"
    ds.SequenceVariant = "NONE"
    ds.ScanOptions = ""
    ds.MRAcquisitionType = "2D"
    ds.EchoTime = 10.0
    ds.EchoTrainLength = 1
    ds.RepetitionTime = 500.0
    return ds


def make_conforming_sc_dataset(
    *, transfer_syntax: str = ExplicitVRLittleEndian
) -> FileDataset:
    """Return a synthetic RGB Secondary Capture dataset for the SC profile.

    Image Type is intentionally omitted: it is Type 3 in the General Image
    module for plain Secondary Capture and therefore must not be required.
    """
    ds = make_rgb_dataset()
    ds.file_meta.TransferSyntaxUID = transfer_syntax
    _add_common_type2(ds)
    ds.ConversionType = "DF"
    return ds


def make_basic_dataset(
    *,
    rows: int = 8,
    columns: int = 8,
    transfer_syntax: str = ExplicitVRLittleEndian,
    modality: str = "CT",
) -> FileDataset:
    """Return a small synthetic grayscale dataset (CT Image Storage by default)."""
    ds = _new_dataset(
        rows=rows,
        columns=columns,
        transfer_syntax=transfer_syntax,
        modality=modality,
    )
    pixels = np.arange(rows * columns, dtype=np.uint16).reshape(rows, columns)
    ds.PixelData = pixels.tobytes()
    return ds


def make_modality_dataset(
    *, modality: str = "MR", transfer_syntax: str = ExplicitVRLittleEndian
) -> FileDataset:
    """Return a synthetic CT/MR-style grayscale dataset labelled with ``modality``.

    This is a minimal grayscale image with the Modality tag set as requested;
    it is not a complete IOD-conformant instance of that modality.
    """
    if modality not in {"CT", "MR", "PT", "NM", "US"}:
        raise ValueError(f"unsupported synthetic modality {modality!r}")
    return make_basic_dataset(modality=modality, transfer_syntax=transfer_syntax)


def make_sequence_dataset() -> FileDataset:
    """Return a dataset containing a nested sequence (RequestAttributesSequence)."""
    ds = make_basic_dataset()
    item = Dataset()
    item.RequestedProcedureID = "SYNTHETIC-PROC-1"
    item.ScheduledProcedureStepID = "SYNTHETIC-STEP-1"
    inner = Dataset()
    inner.CodeValue = "SYNTH-CODE"
    item.ScheduledProtocolCodeSequence = Sequence([inner])
    ds.RequestAttributesSequence = Sequence([item])
    return ds


def make_multiframe_dataset(*, number_of_frames: int = 3) -> FileDataset:
    """Return a synthetic multi-frame grayscale dataset."""
    ds = _new_dataset(sop_class_uid=SecondaryCaptureImageStorage, rows=4, columns=4)
    ds.NumberOfFrames = number_of_frames
    frames = np.arange(number_of_frames * 16, dtype=np.uint16).reshape(
        number_of_frames, 4, 4
    )
    ds.PixelData = frames.tobytes()
    return ds


def make_rgb_dataset(*, rows: int = 4, columns: int = 4) -> FileDataset:
    """Return a synthetic RGB dataset (8 bits allocated, planar configuration 0)."""
    ds = _new_dataset(
        sop_class_uid=SecondaryCaptureImageStorage,
        rows=rows,
        columns=columns,
        bits_allocated=8,
        samples_per_pixel=3,
        photometric="RGB",
    )
    ds.PlanarConfiguration = 0
    pixels = np.arange(rows * columns * 3, dtype=np.uint8).reshape(rows, columns, 3)
    ds.PixelData = pixels.tobytes()
    return ds


def write_dicom(ds: FileDataset, path: Path | str) -> Path:
    """Write ``ds`` as a DICOM Part 10 file to ``path`` and return the path.

    The transfer syntax carried by ``file_meta`` decides the encoding flags, so
    callers only need to set ``ds.file_meta.TransferSyntaxUID`` before saving.
    """
    target = Path(path)
    transfer_syntax = str(ds.file_meta.TransferSyntaxUID)
    if transfer_syntax not in _SUPPORTED_SYNTAXES:
        msg = f"Factory only supports {_SUPPORTED_SYNTAXES}, got {transfer_syntax}"
        raise ValueError(msg)
    save_syntax = str(ds.file_meta.TransferSyntaxUID)
    if save_syntax == ExplicitVRBigEndian:
        # Save a little-endian intermediate, then re-encode below.
        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    try:
        ds.save_as(
            target,
            enforce_file_format=True,
            implicit_vr=save_syntax == ImplicitVRLittleEndian,
            little_endian=True,
        )
    finally:
        ds.file_meta.TransferSyntaxUID = save_syntax
    if save_syntax == ExplicitVRBigEndian:
        _rewrite_big_endian(ds, target)
    return target


def _rewrite_big_endian(ds: FileDataset, path: Path) -> None:
    """Re-encode a freshly written little-endian file as Explicit VR Big Endian.

    pydicom's ``save_as`` refuses to convert byte order on a dataset that has
    an original encoding. The file is therefore read straight back with a
    fresh raw element representation and written with ``dcmwrite`` while
    forcing the big-endian flags; numeric values are byte-swapped on write.
    """
    from pydicom import dcmread
    from pydicom.filewriter import dcmwrite

    fresh = dcmread(path, force=True)
    fresh.file_meta.TransferSyntaxUID = ExplicitVRBigEndian
    fresh.is_implicit_VR = False
    fresh.is_little_endian = False
    fresh._is_little_endian = False
    fresh._is_implicit_VR = False
    # pydicom 3 writes the in-memory pixel buffer verbatim for OW/OB data,
    # so for Explicit VR Big Endian we byte-swap numeric samples ourselves.
    bits_allocated = int(getattr(fresh, "BitsAllocated", 8))
    if bits_allocated in (16, 32, 64) and "PixelData" in fresh:
        dtype = {16: "<u2", 32: "<u4", 64: "<u8"}[bits_allocated]
        samples = np.frombuffer(fresh.PixelData, dtype=dtype)
        fresh.PixelData = samples.astype(samples.dtype.newbyteorder(">")).tobytes()
    dcmwrite(
        path, fresh, enforce_file_format=True, implicit_vr=False, little_endian=False
    )
