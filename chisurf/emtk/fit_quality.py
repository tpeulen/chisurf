"""How the program states a fit's reduced χ²: the number, or that nothing has been fitted yet.

A new analysis evaluates its model once, so that the curve is on screen. The start values of a model
with many parameters can lie so far from the data that χ²ᵣ is 1e10: read as a result, that number is
wrong, and as a start value it says nothing. A start near the data keeps its number, which guides an
adjustment by hand.
"""

from __future__ import annotations

import math
from typing import Any

__all__ = ["FAR_START", "is_fitted", "start_is_far"]

#: From this reduced χ² on, parameters that no fit has reached are only called *not fitted yet*.
FAR_START = 1e3


def is_fitted(fit: Any) -> bool:
    """Whether a run has left its result on *fit* (its own run, or a joint one it is a member of)."""
    return bool(getattr(fit, "results", None)) or getattr(fit, "_last_chi2r", None) is not None


def start_is_far(chi2r: float | None, fitted: bool) -> bool:
    """Whether χ²ᵣ is only that of start values far from the data: *not fitted yet* is shown instead."""
    if fitted or chi2r is None:
        return False
    return not math.isfinite(chi2r) or chi2r >= FAR_START
