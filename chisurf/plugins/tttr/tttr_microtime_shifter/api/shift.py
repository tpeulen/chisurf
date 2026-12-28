"""Pure micro-time shift logic (no GUI, no MMFDB)."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import tttrlib


def _load_tttr(path: str, filetype: str | None = None) -> tttrlib.TTTR:
    """Load a TTTR file: an object of the caller's own, which the shift rewrites in place.

    Parameters
    ----------
    path : str
        File path.
    filetype : str, optional
        Explicit file type for tttrlib; a file that names its own format is read as that.

    Returns
    -------
    tttrlib.TTTR
        Loaded TTTR object.

    """
    from chisurf.plugins.core.formats.staging import open_tttr

    return open_tttr(path, filetype, cache=False, apply_lut=False)


# The pure shift logic now lives in the core module so that both this plugin and
# the core reading seam (chisurf.plugins.core.formats.staging.open_tttr) share one code path.
# Re-exported here under the historic private names for backward compatibility.
from chisurf.plugins.core.formats.tttr_shift import (  # noqa: E402
    apply_shifts as _apply_shifts,
)
from chisurf.plugins.core.formats.tttr_shift import (
    compute_effective_shifts as _compute_effective_shifts,
)


def shift_file(
    path: str,
    *,
    global_shift: int = 0,
    channel_shifts: dict[int, int] | None = None,
    filetype: str | None = None,
    output_dir: str | None = None,
) -> tuple[str, dict[int, int]]:
    """Shift micro-times in a TTTR file and write the result.

    This is the pure API entry point.  No GUI or MMFDB imports.

    Parameters
    ----------
    path : str
        Input TTTR file path.
    global_shift : int
        Global shift applied to all routing channels.
    channel_shifts : dict, optional
        Per-channel shifts.
    filetype : str, optional
        Explicit tttrlib file type.
    output_dir : str, optional
        Output directory.  Defaults to the input file directory.

    Returns
    -------
    tuple of (str, dict)
        Output file path and the ``{channel: effective_shift}`` mapping.

    """
    from chisurf.plugins.core.formats.staging import save_tttr

    channel_shifts = channel_shifts or {}
    tt = _load_tttr(path, filetype=filetype)
    applied = _apply_shifts(tt, global_shift, channel_shifts)

    stem = Path(path).stem
    ext = Path(path).suffix
    out_dir = Path(output_dir) if output_dir else Path(path).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    out_path = str(out_dir / f"{stem}_shifted{ext}")

    temp_out = str(out_dir / f"save_{uuid.uuid4().hex}{ext}")
    try:
        save_tttr(tt, temp_out)
        os.replace(temp_out, out_path)  # an earlier result stays until the new one is complete
    finally:
        Path(temp_out).unlink(missing_ok=True)

    return out_path, applied


def load_file_metadata(path: str) -> dict[str, Any]:
    """Load metadata from a TTTR file (no shifts applied).

    Parameters
    ----------
    path : str
        TTTR file path.

    Returns
    -------
    dict
        Metadata dict with keys ``routing_channels``, ``n_mt``, ``n_photons``.

    """
    tt = _load_tttr(path)
    return {
        "routing_channels": sorted(int(c) for c in tt.get_used_routing_channels()),
        "n_mt": int(tt.header.get_effective_number_of_micro_time_channels()),
        "n_photons": int(len(tt)),
    }


def load_histogram(
    path: str | list[str],
    *,
    global_shift: int = 0,
    channel_shifts: dict[int, int] | None = None,
    filetype: str | None = None,
) -> dict[str, Any]:
    """Load shifted micro-time histogram data for GUI preview.

    Parameters
    ----------
    path : str or list of str
        TTTR file path(s).
    global_shift : int
        Global shift applied to all routing channels.
    channel_shifts : dict, optional
        Per-channel shifts.
    filetype : str, optional
        Explicit tttrlib file type.

    Returns
    -------
    dict
        Histogram payload with ``n_mt``, ``routing_channels``, and
        ``histograms`` keys.

    """
    paths = [path] if isinstance(path, str) else list(path)
    channel_shifts = channel_shifts or {}

    total_histograms: dict[str, np.ndarray] = {}
    n_mt = 0
    all_used = set()

    for p in paths:
        try:
            tt = _load_tttr(p, filetype=filetype)
            file_n_mt = int(tt.header.get_effective_number_of_micro_time_channels())
            if n_mt == 0:
                n_mt = file_n_mt
            elif n_mt != file_n_mt:
                continue

            routing = tt.routing_channels
            micro_times = tt.micro_times
            used = set(int(c) for c in routing)
            all_used.update(used)

            for ch in used:
                mask = routing == ch
                if not np.any(mask):
                    continue
                effective = (global_shift + int(channel_shifts.get(ch, 0))) % n_mt
                shifted = (micro_times[mask] + effective) % n_mt
                hist = np.bincount(shifted, minlength=n_mt)

                ch_str = str(ch)
                if ch_str in total_histograms:
                    total_histograms[ch_str] += hist
                else:
                    total_histograms[ch_str] = hist
        except Exception:
            continue

    histograms_serialized = {k: [int(v) for v in arr] for k, arr in total_histograms.items()}

    return {
        "n_mt": n_mt,
        "routing_channels": sorted(list(all_used)),
        "histograms": histograms_serialized,
    }
