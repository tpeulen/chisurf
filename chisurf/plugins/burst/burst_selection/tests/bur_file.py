"""A ``.bur`` file of a search, for the tests of what reads one."""

from __future__ import annotations

from pathlib import Path

from chisurf.core.datastore import store_from_rows
from chisurf.plugins.burst.burst_selection.api.selection import analyze_file
from chisurf.plugins.core.formats.fluorescence.burst import write_dataframe_to_bur


def write_bur_of(path: Path, settings, folder: Path) -> Path:
    """Search *path* and write its burst table as ``<folder>/<stem>.bur``."""
    result = analyze_file(path, settings=settings)
    target = Path(folder) / f"{Path(path).stem}.bur"
    write_dataframe_to_bur(store_from_rows(result.dataframes[str(path)]), target)
    return target
