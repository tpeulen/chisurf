"""Error bars, scans and chains belong to the fit that made them.

A stored result was reported whatever happened afterwards: after loading another
response, another data set or another range the parameter table kept the old error
bars, and the summary quoted the chain of the first data set beside the values of
the second. And a support-plane scan measured its rise against a minimum counted
with one degree of freedom fewer, which made a 68 % interval 1.4 times too wide.
"""

from __future__ import annotations

import math
import tempfile

import numpy as np
import pytest

import chisurf.core.data
import chisurf.core.models.parse
from chisurf.core.fitting.fit import FitGroup, sample_fit

SIGMA = 0.05
X = np.linspace(1.0, 3.0, 40)
#: The points a fit over the whole range uses: the stop index is not part of a range.
USED = X[:-1]


def _data(slope=2.0, offset=1.0, seed=0, ey=True):
    y = offset + slope * X + np.random.default_rng(seed).normal(0.0, SIGMA, X.size)
    kw = {"ey": np.full(X.size, SIGMA)} if ey else {}
    return chisurf.core.data.DataCurve(x=X, y=y, **kw)


def _fit(*data, func="c+a*x"):
    fit = FitGroup(
        data=chisurf.core.data.DataGroup(list(data) or [_data()]),
        model_class=chisurf.core.models.parse.ParseModel,
    )
    for member in fit.grouped_fits:
        member.fit_range = 0, USED.size
        member.model.func = func
        member.model.find_parameters()
    fit._model.find_parameters()
    fit.run()
    return fit


def _p(fit, name="a"):
    return fit.model.parameters_all_dict[name]


def _change_data(fit):
    fit.data = _data(slope=3.0, seed=1)


def _change_range(fit):
    fit.fit_range = 0, X.size // 2


def _change_mask(fit):
    fit.selected_fit.mask = np.arange(X.size) % 2


def _fix_other(fit):
    _p(fit, "c").fixed = True


def _bound(fit):
    _p(fit).bounds = (0.0, 10.0)
    _p(fit).bounds_on = True


def _noise_model(fit):
    fit.selected_fit.noise_model = "poisson"


CHANGES = [_change_data, _change_range, _change_mask, _fix_other, _bound, _noise_model]


@pytest.mark.parametrize("change", CHANGES, ids=lambda f: f.__name__.strip("_"))
def test_a_change_of_the_conditions_ends_every_stored_result(change):
    fit = _fit()
    fit.adaptive_chi2_scan("a")
    fit.sampling_chain = {"parameter_names": ["c", "a"], "parameter_values": np.zeros((64, 2))}
    fit.sampling_diagnostics = {"parameters": [], "warnings": ["w"]}
    assert _p(fit).error_estimate > 0 and _p(fit).scan_result and fit.sampling_chain
    change(fit)
    fit.check_results()
    assert math.isnan(_p(fit).error_estimate)
    assert _p(fit).scan_result is None
    assert _p(fit).parameter_scan == (None, None)
    assert fit.sampling_chain is None and fit.sampling_diagnostics is None
    assert not fit.at_solution
    assert {row["method"] for row in fit.posterior_summary()} == {"none"}
    assert "N/A" in str(fit) and "w\n" not in str(fit)


def test_the_results_return_with_the_conditions():
    """Undo, or the old range typed again: the results are those of this fit once more."""
    fit = _fit()
    fit.adaptive_chi2_scan("a")
    error = _p(fit).error_estimate
    data = fit.data
    fit.data = _data(slope=3.0, seed=1)
    fit.update()
    assert math.isnan(_p(fit).error_estimate)
    fit.data = data
    fit.update()
    assert _p(fit).error_estimate == error and _p(fit).scan_result is not None
    assert fit.at_solution


def test_a_typed_value_has_no_error_bar_but_the_interval_of_the_scan_stays():
    fit = _fit()
    best = _p(fit).value
    fit.adaptive_chi2_scan("a")
    _p(fit).value = 5.0
    fit.update()
    assert math.isnan(_p(fit).error_estimate) and math.isnan(_p(fit, "c").error_estimate)
    row = next(r for r in fit.posterior_summary() if r["name"] == "a")
    assert row["method"] == "profile" and row["value"] == pytest.approx(best)
    assert row["low"] < best < row["high"]


def test_a_run_drops_the_error_of_a_parameter_it_did_not_vary():
    fit = _fit()
    assert _p(fit, "c").error_estimate > 0
    _p(fit, "c").fixed = True
    fit.run()
    assert math.isnan(_p(fit, "c").error_estimate) and _p(fit).error_estimate > 0


def test_the_listed_chi2_is_of_the_present_data():
    from chisurf.server.services.fits import list_fits
    from chisurf.server.session import SessionState

    fit = _fit()
    state = SessionState(fits=[fit])
    row = list_fits(state)["fits"][0]
    assert row["chi2r"] == pytest.approx(fit.chi2r)
    fit.data = _data(slope=3.0, seed=1)
    row = list_fits(state)["fits"][0]
    assert row["chi2"] is None and row["chi2r"] is None
    for parameter in fit.model.parameters_all:
        parameter.fixed = True
    fit.run()  # nothing to optimise: the chi2 is that of the values as they are
    assert list_fits(state)["fits"][0]["chi2r"] == pytest.approx(fit.chi2r)


def test_a_chain_of_other_data_is_not_quoted():
    fit = _fit()
    np.random.seed(3)
    sample_fit(fit, tempfile.mkdtemp() + "/chain", steps=600, n_runs=4)
    assert fit.sampling_chain is not None and fit.selected_fit.sampling_chain is not None
    fit.data = _data(slope=3.0, seed=1)
    fit.run()
    row = next(r for r in fit.posterior_summary() if r["name"] == "a")
    assert row["method"] == "laplace"
    assert row["low"] < _p(fit).value < row["high"]


def _expected_sigma(x=USED, sigma=SIGMA):
    return sigma / math.sqrt(((x - x.mean()) ** 2).sum())


def test_the_scan_of_a_straight_line_is_its_analytic_interval():
    """For a linear model the profile is a parabola: sd(a) = sigma / sqrt(Sxx)."""
    fit = _fit()
    before = {n: _p(fit, n).error_estimate for n in ("a", "c")}
    assert before["a"] == pytest.approx(_expected_sigma(), rel=1e-4)
    chi2r = fit.chi2r
    stored = len(fit.results)
    result = fit.adaptive_chi2_scan("a", p_value=0.99, max_points_per_side=200)
    # F-test threshold: the scale is the misfit, chi2r (chisurf.core.math.statistics).
    from scipy.stats import f as fisher

    nu = USED.size - 3
    from chisurf.core.fitting.support_plane import confidence_intervals_from_scan_result

    for interval in confidence_intervals_from_scan_result(result, p_values=(0.6827, 0.95, 0.99)):
        half = _expected_sigma() * math.sqrt(chi2r * fisher.isf(1 - interval["p_value"], 1, nu))
        low, high = interval["crossings"]
        assert high - low == pytest.approx(2 * half, rel=0.01), interval["p_value"]
    # The error estimate stays one standard deviation, not the 99 % half width.
    one = _expected_sigma() * math.sqrt(chi2r * fisher.isf(1 - 0.6827, 1, nu))
    assert _p(fit).error_estimate == pytest.approx(one, rel=0.01)
    # The scan points are not results, and the other parameter keeps its own error bar.
    assert len(fit.results) == stored
    assert _p(fit, "c").error_estimate == before["c"]
    assert fit.chi2r == pytest.approx(chi2r) and fit.at_solution


def test_the_profile_of_a_joint_fit_uses_every_data_set():
    """A linked slope of two equal data sets is known sqrt(2) better than from one."""
    from chisurf.core.fitting.engine import get_engine

    fit = _fit(_data(seed=1), _data(seed=2))
    first, second = (f.model.parameters_all_dict["a"] for f in fit.grouped_fits)
    second.link = first
    fit._model.find_parameters()
    fit.run()
    joint = _expected_sigma() / math.sqrt(2)
    assert first.error_estimate == pytest.approx(joint, rel=1e-3)
    assert second.error_estimate == first.error_estimate  # a follower shows its master's
    for member in fit.grouped_fits:  # not only the selected one
        assert member.model.parameters_all_dict["c"].error_estimate > 0
    name = fit._model.parameter_names[list(fit._model.parameters).index(first)]
    engine = get_engine("profile", fit, model=fit._model)
    engine.add_target(name)
    engine.run(p_value=0.6827)
    chi2r = float(np.sum(fit._model.weighted_residuals**2)) / (2 * USED.size - 3 - 1)
    assert engine.marginal(name).sd == pytest.approx(joint * math.sqrt(chi2r), rel=0.03)


def test_data_without_errors_give_every_interval_the_same_scale():
    """Two-column data: the scale comes from the misfit, for the error bar and what is derived."""
    fit = _fit(_data(ey=False))
    a = _p(fit)
    assert a.error_estimate == pytest.approx(_expected_sigma(), rel=0.35)
    fit.model.__dict__["derived_quantities"] = ("slope",)
    type(fit.model).slope = property(lambda self: self.parameters_all_dict["a"].value)
    try:
        row = fit.derived_summary(p_value=math.erf(math.sqrt(0.5)))[0]
    finally:
        del type(fit.model).slope
    assert (row["high"] - row["low"]) / 2 == pytest.approx(a.error_estimate, rel=1e-3)


def test_a_project_saves_no_error_bar_of_another_fit(tmp_path):
    from chisurf.core.project.session import capture_session, restore_session

    fit = _fit()
    error = _p(fit).error_estimate
    restored = restore_session(capture_session([fit.data], [fit])).fits[0]
    assert _p(restored).error_estimate == pytest.approx(error)
    restored.update()
    assert restored.at_solution
    restored.fit_range = 0, X.size // 2
    restored.update()
    assert math.isnan(_p(restored).error_estimate)
    again = restore_session(capture_session([restored.data], [restored])).fits[0]
    assert math.isnan(_p(again).error_estimate)
