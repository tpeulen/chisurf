"""``BasicAV.points`` sit on IMP.bff's voxel centres.

IMP.bff's lattice is fixed in space, so the attachment point is generally not
on a voxel centre. ``update_points`` rebuilt the grid origin from the
attachment point and so moved the whole cloud by up to half a voxel (0.37 A at
0.8 A grid, 2026-12-16); it now takes IMP.bff's own grid origin.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

PDB = pathlib.Path(__file__).resolve().parents[1] / "data/atomic_coordinates/pdb_files/148l.pdb"


def weighted_mean(points):
    return (points[:, :3] * points[:, 3:4]).sum(0) / points[:, 3].sum()


@pytest.mark.parametrize("residue", [27, 95])
def test_points_are_imp_bff_points(residue):
    pytest.importorskip("IMP.bff")
    from chisurf.core.structure import Structure
    from chisurf.core.structure.av import BasicAV

    av = BasicAV(
        Structure(filename=str(PDB)),
        residue_seq_number=residue,
        atom_name="CA",
        linker_length=20.5,
        linker_width=1.5,
        radius1=3.5,
        simulation_type="AV1",
    )
    reference = np.asarray(av._upstream_av.get_points(), dtype=float).reshape(-1, 4)
    reference = reference[reference[:, 3] > 0]
    assert av.n_points == len(reference)
    np.testing.assert_allclose(weighted_mean(av.points), weighted_mean(reference), atol=1e-6)
