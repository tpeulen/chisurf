"""Example maps for the CLSM generator: a cell-like disc with two regions of different lifetime."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from chisurf.plugins.demo_cache import cache_folder, is_current, record

#: What the maps show; lifetimes in ns.
DEMO = {"pixels": 32, "outer_ns": 3.5, "inner_ns": 1.5}
INTENSITY, LIFETIME = "clsm_example_intensity.npy", "clsm_example_lifetime.npy"


def example_maps() -> tuple[np.ndarray, np.ndarray]:
    """Relative brightness, and the lifetime (ns) of a disc with a small quenched spot in it."""
    n = int(DEMO["pixels"])
    y, x = np.mgrid[:n, :n]
    disc = np.hypot(x - n / 2, y - n / 2) < 0.42 * n
    spot = np.hypot(x - 0.62 * n, y - 0.4 * n) < 0.14 * n
    intensity = np.where(spot, 1.0, np.where(disc, 0.5, 0.0))
    lifetime = np.where(spot, DEMO["inner_ns"], DEMO["outer_ns"])
    return intensity, lifetime


def example_files() -> tuple[Path, Path]:
    """The two maps as files of the settings folder (written once)."""
    folder = cache_folder("clsm_generator")
    names = (INTENSITY, LIFETIME)
    if not is_current(folder, names, DEMO):
        folder.mkdir(parents=True, exist_ok=True)
        for name, values in zip(names, example_maps()):
            np.save(folder / name, values)
        record(folder, names, DEMO)
    return folder / INTENSITY, folder / LIFETIME
