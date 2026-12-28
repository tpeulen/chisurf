"""A small table to try the viewer on: the bursts of a made-up measurement."""

from __future__ import annotations

from pathlib import Path

import numpy as np

STEM = "example_bursts.csv"


def example_table(folder: str | Path | None = None) -> Path:
    """Write the table into *folder*, once, and return its path.

    One row per burst: its number, duration in ms, the photons in both channels and the
    proximity ratio ``red / (green + red)``. Two species, at 0.3 and 0.8.
    """
    if folder is None:
        from chisurf.core.settings import get_path

        folder = get_path("settings") / "demos" / "table_viewer"
    path = Path(folder) / STEM
    if path.is_file():
        return path
    rng = np.random.default_rng(20261228)
    duration = rng.gamma(4.0, 0.5, 60)
    photons = rng.poisson(40.0 * duration) + 20
    red = rng.binomial(photons, np.where(np.arange(60) % 3 == 0, 0.8, 0.3))
    lines = ["burst,duration_ms,green,red,proximity_ratio"]
    for i in range(60):
        lines.append(
            f"{i + 1},{duration[i]:.3f},{photons[i] - red[i]},{red[i]},{red[i] / photons[i]:.3f}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
