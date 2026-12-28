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


def _four_linked_fits():
    """Four decays of 4 ns whose fits share the lifetime of the first; nothing is run."""
    program = Program()
    fits = [
        lifetime_fit(program, decay(1e5, seed, (1.0, 4.0), background=5.0)) for seed in range(4)
    ]
    lifetimes = [program.parameters(fit)["t0"] for fit in fits]
    for follower in lifetimes[1:]:
        follower.link = lifetimes[0]
    return program, fits


def _links_and_holds(program, fits):
    rows = [program.parameters(fit) for fit in fits]
    of = {id(row["t0"]): i for i, row in enumerate(rows)}
    follows = [None if r["t0"].link is None else of[id(r["t0"].link)] for r in rows]
    return follows, [r["t0"].fixed for r in rows], [r["background"].fixed for r in rows]


def test_fixing_one_parameter_does_not_fix_a_linked_one():
    """BFF holds the port of a follower; read as the user's choice, it stayed held once unlinked."""
    program, fits = _four_linked_fits()
    assert program.api.set_parameter_fixed("background", True, fit_uid=fits[1])["ok"]
    assert _links_and_holds(program, fits)[1] == [False] * 4
    follower = program.parameters(fits[1])["t0"]
    uid = str(follower.unique_identifier)
    assert program.api.unlink_parameter(uid, fit_uid=fits[1])["ok"] and not follower.is_linked
    assert "t0" in [p.name for p in program.model(fits[1]).parameters]
    # one held before it was linked is held again afterwards
    held = program.parameters(fits[2])["t0"]
    held.fixed = True
    assert held.is_linked and held.fixed
    held.link = None
    assert held.fixed


def _second_fit(program, fit):
    """What the program shows of a fit: free parameters, chi2r, values with errors."""
    free = [p.name for p in program.model(fit).parameters]
    rows = {n: (p.value, p.error_estimate) for n, p in program.parameters(fit).items() if n in free}
    return free, program.info(fit)["chi2r"], rows


@pytest.mark.parametrize("through_a_project", [False, True])
def test_a_fit_after_unlinking_is_that_of_a_fit_never_linked(tmp_path, through_a_project):
    """The lifetime stayed held at the other decay's 4 ns, with one free parameter too few."""

    def two_fits():
        program = Program()
        made = [
            lifetime_fit(program, decay(1e5, seed, (1.0, tau), background=5.0))
            for seed, tau in ((0, 4.0), (1, 3.0))
        ]
        return program, made

    def fix_background_and_run(program, fits):
        assert program.api.set_parameter_fixed("background", True, fit_uid=fits[1])["ok"]
        for fit in fits:
            program.run(fit)

    fresh, fits = two_fits()
    fix_background_and_run(fresh, fits)
    expected = _second_fit(fresh, fits[1])
    assert expected[0] == ["t0", "n0", "timeshift"]

    program, fits = two_fits()
    program.parameters(fits[1])["t0"].link = program.parameters(fits[0])["t0"]
    fix_background_and_run(program, fits)
    assert _second_fit(program, fits[1])[0] == ["n0", "timeshift"]
    if through_a_project:
        assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
        program = Program()
        assert program.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    uid = str(program.parameters(fits[1])["t0"].unique_identifier)
    assert program.api.unlink_parameter(uid, fit_uid=fits[1])["ok"]
    program.run(fits[1])
    free, chi2r, rows = _second_fit(program, fits[1])
    assert free == expected[0]
    assert chi2r == pytest.approx(expected[1], rel=1e-5)
    for name, (value, error) in expected[2].items():
        assert rows[name][0] == pytest.approx(value, abs=1e-2 * error), name
        assert rows[name][1] == pytest.approx(error, rel=1e-2), name


def test_a_project_keeps_who_follows_whom_and_what_is_fixed(tmp_path):
    program, fits = _four_linked_fits()
    program.parameters(fits[1])["t0"].fixed = True
    program.parameters(fits[2])["background"].fixed = True
    before = _links_and_holds(program, fits)
    assert before == ([None, 0, 0, 0], [False, True, False, False], [False, False, True, False])
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    assert _links_and_holds(again, fits) == before


def test_global_view_gives_the_links_back_and_the_fit_is_the_same(tmp_path):
    from chisurf.plugins.core.globalview.gui.model import GlobalViewModel
    from chisurf.plugins.core.globalview.gui.parameter_mutator import FittingClientParamMutator
    from chisurf.server.services import parameters as services

    program, fits = _four_linked_fits()

    class Mutator(FittingClientParamMutator):
        """The window's edits, addressed as it does, sent to this session."""

        def link(self, follower, master):
            return services.parameter_link(
                program.state,
                target_parameter_name=master.param.name,
                target_parameter_uid=master.param_uid,
                **self.address(follower),
            )

        def unlink(self, row):
            return services.parameter_unlink(program.state, **self.address(row))

        def set_value(self, row, value):
            return services.set_parameter_value(program.state, value=value, **self.address(row))

        def set_fixed(self, row, fixed):
            return services.set_parameter_fixed(program.state, fixed=fixed, **self.address(row))

    def run():
        return [program.run(fit)["chi2r"] for fit in fits]

    done = run()
    before = _links_and_holds(program, fits)
    window = GlobalViewModel(
        fits=lambda: list(program.state.fits), groups=lambda: [], mutator=Mutator()
    )
    path = str(tmp_path / "net.graphml")
    window.ask_save_path = lambda *_: path
    window.save_network()
    lifetimes = [program.parameters(fit)["t0"] for fit in fits]
    lifetimes[1].link = None
    lifetimes[1].value = 2.0
    lifetimes[0].fixed = True
    window.rebuild(force=True)
    window.load_network(path)
    assert "3 of 3 links" in window.status
    assert _links_and_holds(program, fits) == before
    assert run() == pytest.approx(done, rel=1e-4)
    assert lifetimes[0].value == pytest.approx(4.0, abs=0.05)
