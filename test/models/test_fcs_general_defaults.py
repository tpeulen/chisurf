"""The general FCS model starts from an identifiable fit, and its editor shows only live panels.

Found walking the diffusion-FCS guide (2026-10-11): with the defaults, a single-focus fit
varied D, w_r and w_z together although the curve depends on D/w_r² and D/w_z² only, so the
reported D followed the start value (Kristine: 166 µm²/s from one start, 39 µm²/s after a
bunching term was added); and the *Outputs (MDF mode)* panel showed all-N/A rows in the Gauss
and two-focus modes, where nothing computes them.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import chisurf.core.data
import chisurf.core.fitting.fit as F
from chisurf.core.models.fcs.general import GeneralFCSModel

VIEW = (
    Path(__file__).resolve().parents[2]
    / "chisurf"
    / "core"
    / "models"
    / "fcs"
    / "general.view.json"
)


def _fit():
    tau = np.logspace(-4.0, 2.5, 200)
    data = chisurf.core.data.DataCurve(x=tau, y=np.ones_like(tau), ey=np.full(tau.size, 1e-3))
    fit = F.Fit(model_class=GeneralFCSModel, data=data)
    fit.model.find_parameters()
    return fit


def test_single_focus_fixes_the_waist_and_two_focus_frees_it():
    model = _fit().model
    assert model.diffusion_mode == "gauss"
    assert model.gauss._w_r.fixed, "D and w_r are degenerate in one focus"
    assert not model.gauss._D.fixed and not model.gauss._w_z.fixed
    assert model.species._w_r.fixed
    assert not model.two_focus._w_r.fixed, "a known focus separation sets the length scale"
    free = {p.name for p in model.parameters_all if not p.fixed and not p.is_output}
    assert {"D", "w_r"} - free == {"w_r"}


def test_the_default_fit_is_not_rank_deficient():
    """D/w_r² and D/w_z²: the default free set has a full-rank Jacobian on a diffusion curve."""
    fit = _fit()
    model = fit.model
    free = [p for p in model.parameters_all if not p.fixed and not p.is_output]

    def curve():
        model.update()
        return np.asarray(model.y, dtype=float).copy()

    jac = []
    for p in free:
        v = float(p.value)
        p.value = v * (1 + 1e-4) + 1e-9
        up = curve()
        p.value = v
        jac.append((up - curve()) / (v * 1e-4 + 1e-9))
    s = np.linalg.svd(np.asarray(jac).T, compute_uv=False)
    assert s[-1] / s[0] > 1e-8, f"degenerate free set {[p.name for p in free]}: {s}"


@pytest.mark.parametrize("mode, shown", [("gauss", False), ("two_focus", False), ("mdf", True)])
def test_the_mdf_outputs_panel_shows_only_in_mdf_mode(mode, shown):
    spec = json.loads(VIEW.read_text("utf-8"))
    panel = next(s for s in spec["sections"] if s.get("title") == "Outputs (MDF mode)")
    rule = panel["hidden_when"]
    hidden = mode != rule["not_equals"] if "not_equals" in rule else mode == rule["equals"]
    assert rule["attr"] == "diffusion_mode"
    assert hidden is not shown


def _type_options():
    spec = json.loads(VIEW.read_text(encoding="utf-8"))
    choice = spec["sections"][0]["sections"][0]
    assert choice["attr"] == "diffusion_mode"
    assert len(choice["options"]) == len(choice["labels"]) == len(choice["descriptions"])
    return choice["options"]


def test_every_diffusion_mode_is_offered():
    assert sorted(_type_options()) == sorted(GeneralFCSModel._DIFFUSION_MODES)


def test_two_components_are_recovered_from_the_start_values():
    """Free dye beside a slow molecule: 30 % at 400 µm²/s and 70 % at 20 µm²/s, N = 2."""
    tau = np.logspace(-4.0, 2.5, 200)  # ms

    def shape(D):
        t = tau * 1e-3  # s; µm
        return 1.0 / (1.0 + 4 * D * t / 0.25**2) / np.sqrt(1.0 + 4 * D * t / 1.0**2)

    truth = 1.0 + (0.3 * shape(400.0) + 0.7 * shape(20.0)) / 2.0
    errors = np.full(tau.size, 1e-3)
    noise = np.random.default_rng(1).normal(0.0, 1e-3, tau.size)
    fit = F.Fit(
        model_class=GeneralFCSModel,
        data=chisurf.core.data.DataCurve(x=tau, y=truth + noise, ey=errors),
    )
    model = fit.model
    model.diffusion_mode = "species"
    model.species._w_z.fixed = True
    fit.fit_range = (0, tau.size)
    fit.run()
    values = {p.name: p.value for p in model.parameters_all}
    assert values["N"] == pytest.approx(2.0, rel=0.02)
    assert values["D_1"] == pytest.approx(400.0, rel=0.1)
    assert values["D_2"] == pytest.approx(20.0, rel=0.05)
    assert values["f_1"] == pytest.approx(0.3, abs=0.02)
    assert values["f_1"] + values["f_2"] == pytest.approx(1.0)
    assert fit.chi2r < 1.3
    free = [p for p in model.parameters_all if not p.fixed and not p.is_output]
    assert all(p.error_estimate and np.isfinite(p.error_estimate) for p in free)
