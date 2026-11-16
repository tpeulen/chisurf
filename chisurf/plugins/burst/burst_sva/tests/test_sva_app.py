"""The SVA tool on a real burst run of the simulated µs-ALEX demo: run, store, read back, draw."""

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
    from .demo_run import demo_run

    return demo_run(tmp_path_factory.mktemp("sva"))


def test_run_stores_the_declared_columns_beside_the_bursts(run):
    from chisurf.core.fluorescence.burst import sva
    from chisurf.plugins.burst.burst_sva.gui.app import create_app

    address, setup = run
    app = create_app()
    app.model.set_run(address, setup)
    drv = Driver(app, (1200, 780))
    drv.draw(2)
    drv.click(app.item_rects["run"])  # the form's own Run SVA button
    app.model.wait(300)
    drv.draw(3)
    assert app.model.result is not None, app.model.status_text
    stored = sva.read_sva(address)
    assert set(stored) == {c["column"] for c in sva.COLUMNS}
    n = np.asarray(__import__("chisurf.core.fluorescence.burst.table", fromlist=["x"]).read_burst_table(address)["First Photon"]).size
    assert all(v.size == n for v in stored.values()), "one row per burst, untested bursts included"
    assert app.model.points() and app.model.curves()
    assert "static region" in app.model.summary_text


def test_controls_have_tooltips_and_the_tour_points_at_them(run):
    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import emtk_inventory

    from chisurf.plugins.burst.burst_sva.gui.app import create_app

    app = create_app()
    app.model.set_run(*run)
    Driver(app, (1200, 780)).draw(3)
    assert emtk_inventory(app, (1200, 780))["controls_without_tooltip"] == []
    for step in json.loads((GUI / "guide.json").read_text())["steps"]:
        name = (step.get("target") or {}).get("name")
        if name and name != "workspace_input_rows":
            assert name in app.item_rects, name


def test_cli_prints_and_stores(run, tmp_path):
    from click.testing import CliRunner

    from chisurf.plugins.burst.burst_sva.cli.main import cli

    address, setup = run
    setup_file = tmp_path / "setup.json"
    setup_file.write_text(json.dumps(setup))
    out = CliRunner().invoke(cli, ["run", address, "--setup", str(setup_file), "--as-json"])
    assert out.exit_code == 0, out.output
    summary = json.loads(out.output[out.output.index("{"):])
    assert summary["tested"] >= 0 and summary["stored"]
