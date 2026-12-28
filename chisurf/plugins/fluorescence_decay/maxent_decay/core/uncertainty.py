"""Error bars of a maximum-entropy distribution and of what is read from it.

The posterior of the distribution ``p`` (in the solver's dimensionless amplitudes) is::

    exp(-M Q / 2) prod_k dp_k / sqrt(p_k)
    M Q / 2 = chi^2 / 2 - alpha S,     alpha = M nu / 4

with ``Q`` the function the solver minimises, ``M`` the number of channels and ``S`` the
entropy. The measure is the one that belongs to the entropy (Skilling 1989): it is flat in
``q = 2 sqrt(p)``. The second derivative in ``q`` at the solution gives the covariance::

    C = P^(1/2) (P^(1/2) F'F P^(1/2) + alpha 1)^(-1) P^(1/2),     P = diag(p)

``F`` is the design in units of the standard deviation of each channel. The sum of the
amplitudes is free, as in the fit. Instrument values that were fitted with the distribution
have a flat prior; they are integrated out by taking their columns out of ``F``.

Single points of a distribution are strongly correlated: what a decay determines are the means,
the width and the share of a peak, which is why :func:`mem_uncertainty` gives those. The errors
hold the photon noise. They do not hold the shift that the entropy itself causes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

#: A maximum counts when it rises above the minimum beside it by this part of the highest one.
PEAK_PROMINENCE = 0.05
#: Two maxima are two peaks when the dip between them exceeds this many standard deviations.
PEAK_SIGNIFICANCE = 3.0


def amplitude_scale(result: Mapping[str, Any]) -> float:
    """Counts per dimensionless amplitude: the scale in which the solver takes the entropy.

    One scale for all points, chosen such that a uniform prior carries the fluorescence counts
    above the additive part. It is not the sum of the amplitudes.
    """
    bins = np.asarray(result["p"]).size
    missing = [key for key in ("Fi", "y", "sigma", "fit_additive") if key not in result]
    if missing:
        raise ValueError(f"The result lacks {', '.join(missing)}: it has no error bars.")
    design, y, sigma, additive = (
        np.asarray(result[key], dtype=float) for key in ("Fi", "y", "sigma", "fit_additive")
    )
    if design.shape != (y.size, bins) or sigma.shape != y.shape or additive.shape != y.shape:
        raise ValueError("The design of the result does not fit its data.")
    counts = float(np.maximum(y - additive, 0.0).sum())
    total = float(np.sum(design * sigma[:, None]))
    return counts * bins / total if counts > 0.0 and total > 0.0 else 1.0


def covariance(result: Mapping[str, Any], columns: np.ndarray | None = None) -> np.ndarray:
    """Covariance of the amplitudes ``p`` of *result*, in its units.

    Parameters
    ----------
    result : mapping
        A result of the solvers.
    columns : numpy.ndarray, optional
        ``(channels, values)``: change of the fitted curve with each instrument value that was
        fitted too, in units of the standard deviation of the channel.
    """
    scale = amplitude_scale(result)
    design = np.asarray(result["Fi"], dtype=float) * scale
    if columns is not None and np.size(columns):
        norm = np.linalg.norm(columns, axis=0)
        u, s, _ = np.linalg.svd(columns[:, norm > 0.0] / norm[norm > 0.0], full_matrices=False)
        # Two values with nearly the same effect (both backgrounds) count once.
        u = u[:, s > 1e-6 * s.max(initial=0.0)]
        design = design - u @ (u.T @ design)
    alpha = np.asarray(result["y"]).size * float(result["nu"]) / 4.0
    root = np.sqrt(np.maximum(np.asarray(result["p"], dtype=float) / scale, 0.0))
    hessian = root[:, None] * (design.T @ design) * root[None, :]
    hessian[np.diag_indices_from(hessian)] += alpha
    return scale**2 * root[:, None] * np.linalg.inv(hessian) * root[None, :]


def peaks(p: np.ndarray, cov: np.ndarray) -> list[slice]:
    """The ranges of the peaks of *p* that the data separate, cut at the lowest point between.

    The inversion splits one broad distribution into two maxima when noise asks for it. Two maxima
    count as two peaks when both rise above the region between them by more than
    :data:`PEAK_SIGNIFICANCE` standard deviations; else the lower one is dropped. Where a point has
    an error above its own amplitude (a very small ``nu``), nothing can be said about a dip.
    """
    from scipy.signal import find_peaks

    p = np.asarray(p, dtype=float)
    if not p.size or not p.max() > 0.0:
        return []
    padded = np.concatenate(([0.0], p, [0.0]))
    tops = [int(top) - 1 for top in find_peaks(padded, prominence=PEAK_PROMINENCE * p.max())[0]]

    def separation(a: int, b: int) -> float:
        """The dip between the maxima *a* and *b* in standard deviations."""
        reach = (b - a) // 4
        between = np.zeros(p.size)
        between[a + max(reach, 1) : b - max(reach, 1) + 1] = 1.0
        if not between.any() or any(np.sqrt(cov[top, top]) > p[top] for top in (a, b)):
            return 0.0
        found = []
        for top in (a, b):
            contrast = -between / between.sum()
            near = slice(max(top - reach, 0), top + reach + 1)
            contrast[near] += 1.0 / contrast[near].size
            found.append(contrast @ p / np.sqrt(contrast @ cov @ contrast))
        return float(min(found))

    while len(tops) > 1:
        dips = [separation(a, b) for a, b in zip(tops[:-1], tops[1:])]
        k = int(np.argmin(dips))
        if dips[k] >= PEAK_SIGNIFICANCE:
            break
        tops.pop(k if p[tops[k]] < p[tops[k + 1]] else k + 1)
    cuts = [int(a + np.argmin(p[a : b + 1])) for a, b in zip(tops[:-1], tops[1:])]
    return [slice(a, b) for a, b in zip([0, *cuts], [*cuts, p.size])]


def derived(axis: np.ndarray, p: np.ndarray, cov: np.ndarray, distances: bool) -> list[dict]:
    """Mean, width and peaks of a distribution with their standard deviations.

    Returns
    -------
    list of dict
        ``key`` (``mean``, ``mean_fluorescence``, ``width``, ``peak_mean``, ``peak_share``),
        ``peak`` (its number, or ``None``), ``value``, ``sd`` and ``unit``.
    """
    axis, p = np.asarray(axis, dtype=float), np.asarray(p, dtype=float)
    total = p.sum()
    if not total > 0.0:
        return []
    unit = "Å" if distances else "ns"
    rows: list[dict] = []

    def add(key, value, gradient, unit=unit, peak=None):
        sd = float(np.sqrt(max(gradient @ cov @ gradient, 0.0)))
        rows.append({"key": key, "peak": peak, "value": float(value), "sd": sd, "unit": unit})

    mean = p @ axis / total
    add("mean", mean, (axis - mean) / total)
    if not distances:
        signal = p @ axis
        weighted = p @ axis**2 / signal
        add("mean_fluorescence", weighted, (axis**2 - weighted * axis) / signal)
    width = np.sqrt(p @ (axis - mean) ** 2 / total)
    if width > 0.0:
        add("width", width, ((axis - mean) ** 2 - width**2) / (2.0 * width * total))
    ranges = peaks(p, cov)
    for number, span in enumerate(ranges if len(ranges) > 1 else [], start=1):
        inside = np.zeros(p.size)
        inside[span] = 1.0
        part = inside @ p
        centre = (inside * p) @ axis / part
        add("peak_mean", centre, inside * (axis - centre) / part, peak=number)
        add("peak_share", part / total, (inside - part / total) / total, unit="", peak=number)
    return rows


def mem_uncertainty(
    result: Mapping[str, Any], columns: np.ndarray | Sequence[np.ndarray] | None = None
) -> dict[str, Any]:
    """``p_cov`` and ``p_sd`` of the amplitudes and ``derived`` quantities of a solver result."""
    distances = "R" in result
    p = np.asarray(result["p"], dtype=float)
    cov = covariance(result, None if columns is None else np.asarray(columns, dtype=float))
    return {
        "p_cov": cov,
        "p_sd": np.sqrt(np.maximum(np.diag(cov), 0.0)),
        "derived": derived(result["R"] if distances else result["tau"], p, cov, distances),
    }


__all__ = ["amplitude_scale", "covariance", "derived", "mem_uncertainty", "peaks"]
