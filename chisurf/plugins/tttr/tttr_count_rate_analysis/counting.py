"""Photons of a channel and the excitation-window check, for the window and the command line.

Kept apart from ``cli.py``: that module needs ``click``, which the web page does not ship.
"""

from typing import Any

import numpy as np
from tttrlib import micro_time_mask

from chisurf.core.fluorescence.excitation import gate_check, gate_setup, windows_preflight


def count_photons(micro: np.ndarray, info: dict[str, Any]) -> int:
    """Photons of a channel entry: micro times inside its gate and its window (both half-open
    ``[start, stop)``; ``None`` keeps every photon)."""
    gate, window = info.get("micro_time_range"), info.get("window_range")
    keep = micro_time_mask(micro, [gate] if gate else None)
    keep &= micro_time_mask(micro, [window] if window else None)
    return int(np.count_nonzero(keep))


def window_check(tttr: Any, setup: dict[str, Any] | None):
    """The excitation-window pre-flight of the count rates (``None``: nothing to say).

    The counts apply the windows and gates as channels of the data, so they are checked that way
    (:func:`~chisurf.core.fluorescence.excitation.gate_setup`: no channel width); an open window
    (``all: None``) counts every photon and has nothing to check, and a setup without range
    windows is checked for its gates only.
    """
    windows = {
        str(k): v
        for k, v in ((setup or {}).get("windows") or {}).items()
        if isinstance(v, (list, tuple)) and len(v) == 2 and None not in v
    }
    if not windows:
        return gate_check(tttr, setup)
    try:
        return windows_preflight(tttr, setup={**(setup or {}), "windows": windows})
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        return None
