"""What a session does to its results: many fits at once, undo and redo, a chain stopped half way,
an IRF whose dataset is gone."""

from __future__ import annotations

import time

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import chisurf
from chisurf.core.project import capture_session
from chisurf.core.project.transition import replace_project
from chisurf.history.core import OperationHistory
from chisurf.server.services import fits as fit_services
from test.pipelines.curves import decay, irf, lifetime_fit
from test.pipelines.program import Program


def _resident() -> float:
    """Resident memory of this process (MB)."""
    psutil = pytest.importorskip("psutil")
    return psutil.Process().memory_info().rss / 1e6


def _shown(program, fit):
    info = program.info(fit)
    rows = {n: (p.value, p.error_estimate) for n, p in program.parameters(fit).items()}
    return rows, info["chi2r"], info["chi2r_current"], info["notes"]


def _same(a, b):
    assert a[0].keys() == b[0].keys()
    for name in a[0]:
        assert a[0][name] == pytest.approx(b[0][name], rel=1e-9, nan_ok=True), name
    assert a[1] == pytest.approx(b[1]) and a[2] == pytest.approx(b[2]) and a[3] == b[3]


def test_undo_and_redo_give_the_result_back_with_its_errors():
    program = Program()
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    state, history = program.state, OperationHistory()
    history.configure_science(
        lambda: capture_session(state.datasets, state.fits, resources=state.project_resources),
        lambda project: replace_project(project, owner=state),
    )
    shown = [_shown(program, fit)]

    def step(name, call):
        call()
        history.record(action_type=name, summary=name, persist=False)
        shown.append(_shown(program, fit))

    step("fit.ran", lambda: program.run(fit))
    step("parameter.set", lambda: program.api.set_parameter_value("t0", 3.0, fit_uid=fit))
    step("fit.range", lambda: program.api.set_fit_range(20, 300, fit_uid=fit))
    step("fit.ran", lambda: program.run(fit))
    done, edited, _, again = (chi2r for _, chi2r, *_ in shown[1:])
    assert done is not None and edited is None and again is not None

    for index in (2, 1, 0, -1, 0, 1, 2, 3):
        history.navigate(index)
        _same(_shown(program, fit), shown[index + 1])
    # and the fit that came back is one that can be run
    history.navigate(-1)
    assert program.run(fit)["chi2r"] == pytest.approx(done, rel=1e-6)


def test_a_chain_stopped_half_way_leaves_the_fit_as_it_was(tmp_path):
    program = Program()
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    program.run(fit)
    before = _shown(program, fit)
    job = fit_services.fit_sample_start(
        program.state, fit_uid=fit, n_steps=100_000, n_runs=1, target_directory=str(tmp_path)
    )
    assert job["ok"], job

    def status():
        return fit_services.fit_sample_status(program.state, job["job_id"])

    end = time.monotonic() + 60
    while status()["status"] in ("queued", "pending") and time.monotonic() < end:
        time.sleep(0.02)
    time.sleep(0.3)
    assert fit_services.fit_sample_cancel(program.state, job["job_id"])["ok"]
    while status()["status"] in ("running", "cancelling") and time.monotonic() < end:
        time.sleep(0.02)
    assert status()["status"] == "cancelled"
    _same(_shown(program, fit), before)


def test_a_project_keeps_the_irf_whose_dataset_was_removed(tmp_path):
    program = Program()
    fit = lifetime_fit(program, decay(1e6, 0, (1.0, 4.0), background=5.0))
    done = program.run(fit)
    response = [d for d in program.state.datasets if d.name == "irf"]
    answer = program.api.remove_datasets(dataset_uids=[str(response[0].unique_identifier)])
    assert answer["ok"] and len(program.state.datasets) == 1
    assert program.info(fit)["chi2r"] == done["chi2r"]
    before = _shown(program, fit)
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    _same(_shown(again, fit), before)
    assert again.run(fit)["chi2r"] == pytest.approx(done["chi2r"], rel=1e-6)


@pytest.mark.slow
def test_a_hundred_fits_in_one_session(monkeypatch):
    """Each keeps its own numbers, the last is as fast as the first, and the memory stays."""
    monkeypatch.setitem(chisurf.core.settings.cs_settings["tcspc"], "noise_model", "poisson")
    program = Program()
    response = program.add("TCSPC", irf())
    fits, seconds = [], []
    truths = np.linspace(1.0, 6.0, 100)
    start = _resident()
    for i, tau in enumerate(truths):
        fit = program.fit(program.add("TCSPC", decay(1e5, i, (1.0, tau))), "Lifetime")
        program.api.model_curve_set("convolve.irf", response, fit_uid=fit)
        t0 = time.perf_counter()
        program.run(fit)
        seconds.append(time.perf_counter() - t0)
        fits.append(fit)
    z = []
    for fit, tau in zip(fits, truths):
        p = program.parameters(fit)["t0"]
        z.append((p.value - tau) / p.error_estimate)
    assert np.mean(np.abs(z) < 1.0) == pytest.approx(0.68, abs=0.16)
    assert np.median(seconds[-10:]) < 3.0 * np.median(seconds[:10])
    assert _resident() - start < 1000.0
