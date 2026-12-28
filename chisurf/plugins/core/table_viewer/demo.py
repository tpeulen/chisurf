"""A small table to try the viewer on: the bursts of a made-up measurement."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

STEM = "example_bursts.csv"
#: What the table is made with: every third burst belongs to the second species.
DEMO: dict[str, Any] = {
    "seed": 20261228,
    "bursts": 60,
    "proximity_ratio": (0.3, 0.8),
    "photons_per_ms": 40.0,
}


def demo_folder() -> Path:
    """The folder of the example table in the settings."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "table_viewer"


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write the table into *folder*, once, and return its path.

    One row per burst: its number, duration in ms, the photons in both channels and the
    proximity ratio ``red / (green + red)``. Two species, at 0.3 and 0.8.
    """
    path = (demo_folder() if folder is None else Path(folder)) / STEM
    if path.is_file() and not overwrite:
        return path
    rng, n = np.random.default_rng(DEMO["seed"]), DEMO["bursts"]
    duration = rng.gamma(4.0, 0.5, n)
    photons = rng.poisson(DEMO["photons_per_ms"] * duration) + 20
    low, high = DEMO["proximity_ratio"]
    red = rng.binomial(photons, np.where(np.arange(n) % 3 == 0, high, low))
    lines = ["burst,duration_ms,green,red,proximity_ratio"]
    for i in range(n):
        lines.append(
            f"{i + 1},{duration[i]:.3f},{photons[i] - red[i]},{red[i]},{red[i] / photons[i]:.3f}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
