"""Constant light on two detectors, recorded with a time-to-amplitude converter of unequal bins.

The photons arrive at random times, so an ideal converter would count the same number in every
micro-time bin. The bins of this one differ in width by a few per cent, in a pattern of its own for
each detector, and its range ends before the first and the last bins -- what the tool measures and
corrects. Nothing here is a measurement; the file is byte-identical on every run, and its JSON
sidecar records ``DEMO`` while a checksum sidecar rejects partial or modified cached data.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from chisurf.plugins.tttr import demo_lib

STEM = "lut_demo.spc"
#: The generator parameters of this plugin's stream, recorded beside the file.
DEMO: dict[str, Any] = {
    "version": 2,
    "seed": 20261229,
    "filename": STEM,
    "file_type": "SPC-130",
    "photons": 4_000_000,
    "count_rate_hz": 100_000.0,
    "macro_resolution_s": 12.5e-9,
    "n_micro": 1024,
    "micro_resolution_s": 12.5e-9 / 1024,
    "first_bin": 40,
    "last_bin": 985,
    "outer_width": 0.02,
    "width_modulation": 0.06,
    "width_period_bins": [310, 190],
}


def demo_folder() -> Path:
    """Return the settings-owned demonstration folder for this plugin."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "tttr_lut_tools"


def _cache_is_good(path: Path) -> bool:
    """Require matching parameters and the complete recorded photon file."""
    try:
        parameters = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        checksum = path.with_suffix(".sha256").read_text(encoding="ascii").split()
        data = path.read_bytes()
        return (
            parameters == DEMO
            and len(checksum) == 2
            and len(data) > 4
            and checksum == [str(len(data)), hashlib.sha256(data).hexdigest()]
        )
    except (OSError, ValueError):
        return False


def make_demo(folder: Path | None = None, *, overwrite: bool = False) -> Path:
    """Write or reuse the deterministic demonstration stream and its sidecars.

    Parameters
    ----------
    folder : pathlib.Path, optional
        Dedicated cache directory; defaults to :func:`demo_folder`.
    overwrite : bool, optional
        Regenerate even when the stored parameters and file checksum match.

    Returns
    -------
    pathlib.Path
        The demonstration stream file.
    """
    folder = demo_folder() if folder is None else Path(folder)
    path = folder / DEMO["filename"]
    if not overwrite and _cache_is_good(path):
        return path
    folder.mkdir(parents=True, exist_ok=True)
    macro, micro, routing = photon_stream(DEMO)
    demo_lib.write_spc(path, demo_lib.config(**DEMO), macro, micro, routing)
    path.with_suffix(".json").write_text(
        json.dumps(DEMO, sort_keys=True, indent=2), encoding="utf-8"
    )
    data = path.read_bytes()
    path.with_suffix(".sha256").write_text(
        f"{len(data)} {hashlib.sha256(data).hexdigest()}\n", encoding="ascii"
    )
    return path


def bin_widths(c: dict[str, Any] | None = None) -> np.ndarray:
    """The true relative bin widths, one row per detector.

    Outside the converter's range a bin catches a photon now and then (``outer_width``).
    """
    c = DEMO if c is None else c
    bins = np.arange(int(c["n_micro"]))
    widths = np.full((len(c["width_period_bins"]), bins.size), float(c["outer_width"]))
    lit = slice(int(c["first_bin"]), int(c["last_bin"]))
    for row, period in zip(widths, c["width_period_bins"], strict=True):
        row[lit] = 1.0 + float(c["width_modulation"]) * np.sin(2.0 * np.pi * bins[lit] / period)
    return widths


def photon_stream(c: dict[str, Any] | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simulate the stream: ``(macro_ticks, micro_bins, routing_channels)``."""
    c = DEMO if c is None else c
    rng = np.random.default_rng(int(c["seed"]))
    n = int(c["photons"])
    per_tick = float(c["count_rate_hz"]) * float(c["macro_resolution_s"])
    macro = np.cumsum(rng.geometric(per_tick, n)).astype(np.uint64)
    widths = bin_widths(c)
    channel = rng.integers(0, len(widths), n).astype(np.int8)
    micro = np.zeros(n, dtype=np.uint16)
    for number, row in enumerate(widths):
        seen = channel == number
        edges = np.cumsum(row) / row.sum()
        micro[seen] = np.searchsorted(edges, rng.random(int(seen.sum())), side="right")
    return macro, micro, channel
