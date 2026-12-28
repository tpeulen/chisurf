"""Photons of a channel and the excitation-window check, for the window and the command line.

Kept apart from ``cli.py``: that module needs ``click``, which the web page does not ship.
"""

from typing import Any

import numpy as np
from tttrlib import micro_time_mask

from chisurf.core.fluorescence.excitation import gate_check, gate_setup, windows_preflight

#: A mean rate (1/s) that no measurement has: with a dead time of 20 to 80 ns a photon detector is
#: saturated there. It comes from a file read as another type, or from a wrong clock.
HIGHEST_RATE = 1e7


def reading_of(setup: dict[str, Any] | None) -> tuple[dict[str, Any], float | None]:
    """How *setup* wants its files read: the keywords of ``open_tttr`` (file type, linearisation,
    shifts) and the macro-time clock in s that replaces the file's, or ``None``."""
    from chisurf.core.data_io.detector_setups import setup_lut_open_kwargs

    if not setup:
        return {}, None
    timing = setup.get("tttr_reading") or {}
    routine = timing.get("file_type")
    clock = None
    if timing.get("override_timing") and float(timing.get("macro_time_resolution", 0) or 0) > 0:
        clock = float(timing["macro_time_resolution"]) * 1e-9
    routine = None if routine in (None, "", "auto", "Auto") else routine
    return {"routine": routine, **setup_lut_open_kwargs(setup)}, clock


def measurement_time(tttr: Any, clock: float | None = None) -> float:
    """The time in s from the first to the last photon.

    Not from zero: a part of a longer measurement keeps the times of the whole.
    """
    macro = tttr.macro_times
    if not len(macro):
        return 0.0
    resolution = tttr.header.macro_time_resolution if clock is None else clock
    return float((int(macro[-1]) - int(macro[0])) * resolution)


def rate_message(rates: dict[str, float]) -> str:
    """A line on count rates that no detector reaches, or ``""``."""
    too_high = [name for name, rate in rates.items() if rate > HIGHEST_RATE]
    if not too_high:
        return ""
    return (
        f"More than {HIGHEST_RATE / 1e6:.0f} MHz in {', '.join(too_high)}: "
        "check the file type of the setup."
    )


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
