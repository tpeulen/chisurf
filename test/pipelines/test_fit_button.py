"""What a fit must get right, checked on the path of the Fit button: ``fit_create`` and ``run_fit``.

Both work on a ``FitGroup``, whose run method is another one than that of a ``Fit``.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import chisurf
from chisurf.core.data import DataCurve
from chisurf.server.services import fits as fit_services
from test.pipelines.curves import PERIOD, N, T, correlation, decay, irf, lifetime_fit, shape
from test.pipelines.program import Program


@pytest.fixture
def program():
    return Program()


def test_the_entropy_weight_of_a_deer_inversion_is_chosen_at_the_solution(program):
    from chisurf.core.models.deer.models import gaussian_signal

    t = np.arange(80) * 0.0375  # µs
    v, _ = gaussian_signal(
        t, np.linspace(15.0, 80.0, 200), [40.0], [3.0], [1.0], 0.3, "exp", 0.1, 3.0, 1.0
    )
    y = v + np.random.default_rng(0).normal(0.0, 0.005, v.size)
    fit = program.fit(
        program.add("DEER", DataCurve(x=t, y=y, ey=np.full(t.size, 0.005), name="deer")),
        "DEER model-free (MaxEnt)",
    )
    program.group(fit).grouped_fits[0].fit_range = (0, t.size)
    model = program.model(fit)
    model.maxent_alpha_samples = 12
    model.update()
    first = model._alpha_cached
    info = program.run(fit)
    r, p = np.asarray(model._r), np.asarray(model._p_r)
    mean = np.sum(r * p) / p.sum()
    assert model._alpha_cached < first
    assert mean == pytest.approx(40.0, abs=1.0)
    assert np.sqrt(np.sum((r - mean) ** 2 * p) / p.sum()) < 4.6
    assert info["chi2r"] < 1.3


@pytest.mark.parametrize("members", (1, 2))
def test_the_noise_model_of_the_settings_is_the_one_minimised(program, monkeypatch, members):
    """20 000 photons per decay: least squares with the counts as weights loses about 4 %."""
    found = {}
    for noise in ("default", "poisson"):
        monkeypatch.setitem(chisurf.core.settings.cs_settings["tcspc"], "noise_model", noise)
        curves = [decay(2e4, s, (1.0, 4.0), background=0.5) for s in range(members)]
        for curve in curves:
            curve.meta_data["polarization"] = "vm"
        fit = lifetime_fit(program, *curves)
        program.run(fit)
        found[noise] = program.parameters(fit)["t0"]
    poisson = found["poisson"]
    assert abs(poisson.value - 4.0) < 3.0 * poisson.error_estimate
    assert abs(found["default"].value - 4.0) > 3.0 * found["default"].error_estimate


def test_a_result_does_not_outlive_its_conditions(program):
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=1.0))

    def errors(info):
        return [
            p["error_estimate"]
            for p in info["members"][0]["parameters_all"]
            if p["name"] in ("t0", "n0") and np.isfinite(p["error_estimate"])
        ]

    changes = (
        lambda: program.api.set_parameter_value("t0", 3.0, fit_uid=fit),
        lambda: program.api.model_curve_set(
            "convolve.irf", program.add("TCSPC", irf(1)), fit_uid=fit
        ),
        lambda: program.api.set_fit_range(30, 300, fit_uid=fit),
    )
    for change in changes:
        done = program.run(fit)
        assert done["chi2r"] == pytest.approx(1.0, abs=0.3) and len(errors(done)) == 2
        change()
        after = program.info(fit)
        assert after["chi2r"] is None and errors(after) == []
        assert after["chi2r_current"] != done["chi2r"], "the curve follows the change"


def test_a_tail_does_not_determine_the_photon_number_and_the_time_shift(program):
    """Behind the pulse one compensates the other: n0 had an error of 1e-5 photons of 250 000."""
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    p = program.parameters(fit)
    program.run(fit)
    whole = {name: p[name].error_estimate for name in ("t0", "n0", "timeshift")}
    program.api.set_fit_range(40, N - 1, fit_uid=fit)
    info = program.run(fit)
    assert abs(p["t0"].value - 4.0) < 4.0 * p["t0"].error_estimate
    assert whole["t0"] < p["t0"].error_estimate < 5.0 * whole["t0"]
    assert np.isnan([p["n0"].error_estimate, p["timeshift"].error_estimate]).all()
    note = " ".join(info["notes"])
    assert "do not determine" in note and "n0" in note and "timeshift" in note
    p["timeshift"].fixed = True
    info = program.run(fit)
    assert info["notes"] == []
    assert p["n0"].error_estimate == pytest.approx(whole["n0"], rel=1.0)


def test_the_information_of_a_group_describes_the_joint_fit(program):
    curves = [decay(1e5, s, (1.0, 4.0), background=1.0) for s in range(3)]
    fit = lifetime_fit(program, *curves)
    info = program.run(fit)
    group = program.group(fit)
    joint = sum(member.chi2 for member in group.grouped_fits)
    points = 3 * (N - 1)  # a range ends at the last channel at most, and that one is not in it
    assert info["n_points"] == points
    assert info["n_free"] == group._model.n_free
    assert info["chi2"] == pytest.approx(joint, rel=1e-6)
    assert info["chi2r"] == pytest.approx(joint / (points - group._model.n_free - 1), rel=1e-6)


def test_error_bars_and_note_of_a_correlation_curve(program):
    fits = {}
    for repeats in (True, False):
        fit = program.fit(
            program.add("FCS", correlation(repeats)),
            "FCS (general: diffusion + bunching/anticorr)",
        )
        program.group(fit).grouped_fits[0].fit_range = (0, 60)
        p = program.parameters(fit)
        p["w_r"].value, p["w_z"].value, p["w_z"].fixed, p["D"].value = 200.0, 800.0, True, 130.0
        fits[repeats] = (program.run(fit), p["D"])
    (scatter, d), (assumed, d_assumed) = fits[True], fits[False]
    assert d.value == pytest.approx(100.0, rel=0.1)
    assert d.error_estimate > 2.0 * d_assumed.error_estimate
    assert "scatter of the 8 merged curves" in " ".join(scatter["notes"])
    assert "too small" in " ".join(assumed["notes"])


def test_a_stopped_run_says_so(program, monkeypatch):
    fit = lifetime_fit(program, decay(1e6, 0, (0.5, 4.0), (0.5, 1.0), background=1.0))
    monkeypatch.setitem(chisurf.core.settings.optimization["leastsq"], "maxfev", 3)
    assert "stopped before it converged" in " ".join(program.run(fit)["notes"])
    monkeypatch.undo()
    assert not any("stopped" in note for note in program.run(fit)["notes"])


@pytest.mark.parametrize("members", (1, 2))
def test_a_fit_stopped_on_the_way_shows_no_result(program, members):
    curves = [decay(1e6, s, (1.0, 4.0), background=1.0) for s in range(members)]
    fit = lifetime_fit(program, *curves)
    lifetime = program.parameters(fit)["t0"]
    lifetime.value = 1.0
    group = program.group(fit)
    reports = []

    def third_step(*_args, **_kwargs):
        reports.append(1)
        if len(reports) == 3:
            group.stop()

    with group.reporting_progress(third_step):
        answer = program.api.run_fit(fit_uid=fit)
    assert answer["ok"] and answer["cancelled"]
    info = program.info(fit)
    assert info["chi2r"] is None and info["chi2r_current"] is not None
    assert not np.isfinite(lifetime.error_estimate)
    info = program.run(fit)  # and the next run is not stopped
    assert abs(lifetime.value - 4.0) < 4.0 * lifetime.error_estimate
    assert info["chi2r"] == pytest.approx(1.0, abs=0.3)


def test_period_and_pile_up_reach_the_fit(program):
    """0.5 photons per pulse: without the correction the lifetime comes out short."""
    pulses, dead = 4.0e6, 100.0  # pulses that found the card ready; ns
    p = 0.5 * shape((1.0, 4.0))
    seen = np.exp(-(np.cumsum(p) - p)) * (1.0 - np.exp(-p))
    y = np.random.default_rng(1).poisson(pulses * seen).astype(float)
    data = DataCurve(x=T, y=y, ey=np.sqrt(np.maximum(y, 1.0)), name="pile-up")
    seconds = (pulses * PERIOD + y.sum() * dead) * 1e-9
    data.meta_data.update(excitation_period_ns=PERIOD, acquisition_time_s=seconds)
    fit = lifetime_fit(program, data)
    model = program.model(fit)
    if "measurement_time" in model.scalar_names():
        pytest.skip("this IMP.bff still has a second measurement time for pile-up")
    assert model.get_scalar("period") == pytest.approx(PERIOD)
    program.run(fit)
    short = program.parameters(fit)["t0"].value
    model.set_scalar("dead_time", dead)
    assert model.get_scalar("t_decay") == pytest.approx(seconds)
    model.corrections.correct_pile_up = True
    info = program.run(fit)
    assert short < 3.8 and program.parameters(fit)["t0"].value == pytest.approx(4.0, rel=0.01)
    assert info["chi2r"] < 1.3


def test_the_linear_distance_axis_is_used_and_kept(program):
    data = program.add("TCSPC", decay(1e5, 0, (1.0, 2.0)))
    response = program.add("TCSPC", irf())
    fit = program.fit(data, "FRET: Gaussian distances")
    program.api.model_curve_set("convolve.irf", response, fit_uid=fit)
    model = program.model(fit)
    for linear in (False, True):
        model.distance_axis.linear = linear
        program.run(fit)
        steps = np.diff(np.asarray(model.distance_distribution[0][1], dtype=float))
        assert model.distance_axis.linear is linear
        assert np.allclose(steps, steps[0]) is linear


def test_the_interval_of_a_scan_is_that_of_the_error_bar(program):
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    program.run(fit)
    lifetime = program.parameters(fit)["t0"]
    value, error = lifetime.value, lifetime.error_estimate
    job = fit_services.fit_parameter_scan_start(
        program.state, "t0", fit_uid=fit, n_steps=21, range_factor=2.0
    )
    assert job["ok"], job
    for _ in range(600):
        answer = fit_services.fit_parameter_scan_result(program.state, job["job_id"])
        if answer["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)
    assert answer["status"] == "completed", answer
    values, chi2 = np.array(answer["values"]), np.array(answer["chi2"])
    inside = values[chi2 <= chi2.min() + 1.0]
    assert 0.5 * np.ptp(inside) == pytest.approx(error, abs=0.25 * error)
    assert lifetime.value == pytest.approx(value, rel=1e-6)


def test_brightness_and_number_of_a_photon_counting_histogram(program):
    from chisurf.core.models.pch.pch import pch_mixture

    k = np.arange(16.0)
    bins = 400_000
    counts = np.random.default_rng(2).multinomial(bins, pch_mixture(k, [1.6], [2.3])).astype(float)
    data = DataCurve(x=k, y=counts / bins, ey=np.sqrt(np.maximum(counts, 1.0)) / bins, name="pch")
    fit = program.fit(program.add("PCH", data), "PCH multi-component")
    program.group(fit).grouped_fits[0].fit_range = (0, 16)
    info = program.run(fit)
    p = program.parameters(fit)
    for name, truth in (("eps1", 1.6), ("N1", 2.3)):
        assert abs(p[name].value - truth) < 4.0 * p[name].error_estimate < 0.1 * truth, name
    assert info["n_free"] == 2 and info["chi2r"] < 2.0
    model = program.model(fit)
    model.add_component()
    assert program.info(fit)["n_free"] == 4
    model.remove_component()
    assert program.info(fit)["n_free"] == 2 and model.n_components == 1


def test_a_buffer_counts_for_the_time_it_was_measured(program, tmp_path):
    """The attached copy forgot its 300 s: chi2r 26 and 4.38 ns instead of 4 ns."""
    rng = np.random.default_rng(5)
    buffer = 0.6 * shape((1.0, 2.0)) + 0.4 * shape()  # fluorescence of an impurity, scattered light
    curves = []
    for name, seconds, expected in (
        ("sample", 100.0, 1.0e6 * shape((1.0, 4.0)) + 2.0e5 * buffer),
        ("buffer", 300.0, 6.0e5 * buffer),
    ):
        y = rng.poisson(expected).astype(float)
        curves.append(DataCurve(x=T, y=y, ey=np.sqrt(np.maximum(y, 1.0)), name=name))
        curves[-1].meta_data.update(excitation_period_ns=PERIOD, acquisition_time_s=seconds)
    uid = lifetime_fit(program, curves[0])
    attached = program.api.model_curve_set(
        "generic.background_curve", program.add("TCSPC", curves[1]), fit_uid=uid
    )
    assert attached["ok"]
    info = program.run(uid)
    assert info["chi2r"] < 1.25
    assert program.parameters(uid)["t0"].value == pytest.approx(4.0, abs=0.02)

    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    (loaded,) = again.state.fits
    assert again.run(str(loaded.unique_identifier))["chi2r"] == pytest.approx(info["chi2r"])
