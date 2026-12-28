"""The burst variance tool on a real burst run of the simulated µs-ALEX demo: run, store, draw."""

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
    from chisurf.plugins.burst.burst_variance.tests.demo_run import demo_run

    return demo_run(tmp_path_factory.mktemp("variance"))


def test_run_stores_both_analyses_beside_the_bursts(run):
    from chisurf.core.fluorescence.burst import variance
    from chisurf.core.fluorescence.burst.table import read_burst_table
    from chisurf.plugins.burst.burst_variance.gui.app import create_app

    address, setup = run
    app = create_app()
    app.model.set_run(address, setup)
    drv = Driver(app, (1200, 780))
    drv.draw(2)
    drv.click(app.item_rects["run"])
    app.model.wait(600)
    drv.draw(3)
    assert app.model.result is not None, app.model.status_text
    table = read_burst_table(address)
    n = np.asarray(table["First Photon"]).size
    for c in variance.columns_of("bva") + variance.columns_of("sva"):  # the demo's analyses
        assert c["column"] in table, c["column"]
        assert np.asarray(table[c["column"]]).size == n, "one row per burst, untested included"
    # the demo's detectors are one channel each: AVA says so instead of storing anything
    assert not any(
        c["column"] in table
        for d in variance.detectors_of("ava")
        for c in variance.columns_of("ava", d)
    )
    assert any(
        note.endswith(
            "needs a detector with separate VV and VH channels, which this setup does not have."
        )
        for note in app.model.notes
    )
    for name in (variance.column("bva", "classes"), variance.column("sva", "classes")):
        classes = set(np.unique(np.asarray(table[name], float)).tolist())
        assert classes <= {-1.0, 0.0, 1.0} and (classes & {0.0, 1.0}), name
    # the legacy and duplicate columns are gone
    for gone in ("Proximity Ratio Std", "SD(Proximity)", "VA(Proximity)", "SVA p", "SVA chi2"):
        assert gone not in table, gone
    # static demo molecules: most tested bursts are inside their 95 % bounds
    bva = app.model.result["bva"][""].summary()
    sva = app.model.result["sva"][""].summary()
    assert bva["tested"] > 20 and bva["dynamic_fraction"] < 0.3, bva
    assert sva["tested"] > 20, sva
    for name in ("bva", "sva"):
        assert variance.analysis(name)["label"] in app.model.summary_text
    # bursts too short for two windows are not silently left out
    assert f"{n - sva['tested']} of {n} bursts untested" in app.model.summary_text
    assert ("shorter Window length" in app.model.summary_text) == (sva["tested"] < n / 2)
    for tab in range(len(app.plot_tabs)):
        app.model.tab = tab
        drv.draw(2)
    assert app.model.points("bva") and app.model.points("sva") and app.model.map_points("combined")
    # the settings tabs are the declared analyses, one each
    tabs = next(s for s in app.spec["sections"] if s.get("type") == "tabs")["sections"]
    assert [t["title"] for t in tabs] == [a["label"] for a in variance.ANALYSES.values()]


def test_controls_have_tooltips_and_the_tour_points_at_them(run):
    sys.modules.pop("test", None)
    from chisurf.plugins.burst.burst_variance.gui.app import create_app
    from test.gui.emtk_port_parity import emtk_inventory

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

    from chisurf.plugins.burst.burst_variance.cli.main import cli

    address, setup = run
    setup_file = tmp_path / "setup.json"
    setup_file.write_text(json.dumps(setup))
    out = CliRunner().invoke(cli, ["run", address, "--setup", str(setup_file), "--as-json"])
    assert out.exit_code == 0, out.output
    summary = json.loads(out.output[out.output.index("{") :])
    assert summary["bva"]["tested"] > 0 and summary["sva"]["tested"] > 0
    out = CliRunner().invoke(
        cli,
        [
            "run",
            address,
            "--setup",
            str(setup_file),
            "--analysis",
            "bva",
            "--set",
            "bva.photons_per_slice=10",
            "--no-store",
            "--as-json",
        ],
    )
    assert out.exit_code == 0, out.output
    only = json.loads(out.output[out.output.index("{") :])
    assert "bva" in only and "sva" not in only


def test_the_summary_is_shown_whole():
    """It was cut to one line: which bursts were not tested was in the tooltip only."""
    view = json.loads((GUI / "view.json").read_text(encoding="utf-8"))
    summary = next(s for s in view["sections"] if s.get("source") == "summary_text")
    assert summary["wrap"] is True
