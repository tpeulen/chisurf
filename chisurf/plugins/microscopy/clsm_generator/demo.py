"""Input maps for the scan simulator with a known answer.

A 32 x 32 brightness map (a disc twice as bright as its surroundings) and one lifetime map per
detector: the left half decays with 1.5 ns, the right half with 3.5 ns. Nothing here is a measurement.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

SIZE = 32
LIFETIMES_NS = (1.5, 3.5)


def make_maps(folder: Path | None = None) -> tuple[Path, Path]:
    """Write ``brightness.npy`` and ``lifetime_ns.npy``; return both paths."""
    from chisurf.core.settings.path_utils import get_path

    folder = get_path("settings") / "demos" / "clsm_generator" if folder is None else Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[:SIZE, :SIZE] - (SIZE - 1) / 2
    brightness = np.where(np.hypot(x, y) < SIZE / 4, 1.0, 0.5)
    lifetime = np.where(x < 0, *LIFETIMES_NS)
    paths = folder / "brightness.npy", folder / "lifetime_ns.npy"
    np.save(paths[0], brightness)
    np.save(paths[1], lifetime)
    return paths


def _add(path: Path, note: str) -> dict:
    from chisurf.core.plugin.workspace_input import register_result

    dataset = register_result(str(path), kind="setup", name=path.stem)
    return {"datasets": [dataset.unique_identifier], "note": note}


def intensity() -> dict:
    """Add the brightness map to the workspace (*Load example* of the intensity input)."""
    return _add(make_maps()[0], "Example: a disc twice as bright as its surroundings, 32 x 32.")


def lifetimes() -> dict:
    """Add the lifetime map to the workspace (*Load example* of the lifetime input)."""
    return _add(make_maps()[1], "Example: 1.5 ns in the left half, 3.5 ns in the right half.")
