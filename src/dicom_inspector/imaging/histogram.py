"""Deterministic intensity histograms over a rendered frame."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

__all__ = ["DEFAULT_HISTOGRAM_BINS", "Histogram", "histogram"]

DEFAULT_HISTOGRAM_BINS = 256


@dataclass(frozen=True, slots=True, eq=False)
class Histogram:
    """Histogram counts and bin edges (counts length == edges length - 1)."""

    counts: NDArray[np.int64]
    edges: NDArray[np.float64]

    @property
    def total(self) -> int:
        return int(np.sum(self.counts))

    @property
    def peak_bin(self) -> int:
        return int(np.argmax(self.counts))


def histogram(
    values: NDArray[Any],
    *,
    bins: int = DEFAULT_HISTOGRAM_BINS,
    value_range: tuple[float, float] = (0.0, 256.0),
) -> Histogram:
    """Count rendered intensity values (for a DisplayImage frame use pixels).

    The default range is the 8-bit display range [0, 256). RGB arrays count
    all channel samples; selecting a single grayscale channel or a luminance
    conversion is the caller's choice.
    """
    if bins <= 0:
        raise ValueError("bins must be a positive integer")
    low, high = value_range
    if not np.isfinite(low) or not np.isfinite(high) or low >= high:
        raise ValueError("value_range must be a finite increasing (low, high) pair")
    array = np.asarray(values)
    if array.ndim == 0:
        array = array.reshape(1)
    if array.size == 0:
        counts = np.zeros(bins, dtype=np.int64)
        edges = np.linspace(low, high, bins + 1, dtype=np.float64)
        return Histogram(counts=counts, edges=edges)
    counts, edges = np.histogram(array, bins=bins, range=(low, high))
    return Histogram(
        counts=counts.astype(np.int64, copy=False),
        edges=edges.astype(np.float64, copy=False),
    )
