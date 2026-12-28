"""General instrument-response-function (IRF) helpers for TCSPC.

These are deliberately lightweight and dependency-free (NumPy only) so they can be reused
across the lifetime models, the FCS/2D-FLC plugins and any tool that needs an IRF when a
measured one is unavailable:

* :func:`synthetic_irf` -- build a (possibly skewed) Gaussian IRF on a time axis, reusing
  :func:`chisurf.core.math.functions.distributions.generalized_normal_distribution`.
* :func:`detect_rising_edge` -- locate the prompt/rise position of a measured decay or IRF.
* :func:`estimate_irf_from_decay` -- detect the rise of a measured decay and return a
  synthetic IRF centred there (a quick "synthetic IRF" when no measured IRF exists).

Extracting an IRF from a measurement (scatter, reference dye, the photons outside the bursts, a
blind estimate) is the IRF Estimation tool's, one implementation every consumer calls:
:mod:`chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction`.
"""

from __future__ import annotations

import numpy as np

from chisurf.core.math.functions.distributions import generalized_normal_distribution

__all__ = [
    "synthetic_irf",
    "detect_rising_edge",
    "prompt_channel",
    "estimate_irf_from_decay",
    "FWHM_TO_SIGMA",
]

# FWHM = 2*sqrt(2*ln2) * sigma  for a Gaussian
FWHM_TO_SIGMA = 1.0 / (2.0 * np.sqrt(2.0 * np.log(2.0)))


def synthetic_irf(
    time_ns: np.ndarray,
    center_ns: float,
    fwhm_ns: float,
    *,
    shape: float = 0.0,
    norm: bool = True,
) -> np.ndarray:
    """Return a synthetic IRF sampled on ``time_ns``.

    A (generalized) normal pulse centred at ``center_ns`` with full-width-half-maximum
    ``fwhm_ns``. ``shape`` adds skewness (0 = symmetric Gaussian), which captures the
    asymmetric tail of a real detector response.

    Parameters
    ----------
    time_ns
        Time axis (ns).
    center_ns
        Pulse centre (ns).
    fwhm_ns
        Full width at half maximum (ns).
    shape
        Skewness parameter passed through to
        :func:`~chisurf.core.math.functions.distributions.generalized_normal_distribution`.
    norm
        Normalize the IRF to unit sum (default).
    """
    time_ns = np.asarray(time_ns, dtype=float)
    scale = max(float(fwhm_ns), 1e-12) * FWHM_TO_SIGMA
    return generalized_normal_distribution(
        time_ns, loc=float(center_ns), scale=scale, shape=float(shape), norm=norm
    )


def detect_rising_edge(decay: np.ndarray, *, smooth: int = 5) -> int:
    """Return the channel at which a decay rises most steeply.

    The rise is the maximum of the (optionally smoothed) first difference, without any model
    fitting. For a **decay** this is the centre of the excitation pulse: the slope of a
    lifetime decay convolved with an IRF follows the IRF. For an **IRF** it is the middle of
    its flank, one standard deviation before the centre: take the maximum there.

    Parameters
    ----------
    decay
        Measured decay or IRF histogram.
    smooth
        Box-smoothing width (samples) applied before differencing (default 5).
    """
    y = np.asarray(decay, dtype=float)
    if y.size < 3:
        return 0
    if smooth and smooth > 1:
        k = np.ones(int(smooth)) / float(smooth)
        y = np.convolve(y, k, mode="same")
    slope = np.diff(y)
    first = last = int(np.argmax(slope))
    # The smoothing turns a sharp rise into equal steps: the middle one is the rise. A step
    # from channel i to i + 1 is a rise at i + 1.
    tolerance = 1e-9 * abs(slope[first])
    while last + 1 < slope.size and slope[last + 1] >= slope[first] - tolerance:
        last += 1
    while first > 0 and slope[first - 1] >= slope[last] - tolerance:
        first -= 1
    return (first + last) // 2 + 1


def prompt_channel(irf: np.ndarray, *, smooth: int = 5) -> int:
    """Return the channel of the maximum of an IRF, box-smoothed over *smooth* channels."""
    y = np.asarray(irf, dtype=float)
    if smooth and 1 < smooth < y.size:
        y = np.convolve(y, np.ones(int(smooth)) / float(smooth), mode="same")
    return int(np.argmax(y)) if y.size else 0


def estimate_irf_from_decay(
    decay: np.ndarray,
    time_ns: np.ndarray,
    *,
    fwhm_ns: float | None = None,
    shape: float = 0.0,
    smooth: int = 5,
) -> np.ndarray:
    """Detect the prompt position of a measured decay and return a matching synthetic IRF.

    Useful when no measured IRF is available: the rising edge of the decay marks the
    excitation pulse, so a synthetic pulse placed there is a serviceable IRF for
    deconvolution. ``fwhm_ns`` defaults to a few time-axis steps.

    Parameters
    ----------
    decay
        Measured decay histogram.
    time_ns
        Its time axis (ns).
    fwhm_ns
        IRF width (ns); defaults to ~4 time-axis bins.
    shape
        Skewness of the synthetic pulse.
    smooth
        Smoothing width for the rising-edge detection.
    """
    time_ns = np.asarray(time_ns, dtype=float)
    idx = detect_rising_edge(decay, smooth=smooth)
    center = float(time_ns[idx])
    if fwhm_ns is None:
        dt = float(np.median(np.diff(time_ns))) if time_ns.size > 1 else 1.0
        fwhm_ns = 4.0 * dt
    return synthetic_irf(time_ns, center, fwhm_ns, shape=shape)
