"""The example of the mean micro-time maps: the simulated scan the pixel tools share."""

from __future__ import annotations

from pathlib import Path

from chisurf.plugins.microscopy.imaging_emtk import pixel_demo
from chisurf.plugins.microscopy.imaging_emtk.pixel_demo import load_into

#: The scan, one of the image browser's example.
DEMO = {"scan": pixel_demo.SCAN}


def demo_folder() -> Path:
    """The folder of the shared example."""
    return pixel_demo.demo_folder()


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write or reuse the scan; returns the photon file."""
    return pixel_demo.make_demo(folder, overwrite=overwrite)


__all__ = ["DEMO", "demo_folder", "load_into", "make_demo"]
