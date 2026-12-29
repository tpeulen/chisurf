"""Qt-free plot accessors for the DEER models (referenced from ``*.view.json``).

Each accessor takes a fit (or fit group) and returns plain arrays the GUI plot
widgets consume; no Qt imports here.
"""

from __future__ import annotations

import numpy as np


def _model(fit_group):
    """Return the selected fit's model, or ``None``."""
    fit = getattr(fit_group, "selected_fit", fit_group)
    return getattr(fit, "model", None)


def get_deer_distance_distribution(fit_group, **kwargs):
    """Return ``(P, r)`` — distribution density and distance axis (Å).

    The distribution plot consumes accessors as ``(y, x)``, so the density is
    returned first and the distance axis (Å) second.
    """
    model = _model(fit_group)
    r = getattr(model, "_r", None)
    p = getattr(model, "_p_r", None)
    if r is None or p is None:
        return np.zeros(0), np.zeros(0)
    return np.asarray(p, dtype=float), np.asarray(r, dtype=float)
