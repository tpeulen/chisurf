"""Stopped flow: a trace is fitted with an equation and with a reaction scheme.

The traces are the closed solutions of the schemes, so the rate constants are known and nothing of
the program's integrator is in them.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from test.pipelines.program import Program

#: The first point comes 5 ms after mixing, the dead time of the instrument.
TIME = np.linspace(0.005, 8.0, 800)


def _double(t):
    return 2.0 * np.exp(-3.0 * t) + np.exp(-0.4 * t) + 0.5


def _reversible(t):
    """A <=> B, 1.5 and 0.5 per second, brightness 1 and 0.2, scaled by 3 on an offset of 0.1."""
    a = 0.25 + 0.75 * np.exp(-2.0 * t)
    return 3.0 * (a + 0.2 * (1.0 - a)) + 0.1


def _bimolecular(t):
    """A + B -> C from 2 of each with 1.7 per second and concentration; only A is bright."""
    return 2.0 / (1.0 + 1.7 * 2.0 * t)


BIMOLECULAR = {
    "reactions": [
        {
            "educts": [0, 1],
            "products": [2],
            "educt_stoichiometry": [1, 1],
            "product_stoichometry": [1],
            "rate": 1.0,
        }
    ],
    "species": [
        {"species": "A", "concentration": 2.0, "brightness": 1.0},
        {"species": "B", "concentration": 2.0, "brightness": 0.0},
        {"species": "C", "concentration": 0.0, "brightness": 0.0},
    ],
}


#: name: (signal, noise, model, {parameter: truth})
CASES = {
    "double exponential": (
        _double,
        0.02,
        "Parse stopped-flow",
        {"a1": 2.0, "k1": 3.0, "a2": 1.0, "k2": 0.4, "c": 0.5},
    ),
    "reversible": (
        _reversible,
        0.01,
        "Reaction-System",
        {"k(0)": 1.5, "k(1)": 0.5, "scaling": 3.0},
    ),
    "bimolecular": (_bimolecular, 0.01, "Reaction-System", {"k(0)": 1.7, "scaling": 1.0}),
}


def _fit(program, case, seed):
    signal, noise, model_name, truth = CASES[case]
    y = signal(TIME) + np.random.default_rng(seed).normal(0.0, noise, TIME.size)
    trace = DataCurve(
        x=TIME, y=y, ex=np.zeros(TIME.size), ey=np.full(TIME.size, noise), name=f"trace {seed}"
    )
    fit = program.fit(program.add("Stopped flow", trace), model_name)
    model = program.model(fit)
    if case == "double exponential":
        model.model_name = "Double exponential"
    elif case == "bimolecular":
        model.set_scheme(BIMOLECULAR)
        model.find_parameters()
    p = program.parameters(fit)
    if case == "reversible":
        p["Q(B)"].value, p["background"].value = 0.2, 0.1
    if case != "double exponential":
        p["background"].fixed = True
        for name in truth:
            p[name].fixed = False
    return fit


def _pulls(program, fit, truth):
    p = program.parameters(fit)
    found = np.array([p[n].value for n in truth])
    error = np.array([p[n].error_estimate for n in truth])
    if "k2" in truth and p["k1"].value < p["k2"].value:  # the two terms may change places
        order = [list(truth).index(n) for n in ("a2", "k2", "a1", "k1", "c")]
        found, error = found[order], error[order]
    return (found - np.array(list(truth.values()))) / error


@pytest.mark.parametrize("case", CASES)
def test_rates_and_their_errors(case):
    """Over 24 traces the deviations are as large as the errors the program states."""
    program, truth = Program(), CASES[case][3]
    pulls, chi2r = [], []
    for seed in range(24):
        fit = _fit(program, case, seed)
        chi2r.append(program.run(fit)["chi2r"])
        pulls.append(_pulls(program, fit, truth))
    pulls = np.array(pulls)
    assert np.mean(chi2r) == pytest.approx(1.0, abs=0.05)
    assert np.abs(pulls.mean(0)).max() < 0.8, "a shift: 24 traces average to 0.2"
    assert 0.6 < np.sqrt(np.mean(pulls**2)) < 1.4


def test_a_project_keeps_the_scheme_and_the_result(tmp_path):
    program = Program()
    fit = _fit(program, "bimolecular", 1)
    chi2r = program.run(fit)["chi2r"]
    shown = {n: (p.value, p.fixed, p.error_estimate) for n, p in program.parameters(fit).items()}
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    assert again.model(fit).reaction_label(0) == "A + B → C"
    for name, p in again.parameters(fit).items():
        assert (p.value, p.fixed, p.error_estimate) == pytest.approx(shown[name], nan_ok=True)
    assert again.info(fit)["chi2r"] == pytest.approx(chi2r)
    assert again.run(fit)["chi2r"] == pytest.approx(chi2r, rel=1e-4)
