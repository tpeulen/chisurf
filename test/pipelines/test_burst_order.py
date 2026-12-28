"""Burst Analysis when steps are repeated, changed or skipped: no result of bursts that are gone
is shown as the present one, and a measurement in several files is analysed whole."""

from __future__ import annotations

import threading

import pytest

from chisurf.core.datastore import row_count
from chisurf.plugins.core.formats.address import canonical_address
from chisurf.plugins.ndxplorer.calibration_bridge import background_from_container

from .conftest import split
from .runs import bursts, results, stored
from .truth import Truth, simulate

FEWER = 100  # photons per burst of the second search (the first uses the default, 60)


def test_a_second_search_replaces_what_every_step_shows(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    (first,) = window.search(split(pie, workspace / "data", 1))
    for role in ("fusion", "variance", "two_cde", "browser", "accurate_fret", "burst_fcs"):
        window.open(role)
    window["two_cde"].controller.run()
    h2mm = window.open("h2mm")
    h2mm.model.max_states, h2mm.model.restarts = 2, 1
    h2mm.run()
    kinetics = window.open("burst_gs")
    kinetics.model.max_bursts = 40
    kinetics.controller.run()
    window.settle()
    assert row_count(window["two_cde"].model.df) == bursts(first)
    assert h2mm.model.result is not None and kinetics.model.analysis is not None
    assert {"gs states", "gs rates"} <= stored(first), kinetics.model.results_text

    (second,) = window.search(min_photons=FEWER)
    count = bursts(second)
    assert second != first and 0 < count < bursts(first)

    # what computes or loads by itself holds the new bursts ...
    assert window["variance"].model.run_path == second
    analysis = next(iter(window["variance"].model.result["bva"].values()))
    assert analysis.sd.size == count
    assert row_count(window["browser"].model.table) == count
    assert window["accurate_fret"].model.filename == second
    assert window["burst_fcs"].controller.files == [second]
    assert "background" in results(second)
    assert background_from_container(first) != background_from_container(second)
    # ... and what waits for its button holds none
    assert window["two_cde"].model.folder == second and window["two_cde"].model.df is None
    assert h2mm.model.input_path() == second and h2mm.model.result is None
    assert "not been fitted" in h2mm.model.status_text
    assert kinetics.model.bur_files == [second] and kinetics.model.analysis is None
    assert window["fusion"].model.folder == second


@pytest.mark.parametrize("advanced", [False, True], ids=["simple", "advanced"])
def test_every_file_of_a_measurement_is_analysed(hub, pie, workspace, advanced):
    window = hub(pie.truth, advanced=advanced)
    for settings in ({}, {"min_photons": FEWER}):  # and again after a second search
        runs = window.search(None if settings else split(pie, workspace / "data", 3), **settings)
        if advanced:
            window.open("variance")
            window.open("two_cde").controller.run()
            window.settle()
        assert len(runs) == 3
        for run in runs:
            assert {"bva", "sva", "2cde fret", "background"} <= results(run), run


def test_fusing_a_measurement_in_three_files_keeps_all_of_them(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    runs = window.search(split(pie, workspace / "data", 3))
    before = [bursts(r) for r in runs]
    fusion = window.open("fusion")
    fusion.controller.run()
    window.settle()

    fused = window.runs
    assert [r.split(" fused")[0] for r in fused] == runs
    after = [bursts(r) for r in fused]
    assert all(0 < a <= b for a, b in zip(after, before)) and sum(after) < sum(before)
    assert [canonical_address(p) for p in window["mle"].model.session.bur_files] == fused
    assert window.open("burst_fcs").controller.files == fused
    # a new search is of the photons: the fused bursts are not the present ones any more
    assert all("fused" not in r for r in window.search(min_photons=FEWER))


def test_a_search_or_fit_ends_while_another_step_is_open(hub, pie, workspace):
    from chisurf.plugins.burst.burst_analysis.gui.native import receive_photons

    window = hub(pie.truth, advanced=True)
    window.app.select("data")
    files = split(pie, workspace / "data", 1)
    receive_photons(window.app, {"files": [str(f) for f in files]})
    window.driver.draw(2)
    window.app.select("selection")
    window.driver.draw(2)
    window.driver.click(window.app.item_rects["next"])
    window.app.select("data")
    window.settle()
    assert len(window.runs) == 1

    h2mm = window.open("h2mm")
    h2mm.model.max_states, h2mm.model.restarts = 2, 1
    h2mm.run()
    window.open("browser")
    assert h2mm.model.result is not None and not window.app._finish_busy()


def test_a_changed_setup_says_that_the_bursts_are_older(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    window.search(split(pie, workspace / "data", 1))
    assert not window.app.search_outdated()
    assert window.app.badge("selection") == "✓"

    detectors = window.app.setup_model.data["detectors"]
    start, stop = detectors["G|G"]["micro_time_ranges"][0]
    detectors["G|G"]["micro_time_ranges"] = [[start, stop - 200]]
    window.app.setup_model.changed()
    window.app._hub_setup_changed(window.app.setup_model.get_settings())
    window.app._outdated = (0.0, False)  # looked up a few times a second
    window.settle()
    window.app._outdated = (0.0, False)
    assert window.app.search_outdated()
    assert window.app.badge("selection") == "•"
    assert "run 2. Burst Selection again" in window.app.summary()

    window.search()
    window.app._outdated = (0.0, False)
    assert not window.app.search_outdated()


def test_a_step_that_reads_one_run_says_so(hub, pie, workspace):
    window = hub(pie.truth, advanced=True)
    window.search(split(pie, workspace / "data", 3))
    window.open("browser")
    assert "the first of 3 measurements" in window.app.summary()
    window.open("variance")
    assert "the first of" not in window.app.summary()


def test_a_result_belongs_to_the_run_it_was_computed_for():
    """The run is replaced while its computation runs: that result is not shown for the new run,
    and the new run can be computed at once."""
    from chisurf.plugins.burst.run_step import RunStepModel

    release = {"a": threading.Event(), "b": threading.Event()}
    started = threading.Event()

    class Step(RunStepModel):
        def compute(self):
            run = self.run_path
            started.set()
            release[run].wait(20)
            assert self.run_path == run  # it works on the run it was started with
            return f"result of {run}", "done"

    step = Step()
    step.set_run("a", {})
    assert step.run()
    first = step._thread
    assert started.wait(20)
    step.set_run("b", {})
    assert not step.running and step.run()
    release["a"].set()
    first.join(20)
    assert not step.poll() and step.result is None
    release["b"].set()
    step.wait(20)
    assert step.result == "result of b"


def test_a_search_that_finds_nothing_stops_the_workflow(hub, pie, workspace):
    """The bursts of the search before leave every step, and Next stays at Burst Selection."""
    window = hub(pie.truth, advanced=True)
    window.search(split(pie, workspace / "data", 1))
    for role in ("variance", "two_cde", "browser", "accurate_fret"):
        window.open(role)
    window["two_cde"].controller.run()
    window.settle()
    window.search(min_photons=100_000)

    app = window.app
    assert not window["mle"].model.burst_results and not app.step_done("mle")
    assert app.selected == "selection" and "No bursts found" in app.status
    assert not app.step_done("selection") and not app.panel_enabled("variance")
    assert not app.badge("variance") and not app.badge("mle")
    assert window["variance"].model.result is None
    assert window["two_cde"].model.df is None
    assert window["browser"].model.table is None
    assert not window["accurate_fret"].model._columns

    window.search(min_photons=60)
    assert app.step_done("selection") and window["variance"].model.result is not None


def test_a_file_without_bursts_does_not_stop_the_others(hub, pie, workspace):
    (full,) = split(pie, workspace / "data", 1)
    quiet = simulate(Truth(excitation="pie", seconds=1.0, molecules=1e-4, seed=3))
    empty = quiet.write(workspace / "data" / "a_quiet.ptu")
    window = hub(pie.truth, advanced=True)
    window.search([empty, full])
    (run,) = window.runs
    assert "m0" in run and bursts(run) > 100
    window.open("variance")
    assert "no bursts: a_quiet.ptu" in window.app.summary()
    analysis = next(iter(window["variance"].model.result["bva"].values()))
    assert analysis.sd.size == bursts(run)
