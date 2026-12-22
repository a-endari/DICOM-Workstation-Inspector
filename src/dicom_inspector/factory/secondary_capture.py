"""Create privacy-safe Secondary Capture objects from NumPy arrays."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Final

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.filebase import DicomBytesIO
from pydicom.filewriter import write_file_meta_info
from pydicom.uid import (
    ExplicitVRLittleEndian,
    SecondaryCaptureImageStorage,
    generate_uid,
)

_PIXEL_DATA_TAG: Final = 0x7FE00010


def make_secondary_capture(pixels: NDArray[np.uint8]) -> FileDataset:
    """Return a Part 10 Secondary Capture dataset for 8-bit grayscale or RGB pixels.

    Patient details default to invented synthetic placeholders. Callers may
    replace them before writing. Each call creates fresh study, series, and
    instance UIDs, so separately created objects are not members of one study.
    """
    array = np.asarray(pixels, dtype=np.uint8)
    if array.ndim == 2:
        samples, photometric = 1, "MONOCHROME2"
        rows, columns = array.shape
    elif array.ndim == 3 and array.shape[-1] == 3:
        samples, photometric = 3, "RGB"
        rows, columns, _ = array.shape
    else:
        raise ValueError("pixels must have shape (rows, columns) or (rows, columns, 3)")
    if rows == 0 or columns == 0:
        raise ValueError("pixels must have non-zero rows and columns")

    captured_at = datetime.now().astimezone()
    instance_uid = generate_uid()
    meta = FileMetaDataset()
    meta.FileMetaInformationVersion = b"\x00\x01"
    meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = instance_uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = generate_uid()
    # Let pydicom calculate Group Length and add the Implementation Version Name.
    # Without this the in-memory File Meta Information is incomplete until saved.
    write_file_meta_info(DicomBytesIO(), meta)

    dataset = FileDataset(
        BytesIO(),
        {},
        file_meta=meta,
        preamble=b"\x00" * 128,
        is_implicit_VR=False,
        is_little_endian=True,
    )
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.SOPInstanceUID = instance_uid
    dataset.StudyInstanceUID = generate_uid()
    dataset.SeriesInstanceUID = generate_uid()
    dataset.Modality = "OT"
    dataset.PatientName = "SYNTHETIC^TEST"
    dataset.PatientID = "SYNTHETIC-0001"
    dataset.PatientBirthDate = ""
    dataset.PatientSex = "O"
    dataset.StudyDate = captured_at.strftime("%Y%m%d")
    dataset.StudyTime = captured_at.strftime("%H%M%S")
    dataset.AccessionNumber = ""
    dataset.ReferringPhysicianName = ""
    dataset.StudyID = ""
    dataset.SeriesNumber = 1
    dataset.InstanceNumber = 1
    dataset.ConversionType = "WSD"
    dataset.Rows = rows
    dataset.Columns = columns
    dataset.SamplesPerPixel = samples
    dataset.PhotometricInterpretation = photometric
    dataset.BitsAllocated = 8
    dataset.BitsStored = 8
    dataset.HighBit = 7
    dataset.PixelRepresentation = 0
    if samples == 3:
        dataset.PlanarConfiguration = 0
    # State the VR explicitly: assigning via PixelData produces an ambiguous
    # "OB or OW" VR until the dataset is serialised.
    dataset.add_new(_PIXEL_DATA_TAG, "OB", array.tobytes())
    return dataset
