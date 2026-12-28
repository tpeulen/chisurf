"""The quantum yields of the dyes enter the correction factors of a light path once.

The light path is simulated with dyes, filters and detectors made here, so gamma, alpha and delta are
known from their curves. The acceptor's name sorts before the donor's.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.fret.calibration import (
    crosstalk_matrices_from_lightpath,
    included_quantum_yields,
    lightpath_correction_factors,
    two_colour_roles,
)
from chisurf.core.models.pda2c.nusiance import Pda2cFretNuisance
from chisurf.plugins.core.lightpath_simulator.core.parameters import LightPathParameters

X = np.arange(350.0, 801.0, 5.0)
QY_D, QY_A = 0.8, 0.3
EC_D, EC_A = 90000.0, 250000.0
#: The share of the light of each dye that its own and the other detector sees.
DONOR = {"Green": 0.50, "Red": 0.04}
ACCEPTOR = {"Red": 0.40}
#: Absorption at 488 and 640 nm, relative to the maximum.
ABS_D, ABS_A = (0.9, 0.0), (0.02, 0.8)
GAMMA = ACCEPTOR["Red"] * QY_A / (DONOR["Green"] * QY_D)
ALPHA = DONOR["Red"] / DONOR["Green"]
DELTA = ABS_A[0] / ABS_A[1]


def _step(at_488, at_640):
    """A curve that is flat around each laser line."""
    return np.where(X < 560.0, at_488, at_640).astype(float)


@pytest.fixture
def matrices(tmp_path):
    from mmfdb.repository import MFDatabase

    from chisurf.core.optical_configuration import build_easy_graph
    from chisurf.plugins.core.lightpath_simulator.core.workflow import simulate_lightpath

    db_path = tmp_path / "dyes.db"
    ids = {}
    with MFDatabase(str(db_path)) as db:
        kind = db.conn.execute(
            "INSERT INTO probe_types (type_name, display_name) VALUES ('test', 'Test probes')"
        ).lastrowid
        band = {"Zeta 488": (X >= 500) & (X < 550), "Alpha 640": (X >= 660) & (X < 710)}
        for name, absorption, qy, ec in (
            ("Zeta 488", ABS_D, QY_D, EC_D),
            ("Alpha 640", ABS_A, QY_A, EC_A),
        ):
            ids[name] = db.add_probe(name, kind, category="organic_dye")
            db.add_optical_property(ids[name], "qy", str(qy))
            db.add_optical_property(ids[name], "ext_coeff", str(ec))
            db.add_spectrum(ids[name], "absorption", X, _step(*absorption))
            db.add_spectrum(ids[name], "emission", X, band[name].astype(float))
        # the splitter sends the long side to "Red"; the donor leaks through it
        leak = DONOR["Red"] / (DONOR["Red"] + DONOR["Green"])
        ids["splitter"] = db.add_probe("splitter", kind, category="dichroic")
        db.add_spectrum(ids["splitter"], "transmission", X, np.where(X < 600, leak, 1.0))
        for name, efficiency in (("QE", DONOR["Red"] + DONOR["Green"]), ("QE red", None)):
            ids[name] = db.add_probe(name, kind, category="detector")
            curve = (
                np.where(X < 600, DONOR["Red"] + DONOR["Green"], ACCEPTOR["Red"])
                if efficiency is None
                else np.full_like(X, efficiency)
            )
            db.add_spectrum(ids[name], "quantum_efficiency", X, curve)
    graph = build_easy_graph(
        {
            "lasers": "488:1.0, 640:1.0",
            "dyes": {
                str(ids["Zeta 488"]): {"qy": QY_D, "ec": EC_D},
                str(ids["Alpha 640"]): {"qy": QY_A, "ec": EC_A},
            },
            "emission_splitters": [{"type": "Dichroic", "probe_id": ids["splitter"]}],
            "detectors": [
                {"name": "Red", "qe_probe_id": ids["QE red"]},
                {"name": "Green", "qe_probe_id": ids["QE"]},
            ],
        }
    )
    return simulate_lightpath(graph, db_path=str(db_path))["crosstalk_matrices"]


def _factors(matrices, **options):
    return lightpath_correction_factors(
        matrices,
        "Zeta 488",
        "Alpha 640",
        "Green",
        "Red",
        green_laser="488 nm",
        red_laser="640 nm",
        **options,
    )


def test_the_donor_is_found_by_its_excitation_not_by_its_name(matrices):
    assert matrices["excitation"]["columns"] == ["Alpha 640", "Zeta 488"]
    assert two_colour_roles(matrices) == {
        "donor": "Zeta 488",
        "acceptor": "Alpha 640",
        "green_detector": "Green",
        "red_detector": "Red",
        "green_laser": "488 nm",
        "red_laser": "640 nm",
    }


def test_the_simulated_light_path_gives_the_planted_factors(matrices):
    factors = _factors(matrices)
    assert factors["gamma"] == pytest.approx(GAMMA, rel=0.02)
    assert factors["alpha"] == pytest.approx(ALPHA, rel=1e-6)
    assert factors["delta"] == pytest.approx(DELTA, rel=1e-6)


def test_the_yields_of_the_light_path_are_not_multiplied_a_second_time(matrices):
    assert included_quantum_yields(matrices) == {"Alpha 640": QY_A, "Zeta 488": QY_D}
    alone = _factors(matrices)["gamma"]
    assert _factors(matrices, qy_d=QY_D, qy_a=QY_A)["gamma"] == pytest.approx(alone)
    # another yield takes the place of the one inside
    assert _factors(matrices, qy_d=QY_D, qy_a=2 * QY_A)["gamma"] == pytest.approx(2 * alone)
    dyes, detectors = ["Zeta 488", "Alpha 640"], ["Green", "Red"]
    lasers = ["488 nm", "640 nm"]
    _, plain = crosstalk_matrices_from_lightpath(matrices, dyes, lasers, detectors)
    _, given = crosstalk_matrices_from_lightpath(
        matrices, dyes, lasers, detectors, quantum_yields={"Zeta 488": QY_D, "Alpha 640": QY_A}
    )
    np.testing.assert_allclose(given, plain)


def test_a_light_path_saved_without_its_yields_ignores_given_ones(matrices, caplog):
    del matrices["emission"]["quantum_yields"]
    alone = _factors(matrices)["gamma"]
    assert _factors(matrices, qy_d=QY_D, qy_a=QY_A)["gamma"] == pytest.approx(alone)
    assert "Zeta 488" in caplog.text and "not used" in caplog.text


def test_a_matrix_of_spectral_probabilities_takes_the_yields():
    matrices = {
        "excitation": {"rows": ["488"], "columns": ["D", "A"], "values": [[1.0, 0.1]]},
        "emission": {"rows": ["D", "A"], "columns": ["g", "r"], "values": [[0.5, 0.0], [0.0, 0.4]]},
    }
    assert lightpath_correction_factors(matrices, "D", "A", "g", "r", qy_d=QY_D, qy_a=QY_A)[
        "gamma"
    ] == pytest.approx(0.4 * QY_A / (0.5 * QY_D))


@pytest.mark.parametrize("recorded", [True, False])
def test_the_light_path_in_pda_has_the_yields_once(matrices, recorded):
    if not recorded:
        del matrices["emission"]["quantum_yields"]
    nuisance = Pda2cFretNuisance()
    for _ in range(2):  # a second press changes nothing
        nuisance.apply_lightpath_matrices(
            matrices, "Zeta 488", "Alpha 640", "Green", "Red", "488 nm"
        )
        assert nuisance.gamma == pytest.approx(_factors(matrices)["gamma"])
    if recorded:
        assert (nuisance.QYD, nuisance.QYA) == pytest.approx((QY_D, QY_A))


def test_the_optical_path_of_the_global_view(matrices):
    group = LightPathParameters(matrices)
    expected = _factors(matrices)
    for name in ("gamma", "alpha", "delta"):
        assert getattr(group, name) == pytest.approx(expected[name]), name
    assert group.value("qy", "Alpha 640") == pytest.approx(QY_A)
    # the catalogue keeps absorption relative to its maximum, which is at 640 nm here
    assert group.value("ex", "640 nm", "Alpha 640") == pytest.approx(EC_A)
    prior = group.as_prior_arguments()
    assert (prior["donor"], prior["acceptor"]) == ("Zeta 488", "Alpha 640")
