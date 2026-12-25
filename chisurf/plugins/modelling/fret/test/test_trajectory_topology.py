"""The trajectory helpers of the pair selection read the core Topology (a chain has no ``residues`` there)."""

from pathlib import Path

import numpy as np

from chisurf.core.structure import trajectory_data as md
from chisurf.plugins.modelling.fret.core.trajectory import (
    build_atom_pairs,
    build_sites,
    compute_efficiencies,
    compute_efficiencies_per_pair_r0,
    get_chain,
    rmsd_matrix,
)

REPO = next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
TOP = REPO / "test/data/atomic_coordinates/trajectory/hgbp1/topol.pdb"


def test_build_sites_on_the_core_topology():
    traj = md.load(str(TOP))
    assert get_chain(traj.topology, "A") is not None
    sites = build_sites(traj, "A", [35, 36, 37], "CB", "CA")
    assert [s.resseq for s in sites] == [35, 36, 37]
    assert all(s.atom_name in ("CB", "CA") and s.chain_id == "A" for s in sites)
    assert traj.topology.atom(sites[0].atom_index).name == sites[0].atom_name


def test_distances_and_rmsd_are_in_angstroms():
    """Neighbouring C-alpha atoms are 3.8 A apart, so E = 1/2 for R0 = 3.8 A.

    Coordinates are read in angstroms; three functions still multiplied by the
    ten of the former nanometres, which made every efficiency practically zero.
    """
    traj = md.load(str(TOP))
    pairs, _ = build_atom_pairs(build_sites(traj, "A", [35, 36], "CA"))
    np.testing.assert_allclose(compute_efficiencies(traj, pairs, 3.8), 0.5, atol=0.05)
    np.testing.assert_allclose(
        compute_efficiencies_per_pair_r0(traj, pairs, np.array([3.8])), 0.5, atol=0.05
    )

    # Swollen by 10 % about its centre, a molecule differs by a tenth of its radius of gyration.
    centred = traj.xyz[0] - traj.xyz[0].mean(axis=0)
    gyration = np.sqrt((centred**2).sum(axis=1).mean())
    two = md.Trajectory(np.stack([centred, 1.1 * centred]), traj.topology)
    rmsd = rmsd_matrix(two)
    np.testing.assert_allclose(rmsd[0, 1], 0.1 * gyration, rtol=1e-3)
    assert 2.0 < rmsd[0, 1] < 6.0  # hGBP1: a gyration radius of 2 to 6 nm
