"""Lee-filtered inter-photon-time burst search (the 'Paris' burstwise search).

Every inter-photon time Δt_i = t_{i+1} - t_i is replaced by its Lee-filtered value

    Δt'_i = μ_i + σ²_i / (σ²_i + s0²) · (Δt_i - μ_i)

with μ_i and σ²_i the mean and variance of Δt over the window i-m .. i+m (2m+1 values;
the series is edge-padded). A burst is a run of consecutive Δt' below ``threshold``;
it is kept when its core holds at least ``min_photons`` photons and is then widened by
``plus_minus`` photons on each side.

The search itself lives in tttrlib (``TTTR.burst_search_lee``, registry name ``lee``);
:func:`tttrlib_lee_mask` runs it. The numpy functions here are its definition and the
fallback for a tttrlib without it.

Parameters follow the burstwise analysis of the legacy Paris software (Info file:
``Lee Filter m``, ``s0``; ``Threshold``; ``min. #``; ``+/- photons``), with times in
milliseconds. Checked against Paris burst tables of an 8-channel HT3 MFD measurement
(m = 30, s0 = 10 ms, threshold 0.07 ms, min. 60, +/- 7): 146 bursts vs 145, 116
with identical first/last photon, the others within a few photons at one edge.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

__all__ = ["lee_filter", "lee_bursts", "lee_burst_mask", "tttrlib_has_lee", "tttrlib_lee_mask"]


def lee_filter(dt: np.ndarray, m: int = 30, s0: float = 10.0) -> np.ndarray:
    """Lee-filtered inter-photon times (same units as ``dt`` and ``s0``)."""
    dt = np.asarray(dt, dtype=np.float64)
    if dt.size == 0:
        return dt
    window = sliding_window_view(np.pad(dt, m, mode="edge"), 2 * m + 1)
    mu = window.mean(axis=1)
    var = window.var(axis=1)
    return mu + var / (var + s0 * s0) * (dt - mu)


def lee_bursts(
    macro_times_ms: np.ndarray,
    *,
    m: int = 30,
    s0: float = 10.0,
    threshold: float = 0.1,
    min_photons: int = 60,
    plus_minus: int = 7,
) -> np.ndarray:
    """Burst start/stop photon indices (inclusive), shape ``(n, 2)``.

    ``macro_times_ms`` are the arrival times (ms) of the photons the search uses.
    """
    t = np.asarray(macro_times_ms, dtype=np.float64)
    n = t.size
    if n < 2:
        return np.empty((0, 2), dtype=np.int64)
    below = lee_filter(np.diff(t), m, s0) < threshold
    edges = np.flatnonzero(np.diff(np.r_[0, below.astype(np.int8), 0]))
    starts, stops = edges[::2], edges[1::2]  # Δt run a..b-1 -> photons a..b
    core = stops - starts + 1
    keep = core >= min_photons
    first = np.maximum(starts[keep] - plus_minus + 1, 0)
    last = np.minimum(stops[keep] + plus_minus + 1, n - 1)
    return np.column_stack([first, last]).astype(np.int64)


def lee_burst_mask(macro_times_ms: np.ndarray, **kw) -> np.ndarray:
    """Boolean photon mask of :func:`lee_bursts`."""
    n = len(macro_times_ms)
    mask = np.zeros(n, dtype=bool)
    for a, b in lee_bursts(macro_times_ms, **kw):
        mask[a : b + 1] = True
    return mask


def tttrlib_has_lee() -> bool:
    """Whether the installed tttrlib provides the 'lee' burst search."""
    import tttrlib

    try:
        return "lee" in tttrlib.TTTR.burst_search_algorithms()
    except AttributeError:
        return False


def tttrlib_lee_mask(
    tttr,
    *,
    m: int = 30,
    s0: float = 10.0,
    threshold: float = 0.1,
    min_photons: int = 60,
    plus_minus: int = 7,
):
    """Photon mask of tttrlib's 'lee' search (``s0``, ``threshold`` in ms); ``None`` when
    the installed tttrlib does not provide it."""
    if not tttrlib_has_lee():
        return None
    bursts = np.asarray(
        tttr.burst_search_by_name(
            "lee",
            L=int(min_photons),
            m=int(m),
            threshold=float(threshold) * 1e-3,
            s0=float(s0) * 1e-3,
            plus_minus=int(plus_minus),
        ),
        dtype=np.int64,
    ).reshape(-1, 2)
    mask = np.zeros(len(tttr), dtype=bool)
    for a, b in bursts:
        mask[a : b + 1] = True
    return mask
