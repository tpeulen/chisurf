"""Read CLSM photon-count maps in an integer type that holds every count."""

from __future__ import annotations

from typing import Any

import numpy as np


def clsm_counts(clsm: Any) -> np.ndarray:
    """The photon counts of every pixel of every frame, in tttrlib's integer type.

    The 32-bit accessor is used: ``get_intensity()`` holds 16 bits, and a bright
    pixel wraps around.
    """
    return np.asarray(clsm.get_intensity_u32())


def clsm_intensity_counts(clsm: Any) -> np.ndarray:
    """:func:`clsm_counts` as float64 (195 MB for 93 frames of 512 x 512 px)."""
    return clsm_counts(clsm).astype(np.float64)


def compact_counts(counts: np.ndarray) -> np.ndarray:
    """The same photon counts in the smallest unsigned integer that holds them all.

    For stacks that are kept: a pixel of one frame holds a few photons, and as float64 the
    frames of one scan took eight times what they need -- per window and per tool. Convert
    before calculating with them (integers wrap).
    """
    counts = np.asarray(counts)
    top = counts.max(initial=0)
    for dtype in (np.uint8, np.uint16, np.uint32):
        if top <= np.iinfo(dtype).max:
            return counts.astype(dtype)
    return counts
