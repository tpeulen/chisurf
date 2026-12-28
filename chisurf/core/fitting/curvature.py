"""From the derivatives of the residuals to the covariance of the parameters the data determine."""

from __future__ import annotations

import numpy as np

#: A combination of parameters counts as undetermined when it moves the residuals less than this
#: fraction of what the parameters move them one by one. Finite differences are good to 1e-8.
UNDETERMINED = 1.0e-6
#: Share (squared) of an undetermined combination from which a parameter belongs to it.
_PART_OF_IT = 1.0e-8


def covariance_from_jacobian(jacobian) -> tuple[np.ndarray, list[int]]:
    """``(J'J)^-1`` over the parameters that the data determine.

    A parameter without effect on the residuals has no error bar, and neither has one whose
    effect others compensate (amplitude and time shift of an exponential tail). A pseudo-inverse
    gives these the smallest error bars of all: it takes the undetermined combination for known.
    The columns are scaled to unit length first, for a photon number of 1e5 beside a scatter
    fraction of 1e-3 is a difference of units, not of what the data say.

    Parameters
    ----------
    jacobian : array_like
        ``d(weighted residuals)/d(parameter)``, one row per parameter.

    Returns
    -------
    covariance : numpy.ndarray
        Covariance of the determined parameters.
    used : list of int
        Their rows in *jacobian*.
    """
    rows = np.atleast_2d(np.asarray(jacobian, dtype=float))
    length = np.sqrt(np.sum(rows**2, axis=1))
    moving = np.flatnonzero(np.isfinite(length) & (length > 0.0))
    if not moving.size:
        return np.zeros((0, 0)), []
    length = length[moving]
    u, s, _ = np.linalg.svd(rows[moving] / length[:, None], full_matrices=False)
    kept = s > UNDETERMINED * s[0]
    u, s = u[:, kept], s[kept]
    determined = 1.0 - np.sum(u**2, axis=1) < _PART_OF_IT
    u, length = u[determined] / s, length[determined]
    return (u @ u.T) / np.outer(length, length), moving[determined].tolist()


def is_well_conditioned(covariance) -> bool:
    """Whether a covariance describes parameters that the data determine one by one."""
    sd = np.sqrt(np.diag(covariance))
    if not np.all(np.isfinite(sd)) or not np.all(sd > 0.0):
        return False
    correlation = covariance / np.outer(sd, sd)
    try:
        smallest = np.linalg.eigvalsh(correlation)[0]
    except np.linalg.LinAlgError:
        return False
    return bool(smallest > UNDETERMINED)
