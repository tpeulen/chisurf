"""A structure and a density map for the tests, from this repository alone.

Tests that read a downloaded copy out of the user's folder skipped wherever nobody had fetched it:
on every CI system, and unnoticed.
"""

from __future__ import annotations

import pathlib
import shutil

import numpy as np

#: The complete entry 148L, with its waters, its substrate and its helix records.
LYSOZYME = pathlib.Path(__file__).resolve().parents[2] / "quenching_estimator" / "test" / "148l.pdb"


def write_a_map(path: pathlib.Path, resolution: float = 9.0) -> pathlib.Path:
    """Write the density of 148L at *resolution* Å as an MRC file."""
    from chimol.analysis.molmap import simulate_map
    from chimol.io.mrc import write_mrc

    from chisurf.plugins.core.formats.structure import coordinates

    atoms = np.asarray(coordinates.read_coordinates(str(LYSOZYME))["xyz"], dtype=float)
    grid = simulate_map(atoms, resolution)
    return write_mrc(path, grid.values, grid.origin, float(grid.step[0]))


def fetched(settings: pathlib.Path) -> pathlib.Path:
    """A settings folder for ``CHISURF_SETTINGS_DIR`` in which ``fetch 148L`` finds its file."""
    folder = settings / "structures" / "chimol"
    folder.mkdir(parents=True)
    shutil.copyfile(LYSOZYME, folder / "chimol_pdb_148l.pdb")
    return settings
