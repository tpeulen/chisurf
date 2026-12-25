"""The structural potentials run on IMP.bff alone, in a process that has only the declared builds."""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from chisurf.core.structure.potential import kernels

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def chain():
    """Two C-alpha/C-beta residues 5 Angstrom apart, 100 Angstrom from a third one."""
    x = np.array([0.0, 5.0, 100.0])
    xyz = np.zeros((3, 3))
    xyz[:, 0] = x
    lookup = np.tile(np.arange(3, dtype=np.int32)[:, None], (1, 7))
    distances = np.abs(x[:, None] - x[None, :])
    return xyz, lookup, distances


def test_contacts_sum_the_table_entry_of_every_pair_within_the_cutoff(chain):
    xyz, lookup, distances = chain
    table = np.arange(9.0).reshape(3, 3)
    count, energy = kernels.contact_energy(lookup, np.array([1, 2, 0]), distances, xyz, table)
    assert (count, energy) == (1, table[1, 2])


def test_a_go_pair_is_at_the_well_bottom_up_to_its_native_distance_and_rises_beyond(chain):
    _, _, distances = chain
    depths, native = kernels.go_matrices(distances, 1.0, 0.1, 6.5)
    assert np.array_equal(native, distances)
    assert np.array_equal(depths, depths.T)
    factor = 17.0 / 55.0 + 1.0
    assert depths[0, 1] == pytest.approx(1.0 / (factor * 5.0))
    assert depths[0, 2] == pytest.approx(0.1 / (factor * 100.0))
    bottom = -depths[np.triu_indices(3, 1)].sum()
    for scale in (0.9, 1.0):
        assert kernels.go_energy(distances * scale, depths, native) == pytest.approx(bottom)
    s = 2.0 * (1.0 / 1.1) ** 6
    beyond = kernels.go_energy(distances * 1.1, depths, native)
    assert beyond == pytest.approx(bottom * (s - s * s / 4.0 - 0.00818), rel=1e-3)


def test_the_area_is_the_sphere_a_probe_can_reach(chain):
    xyz, lookup, distances = chain
    directions = kernels.sphere_points(500)
    assert np.allclose(np.linalg.norm(directions, axis=1), 1.0)
    sphere = 4.0 * math.pi * 2.5**2
    lone = kernels.accessible_area(xyz[2:], lookup[:1], distances[2:, 2:], directions)
    assert lone == pytest.approx(sphere)
    # a surface point counts as buried within radius + probe of the other site, here beyond a cap
    pair = kernels.accessible_area(xyz[:2], lookup[:2], distances[:2, :2] ** 2, directions)
    cos_cap = (5.0**2 + 2.5**2 - 3.5**2) / (2.0 * 5.0 * 2.5)
    assert pair == pytest.approx(2.0 * sphere * (1.0 + cos_cap) / 2.0, rel=5e-3)


def test_overlapping_spheres_cost_energy_and_separate_ones_do_not():
    apart = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]])
    close = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
    radii = np.array([1.7, 1.7])
    assert kernels.clash_energy(apart, radii) == 0.0
    assert kernels.clash_energy(close, radii) > 0.0
    assert kernels.clash_energy(close[:1], radii[:1]) == 0.0


def test_every_potential_is_importable_in_a_cold_process(tmp_path):
    """No package outside the declared builds is needed: nothing is on the path but ChiSurf."""
    code = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
from chisurf.core.structure.potential import potentials
assert not any(name.startswith('IMP.cgmol') for name in sys.modules)
print(potentials.__file__)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert str(ROOT) in result.stdout
