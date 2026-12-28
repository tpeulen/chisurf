"""Every field of a labelling plan reaches the accessible volumes of the FRET tools.

The FRET tools read a list of fields of their own until 2026-12-28: linker,
radii, grid and allowed sphere. A plan with a contact volume gave the distances
of the plan without it, 2.2 A off on this structure, while ChiMOL and IMP.bff
applied it. Each test here changes one field and compares with IMP.bff's own
volume for the position, so a tool that drops the field fails.
"""

from __future__ import annotations

import json
import logging
import pathlib

import numpy as np
import pytest

from ..core import av as fret_av
from ..core import distance, distributions, evaluate, screening, trajectory

PDB = str(
    pathlib.Path(__file__).resolve().parents[5]
    / "test"
    / "data"
    / "atomic_coordinates"
    / "pdb_files"
    / "148l.pdb"
)
R0 = 52.0
PAIR = {
    "position1_name": "D",
    "position2_name": "A",
    "distance_type": "RDAMeanE",
    "Forster_radius": R0,
    "distance": 50.0,
    "error_pos": 2.0,
    "error_neg": 2.0,
}
CONTACT = {"contact_volume_thickness": 3.0, "contact_volume_trapped_fraction": 0.6}


def plan(**fields):
    site = {
        "chain_identifier": "E",
        "atom_name": "CB",
        "linker_length": 20.0,
        "linker_width": 4.5,
        "radius1": 3.5,
        "simulation_type": "AV1",
        **fields,
    }
    return {
        "D": dict(site, residue_seq_number=44),
        "A": dict(site, residue_seq_number=150),
    }


def exact(p, q):
    """<R_DA>_E over all pairs of two clouds, by numpy."""
    total = 0.0
    for i in range(0, len(p), 500):
        r = np.linalg.norm(p[i : i + 500, None, :3] - q[None, :, :3], axis=2)
        total += (p[i : i + 500, 3, None] * q[None, :, 3] / (1.0 + (r / R0) ** 6)).sum()
    efficiency = total / (p[:, 3].sum() * q[:, 3].sum())
    return R0 * (1.0 / efficiency - 1.0) ** (1.0 / 6.0)


def imp_bff(positions):
    """IMP.bff's volumes, position by position."""
    import IMP.bff

    step = IMP.bff.AV_DEFAULT_SIMULATION_GRID_RESOLUTION
    return {
        name: np.asarray(
            IMP.bff.get_av_from_structure(
                PDB, json.dumps(position), position.get("simulation_grid_resolution", step)
            ).points,
            dtype=float,
        ).reshape(-1, 4)
        for name, position in positions.items()
    }


def test_the_contact_volume_changes_the_distance():
    plain = fret_av.compute_avs_for_structure(plan(), PDB)
    contact = fret_av.compute_avs_for_structure(plan(**CONTACT), PDB)
    before = distance.mean_fret_distance(plain["D"], plain["A"], R0)
    after = distance.mean_fret_distance(contact["D"], contact["A"], R0)
    # numpy, over all pairs: 52.66 and 50.48 A; 50000 sampled pairs are good to about 0.1 A
    assert before == pytest.approx(exact(plain["D"].points, plain["A"].points), abs=0.2)
    assert after == pytest.approx(exact(contact["D"].points, contact["A"].points), abs=0.2)
    assert before - after == pytest.approx(2.18, abs=0.3)


@pytest.mark.parametrize(
    "fields",
    [
        CONTACT,
        {"link_search": "fps"},
        {"radius_scale": 1.0},
        {"radii_source": "olga"},
        {"strip_mask": "chain E and resid 40 to 48 and not name CA CB"},
        {"chain_weighting": True},
        {"allowed_sphere_radius": 5.0},
        {"simulation_grid_resolution": 1.5},
        {"simulation_type": "AV3"},
    ],
    ids=lambda fields: next(iter(fields)),
)
def test_each_field_reaches_the_volume(fields):
    positions = plan(**fields)
    if fields.get("simulation_type") == "AV3":
        for position in positions.values():
            del position["radius1"]  # an AV3 without radii has FPS's three
    plain = fret_av.compute_avs_for_structure(plan(), PDB)["D"].points
    points = fret_av.compute_avs_for_structure(positions, PDB)
    for name, expected in imp_bff(positions).items():
        np.testing.assert_array_equal(points[name].points, expected)
    changed = points["D"].points
    assert changed.shape != plain.shape or not np.array_equal(changed, plain)


def test_every_tool_applies_the_contact_volume(tmp_path):
    """Distributions, screening, evaluation of a structure and of a trajectory."""
    from chisurf.core.structure import trajectory_data as md

    from ..evaluators import DistanceEvaluator

    clouds = imp_bff(plan(**CONTACT))
    expected = exact(clouds["D"], clouds["A"])
    without = imp_bff(plan())
    # the tolerances below tell them apart
    assert exact(without["D"], without["A"]) - expected > 1.5

    def tools(positions):
        yield (
            "screening",
            screening.score_single_structure(
                PDB, positions, {"DA": PAIR}, tf_type="direct"
            ).model_distances["DA"],
        )
        evaluator = DistanceEvaluator("DA", "D", "A", distance_type="RDAMeanE", forster_radius=R0)
        yield "structure", evaluate.evaluate_structure(PDB, positions, [evaluator])["DA"].value
        frame = evaluate.evaluate_trajectory(PDB, PDB, positions, [evaluator])
        yield "trajectory", frame.results["DA"][0]
        efficiency = trajectory.compute_efficiencies_from_fps_av(
            md.load(PDB), {"Positions": positions}, [("D", "A")], np.array([R0]), n_samples=50000
        )[0, 0]
        yield "pair selection", R0 * (1.0 / efficiency - 1.0) ** (1.0 / 6.0)
        p = distributions.compute_distance_distributions(PDB, positions, {"DA": PAIR}, n_bins=199)
        r, w = np.asarray(p["rda_axis"]), np.asarray(p["pairs"]["DA"]["p"])
        yield "distribution", R0 * (w.sum() / (w / (1 + (r / R0) ** 6)).sum() - 1) ** (1 / 6)

    for tool, value in tools(plan(**CONTACT)):
        assert value == pytest.approx(expected, abs=0.35), tool


def test_a_field_without_an_effect_is_named_once(caplog, monkeypatch):
    monkeypatch.setattr(fret_av, "_NAMED", set())
    positions = plan(contact_volume_thicknes=3.0, min_sphere_volume_fraction=0.1, **CONTACT)
    with caplog.at_level(logging.WARNING):
        fret_av.compute_avs_for_structure(positions, PDB)
        fret_av.compute_avs_for_structure(positions, PDB)
    named = [r.getMessage() for r in caplog.records if "without an effect" in r.getMessage()]
    assert len(named) == 1
    assert "contact_volume_thicknes (2 of 2 positions)" in named[0]
    assert "min_sphere_volume_fraction (2 of 2 positions)" in named[0]
    assert "contact_volume_trapped_fraction" not in named[0]


def test_a_given_grid_replaces_the_declared_one():
    positions = plan(simulation_grid_resolution=0.9)
    av = fret_av.compute_avs_for_structure(positions, PDB, disc_step=1.5)["D"]
    assert av.grid_step == pytest.approx(1.5)
    assert positions["D"]["simulation_grid_resolution"] == 0.9


def test_one_plan_gives_the_same_volumes_in_chimol():
    """ChiMOL computes the plan of the T4L network as the FRET tools do."""
    av = pytest.importorskip("chimol.plugins.labelling.av")
    if "imp-bff" not in av.available_backends():
        pytest.skip("ChiMOL has no IMP.bff here")
    positions = plan(link_search="fast", **CONTACT)
    here = fret_av.compute_avs_for_structure(positions, PDB)
    there = av.compute_avs_for_structure(PDB, positions)
    for name in positions:
        np.testing.assert_allclose(np.asarray(there[name].points), here[name].points, atol=1e-4)
