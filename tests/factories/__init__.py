"""Programmatic builders for synthetic DICOM datasets used in tests.

Everything produced here contains invented values only: example names such as
``SYNTHETIC^TEST`` and generated UIDs. No real patient data is ever used.

These builders rely on pydicom and are intended for test code, not for the
application runtime. Only little-endian native transfer syntaxes (Explicit and
Implicit VR Little Endian) are produced.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import (
    CTImageStorage,
    ExplicitVRLittleEndian,
    ImplicitVRLittleEndian,
    SecondaryCaptureImageStorage,
    generate_uid,
)

__all__ = [
    "make_basic_dataset",
    "make_multiframe_dataset",
    "make_rgb_dataset",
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
_SUPPORTED_SYNTAXES = (ExplicitVRLittleEndian, ImplicitVRLittleEndian)


def _new_dataset(
    *,
    sop_class_uid: str = CTImageStorage,
    rows: int = 8,
    columns: int = 8,
    bits_allocated: int = 16,
    samples_per_pixel: int = 1,
    photometric: str = "MONOCHROME2",
    transfer_syntax: str = ExplicitVRLittleEndian,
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
    ds.StudyInstanceUID = _SYNTHETIC_STUDY_UID
    ds.SeriesInstanceUID = _SYNTHETIC_SERIES_UID
    ds.PatientID = _SYNTHETIC_PATIENT_ID
    ds.PatientName = _SYNTHETIC_PATIENT_NAME
    ds.Modality = "CT" if sop_class_uid == CTImageStorage else "OT"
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


def make_basic_dataset(
    *,
    rows: int = 8,
    columns: int = 8,
    transfer_syntax: str = ExplicitVRLittleEndian,
) -> FileDataset:
    """Return a small synthetic grayscale dataset (CT Image Storage by default)."""
    ds = _new_dataset(rows=rows, columns=columns, transfer_syntax=transfer_syntax)
    pixels = np.arange(rows * columns, dtype=np.uint16).reshape(rows, columns)
    ds.PixelData = pixels.tobytes()
    return ds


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
    callers only need to set ``ds.file_meta.TransferSyntaxUID`` before saving
    (only little-endian native syntaxes are supported by this factory).
    """
    target = Path(path)
    transfer_syntax = str(ds.file_meta.TransferSyntaxUID)
    ds.save_as(
        target,
        enforce_file_format=True,
        implicit_vr=transfer_syntax == ImplicitVRLittleEndian,
        little_endian=True,
    )
    return target
