"""A VV/VH pair as one dataset: what changes one decay's model changes both, and the truth comes back."""

from __future__ import annotations

import numpy as np
import pytest

from test.pipelines.curves import OPTICS, PAIR, lifetime_fit, polarised_pair
from test.pipelines.program import Program


@pytest.fixture
def program(monkeypatch):
    import chisurf.core.settings

    tcspc = dict(chisurf.core.settings.cs_settings["tcspc"], noise_model="poisson")
    monkeypatch.setitem(chisurf.core.settings.cs_settings, "tcspc", tcspc)
    return Program()


@pytest.fixture
def pair(program):
    """The fit of a simulated pair with one rotation, its optics known; not run."""
    uid = lifetime_fit(program, *polarised_pair(1.0e6, seed=2))
    for name, value in OPTICS.items():
        program.parameters(uid)[name].value = value
    return uid


def test_a_second_rotation_is_added_to_both_decays_and_found(program, monkeypatch):
    """It went to the shown decay only, and the other was not computed again when a shared parameter
    moved: chi2r 1.7 with r0 0.26, or 3.5 from the true values."""
    from test.pipelines import curves

    # 25 ps: with four times wider channels the convolution's own error moves the rotations
    monkeypatch.setattr(curves, "DT", 0.025)
    monkeypatch.setattr(curves, "N", 2048)
    monkeypatch.setattr(curves, "FINE", 5)
    monkeypatch.setattr(curves, "T", np.arange(2048) * 0.025)
    uid = lifetime_fit(program, *polarised_pair(3.0e6, seed=2, background=1.0))
    for name, value in OPTICS.items():
        program.parameters(uid)[name].value = value
    one = program.run(uid)["chi2r"]
    assert program.api.model_component_add("anisotropy", fit_uid=uid)["ok"]
    assert program.model(uid, 0).structure == program.model(uid, 1).structure
    info = program.run(uid)
    assert info["chi2r"] < 1.12 < one
    q = program.parameters(uid)
    for name, width in {"t0": 0.015, "rho0": 2.0, "rho1": 0.2, "r0": 0.025, "b1": 0.06}.items():
        assert q[name].value == pytest.approx(PAIR[name], abs=width), name
        assert 0.0 < q[name].error_estimate < width, name


def test_every_decay_is_computed_when_a_shared_parameter_moves(program, pair):
    from chisurf.core.fitting.fit import get_wres

    program.api.model_component_add("anisotropy", fit_uid=pair)
    joint = program.group(pair)._model
    start = np.array(joint.parameter_values, dtype=float)
    names = [p.name for p in joint.parameters]
    before = np.array(get_wres(start, joint), dtype=float)
    for name in ("t0", "rho0", "b1", "rho1", "r0"):
        moved = start.copy()
        moved[names.index(name)] *= 1.1
        change = np.abs(np.array(get_wres(moved, joint), dtype=float) - before)
        vv, vh = np.split(change, 2)
        assert vv.max() > 0.0 and vh.max() > 0.0, name
        get_wres(start, joint)


def test_removing_and_switching_reach_both_decays(program, pair):
    group = program.group(pair)
    group.selected_fit = 1  # the VH decay is the one shown
    assert program.api.model_component_add("anisotropy", fit_uid=pair)["ok"]
    assert program.api.model_component_add("lifetimes", fit_uid=pair)["ok"]
    assert program.api.model_component_remove("anisotropy", fit_uid=pair)["ok"]
    keys = {program.model(pair, k).structure for k in (0, 1)}
    assert keys == {"lifetime.components.2.rotations.1"}

    assert program.api.model_state_set({"corrections.window_function": "hamming"}, fit_uid=pair)[
        "ok"
    ]
    windows = [program.model(pair, k).corrections.window_function for k in (0, 1)]
    assert windows == ["hamming", "hamming"]


def test_what_was_not_linked_stays_so(program, pair):
    follower = program.parameters(pair, 1)["rho0"]
    follower.link = None
    program.api.model_component_add("anisotropy", fit_uid=pair)
    q = program.parameters(pair, 1)
    assert not q["rho0"].is_linked and not q["rho0"].fixed
    assert q["rho1"].is_linked and q["t0"].is_linked


def test_a_parameter_that_a_bound_stopped_is_named(program, pair):
    assert program.api.set_parameter_bounds("r0", (0.0, 0.2), fit_uid=pair)["ok"]
    info = program.run(pair)
    q = program.parameters(pair)
    assert q["r0"].value == pytest.approx(0.2, abs=1e-6)
    assert [n for n in info["notes"] if "r0 = 0.2" in n]


def test_chosen_bounds_hold_through_runs_and_changes_of_the_model(program, tmp_path):
    """A run builds the model anew and took the default bounds: a limit of 3 ns gave 4 ns."""
    from test.pipelines.curves import decay

    uid = lifetime_fit(program, decay(1.0e6, 1, (1.0, 4.0), background=5.0))
    assert program.api.set_parameter_bounds("t0", (0.1, 3.0), fit_uid=uid)["ok"]
    before = program.run(uid)["notes"]
    assert program.parameters(uid)["t0"].value == pytest.approx(3.0, abs=1e-6)
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    program.api.model_component_add("lifetimes", fit_uid=uid)
    program.model(uid).set_scalar("max_components", 4.0)
    program.group(uid).update()
    assert tuple(program.parameters(uid)["t0"].bounds) == (0.1, 3.0)

    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    (loaded,) = again.state.fits
    assert loaded.notes == before, "the remarks of the run belong to the result that is shown"
    again.run(str(loaded.unique_identifier))
    assert tuple(again.parameters(str(loaded.unique_identifier))["t0"].bounds) == (0.1, 3.0)

    # wider than the default, with a value that only the wider bounds allow
    program.api.set_parameter_bounds("t0", (0.1, 90.0), fit_uid=uid)
    program.parameters(uid)["t0"].value = 70.0
    program.model(uid).set_scalar("max_components", 5.0)
    program.group(uid).update()
    assert program.parameters(uid)["t0"].value == pytest.approx(70.0)
