"""The Burst cleanup step on a burst run of the simulated µs-ALEX demo."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.emtk_test_input import Driver

GUI = Path(__file__).parents[1] / "gui"


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    from chisurf.plugins.burst.alex_suite.api.auto import accurate_fret
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run

    address, setup = demo_run(tmp_path_factory.mktemp("cleanup"))
    accurate_fret(address, 52.0, 0)
    return address, setup


def test_cleanup_stores_a_mask(run):
    from chisurf.core.fluorescence.burst.cleanup import read_cleanup_mask
    from chisurf.plugins.burst.burst_cleanup.gui.cleanup_app import create_app as cleanup_app

    address, setup = run
    app = cleanup_app()
    app.model.set_run(address, setup)
    drv = Driver(app, (1200, 780))
    drv.draw(2)
    drv.click(app.item_rects["run"])
    app.model.wait(300)
    drv.draw(3)
    result = app.model.result
    assert result is not None, app.model.status_text
    assert np.array_equal(read_cleanup_mask(address), result.keep)
    assert {"|TGX-TRR| (ms)", "ALEX-2CDE", "Number of Photons", "Duration (ms)", "SVA"} == set(
        result.thresholds
    )
    assert len(app.model.histograms()) == 4


def test_the_sva_cut_is_reported_with_the_quantile_it_used(run):
    """A stored SVA was reported as 99 % whatever its quantile, and the oldest one was cut on."""
    from chisurf.core.fluorescence.burst import cleanup, variance

    address, setup = run
    for quantile in (0.95, 0.5):
        results, _notes = variance.analyse_run(address, setup, {"sva": {"quantile": quantile}})
        result = cleanup.compute_cleanup(address, setup)
        assert result.thresholds["SVA"] == quantile
        flagged = results["sva"][""].classes == 0
        assert flagged.any()
        assert np.array_equal(result.values["sva_static"] < 0.5, flagged)


def test_run_step_prefers_the_run_recorded_setup(monkeypatch):
    from chisurf.plugins.burst import workspace_io
    from chisurf.plugins.burst.alex_suite.gui import alternation_model
    from chisurf.plugins.burst.run_step import RunStepModel

    recorded = {"detectors": {"G|G": {"chs": [7]}}}
    monkeypatch.setattr(workspace_io, "recorded_setup_for_runs", lambda _runs: recorded)
    monkeypatch.setattr(
        alternation_model, "container_setup", lambda _path: {"detectors": {"G|G": {"chs": [3]}}}
    )
    assert RunStepModel._stored_setup("/tmp/m.pto/run") == recorded


def test_controls_have_tooltips_and_the_tour_points_at_them(run):
    sys.modules.pop("test", None)
    from chisurf.plugins.burst.burst_cleanup.gui.cleanup_app import create_app
    from test.gui.emtk_port_parity import emtk_inventory

    app = create_app()
    app.model.set_run(*run)
    Driver(app, (1200, 780)).draw(3)
    assert emtk_inventory(app, (1200, 780))["controls_without_tooltip"] == []
    for step in json.loads((GUI / "guide.json").read_text())["steps"]:
        name = (step.get("target") or {}).get("name")
        if name and name not in ("workspace_input_rows", "fences"):
            assert name in app.item_rects, name
