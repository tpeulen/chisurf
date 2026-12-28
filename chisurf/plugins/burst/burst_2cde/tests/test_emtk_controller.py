"""Native workflow orchestration exercises the real backend boundaries."""

import threading
from pathlib import Path

import pandas as pd
import pytest

from chisurf.plugins.burst.burst_2cde.core import computation as core
from chisurf.plugins.burst.burst_2cde.gui.app import BurstTwoCdeApp
from chisurf.plugins.burst.burst_2cde.gui.controller import TwoCdeController
from chisurf.plugins.burst.burst_2cde.gui.view_model import TwoCdeViewModel


def test_native_compute_snapshot_output_and_unlock(tmp_path, monkeypatch):
    model = TwoCdeViewModel()
    model.set_folder(tmp_path)
    ctrl = TwoCdeController(model)
    table = pd.DataFrame({"Proximity Ratio": [0.4], core.COLUMN_FRET_2CDE: [12.0]})
    monkeypatch.setattr(core, "read_burst_analysis", lambda *args, **kw: (table, {}))
    settings = []
    monkeypatch.setattr(core, "compute_2cde", lambda df, tttrs, **kw: settings.append(kw) or df)
    written = []
    monkeypatch.setattr(
        core, "write_2cde_container", lambda df, variant, **kw: written.append(variant) or []
    )
    try:
        ctrl.run()
        assert model.is_locked
        model.variant = "alex"
        ctrl._future.result(timeout=5)
        ctrl.poll()
        assert settings[0]["tau"] == pytest.approx(100e-6)
        assert settings[0]["variant"] == "fret"
        assert written == ["fret"]
        assert model.last_computed_variant == "fret"
        assert not model.is_locked and not model.is_running
    finally:
        ctrl.close()


def test_native_stop_discards_result_and_does_not_write(tmp_path, monkeypatch):
    model = TwoCdeViewModel()
    model.set_folder(tmp_path)
    ctrl = TwoCdeController(model)
    ready, release = threading.Event(), threading.Event()

    def read(*args, **kwargs):
        ready.set()
        assert release.wait(5)
        return pd.DataFrame(), {}

    monkeypatch.setattr(core, "read_burst_analysis", read)
    writes = []
    monkeypatch.setattr(core, "write_2cde_container", lambda *args, **kw: writes.append(True) or [])
    try:
        ctrl.run()
        assert ready.wait(5)
        ctrl.stop()
        release.set()
        try:
            ctrl._future.result(timeout=5)
        except InterruptedError:
            pass
        ctrl.poll()
        assert model.df is None and not writes
        assert not model.is_running
        assert "cancelled" in model.status_text
    finally:
        release.set()
        ctrl.close()


def test_a_new_run_does_not_wait_for_the_old_computation(tmp_path, monkeypatch):
    """The bursts changed while 2CDE computed: the old run's result is not shown for the new run."""
    release = {"old": threading.Event(), "new": threading.Event()}
    started = threading.Event()

    def read(folder, *args, **kwargs):
        name = Path(folder).name
        started.set()
        assert release[name].wait(5)
        return pd.DataFrame({"run": [name], core.COLUMN_FRET_2CDE: [12.0]}), {}

    monkeypatch.setattr(core, "read_burst_analysis", read)
    monkeypatch.setattr(core, "compute_2cde", lambda df, tttrs, **kw: df)
    monkeypatch.setattr(core, "write_2cde_container", lambda *args, **kw: [])
    for name in release:
        (tmp_path / name).mkdir()
    model = TwoCdeViewModel()
    ctrl = TwoCdeController(model)
    try:
        model.set_folder(tmp_path / "old")
        ctrl.run()
        old = ctrl._future
        assert started.wait(5)
        ctrl.release()
        assert not model.is_running and not model.is_locked
        model.set_folder(tmp_path / "new")
        assert model.df is None
        ctrl.run()
        release["old"].set()
        with pytest.raises(InterruptedError):
            old.result(timeout=5)
        ctrl.poll()
        assert model.df is None and model.is_running
        release["new"].set()
        ctrl._future.result(timeout=5)
        ctrl.poll()
        assert list(model.df["run"]) == ["new"]
        assert model.computed_settings["variant"] == "fret"
    finally:
        for event in release.values():
            event.set()
        ctrl.close()


def test_native_app_has_wired_workflow_and_refuses_a_non_burst_input(tmp_path):
    import pytest

    from chisurf.plugins.burst.burst_2cde.gui.app import receive_bursts

    app = BurstTwoCdeApp()
    try:
        assert app.two_cde_gui.on_run == app.controller.run
        stray = tmp_path / "run.ptu"
        with pytest.raises(ValueError, match="not a burst run"):
            receive_bursts(app, {"folder": str(stray), "datasets": ["uid-1"]})
        assert app.model.folder == ""
    finally:
        app.controller.close()


def test_a_setup_without_an_acceptor_computes_nothing(tmp_path, monkeypatch):
    """One colour (G|G alone, as in the example): 2CDE took channels 1 and 9 of its own form for the acceptor."""
    model = TwoCdeViewModel()
    model.set_folder(tmp_path)
    model.apply_channel_settings({"detectors": {"G|G": {"chs": [0, 1]}}})
    assert (model.donor_channels, model.acceptor_channels) == ([0, 1], [])
    assert "R|G" in model.can_run()
    monkeypatch.setattr(core, "read_burst_analysis", lambda *a, **k: pytest.fail("it computed"))
    ctrl = TwoCdeController(model)
    try:
        ctrl.run()
        assert not model.is_running and "acceptor" in model.status_text
    finally:
        ctrl.close()
    model.apply_channel_settings({"detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [2, 3]}}})
    assert model.acceptor_channels == [2, 3] and model.can_run() is None


def test_the_map_holds_every_burst():
    """The map ended at 0 and at the 99.5 % quantile while the axis went on: bursts were missing in it."""
    import numpy as np

    from chisurf.plugins.burst.burst_2cde.gui.app import BurstTwoCdeGui

    e = np.linspace(0.05, 0.95, 400)
    y = np.full(400, 10.0)
    y[:3] = (-85.0, 60.0, 180.0)
    gui = BurstTwoCdeGui(model=TwoCdeViewModel())
    grid, (rows, cols), ((_, low), (_, top)) = gui._burst_histogram(e, y)
    assert int(round(np.expm1(grid).sum())) == 400 and grid.size == rows * cols
    assert low <= -85.0 and top >= 180.0
