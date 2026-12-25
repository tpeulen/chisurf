"""The Record tool's test mode: live data, nothing written, a rolling integration time, and
device edits that take effect at once (the test run restarts with them).

The simulator stands in for the device: the restart is the model's (stop, send, start), the same
for every source.
"""

from __future__ import annotations

import time

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SIZE = (1500, 950)


def _pump(ui, until, timeout=120.0):
    end = time.monotonic() + timeout
    while not until():
        ui.draw(1)
        assert time.monotonic() < end, "the waited-for state never arrived"


def _total(snap):
    return sum(int(np.sum(h)) for h in ((snap or {}).get("channel_decays") or {}).values())


def test_a_test_run_writes_nothing_and_shows_the_last_integration_time(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        model.test_mode = True
        model.test_window_s = 0.2
        ui.draw(2)
        assert "test_window_s" in app.form.rects  # shown with test mode on
        assert model.start(), model.status_detail
        assert model.saved_path is None
        _pump(
            ui,
            lambda: (
                model.session.decay_window_s == 0.2
                and (model.snapshot or {}).get("channel_decays_window_s") == 0.2
                and model.session._received[0] > 20000
            ),
        )
        model.poll(force=True)
        shown = _total(model.snapshot)
        whole = sum(int(h.sum()) for h in model.session._channel_decays.values())
        assert 0 < shown < whole, (shown, whole)
        model.stop()
        _pump(ui, lambda: not model.running)
        assert not list((tmp_path / "rec").rglob("*.ptu"))
    finally:
        app.close()


def test_an_edit_during_a_test_run_restarts_it(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        model.test_mode = True
        assert model.start()
        first = model.session
        _pump(ui, lambda: first.running and first._received[0] > 0)
        assert model.test_live_edit()
        _pump(ui, lambda: model.session is not first and model.running)
        assert model.test_mode and model.saved_path is None
        model.stop()
        _pump(ui, lambda: not model.running)
        # a recording never restarts on an edit
        model.test_mode = False
        assert model.start()
        rec = model.session
        assert not model.test_live_edit()
        assert model.session is rec and model.running
        model.stop()
        _pump(ui, lambda: not model.running)
    finally:
        app.close()


def test_an_fcs_test_run_shows_the_last_integration_interval(tmp_path, monkeypatch):
    """SymPhoTime's test FCS: each integration time is correlated afresh; the view holds the
    last completed interval while the next one builds."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        model.mode = "fcs"
        model.load_example()
        model.test_mode = True
        model.test_window_s = 0.5
        assert model.start(), model.status_detail
        _pump(ui, lambda: model.session._held is not None and model.session._received[0] > 0)
        # the snapshot is taken without waiting on the analysis lock: wait for a filled one
        _pump(
            ui, lambda: model.poll(force=True) or int((model.snapshot or {}).get("photons", 0)) > 0
        )
        held = int(model.snapshot.get("photons", 0))
        assert 0 < held < model.session._received[0]
        assert len((model.snapshot.get("correlations") or {}).get("all", {}).get("g", [])) > 0
        model.stop()
        _pump(ui, lambda: not model.running)
        assert not list((tmp_path / "rec").rglob("*.ptu"))
    finally:
        app.close()


def test_simple_and_advanced_switch_while_a_run_goes_on(tmp_path, monkeypatch):
    """Only the views change: the Advanced docks come and go, the run is not touched.
    Guided (its wizard runs the measurement) is refused while a run goes on."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        model.test_mode = True
        assert model.start()
        session = model.session
        _pump(ui, lambda: session.running and session._received[0] > 0)
        assert model.enabled("ui_mode")
        model.ui_mode = "advanced"
        assert model.ui_mode_changed() and model.advanced
        ui.draw(3)
        assert app.docks.windows["settings"].visible
        model.ui_mode = "simple"
        assert model.ui_mode_changed() and not model.advanced
        ui.draw(3)
        assert not app.docks.windows["settings"].visible
        model.ui_mode = "calibration"  # a modal mode: refused during a run
        assert not model.ui_mode_changed() and model.ui_mode == "simple"
        assert model.session is session and model.running
        model.stop()
        _pump(ui, lambda: not model.running)
    finally:
        app.close()


def test_test_mode_hides_photon_saving(tmp_path, monkeypatch):
    """Instrument setup stores nothing: no recording name, no Store photons, no Saved."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.draw(2)
        assert {"run_name", "recording_store"} <= set(app.form.rects)
        model.ui_mode = "test"
        assert model.ui_mode_changed() and model.test_mode
        app.form.rects.clear()
        ui.draw(2)
        assert "run_name" not in app.form.rects and "recording_store" not in app.form.rects
        assert "Store photons" not in ui.strings()
    finally:
        app.close()


def test_alignment_in_test_mode_pins_the_rates_mean(tmp_path, monkeypatch):
    """Test mode's trace is the count rates over time; Set to mean pins each stream's mean as
    a dashed line and says how far each rate is from it -- for aligning the setup."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        model.ui_mode = "test"
        assert model.ui_mode_changed()
        assert model.start(), model.status_detail
        _pump(
            ui,
            lambda: (
                model.poll(force=True) or ((model.snapshot or {}).get("trace") or {}).get("counts")
            ),
        )
        _pump(ui, lambda: len(model.rate_means_khz()) > 0)
        app.focus_dock("plot_trace")
        ui.draw(2)
        assert "set_rates_to_mean" in app.form.rects
        ui.click("set_rates_to_mean")
        ref = model.rate_reference_khz
        assert ref and all(v >= 0 for v in ref.values())
        ui.draw(2)
        assert any("%)" in s for s in ui.strings())
        model.clear_rate_reference()
        assert model.rate_reference_khz == {}
        model.stop()
        _pump(ui, lambda: not model.running)
    finally:
        app.close()
