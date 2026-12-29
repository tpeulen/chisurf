"""Bayesian Online Changepoint Detection (BOCPD) for burst detection.

The search is tttrlib's (``burst_search_bocpd``, see ``BurstSearchBOCPD.h``).

The algorithm is Adams & MacKay, *Bayesian Online Changepoint Detection*,
arXiv:0710.3742 (2007).
"""

import numpy as np
import tttrlib

from chisurf.core.fluorescence.burst.utils import create_array_with_ones


def bocpd_filter(
    tttr: tttrlib.TTTR,
    min_ph: int = 20,
    dt: float = 1e-3,
    prior_count: float = 1.0,
    prior_duration: float = 1.0,
    changepoint_prob: float = 0.1,
    max_run: int = 256,
    per_channel: bool = True,
) -> np.ndarray:
    """Filter photons using BOCPD burst search via tttrlib's C++ engine.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        TTTR object containing the photon data.
    min_ph : int
        Minimum photons per burst (L).
    dt : float
        Bin width in seconds.
    prior_count : float
        Gamma shape prior (pseudo-count before data).
    prior_duration : float
        Gamma rate prior (prior duration in bins).
    changepoint_prob : float
        Hazard rate — probability of a changepoint in any bin.
    max_run : int
        Maximum run length to track.
    per_channel : bool
        Track one Gamma pair per routing channel.

    Returns
    -------
    np.ndarray
        Boolean mask of selected photons.
    """
    start_stop = tttr.burst_search_bocpd(
        L=min_ph,
        dt=dt,
        prior_count=prior_count,
        prior_duration=prior_duration,
        changepoint_prob=changepoint_prob,
        max_run=max_run,
        per_channel=per_channel,
    )
    start_stop = np.asarray(start_stop).reshape((-1, 2))
    # inclusive -> half-open for create_array_with_ones
    start_stop[:, 1] += 1
    n = len(tttr)
    return create_array_with_ones(start_stop, n)


def convert_bursts_to_start_stop(bursts, tttr: tttrlib.TTTR) -> np.ndarray:
    """Convert burst dicts to (n, 2) start-stop photon indices."""
    if not bursts:
        return np.array([], dtype=np.uint64).reshape(0, 2)
    macro_times = np.asarray(tttr.macro_times)
    time_unit = tttr.header.macro_time_resolution
    starts_time = np.array([b["start"] for b in bursts])
    ends_time = np.array([b["end"] for b in bursts])
    starts_mt = starts_time / time_unit
    ends_mt = ends_time / time_unit
    start_indices = np.searchsorted(macro_times, starts_mt)
    end_indices = np.searchsorted(macro_times, ends_mt, side="right") - 1
    valid = start_indices <= end_indices
    if not np.any(valid):
        return np.array([], dtype=np.uint64).reshape(0, 2)
    return np.stack([start_indices[valid], end_indices[valid]], axis=1).astype(np.uint64)
