"""Error bars from repeated measurements of a curve whose neighbouring points vary together.

The covariance of a least-squares fit, :math:`(J^T J)^{-1}` with the Jacobian *J* of the weighted
residuals, holds for independent points. The points of a correlation curve are not: one slow
fluctuation of the measurement moves many lags at once (Wohland, Rigler & Vogel, Biophys. J. 80,
2987, 2001). For data that carry the *n* curves :math:`y_k` they are the mean of, the scatter of
these curves takes the place of the assumption. Each curve moves the estimate by
:math:`(J^T J)^{-1} s_k` with :math:`s_k = J^T W (y_k - \\bar y)`, so that

.. math:: C = (J^T J)^{-1} \\Big[ \\sum_k s_k s_k^T / (n (n - 1)) \\Big] (J^T J)^{-1}

which is the covariance of the mean of *n* separate estimates (the "sandwich" covariance).
"""

from __future__ import annotations

import typing

import numpy as np

#: With fewer curves their scatter says less about the errors than the assumption does.
MIN_REPEATS = 5


def repeats_of(data) -> np.ndarray | None:
    """The curves *data* are the mean of, one row each; ``None`` when unknown or too few."""
    rows = (getattr(data, "meta_data", None) or {}).get("repeats")
    if rows is None:
        return None
    try:
        curves = np.asarray(rows, dtype=float)
    except (TypeError, ValueError):
        return None
    if curves.ndim != 2 or len(curves) < MIN_REPEATS or curves.shape[1] != len(data.y):
        return None
    return curves if np.all(np.isfinite(curves)) else None


def points_vary_together(data) -> bool:
    """Whether *data* are a curve whose points are known not to be independent."""
    return bool((getattr(data, "meta_data", None) or {}).get("points_vary_together"))


def _parts(fit, model) -> list:
    """The fits whose residuals the objective of *model* stacks, in their order."""
    parts = list(getattr(model, "fits", None) or ())
    return parts or [getattr(model, "fit", None) or fit]


def covariance_from_repeats(
    fit, model, covariance: np.ndarray, used: typing.Sequence[int]
) -> np.ndarray:
    """*covariance* with the measured scatter of the data that carry their repeats.

    Parameters
    ----------
    fit, model : Fit, Model
        The fit and the model the covariance is over.
    covariance : numpy.ndarray
        ``(J'J)^-1`` over the parameters *used*.
    used : sequence of int
        Their indices among the free parameters of *model*.

    Returns
    -------
    numpy.ndarray
        The covariance as it was when no data of the fit carry repeats.
    """
    parts = _parts(fit, model)
    curves = [repeats_of(getattr(part, "data", None)) for part in parts]
    if not len(used) or all(c is None for c in curves):
        return covariance
    from chisurf.core.fitting.fit import approx_grad
    from chisurf.core.models.model import PERTURBATION_LOCK

    with PERTURBATION_LOCK:
        _, jacobian = approx_grad(np.array(model.parameter_values), fit, model=model)
    jacobian = np.asarray(jacobian, dtype=float)[list(used)]
    windows = [(int(part.xmin), int(part.xmax)) for part in parts]
    if jacobian.shape[1] != sum(stop - start for start, stop in windows):
        return covariance
    scatter = np.zeros((len(used), len(used)))
    first = 0
    for part, repeats, (start, stop) in zip(parts, curves, windows):
        rows = jacobian[:, first : first + stop - start]
        first += stop - start
        if repeats is None:
            scatter += rows @ rows.T
            continue
        weights = 1.0 / np.asarray(part.data.ey, dtype=float)[start:stop]
        mask = getattr(part, "mask", None)
        if mask is not None and np.size(mask) == len(part.data.y):
            weights = weights * np.asarray(mask, dtype=float).ravel()[start:stop]
        n = len(repeats)
        s = rows @ (weights * (repeats - repeats.mean(axis=0))[:, start:stop]).T
        scatter += s @ s.T / (n * (n - 1))
    return covariance @ scatter @ covariance
