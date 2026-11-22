"""The Burst cleanup and burst-wise PDA steps on a burst run of the simulated µs-ALEX demo."""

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

    address, setup = demo_run(tmp_path_factory.mktemp("pda"))
    accurate_fret(address, 52.0, 0)
    return address, setup


def test_cleanup_stores_a_mask_the_pda_reads(run):
    from chisurf.core.fluorescence.burst.cleanup import read_cleanup_mask
    from chisurf.plugins.burst.burst_pda.gui.cleanup_app import create_app as cleanup_app
    from chisurf.plugins.burst.burst_pda.gui.pda_app import create_app as pda_app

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
    assert {"|TGX-TRR| (ms)", "ALEX-2CDE", "Number of Photons", "Duration (ms)", "SVA"} == set(result.thresholds)
    assert len(app.model.histograms()) == 4

    pda = pda_app()
    pda.model.set_run(address, setup)
    pda.model.states = "1,2"
    assert pda.run_step()
    pda.model.wait(600)
    assert pda.model.result is not None, pda.model.status_text
    sel = pda.model.result.selection
    assert sel["bursts_selected"] == int((result.keep & result.selected).sum())
    assert Path(pda.model.result.session).is_file()
    data, models = pda.model.curves()
    assert data is not None and len(models) == 2


@pytest.mark.parametrize("factory,guide", [("cleanup_app", "cleanup_guide.json"), ("pda_app", "guide.json")])
def test_controls_have_tooltips_and_the_tour_points_at_them(run, factory, guide):
    sys.modules.pop("test", None)
    import importlib

    from test.gui.emtk_port_parity import emtk_inventory

    app = importlib.import_module(f"chisurf.plugins.burst.burst_pda.gui.{factory}").create_app()
    app.model.set_run(*run)
    Driver(app, (1200, 780)).draw(3)
    assert emtk_inventory(app, (1200, 780))["controls_without_tooltip"] == []
    for step in json.loads((GUI / guide).read_text())["steps"]:
        name = (step.get("target") or {}).get("name")
        if name and name not in ("workspace_input_rows", "fences", "pda_plot"):
            assert name in app.item_rects, name
