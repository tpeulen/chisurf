"""Long-running fit work must live in the shared job manager (INC-08).

Sampling and parameter scans each kept their own module-level ``dict`` of job
state, mutated from worker threads without a lock and never pruned, while
``JobManager`` -- the thing built for exactly this -- sat unused. These tests
pin that both job families are now registered jobs with real status
transitions, cooperative cancellation, and no cross-talk between the two
endpoint families.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from chisurf.server.services import fits as fit_service


def _fit():
    """A straight line ``c+a*x`` with a = 2, fitted: ``a`` and ``c`` are correlated."""
    import chisurf.core.data
    import chisurf.core.models.parse
    from chisurf.core.fitting.fit import FitGroup

    x = np.linspace(1.0, 3.0, 40)
    y = 1.0 + 2.0 * x + 0.05 * np.sin(np.arange(x.size) * 1.7)
    data = chisurf.core.data.DataCurve(x=x, y=y, ey=np.full(x.size, 0.05))
    fit = FitGroup(
        data=chisurf.core.data.DataGroup([data]), model_class=chisurf.core.models.parse.ParseModel
    )
    fit.fit_range = 0, x.size
    fit.model.func = "c+a*x"
    fit.model.find_parameters()
    fit.run()
    return fit


def _value(fit) -> float:
    return fit.model.parameters_all_dict["a"].value


class _State:
    """Minimal stand-in for the server's session state."""

    def __init__(self, fits):
        """Hold the list of fits the service resolves against."""
        self.fits = fits


def _wait_for(job_id: str, timeout: float = 30.0) -> dict:
    """Poll a scan job until it leaves the queued/running states."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = fit_service.fit_parameter_scan_result(None, job_id)
        if result.get("status") not in ("queued", "running", "cancelling"):
            return result
        time.sleep(0.01)
    raise AssertionError("parameter scan did not finish in time")


def test_a_parameter_scan_is_a_job_in_the_shared_manager():
    """The scan must be registered, complete, and hand back its curve."""
    fit = _fit()
    start = _value(fit)
    started = fit_service.fit_parameter_scan_start(
        _State([fit]),
        parameter_name="a",
        fit_index=0,
        n_steps=11,
    )
    assert started["ok"]
    job_id = started["job_id"]

    job = fit_service._JOBS.get_job(job_id)
    assert job is not None
    assert job.action == fit_service.PARAMETER_SCAN_ACTION
    assert job.params["parameter_name"] == "a"

    result = _wait_for(job_id)
    assert result["status"] == "completed", result.get("error")
    assert result["progress"] == 100
    assert len(result["values"]) == 11
    assert len(result["chi2"]) == 11
    # The other parameter is re-optimised at every point: the curve rises by one per
    # standard deviation squared. A cut with ``c`` held rises 26 times as fast here.
    a = fit.model.parameters_all_dict["a"]
    rise = np.asarray(result["chi2"]) - fit.chi2
    expected = ((np.asarray(result["values"]) - start) / a.error_estimate) ** 2
    np.testing.assert_allclose(rise, expected, atol=1e-3)
    # Two standard deviations either side, and the curve is on the fit's own scale.
    assert expected[0] == pytest.approx(4.0) and rise[5] == pytest.approx(0.0, abs=1e-6)
    # The scan walks the live model, so it owes the starting value back.
    assert _value(fit) == start


def test_cancelling_a_scan_stops_it_and_restores_the_parameter(monkeypatch):
    """Cancellation is cooperative: the worker must notice and put things back."""
    fit = _fit()
    start = _value(fit)
    real_run = fit.run
    monkeypatch.setattr(fit, "run", lambda **kw: (time.sleep(0.01), real_run(**kw)))
    started = fit_service.fit_parameter_scan_start(
        _State([fit]),
        parameter_name="a",
        fit_index=0,
        n_steps=500,
    )
    job_id = started["job_id"]

    # Let the worker take a few steps so it is genuinely mid-scan.
    time.sleep(0.05)
    cancelled = fit_service.fit_parameter_scan_cancel(None, job_id)
    assert cancelled["ok"]

    result = _wait_for(job_id)
    assert result["status"] == "cancelled"
    assert result["values"] == []
    assert _value(fit) == start


def test_a_failing_scan_is_reported_as_failed(monkeypatch):
    """An exception in the worker must surface as a failed job, not a hang."""
    fit = _fit()
    start = _value(fit)

    def _boom(**_kw) -> None:
        raise RuntimeError("model blew up")

    monkeypatch.setattr(fit, "run", _boom)
    started = fit_service.fit_parameter_scan_start(
        _State([fit]),
        parameter_name="a",
        fit_index=0,
        n_steps=5,
    )
    result = _wait_for(started["job_id"])
    assert result["status"] == "failed"
    assert "model blew up" in (result["error"] or "")
    # Even a scan that never took a single successful step must not leave the
    # fit holding a probe value.
    assert _value(fit) == start


def test_a_failing_scan_still_restores_the_parameter(monkeypatch):
    """A probe value outside the model's domain is the normal way a scan fails.

    Walking towards the edge of a model's domain is what a scan is for, so
    ``update_model`` raising mid-scan is expected -- and the borrowed parameter
    must come back regardless, not keep whichever probe value blew up.
    """
    fit = _fit()
    start = _value(fit)
    real_run = fit.run
    calls = {"n": 0}

    def _boom_on_the_fourth_step(**kw) -> None:
        """Behave normally, then raise once the scan is genuinely under way."""
        calls["n"] += 1
        if calls["n"] == 4:
            raise RuntimeError("model blew up")
        real_run(**kw)

    monkeypatch.setattr(fit, "run", _boom_on_the_fourth_step)
    started = fit_service.fit_parameter_scan_start(
        _State([fit]),
        parameter_name="a",
        fit_index=0,
        n_steps=11,
    )
    result = _wait_for(started["job_id"])
    assert result["status"] == "failed"
    assert "model blew up" in (result["error"] or "")
    assert _value(fit) == start


def test_the_two_job_families_do_not_share_an_id_space():
    """A scan id must not be pollable through the sampling endpoints."""
    fit = _fit()
    _value(fit)
    started = fit_service.fit_parameter_scan_start(
        _State([fit]),
        parameter_name="a",
        fit_index=0,
        n_steps=5,
    )
    job_id = started["job_id"]
    _wait_for(job_id)

    status = fit_service.fit_sample_status(None, job_id)
    assert not status.get("ok", False)
    cancelled = fit_service.fit_sample_cancel(None, job_id)
    assert not cancelled.get("ok", False)


def test_an_unknown_scan_job_is_an_error():
    """Polling a job that never existed must not look like a clean result."""
    assert not fit_service.fit_parameter_scan_result(None, "no-such-job").get("ok", False)
    assert not fit_service.fit_parameter_scan_cancel(None, "no-such-job").get("ok", False)


def test_a_fit_in_a_job_takes_no_second_one_and_no_run(monkeypatch, tmp_path):
    """Two threads on one model: the second read a probe value as the fitted one and left the
    fit there, with both jobs reported as completed."""
    fit = _fit()
    start = _value(fit)
    state = _State([fit])
    real_run = fit.run
    monkeypatch.setattr(fit, "run", lambda **kw: (time.sleep(0.01), real_run(**kw)))
    first = fit_service.fit_parameter_scan_start(state, "a", fit_index=0, n_steps=100)
    refused = [
        fit_service.fit_parameter_scan_start(state, "c", fit_index=0, n_steps=5),
        fit_service.fit_sample_start(state, fit_index=0, target_directory=str(tmp_path)),
        fit_service.run_fit(state, fit_index=0),
    ]
    for answer in refused:
        assert answer["ok"] is False and answer["error_code"] == fit_service.INVALID_STATE
        assert "scanned" in answer["error"]
    # Another fit is free.
    other = fit_service.fit_parameter_scan_start(_State([_fit()]), "a", fit_index=0, n_steps=3)
    assert _wait_for(other["job_id"])["status"] == "completed"

    fit_service.fit_parameter_scan_cancel(None, first["job_id"])
    _wait_for(first["job_id"])
    assert _value(fit) == start
    assert fit_service.run_fit(state, fit_index=0)["ok"]


def test_the_scan_page_waits_for_the_job_of_its_fit(monkeypatch):
    """The page scans in the window's own thread when the server gives it no job."""
    from chisurf.emtk.fit_pages.pages.parameter_scan.parameter_scan import ParameterScanPlot

    fit = _fit()
    page = ParameterScanPlot(fit)
    page.parameter_name = "a"
    assert page.enabled("scan_parameter")
    real_run = fit.run
    monkeypatch.setattr(fit, "run", lambda **kw: (time.sleep(0.01), real_run(**kw)))
    monkeypatch.setattr(fit, "chi2_scan", lambda **kw: pytest.fail("scanned beside the job"))
    job = fit_service.fit_parameter_scan_start(_State([fit]), "c", fit_index=0, n_steps=100)
    assert not page.enabled("scan_parameter") and not page.enabled("smart_scan_parameter")
    page.scan_parameter()
    fit_service.fit_parameter_scan_cancel(None, job["job_id"])
    _wait_for(job["job_id"])
    assert page.enabled("scan_parameter")
