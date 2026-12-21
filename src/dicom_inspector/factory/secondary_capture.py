"""Create privacy-safe Secondary Capture objects from NumPy arrays."""

from __future__ import annotations

from io import BytesIO

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    ExplicitVRLittleEndian,
    SecondaryCaptureImageStorage,
    generate_uid,
)


def make_secondary_capture(pixels: NDArray[np.uint8]) -> FileDataset:
    array = np.asarray(pixels, dtype=np.uint8)
    if array.ndim == 2:
        samples, photometric = 1, "MONOCHROME2"
        rows, columns = array.shape
    elif array.ndim == 3 and array.shape[-1] == 3:
        samples, photometric = 3, "RGB"
        rows, columns, _ = array.shape
    else:
        raise ValueError("pixels must have shape (rows, columns) or (rows, columns, 3)")
    instance_uid = generate_uid()
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = instance_uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = generate_uid()
    dataset = FileDataset(BytesIO(), {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.SOPClassUID = SecondaryCaptureImageStorage
    dataset.SOPInstanceUID = instance_uid
    dataset.Modality = "OT"
    dataset.PatientName = "SYNTHETIC^TEST"
    dataset.PatientID = "SYNTHETIC-0001"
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
    dataset.PixelData = array.tobytes()
    return dataset
