import numpy as np

from dicom_inspector.factory import make_secondary_capture


def test_secondary_capture_factory_creates_grayscale_and_rgb_objects() -> None:
    grayscale = make_secondary_capture(np.zeros((2, 3), dtype=np.uint8))
    rgb = make_secondary_capture(np.zeros((2, 3, 3), dtype=np.uint8))
    assert grayscale.PhotometricInterpretation == "MONOCHROME2"
    assert rgb.PhotometricInterpretation == "RGB"
