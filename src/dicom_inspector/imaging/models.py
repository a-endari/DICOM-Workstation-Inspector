"""Immutable imaging data models (pure NumPy, no Qt)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "DecodedImage",
    "DisplayImage",
    "PixelData",
    "PixelInfo",
    "WindowSettings",
    "WindowSource",
]


class WindowSource(StrEnum):
    """Where the effective window came from."""

    DATASET = "dataset"
    AUTO = "auto"
    USER = "user"


@dataclass(frozen=True, slots=True)
class WindowSettings:
    """A linear VOI window (PS3.3 C.11.2.1.2.1). Width must be at least 1."""

    center: float
    width: float
    source: WindowSource = WindowSource.DATASET

    def __post_init__(self) -> None:
        if not math.isfinite(self.center) or not math.isfinite(self.width):
            raise ValueError("window center and width must be finite")
        if self.width < 1:
            raise ValueError("window width must be at least 1")


@dataclass(frozen=True, slots=True)
class PixelInfo:
    """Validated pixel description and the rendering metadata attached to it."""

    rows: int
    columns: int
    number_of_frames: int
    samples_per_pixel: int
    bits_allocated: int
    bits_stored: int
    high_bit: int
    pixel_representation: int
    photometric_interpretation: str
    planar_configuration: int | None
    transfer_syntax_uid: str
    transfer_syntax_name: str
    rescale_slope: float = 1.0
    rescale_intercept: float = 0.0
    windows: tuple[WindowSettings, ...] = ()
    window_problem: str | None = None

    @property
    def is_signed(self) -> bool:
        return self.pixel_representation == 1

    @property
    def is_monochrome(self) -> bool:
        return self.photometric_interpretation in {"MONOCHROME1", "MONOCHROME2"}

    @property
    def is_rgb(self) -> bool:
        return self.photometric_interpretation == "RGB"


@dataclass(frozen=True, slots=True, eq=False)
class DecodedImage:
    """Native stored pixel values, normalized to ``(frames, rows, columns[, 3])``.

    The array is read-only. Values are stored pixel values after DICOM's
    Bits Stored/High Bit sign handling but before Rescale Slope/Intercept or
    any display window is applied.
    """

    values: NDArray[Any]
    info: PixelInfo

    @property
    def frame_count(self) -> int:
        return self.info.number_of_frames

    def frame(self, index: int) -> NDArray[Any]:
        """Return one frame; negative or out-of-range indices are rejected."""
        if isinstance(index, bool) or not isinstance(index, int):
            raise TypeError("frame index must be an integer")
        if index < 0 or index >= self.info.number_of_frames:
            raise IndexError("frame index is outside the image")
        frame: NDArray[Any] = self.values[index]
        return frame


# The roadmap calls this concept PixelData; keep both names available.
PixelData = DecodedImage


@dataclass(frozen=True, slots=True, eq=False)
class DisplayImage:
    """An 8-bit display image for one frame and information about its window."""

    pixels: NDArray[np.uint8]
    window: WindowSettings | None
    auto_range_used: bool
    fallback_reason: str | None
    inverted: bool
