"""Read CLSM photon-count maps without the legacy 16-bit overflow."""

from __future__ import annotations

from typing import Any

import numpy as np


def clsm_counts(clsm: Any) -> np.ndarray:
    """The photon counts of every pixel of every frame, in tttrlib's integer type.

    tttrlib's historical ``get_intensity()`` accessor can expose a 16-bit
    wrapped buffer. Prefer its 32-bit count accessor whenever it exists; keep
    the old call/property only for tttrlib versions that predate that API.
    """
    getter = getattr(clsm, "get_intensity_u32", None)
    if callable(getter):
        values = getter()
    else:
        getter = getattr(clsm, "get_intensity", None)
        values = getter() if callable(getter) else clsm.intensity
    return np.asarray(values)


def clsm_intensity_counts(clsm: Any) -> np.ndarray:
    """:func:`clsm_counts` as float64 (195 MB for 93 frames of 512 x 512 px)."""
    return clsm_counts(clsm).astype(np.float64)
