"""Rescale, linear VOI windowing, photometric inversion and RGB display scaling."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from ..core.errors import PixelDecodeError
from .models import DecodedImage, DisplayImage, WindowSettings, WindowSource

__all__ = [
    "apply_modality_lut",
    "apply_rescale",
    "apply_window",
    "auto_window",
    "render_frame",
]


def apply_rescale(
    values: NDArray[np.generic],
    slope: float = 1.0,
    intercept: float = 0.0,
) -> NDArray[np.float64]:
    """Apply DICOM Modality LUT linear rescale: output = values * slope + intercept."""
    if not math.isfinite(slope) or not math.isfinite(intercept):
        raise ValueError("rescale slope and intercept must be finite")
    source = np.asarray(values, dtype=np.float64)
    return source * float(slope) + float(intercept)


# More DICOM-specific name for the same operation.
apply_modality_lut = apply_rescale


def auto_window(values: NDArray[np.generic]) -> WindowSettings:
    """Choose a full-range linear window from the finite frame values.

    For integer display ranges, center=(min+max+1)/2 and width=max-min+1
    map the observed minimum to 0 and maximum to 255 (PS3.3 C.11.2.1.2.1
    example). A constant frame yields width 1. NaN/inf values are ignored;
    an all-non-finite frame is an error rather than a fabricated range.
    """
    array = np.asarray(values, dtype=np.float64)
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        raise ValueError("cannot auto-window an image without finite pixel values")
    minimum = float(np.min(finite))
    maximum = float(np.max(finite))
    center = (minimum + maximum + 1.0) / 2.0
    width = maximum - minimum + 1.0
    if not math.isfinite(center) or not math.isfinite(width):
        raise ValueError("pixel range is too large to auto-window")
    return WindowSettings(center=center, width=width, source=WindowSource.AUTO)


def apply_window(
    values: NDArray[np.generic], center: float, width: float
) -> NDArray[np.uint8]:
    """Apply the DICOM LINEAR VOI window and quantize the display to 0..255.

    Uses the exact thresholds from PS3.3 C.11.2.1.2.1. Width 1 is a threshold
    at center - 0.5; zero/negative/non-finite width is rejected. Quantization
    rounds to nearest (half up) after clipping. For width 1 the continuous
    branch is never reached, avoiding division by zero.
    """
    if not math.isfinite(center) or not math.isfinite(width) or width < 1:
        raise ValueError("window center must be finite and width must be at least 1")
    source = np.asarray(values, dtype=np.float64)
    output = np.zeros(source.shape, dtype=np.uint8)
    lower = center - 0.5 - (width - 1.0) / 2.0
    upper = center - 0.5 + (width - 1.0) / 2.0
    if width == 1.0:
        output[source > lower] = 255
        return output
    middle = (source > lower) & (source <= upper)
    mapped = (source[middle] - (center - 0.5)) / (width - 1.0)
    mapped = (mapped + 0.5) * 255.0
    output[middle] = np.clip(np.floor(mapped + 0.5), 0, 255).astype(np.uint8)
    output[source > upper] = 255
    return output


def _render_rgb(frame: NDArray[np.generic], bits_stored: int) -> NDArray[np.uint8]:
    values = np.asarray(frame, dtype=np.float64)
    maximum = float((1 << bits_stored) - 1)
    if maximum <= 0:
        raise PixelDecodeError(
            "RGB Bits Stored is invalid for display.",
            public_message="RGB Bits Stored is invalid for display.",
        )
    scaled = np.clip(values, 0.0, maximum) * (255.0 / maximum)
    return np.clip(np.floor(scaled + 0.5), 0, 255).astype(np.uint8)


def render_frame(
    decoded: DecodedImage,
    frame_index: int = 0,
    *,
    window_index: int = 0,
    center: float | None = None,
    width: float | None = None,
) -> DisplayImage:
    """Render one frame to 8-bit RGB or windowed monochrome display values.

    For monochrome, a valid dataset Window Center/Width is used by default;
    otherwise a full-range auto window is used and reported through
    ``auto_range_used`` and ``fallback_reason``. Passing explicit center and
    width overrides the dataset. MONOCHROME1 is inverted after windowing.
    """
    frame = decoded.frame(frame_index)
    info = decoded.info
    if info.is_rgb:
        if center is not None or width is not None:
            raise ValueError("window center/width apply only to monochrome images")
        pixels = _render_rgb(frame, info.bits_stored)
        return DisplayImage(
            pixels=pixels,
            window=None,
            auto_range_used=False,
            fallback_reason=None,
            inverted=False,
        )
    if not info.is_monochrome:
        message = (
            f"Photometric Interpretation {info.photometric_interpretation} is not "
            "supported for display rendering."
        )
        raise PixelDecodeError(message, public_message=message)
    if (center is None) != (width is None):
        raise ValueError("provide both window center and width, or neither")

    values = apply_rescale(frame, info.rescale_slope, info.rescale_intercept)
    fallback: str | None = None
    auto_used = False
    if center is not None and width is not None:
        window = WindowSettings(float(center), float(width), WindowSource.USER)
    elif info.windows:
        if window_index < 0 or window_index >= len(info.windows):
            raise ValueError("window_index is outside the image's dataset windows")
        window = info.windows[window_index]
    else:
        window = auto_window(values)
        auto_used = True
        fallback = info.window_problem or (
            "No Window Center/Window Width pair was present; auto-range was used."
        )

    pixels = apply_window(values, window.center, window.width)
    inverted = info.photometric_interpretation == "MONOCHROME1"
    if inverted:
        pixels = (255 - pixels).astype(np.uint8)
    return DisplayImage(
        pixels=pixels,
        window=window,
        auto_range_used=auto_used,
        fallback_reason=fallback,
        inverted=inverted,
    )
