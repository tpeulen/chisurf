"""The example of the tools that map a photon stream pixel by pixel: a small simulated scan.

It is the scan of the pixel-wise lifetime fit, a PTU with line and frame markers: the left half of the
image decays with 1.5 ns, the right half with 3.5 ns. A map of the mean arrival time and a phasor plot
therefore have a known answer, and the single tools show the same image.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chisurf.plugins.microscopy.img_pixel_mle import demo as _scan

#: What the scan was simulated with; lifetimes in ns.
SCAN = {key: _scan.DEMO[key] for key in ("tau_left_ns", "tau_right_ns", "n_pixel", "n_frames")}


def demo_folder() -> Path:
    """The folder that holds the scan and its instrument response."""
    return _scan.demo_folder()


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write or reuse the simulated scan; returns the photon file."""
    return Path(_scan.make_demo(Path(folder) if folder else None, overwrite=overwrite))


def load_into(app: Any) -> Path:
    """Select the simulated scan and compute its maps; returns the file."""
    path = make_demo()
    app.model.open_path(str(path))
    app.model.run_maps()
    return path
