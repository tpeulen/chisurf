"""The example of the tools that map a photon stream pixel by pixel: a small simulated scan.

It is the first scan of the image browser's example (a PTU with line and frame markers), so the
steps of the imaging workflow and the single tools show the same image.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

#: The scan of the image browser's example that the pixel tools show.
SCAN = "scan_1.ptu"


def demo_folder() -> Path:
    """The folder of the image browser's example, which holds the scan."""
    from chisurf.plugins.tttr.tttr_image_browser.demo import demo_folder

    return demo_folder()


def make_demo(folder: str | Path | None = None, *, overwrite: bool = False) -> Path:
    """Write or reuse the simulated scans; returns the file the pixel tools show."""
    from chisurf.plugins.tttr.tttr_image_browser.demo import make_demo

    return make_demo(folder, overwrite=overwrite) / SCAN


def load_into(app: Any) -> Path:
    """Select the simulated scan and compute its maps; returns the file."""
    path = make_demo()
    app.model.open_path(str(path))
    app.model.run_maps()
    return path
