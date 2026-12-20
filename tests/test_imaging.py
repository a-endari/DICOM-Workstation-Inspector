"""Numerical and failure-path tests for the Qt-independent imaging layer."""

from __future__ import annotations

import numpy as np
import pytest
from pydicom.uid import JPEGBaseline8Bit

from dicom_inspector.core.errors import PixelDecodeError, UnsupportedTransferSyntaxError
from dicom_inspector.imaging import (
    apply_rescale,
    apply_window,
    decode_pixel_data,
    histogram,
    render_frame,
)
from tests.factories import (
    make_basic_dataset,
    make_multiframe_dataset,
    make_rgb_dataset,
)


def test_decode_native_pixels_and_metadata() -> None:
    decoded = decode_pixel_data(make_basic_dataset(rows=2, columns=3))

    np.testing.assert_array_equal(decoded.values, [[[0, 1, 2], [3, 4, 5]]])
    assert decoded.info.transfer_syntax_name == "Explicit VR Little Endian"
    assert decoded.values.flags.writeable is False


def test_decode_multiframe_and_frame_bounds() -> None:
    decoded = decode_pixel_data(make_multiframe_dataset(number_of_frames=3))

    assert decoded.frame_count == 3
    np.testing.assert_array_equal(decoded.frame(2), np.arange(32, 48).reshape(4, 4))
    with pytest.raises(IndexError):
        decoded.frame(3)


def test_decode_rgb() -> None:
    decoded = decode_pixel_data(make_rgb_dataset(rows=1, columns=2))

    assert decoded.info.is_rgb
    np.testing.assert_array_equal(decoded.frame(0), [[[0, 1, 2], [3, 4, 5]]])
    rendered = render_frame(decoded)
    np.testing.assert_array_equal(rendered.pixels, decoded.frame(0))


def test_decode_signed_pixels_with_reduced_bits_stored() -> None:
    dataset = make_basic_dataset(rows=1, columns=3)
    dataset.BitsStored = 12
    dataset.HighBit = 11
    dataset.PixelRepresentation = 1
    dataset.PixelData = np.array([-2048, -1, 2047], dtype=np.int16).tobytes()

    decoded = decode_pixel_data(dataset)

    np.testing.assert_array_equal(decoded.frame(0), [[-2048, -1, 2047]])
    assert decoded.info.is_signed


def test_decode_planar_rgb_is_normalized_to_pixel_interleaving() -> None:
    dataset = make_rgb_dataset(rows=1, columns=2)
    dataset.PlanarConfiguration = 1
    dataset.PixelData = np.array([10, 20, 30, 40, 50, 60], dtype=np.uint8).tobytes()

    decoded = decode_pixel_data(dataset)

    np.testing.assert_array_equal(decoded.frame(0), [[[10, 30, 50], [20, 40, 60]]])


def test_rescale_window_and_monochrome1_inversion() -> None:
    dataset = make_basic_dataset(rows=1, columns=3)
    dataset.RescaleSlope = 2
    dataset.RescaleIntercept = -1
    dataset.WindowCenter = 2
    dataset.WindowWidth = 3
    dataset.PhotometricInterpretation = "MONOCHROME1"

    rendered = render_frame(decode_pixel_data(dataset))

    np.testing.assert_allclose(apply_rescale(np.array([0, 1]), 2, -1), [-1, 1])
    np.testing.assert_array_equal(
        apply_window(np.array([0, 1, 2]), 1.5, 2), [0, 128, 255]
    )
    assert rendered.inverted is True
    assert rendered.auto_range_used is False


def test_auto_window_is_reported_when_dataset_window_is_invalid() -> None:
    dataset = make_basic_dataset(rows=1, columns=2)
    dataset.WindowCenter = [1, 2]
    dataset.WindowWidth = [0]

    rendered = render_frame(decode_pixel_data(dataset))

    assert rendered.auto_range_used is True
    assert rendered.fallback_reason


def test_histogram_counts_and_empty_input() -> None:
    result = histogram(np.array([0, 1, 1, 3]), bins=4, value_range=(0, 4))
    assert result.total == 4
    assert result.peak_bin == 1
    assert histogram(np.array([]), bins=2).total == 0


def test_decoder_rejects_unsupported_syntax_and_size_limit() -> None:
    compressed = make_basic_dataset()
    compressed.file_meta.TransferSyntaxUID = JPEGBaseline8Bit
    with pytest.raises(UnsupportedTransferSyntaxError, match="JPEG Baseline"):
        decode_pixel_data(compressed)

    with pytest.raises(PixelDecodeError, match="maximum"):
        decode_pixel_data(make_basic_dataset(rows=8, columns=8), max_decoded_bytes=1)


def test_decoder_rejects_missing_pixel_data() -> None:
    dataset = make_basic_dataset()
    del dataset.PixelData
    with pytest.raises(PixelDecodeError, match="Pixel Data"):
        decode_pixel_data(dataset)


def test_decoder_rejects_incomplete_pixel_data() -> None:
    dataset = make_basic_dataset(rows=2, columns=2)
    dataset.PixelData = b"\x00\x01"

    with pytest.raises(PixelDecodeError, match="could not be decoded"):
        decode_pixel_data(dataset)
