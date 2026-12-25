"""Example data for the FRC tool: one band-limited object, independent noise per frame.

``make_demo`` writes ``frc_demo.tif``: a stack whose object carries no detail
above the 0.15 cut-off, so the FRC crossing must sit near ``1 / 0.15`` px (see
:mod:`chisurf.plugins.microscopy.demo_stack`). *Load example* opens the stack
and measures, the way a dropped file is handled.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chisurf.plugins.microscopy import demo_stack

STEM = "frc_demo"
#: The spatial frequency the object is band-limited to (cycles/px).
CUTOFF = 0.15
#: The generator's parameters: the cached stack is this, seeded.
DEMO: dict[str, Any] = {"cutoff": CUTOFF, "seed": 3, "object_seed": 1}


def demo_folder() -> Path:
    """The settings-owned demonstration folder of the FRC tool."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "img_frc"


def make_demo(folder: Path | None = None, *, overwrite: bool = False) -> Path:
    """Write (or reuse) the band-limited stack."""
    folder = demo_folder() if folder is None else Path(folder)
    path = folder / f"{STEM}.tif"
    if overwrite or not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        demo_stack.write_tif(path, demo_stack.frc_stack(**DEMO))
    return path


def load_into(app) -> Path:
    """Load the example, then measure (loading alone does not measure)."""
    path = make_demo()
    app.model.open_path(str(path))
    app.job.then(app.model.measure)
    return path
