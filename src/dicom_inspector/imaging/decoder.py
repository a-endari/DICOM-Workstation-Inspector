"""Native uncompressed pixel decoding with explicit failures and size guards."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydicom.dataset import Dataset
from pydicom.tag import BaseTag, Tag
from pydicom.uid import (
    UID,
    ExplicitVRBigEndian,
    ExplicitVRLittleEndian,
    ImplicitVRLittleEndian,
)

from ..core.errors import PixelDecodeError, UnsupportedTransferSyntaxError
from .models import DecodedImage, PixelInfo, WindowSettings

__all__ = [
    "DEFAULT_MAX_DECODED_BYTES",
    "SUPPORTED_TRANSFER_SYNTAXES",
    "decode_pixel_data",
]

DEFAULT_MAX_DECODED_BYTES = 256 * 1024 * 1024
SUPPORTED_TRANSFER_SYNTAXES = (
    str(ExplicitVRLittleEndian),
    str(ImplicitVRLittleEndian),
    str(ExplicitVRBigEndian),
)
_SUPPORTED_TRANSFER_SYNTAX_NAMES = (
    "Explicit VR Little Endian",
    "Implicit VR Little Endian",
    "Explicit VR Big Endian",
)
_ALLOWED_BITS = {1: 1, 8: 1, 16: 2, 32: 4, 64: 8}
_ALLOWED_PHOTOMETRIC = {"MONOCHROME1", "MONOCHROME2", "RGB"}

_ROWS = Tag(0x00280010)
_COLUMNS = Tag(0x00280011)
_SAMPLES_PER_PIXEL = Tag(0x00280002)
_PHOTOMETRIC = Tag(0x00280004)
_PLANAR_CONFIGURATION = Tag(0x00280006)
_BITS_ALLOCATED = Tag(0x00280100)
_BITS_STORED = Tag(0x00280101)
_HIGH_BIT = Tag(0x00280102)
_PIXEL_REPRESENTATION = Tag(0x00280103)
_PIXEL_DATA = Tag(0x7FE00010)
_NUMBER_OF_FRAMES = Tag(0x00280008)
_RESCALE_INTERCEPT = Tag(0x00281052)
_RESCALE_SLOPE = Tag(0x00281053)
_WINDOW_CENTER = Tag(0x00281050)
_WINDOW_WIDTH = Tag(0x00281051)


def _decode_error(message: str) -> PixelDecodeError:
    return PixelDecodeError(message, public_message=message)


def _required_int(dataset: Dataset, tag: int | BaseTag, name: str) -> int:
    if tag not in dataset:
        raise _decode_error(f"{name} is required to decode pixel data.")
    value = dataset[tag].value
    if isinstance(value, (list, tuple)) or isinstance(value, np.ndarray):
        raise _decode_error(f"{name} must be a single integer.")
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise _decode_error(f"{name} is not a valid integer.") from exc


def _number_of_frames(dataset: Dataset) -> int:
    if _NUMBER_OF_FRAMES not in dataset:
        return 1
    frames = _required_int(dataset, _NUMBER_OF_FRAMES, "Number of Frames")
    if frames < 1:
        raise _decode_error("Number of Frames must be at least 1.")
    return frames


def _optional_float(
    dataset: Dataset, tag: int | BaseTag, default: float, name: str
) -> float:
    if tag not in dataset:
        return default
    value = dataset[tag].value
    if isinstance(value, (list, tuple)) or isinstance(value, np.ndarray):
        raise _decode_error(f"{name} must be a single numeric value.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise _decode_error(f"{name} is not a valid number.") from exc
    if not math.isfinite(number):
        raise _decode_error(f"{name} must be finite.")
    return number


def _float_values(dataset: Dataset, tag: int | BaseTag) -> tuple[float, ...]:
    if tag not in dataset:
        return ()
    value = dataset[tag].value
    items: list[Any]
    if isinstance(value, (str, bytes, bytearray)):
        items = [value]
    elif isinstance(value, Iterable):
        items = list(value)
    else:
        items = [value]
    result: list[float] = []
    for item in items:
        result.append(float(item))
    return tuple(result)


def _parse_windows(
    dataset: Dataset,
) -> tuple[tuple[WindowSettings, ...], str | None]:
    centers_present = _WINDOW_CENTER in dataset
    widths_present = _WINDOW_WIDTH in dataset
    if not centers_present and not widths_present:
        return (), None
    try:
        centers = _float_values(dataset, _WINDOW_CENTER) if centers_present else ()
        widths = _float_values(dataset, _WINDOW_WIDTH) if widths_present else ()
    except (TypeError, ValueError, OverflowError):
        return (
            (),
            "Window Center/Width could not be read as numbers; auto-range was used.",
        )
    if not centers or not widths:
        return (
            (),
            "Window Center and Window Width must both be present; auto-range used.",
        )
    if len(centers) != len(widths):
        return (
            (),
            "Window Center and Window Width counts differ; auto-range used.",
        )
    windows: list[WindowSettings] = []
    skipped = False
    for center, width in zip(centers, widths, strict=True):
        if not math.isfinite(center) or not math.isfinite(width) or width < 1:
            skipped = True
            continue
        windows.append(WindowSettings(center, width))
    if not windows:
        return (
            (),
            "Dataset Window Width values are invalid (must be at least 1); "
            "auto-range used.",
        )
    problem = "Some invalid dataset window entries were skipped." if skipped else None
    return tuple(windows), problem


def _transfer_syntax(dataset: Dataset) -> str:
    meta = getattr(dataset, "file_meta", None)
    if meta is None or "TransferSyntaxUID" not in meta:
        raise _decode_error("A Transfer Syntax UID is required to decode pixel data.")
    text = str(meta.TransferSyntaxUID)
    try:
        uid = UID(text)
    except (TypeError, ValueError) as exc:
        raise _decode_error("Transfer Syntax UID is invalid.") from exc
    if text not in SUPPORTED_TRANSFER_SYNTAXES:
        if uid.is_transfer_syntax:
            name = uid.name or text
            kind = "compressed" if uid.is_compressed else "unsupported"
            message = (
                f"Pixel decoding does not support the {kind} Transfer Syntax "
                f"{name} ({text}); only native uncompressed Explicit/Implicit "
                "VR Little Endian and Explicit VR Big Endian are supported."
            )
        else:
            message = (
                f"Pixel decoding does not support the unregistered Transfer Syntax "
                f"UID ({text}); only native uncompressed Explicit/Implicit VR Little "
                "Endian and Explicit VR Big Endian are supported."
            )
        raise UnsupportedTransferSyntaxError(message, public_message=message)
    return text


def decode_pixel_data(
    dataset: Dataset, *, max_decoded_bytes: int = DEFAULT_MAX_DECODED_BYTES
) -> DecodedImage:
    """Decode one native uncompressed grayscale or RGB image to a read-only array.

    Supported Transfer Syntaxes are the three native uncompressed syntaxes.
    Compressed syntaxes raise UnsupportedTransferSyntaxError naming the UID and
    syntax. Invalid metadata or pixel buffers raise PixelDecodeError. The
    decoded-size guard runs before Pixel Data is read or allocated.
    """
    if max_decoded_bytes <= 0:
        raise ValueError("max_decoded_bytes must be positive")
    transfer_syntax = _transfer_syntax(dataset)

    rows = _required_int(dataset, _ROWS, "Rows")
    columns = _required_int(dataset, _COLUMNS, "Columns")
    if rows <= 0 or columns <= 0:
        raise _decode_error("Rows and Columns must be positive to decode pixel data.")
    frames = _number_of_frames(dataset)
    samples = _required_int(dataset, _SAMPLES_PER_PIXEL, "Samples per Pixel")
    bits_allocated = _required_int(dataset, _BITS_ALLOCATED, "Bits Allocated")
    bits_stored = _required_int(dataset, _BITS_STORED, "Bits Stored")
    high_bit = _required_int(dataset, _HIGH_BIT, "High Bit")
    representation = _required_int(
        dataset, _PIXEL_REPRESENTATION, "Pixel Representation"
    )
    if _PHOTOMETRIC not in dataset:
        raise _decode_error(
            "Photometric Interpretation is required to decode pixel data."
        )
    photometric = str(dataset[_PHOTOMETRIC].value).strip()

    if bits_allocated not in _ALLOWED_BITS:
        raise _decode_error(
            "Bits Allocated must be 1, 8, 16, 32 or 64 to decode native pixel data."
        )
    if bits_stored < 1 or bits_stored > bits_allocated:
        raise _decode_error("Bits Stored must be between 1 and Bits Allocated.")
    if high_bit != bits_stored - 1:
        raise _decode_error("High Bit must be exactly one less than Bits Stored.")
    if representation not in (0, 1):
        raise _decode_error("Pixel Representation must be 0 or 1.")
    if photometric not in _ALLOWED_PHOTOMETRIC:
        raise _decode_error(
            f"Photometric Interpretation {photometric} is not supported by this "
            "decoder; only MONOCHROME1, MONOCHROME2 and RGB are supported."
        )
    if photometric in {"MONOCHROME1", "MONOCHROME2"} and samples != 1:
        raise _decode_error(
            "Monochrome pixel data must have Samples per Pixel equal to 1."
        )
    if photometric == "RGB" and samples != 3:
        raise _decode_error("RGB pixel data must have Samples per Pixel equal to 3.")
    planar: int | None = None
    if samples > 1:
        if _PLANAR_CONFIGURATION not in dataset:
            raise _decode_error(
                "Planar Configuration is required when Samples per Pixel is "
                "greater than 1."
            )
        planar = _required_int(dataset, _PLANAR_CONFIGURATION, "Planar Configuration")
        if planar not in (0, 1):
            raise _decode_error("Planar Configuration must be 0 or 1.")

    # Guard before pydicom loads deferred Pixel Data or allocates the result.
    bytes_per_sample = 1 if bits_allocated == 1 else _ALLOWED_BITS[bits_allocated]
    decoded_bytes = rows * columns * frames * samples * bytes_per_sample
    if decoded_bytes > max_decoded_bytes:
        raise _decode_error(
            "The decoded image would exceed the configured maximum of "
            f"{max_decoded_bytes} bytes; increase the limit explicitly if intended."
        )
    if _PIXEL_DATA not in dataset:
        raise _decode_error(
            "Pixel Data (7FE0,0010) is missing; there is nothing to decode."
        )

    try:
        array: NDArray[Any] = np.asarray(dataset.pixel_array)
    except Exception as exc:  # pydicom handler errors can mention data values
        raise _decode_error(
            "Pixel Data could not be decoded with the native uncompressed handler; "
            "check image dimensions, bit depth, planar configuration and pixel length."
        ) from exc

    # Normalize big-endian dtypes to native order while retaining exact values.
    native = array.dtype.newbyteorder("=")
    if array.dtype != native:
        array = array.astype(native, copy=False)
    expected_shape: tuple[int, ...] = (
        (frames, rows, columns, samples) if samples > 1 else (frames, rows, columns)
    )
    if frames == 1:
        if samples == 1 and array.ndim == 2:
            array = array[np.newaxis, ...]
        elif samples > 1 and array.ndim == 3 and array.shape[-1] == samples:
            array = array[np.newaxis, ...]
    if array.shape != expected_shape:
        raise _decode_error(
            "Decoded pixel array shape does not match Number of Frames, Rows, "
            "Columns and Samples per Pixel."
        )
    array = np.ascontiguousarray(array)
    array.setflags(write=False)

    slope = _optional_float(dataset, _RESCALE_SLOPE, 1.0, "Rescale Slope")
    intercept = _optional_float(dataset, _RESCALE_INTERCEPT, 0.0, "Rescale Intercept")
    windows, window_problem = _parse_windows(dataset)
    info = PixelInfo(
        rows=rows,
        columns=columns,
        number_of_frames=frames,
        samples_per_pixel=samples,
        bits_allocated=bits_allocated,
        bits_stored=bits_stored,
        high_bit=high_bit,
        pixel_representation=representation,
        photometric_interpretation=photometric,
        planar_configuration=planar,
        transfer_syntax_uid=transfer_syntax,
        transfer_syntax_name=str(UID(transfer_syntax).name),
        rescale_slope=slope,
        rescale_intercept=intercept,
        windows=windows,
        window_problem=window_problem,
    )
    return DecodedImage(values=array, info=info)
