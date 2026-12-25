"""What the emtk burst-MLE windows show of the per-burst lifetimes, read from the rows the batch computed.

The engine owns the fit. This module turns the rows of the last batch run (``MleViewModel.burst_results``) into the
lifetime series of the Lifetime table. With no batch run each function returns an empty result and the windows
draw an empty-state message: nothing is ever invented.

GUI-free and engine-free: plain rows in, arrays out, so the tests can feed literal rows.
"""

from __future__ import annotations

import re

import numpy as np

_TAU_COLUMN = re.compile(r"^Tau(?: S(?P<state>\d+))? \((?P<colour>.+)\)$")
_REJECT_KEY = re.compile(r"^Fit rejected(?: S(?P<state>\d+))? \((?P<colour>.+)\)$")


def burst_lifetimes(rows: list[dict] | None) -> dict[str, np.ndarray]:
    """Per-burst lifetimes by series from the rows of the last batch run.

    The key is the detection colour (``"G|G"``) or, in the segment-level analysis, ``"S0 G|G"``. Only finite
    values are kept; a column nobody filled is left out.
    """
    series: dict[str, list[float]] = {}
    for row in rows or []:
        for column, value in row.items():
            match = _TAU_COLUMN.match(str(column))
            if match is None:
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if not np.isfinite(number):
                continue
            key = (
                match["colour"]
                if match["state"] is None
                else f"S{match['state']} {match['colour']}"
            )
            series.setdefault(key, []).append(number)
    # Sorted by series: the batch rows arrive in worker order; the plot must not depend on it.
    return {
        key: np.asarray(values, dtype=np.float64)
        for key, values in sorted(series.items())
        if values
    }


def rejected_fits(rows: list[dict] | None) -> dict[str, dict[int, int]]:
    """Per series, how many bursts' fits were rejected and why: ``{series: {reason: count}}``
    (the reasons of ``_mp_worker.REJECT_REASONS``; series named as :func:`burst_lifetimes`)."""
    out: dict[str, dict[int, int]] = {}
    for row in rows or []:
        for column, value in row.items():
            match = _REJECT_KEY.match(str(column))
            if match is None:
                continue
            try:
                reason = int(value)
            except (TypeError, ValueError):
                continue
            key = (
                match["colour"]
                if match["state"] is None
                else f"S{match['state']} {match['colour']}"
            )
            counts = out.setdefault(key, {})
            if reason:
                counts[reason] = counts.get(reason, 0) + 1
    return out
