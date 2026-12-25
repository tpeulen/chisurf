"""Burst FCS correlates a run of a measurement's ``.pto`` and writes the diffusion times back into it.

The Runs table lists the burst searches of the container among the inputs; the one picked is the burst table that is
correlated, over the container's own photons. The data is the demonstration stream (8 bursts, two detectors) packed into
a container with a full run and a run of its first three bursts.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from chisurf.core.datastore import numeric_column
from chisurf.plugins.burst.burst_fcs_correlator import demo
from chisurf.plugins.burst.burst_fcs_correlator.core import algorithms as core
from chisurf.plugins.burst.burst_fcs_correlator.gui.controller import BurstFcsController
from chisurf.plugins.burst.burst_selection.api.io import write_container
from chisurf.plugins.core.formats.pto import Measurement

from .driving import BIG, BurstDriver, hermetic_env

FULL, FIRST3 = "runFull#1", "runFirst3#2"
PAIRS = [{"pair_name": "ACF_0", "chs_a": [0], "chs_b": [0]}]


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)


def burst_table(ranges) -> pd.DataFrame:
    """A burst table as the container stores it: zero rows between the bursts, as a ``.bur`` has them."""
    n = len(ranges)
    table = pd.DataFrame(
        {
            "First Photon": np.zeros(2 * n + 1),
            "Last Photon": np.zeros(2 * n + 1),
            "First File": ["0"] * (2 * n + 1),
        }
    )
    table.loc[1::2, "First Photon"] = [a for a, _ in ranges]
    table.loc[1::2, "Last Photon"] = [b for _, b in ranges]
    table.loc[1::2, "First File"] = demo.SPC_FILENAME
    return table


@pytest.fixture
def container(tmp_path) -> Path:
    """``<tmp>/burst_fcs_demo.pto``: the demo's photons with a full and a three-burst search."""
    raw = demo.make_demo(tmp_path / "demo").parent / demo.SPC_FILENAME
    ranges = demo.photon_stream()[3]
    write_container(raw, burst_table(ranges), parameters={"run": 1}, run=FULL)
    write_container(raw, burst_table(ranges[:3]), parameters={"run": 2}, run=FIRST3)
    return raw.with_suffix(".pto")


def wait(ctrl: BurstFcsController, timeout: float = 60.0) -> None:
    end = time.monotonic() + timeout
    while ctrl._future is not None and time.monotonic() < end:
        time.sleep(0.02)
        ctrl.poll()
    assert ctrl._future is None and not ctrl.running


def test_a_run_of_a_container_has_one_range_per_burst_row(container):
    raw, ranges = core.parse_burst_container(f"{container}/{FIRST3}")
    assert raw == container.resolve() and len(ranges) == 3
    assert all(stop > start for start, stop in ranges)


def test_picking_a_run_correlates_that_run_and_writes_into_the_container(container):
    ctrl = BurstFcsController()
    try:
        ctrl.apply_pairs(__import__("json").dumps(PAIRS))
        ctrl.add_files([str(container)])
        rows = ctrl.run_rows()
        assert [r["run_name"] for r in rows] == [FULL, FIRST3]
        ctrl.select_run(rows[1])
        assert ctrl.files == [f"{container}/{FIRST3}"]
        ctrl._on_run()
        wait(ctrl)
        assert {c["burst_index"] for c in ctrl._curves} <= {0, 1, 2}
        assert ctrl._curves, ctrl.status
        with Measurement.open(container, writable=False) as m:
            table = m.get_store("burst fcs")
        assert set(numeric_column(table, "Burst Index")) <= {0.0, 1.0, 2.0}
        assert not list(container.parent.glob("**/td4"))

        ctrl.select_run(rows[0])
        assert ctrl._curves == [] and ctrl.files == [f"{container}/{FULL}"]
        ctrl._on_run()
        wait(ctrl)
        assert max(c["burst_index"] for c in ctrl._curves) > 2
    finally:
        ctrl.close()


def test_selected_burst_ranges_keep_original_source_row_indices(container):
    ctrl = BurstFcsController()
    try:
        run = f"{container}/{FULL}"
        _raw, ranges = core.parse_burst_container(run)
        ctrl.add_files([run])
        ctrl.selection_ranges[run] = [ranges[1], ranges[4]]
        ctrl.selection_label = "population"
        ctrl.apply_pairs(__import__("json").dumps(PAIRS))
        ctrl._on_run()
        wait(ctrl)
        assert ctrl._curves, ctrl.status
        assert {curve["burst_index"] for curve in ctrl._curves} == {1, 4}
        assert ctrl._run_parameters["selected_burst_indices"][run] == [1, 4]
        with Measurement.open(container, writable=False) as m:
            table = m.get_store("burst fcs")
        assert set(numeric_column(table, "Burst Index")) == {1.0, 4.0}
    finally:
        ctrl.close()


def test_ambiguous_or_missing_selected_ranges_are_rejected():
    ctrl = BurstFcsController()
    try:
        ctrl.selection_ranges["a"] = [(1, 2)]
        with pytest.raises(ValueError, match="uniquely"):
            ctrl._selected_ranges("a", [(1, 2), (1, 2)])
        with pytest.raises(ValueError, match="uniquely"):
            ctrl._selected_ranges("a", [(3, 4)])
    finally:
        ctrl.close()


def test_the_view_spec_has_no_run_picker_of_its_own():
    """The runs are rows of the Datasets workspace (the Input section lists them)."""
    from chisurf.plugins.burst.burst_fcs_correlator.gui import app

    text = (Path(app.__file__).parent / "burst_fcs_emtk.view.json").read_text(encoding="utf-8")
    assert "run_rows" not in text and "select_run" not in text


def test_picking_runs_in_the_input_section_lists_them(container):
    """The container's runs are workspace rows; the picked ones become the inputs."""
    from chisurf.core.api import dataset_container
    from chisurf.plugins.burst.burst_fcs_correlator.gui.app import create_app
    from chisurf.plugins.burst.workspace_io import register_container

    held = dataset_container()
    before = list(held)
    app = create_app()
    try:
        register_container(container)
        drv = BurstDriver(app, BIG)
        drv.draw(3)
        model = app._input
        for run in (FULL, FIRST3):
            app.controller.files.clear()
            model.workspace_input_selection = [
                r for r in model.workspace_input_rows() if r["name"] == run
            ]
            model.workspace_input_use()
            drv.draw(2)
            assert app.controller.files == [f"{container}/{run}"]
    finally:
        app.close()
        held[:] = before
