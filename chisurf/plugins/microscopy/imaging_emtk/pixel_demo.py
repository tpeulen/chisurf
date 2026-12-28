"""The example of the tools that map a photon stream pixel by pixel: a small simulated scan.

It is the first scan of the image browser's example (a PTU with line and frame markers), so the
steps of the imaging workflow and the single tools show the same image.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def load_into(app: Any) -> Path:
    """Select the simulated scan and compute its maps; returns the file."""
    from chisurf.plugins.tttr.tttr_image_browser.demo import make_demo

    path = make_demo() / "scan_1.ptu"
    app.model.open_path(str(path))
    app.model.run_maps()
    return path
