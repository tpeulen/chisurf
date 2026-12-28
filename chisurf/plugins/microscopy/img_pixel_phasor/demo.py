"""The example of the phasor maps: the simulated scan the pixel tools share."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chisurf.plugins.microscopy.imaging_emtk import pixel_demo
from chisurf.plugins.microscopy.img_pixel_mle.demo import irf_path

#: What the scan was simulated with.
DEMO = {"scan": pixel_demo.SCAN}


def demo_folder() -> Path:
    """The folder of the shared example."""
    return pixel_demo.demo_folder()


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write or reuse the scan; returns the photon file."""
    return pixel_demo.make_demo(folder, overwrite=overwrite)


def load_into(app: Any) -> Path:
    """Select the scan with its instrument response, so that the phasors are calibrated."""
    path = make_demo()
    app.model.open_path(str(path))
    app.model.commit_irf(str(irf_path(path.parent)))
    app.model.run_maps()
    return path


__all__ = ["DEMO", "demo_folder", "load_into", "make_demo"]
