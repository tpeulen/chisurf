from __future__ import annotations

import numpy as np

from ..api.models import IRFEstimationResult, IRFEstimationSettings


def estimate_irf(
    intensity: np.ndarray,
    dt: float,
    settings: IRFEstimationSettings | None = None,
    channel_axis: np.ndarray | None = None,
) -> IRFEstimationResult:
    """The instrument response of a fluorescence decay, blind, and the lifetimes of its tail.

    :func:`chisurf.core.fluorescence.tcspc.blind_irf.blind_irf` on the selected channels.

    Parameters
    ----------
    intensity : np.ndarray
        Counts per channel, as measured: a background is part of the model, never subtracted.
    dt : float
        Time per channel in nanoseconds.
    settings : IRFEstimationSettings, optional
        Estimation parameters. ``manual_background`` 0 fits the background.
    channel_axis : np.ndarray, optional
        The time axis; the estimate itself is done in channels and does not depend on it.

    Returns
    -------
    IRFEstimationResult
        The IRF, the lifetimes with their shares, the background and the forward model.
        ``lifetime_ns`` is the lifetime, or the amplitude-weighted mean of several.

    Raises
    ------
    ValueError
        The decay is empty, or its tail is too short to read a lifetime from.
    """
    from chisurf.core.fluorescence.tcspc.blind_irf import blind_irf

    settings = settings or IRFEstimationSettings()
    counts = np.asarray(intensity, dtype=float)
    first, stop = 0, counts.size
    if settings.use_range_selection:
        low, high = sorted(int(np.clip(b, 0, counts.size - 1)) for b in settings.range_bounds)
        first, stop = low, high + 1
    found = blind_irf(
        counts[first:stop],
        max_lifetimes=settings.max_lifetimes,
        background=settings.manual_background if settings.manual_background > 0 else None,
        iterations=settings.rl_iterations,
        smooth=settings.regularization,
    )
    irf = np.zeros(counts.size)
    irf[first:stop] = found.irf
    model: list[float | None] = [None] * first
    model += [float(v) if np.isfinite(v) else None for v in found.model]
    model += [None] * (counts.size - stop)
    lifetimes = found.lifetimes * dt
    mean = float(found.fractions @ lifetimes)
    amplitude = float(np.sum(found.tail.amplitudes))
    return IRFEstimationResult(
        irf=irf.tolist(),
        # ``k`` is per channel, ``k_per_ns`` per nanosecond, the axes' unit
        params={
            "A": amplitude,
            "C": float(found.background),
            "k": dt / mean,
            "k_per_ns": 1.0 / mean,
        },
        time_axis=(np.arange(counts.size) * dt).tolist(),
        dt=dt,
        lifetime_ns=mean,
        decay_rate_ns=1.0 / mean,
        amplitude=amplitude,
        offset=float(found.background),
        lifetimes_ns=lifetimes.tolist(),
        fractions=found.fractions.tolist(),
        model=model,
        chi2r=found.chi2r,
        pulses_ns=[(first + pulse) * dt for pulse in found.pulses],
    )
