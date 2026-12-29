"""The ALEX Suite's Simple mode: drop the files, read the results -- no other input.

Simple shows two steps, 1. Files and 2. Results; the files arriving start the whole analysis
(:func:`..api.auto.run_auto`: alternation, CUSUM-SPRT search, background, accurate FRET, burst
variance, cleanup, PDA) with the headless batch's choices, and every choice is listed in the results. Its
container, setup and run then feed Advanced, which has every step.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from chisurf.plugins.emtk_test_input import Driver


@pytest.fixture
def hub(tmp_path, monkeypatch):
    for key in ("CHISURF_SETTINGS_DIR", "MMFDB_SETTINGS_DIR", "NDXPLORER_SETTINGS_DIR"):
        (tmp_path / key).mkdir()
        monkeypatch.setenv(key, str(tmp_path / key))
    from chisurf.plugins.burst.alex_suite.gui.native import create_app

    app = create_app()
    yield app
    app.close()


def test_simple_is_files_and_results(hub):
    assert not hub.advanced
    assert hub.shown_roles() == ["data", "results"]
    assert hub.selected == "data"
    hub.set_advanced(True)
    assert "results" not in hub.shown_roles() and "cleanup" in hub.shown_roles()
    hub.set_advanced(False)
    assert hub.selected in ("data", "results")


def test_finish_is_offered_at_the_end_and_asks_before_it_closes(hub, monkeypatch):
    """Bursts alone offered Finish, and pressing it looked for a lifetime fit the suite does not have."""
    asked = []
    monkeypatch.setattr(
        hub.dialogs, "confirm", lambda title, text, on_answer: asked.append((text, on_answer))
    )
    hub.context.burst_folder = "bursts"
    assert not hub.show_finish()
    monkeypatch.setattr(hub, "step_done", lambda role: role == "cleanup")
    assert hub.show_finish()
    hub.finish()
    Driver(hub, (1200, 800)).draw(3)
    text, answer = asked[0]
    assert "ALEX Suite" in text and not hub.close_requested
    answer(True)
    assert hub.close_requested


def test_dropping_the_demo_runs_everything_with_no_input(hub):
    from chisurf.plugins.burst.alex_suite.api import auto

    drv = Driver(hub, (1200, 800))
    drv.draw(3)
    strings = drv.draw(2).strings
    assert "1. Files" in strings and "2. Results" in strings
    drv.draw(4)
    rect = hub._target_rect("load_example")
    assert rect is not None, hub.status
    drv.click(rect)  # the one action Simple needs: give it files
    drv.draw(2)
    assert hub.selected == "results", (hub.status, hub.context.raw_files)
    model = hub.children["results"].model
    end = time.monotonic() + 600
    while model.running and time.monotonic() < end:
        time.sleep(0.1)
        drv.draw(1)
    drv.draw(3)
    assert model.result is not None, model.status_text
    steps = [step for step, _text in model.result.choices]
    # one choice per declared burst variance analysis the demo's setup allows (BVA, SVA), and a
    # note for the ones it does not (AVA: the demo's detectors are not polarisation resolved)
    from chisurf.core.fluorescence.burst import variance

    labels = [variance.analysis(n)["label"] for n in ("bva", "sva")]
    assert steps[:4] == ["Alternation", "Burst search", "Background", "Accurate FRET"]
    assert steps[4:6] == labels and "Burst variance" in steps
    assert steps[-1] == "Cleanup"
    assert "S/B 20" in model.result.report() and "static bound" in model.result.report()
    assert hub.finish_ready()
    # the defaults are the headless batch's
    assert auto.SEARCH["sb_ratio"] == 20.0 and auto.SEARCH["min_photons"] == 60
    assert auto.SELECTION["s_range"] == (0.3, 0.75)
    # the run is a dataset of the workspace, as after the search step: other tools can take it
    from chisurf.core.api import dataset_objects
    from chisurf.plugins.core.formats.address import canonical_address

    rows = [str(getattr(d, "address", "")) for d in dataset_objects()]
    assert canonical_address(str(model.result.run)) in rows, rows
    # Advanced opens on what Simple produced
    hub.set_advanced(True)
    assert Path(hub.context.burst_folder) == Path(model.result.run)
    # ... the setup step on the measured setup, not on the one proposed from the file's channels
    hub.select("setup")
    drv.draw(2)
    assert hub.children["setup"].selected_setup_name() == model.result.setup["setup_name"]
    assert "R|R" in hub.context.channel_settings["detectors"]
    assert "measured setup" in hub.status or hub.context.setup_name in hub.status, hub.status
    hub.select("cleanup")
    drv.draw(2)
    assert hub.children["cleanup"].model.run_path == model.result.run


def test_a_later_step_that_fails_keeps_the_map_of_accurate_fret(monkeypatch):
    """The plot went on saying "appears when accurate FRET is done" after the variance had failed."""
    import numpy as np

    from chisurf.plugins.burst.alex_suite.api import auto
    from chisurf.plugins.burst.alex_suite.gui.results_app import ResultsApp

    def failing_run(files, *, forster_radius, progress, result):
        result.choices.append(("Accurate FRET", "done"))
        result.es = (np.array([0.2, 0.8, np.nan]), np.array([0.5, 0.5, 0.5]))
        progress("5/6 Burst variance...")
        raise ValueError("no alternation")

    monkeypatch.setattr(auto, "run_auto", failing_run)
    app = ResultsApp()
    drv = Driver(app, (1000, 700))
    assert any("The E–S map appears" in s for s in drv.draw(2).strings)
    app.model.set_files(["a.pto"])
    app.model.wait(10.0)
    assert app.model.status_text.startswith("Stopped at 5/6 Burst variance: ")
    assert "The steps before it are done." in app.model.status_text
    points = app.model.es_points()
    assert [len(e) for e, _s in points.values()] == [2]  # no cleanup yet: one group, finite rows
    assert not any("The E–S map appears" in s for s in drv.draw(2).strings)
