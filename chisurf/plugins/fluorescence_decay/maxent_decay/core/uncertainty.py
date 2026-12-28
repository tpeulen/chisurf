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

#: A maximum counts when it rises above the minimum beside it by this part of the highest one,
#: in amplitude or in photons.
PEAK_PROMINENCE = 0.05
#: Rise of chi^2 with one maximum in the place of two above which they are two peaks. For decays
#: of one lifetime or distance peak (width 0.05 to 1.3 ns, 6 Angstrom; 1e5 and 1.5e6 photons) the
#: largest rise in 480 simulations was 3.4.
PEAK_CHI2 = 4.0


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


def _without(columns: np.ndarray | None, *arrays: np.ndarray) -> list[np.ndarray]:
    """*arrays* (channels first) without the part that the instrument values can take over."""
    if columns is None or not np.size(columns):
        return list(arrays)
    norm = np.linalg.norm(columns, axis=0)
    u, s, _ = np.linalg.svd(columns[:, norm > 0.0] / norm[norm > 0.0], full_matrices=False)
    # Two values with nearly the same effect (both backgrounds) count once.
    u = u[:, s > 1e-6 * s.max(initial=0.0)]
    return [array - u @ (u.T @ array) for array in arrays]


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
    (design,) = _without(columns, np.asarray(result["Fi"], dtype=float) * scale)
    alpha = np.asarray(result["y"]).size * float(result["nu"]) / 4.0
    root = np.sqrt(np.maximum(np.asarray(result["p"], dtype=float) / scale, 0.0))
    hessian = root[:, None] * (design.T @ design) * root[None, :]
    hessian[np.diag_indices_from(hessian)] += alpha
    return scale**2 * root[:, None] * np.linalg.inv(hessian) * root[None, :]


def _one_maximum(design: np.ndarray, target: np.ndarray, span: slice, start: int) -> float:
    """Lowest chi^2 of the distributions with one maximum in *span*, free outside of it."""
    from chisurf.core.math.numerics import nnls

    bins = design.shape[1]

    def chi2(top: int) -> float:
        # Amplitudes that rise up to ``top`` and fall after it are sums of steps >= 0.
        steps = np.eye(bins)
        rise, fall = slice(span.start, top + 1), slice(top + 1, span.stop)
        steps[rise, rise] = np.tril(np.ones((top + 1 - span.start,) * 2))
        steps[fall, fall] = np.triu(np.ones((span.stop - top - 1,) * 2))
        trial = design @ steps
        norm = np.linalg.norm(trial, axis=0)
        return nnls(trial / np.where(norm > 0.0, norm, 1.0), target, maxiter=50 * bins)[1] ** 2

    tops = np.unique(np.linspace(span.start, span.stop - 1, 9).astype(int).tolist() + [start])
    found = {int(top): chi2(int(top)) for top in tops}
    while True:  # halve the distance to the neighbours of the best one
        best, known = min(found, key=found.__getitem__), sorted(found)
        k = known.index(best)
        beside = [known[j] for j in (k - 1, k + 1) if 0 <= j < len(known)]
        new = {(best + other) // 2 for other in beside} - set(found)
        if not new:
            return found[best]
        found.update((top, chi2(top)) for top in new)


def _maxima(p: np.ndarray, rise: np.ndarray) -> list[int]:
    """Positions of the maxima of *p* that stand out by at least *rise* there; beyond its ends *p*
    is 0.

    A maximum stands out by its height above the higher of the two minima that separate it from
    higher ground on either side (its prominence). Of a flat top the middle counts.
    """
    padded = np.concatenate(([0.0], p, [0.0]))
    first = np.flatnonzero(np.diff(padded, prepend=np.nan) != 0.0)  # of every run of equal values
    level = padded[first]
    found = []
    for k in np.flatnonzero((level[1:-1] > level[:-2]) & (level[1:-1] > level[2:])) + 1:
        higher = np.flatnonzero(level > level[k])
        left, right = higher[higher < k], higher[higher > k]
        before = level[left[-1] if left.size else 0 : k].min()
        after = level[k + 1 : right[0] if right.size else None].min()
        top = int(first[k] + first[k + 1] - 1) // 2 - 1
        if level[k] - max(before, after) >= rise[top]:
            found.append(top)
    return found


def peaks(result: Mapping[str, Any], columns: np.ndarray | None = None) -> list[slice]:
    """The ranges of the peaks that the data ask for, cut at the lowest point between two.

    The inversion splits one broad distribution into two maxima when noise asks for it. Two maxima
    count as two peaks when no distribution with a single maximum there fits the decay as well: its
    chi^2 is higher by more than :data:`PEAK_CHI2` than that of the best distribution. The test
    does not depend on ``nu``.
    """
    from chisurf.core.math.numerics import nnls

    p = np.asarray(result["p"], dtype=float)
    if not p.size or not p.max() > 0.0:
        return []
    # In amplitude alone a spike at the shortest lifetimes, which holds no photons, hides the rest.
    photons = np.sum(np.asarray(result["Fi"], dtype=float).T * result["sigma"], axis=1)
    highest = np.minimum(p.max(), (p * photons).max() / np.maximum(photons, 1e-300))
    tops = _maxima(p, PEAK_PROMINENCE * highest)
    inner = [int(a + np.argmin(p[a : b + 1])) for a, b in zip(tops[:-1], tops[1:])]
    cuts = [0, *inner, p.size]
    if len(tops) > 1:
        sigma = np.asarray(result["sigma"], dtype=float)
        target = (np.asarray(result["y"], dtype=float) - result["fit_additive"]) / sigma
        design, target = _without(columns, np.asarray(result["Fi"], dtype=float), target)
        design = design / np.linalg.norm(design, axis=0).max()
        q, r = np.linalg.qr(design)
        reduced = q.T @ target
        rest = float(target @ target - reduced @ reduced)
        best = nnls(r, reduced, maxiter=50 * p.size)[1] ** 2
        # A decay the model does not describe asks for more: its misfit is the unit.
        limit = PEAK_CHI2 * max(1.0, (rest + best) / max(target.size - p.size, 1))
        while len(tops) > 1:
            gains = [
                _one_maximum(r, reduced, slice(cuts[k], cuts[k + 2]), tops[k]) - best
                for k in range(len(tops) - 1)
            ]
            k = int(np.argmin(gains))
            if gains[k] > limit:
                break
            tops.pop(k if p[tops[k]] < p[tops[k + 1]] else k + 1)
            cuts.pop(k + 1)  # their minimum goes, however deep: the other cuts stay where they are
    return [slice(a, b) for a, b in zip(cuts[:-1], cuts[1:])]


def derived(
    axis: np.ndarray, p: np.ndarray, cov: np.ndarray, ranges: Sequence[slice], distances: bool
) -> list[dict]:
    """Mean, width and, for more than one of the *ranges*, the peaks, with standard deviations.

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
    axis, p = result["R"] if distances else result["tau"], np.asarray(result["p"], dtype=float)
    free = None if columns is None else np.asarray(columns, dtype=float)
    cov = covariance(result, free)
    return {
        "p_cov": cov,
        "p_sd": np.sqrt(np.maximum(np.diag(cov), 0.0)),
        "derived": derived(axis, p, cov, peaks(result, free), distances),
    }


__all__ = ["amplitude_scale", "covariance", "derived", "mem_uncertainty", "peaks"]
