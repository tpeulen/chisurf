"""The live correlator's settings (Settings: Correlation) and the correlation functions an
integrated run keeps beside its recording."""

import json
import time

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.live.fcs import LiveCorrelations
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SETUP = {"detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}}, "polarization_resolved": True}


def test_every_combination_and_the_lag_limit():
    setup = LiveCorrelations(1e-8, SETUP)
    every = LiveCorrelations(1e-8, SETUP, combinations="all")
    assert set(setup.defs) <= set(every.defs)
    singles = [k for k, (a, b) in every.defs.items() if b is None and len(a) == 1]
    pairs = [k for k, (a, b) in every.defs.items() if b is not None and len(a) == len(b) == 1]
    assert len(singles) == 4 and len(pairs) == 6      # 4 inputs: each alone, every pair
    rng = np.random.default_rng(0)
    macro = np.cumsum(rng.integers(1, 2000, 50000)).astype(np.uint64)
    ch = rng.integers(0, 4, macro.size)
    for frac in (0.5, 0.1):
        c = LiveCorrelations(1e-8, SETUP, max_lag_fraction=frac)
        c.push_np(macro, ch)
        c.flush()
        span = float(macro[-1] - macro[0]) * 1e-8
        assert c.snapshot()["all"]["tau_s"].max() <= frac * span


def test_an_integrated_fcs_run_keeps_its_correlations(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.mode = "fcs"
        model.mode_changed()
        model.load_example()
        model.ui_mode = "advanced"
        model.ui_mode_changed()
        model.corr_combinations = "all"
        model.corr_selected = None
        model.stop_after, model.duration_s = True, 2.0
        assert model.start()
        assert model.session.correlation_settings["combinations"] == "all"
        end = time.monotonic() + 120
        while model.running:
            ui.draw(1)
            assert time.monotonic() < end
        ui.draw(2)
        path = model.saved_path.with_suffix(".correlations.json")
        doc = json.loads(path.read_text())
        assert doc["format"] == "chisurf-correlations/1" and doc["settings"]["combinations"] == "all"
        assert "all" in doc["correlations"] and len(doc["correlations"]["all"]["tau_s"]) > 10
        # the Settings page shows the correlator's controls
        app.open_settings()
        app.settings_panel.category = "correlation"
        ui.draw(3)
        assert any("Longest lag" in t for t in ui.strings())
    finally:
        app.close()


def test_the_shortest_lag_bins_before_correlating():
    """1 us instead of the macro tick: the same curve from its first lag on, cascades taken
    off so the longest lag stays."""
    rng = np.random.default_rng(3)
    macro = np.cumsum(rng.integers(1, 400, 200000)).astype(np.uint64)
    ch = rng.integers(0, 4, macro.size)
    native = LiveCorrelations(4e-8, SETUP, max_lag_fraction=0.5)
    coarse = LiveCorrelations(4e-8, SETUP, max_lag_fraction=0.5, min_lag_s=1e-6)
    for c in (native, coarse):
        c.push_np(macro, ch)
        c.flush()
    a, b = native.snapshot()["all"], coarse.snapshot()["all"]
    assert b["tau_s"][0] >= 1e-6 * 0.99 and a["tau_s"][0] < 1e-7
    assert abs(a["tau_s"].max() - b["tau_s"].max()) / a["tau_s"].max() < 0.5
    assert abs(a["count_rate_hz"] - b["count_rate_hz"]) / a["count_rate_hz"] < 1e-3


def test_the_correlation_never_holds_up_the_acquisition(monkeypatch):
    """The correlators run on their own thread: a slow correlation makes gaps in the curve
    (counted), never a slow acquisition; at the end every queued batch is correlated."""
    import threading
    from types import SimpleNamespace

    from chisurf.plugins.core.acq.live import fcs as fcs_mod
    from chisurf.plugins.core.acq.live.session import RecordSession

    gate = threading.Event()
    pushed = []

    class Slow(LiveCorrelations):
        def push_np(self, macro, channel, weight=1.0):
            gate.wait(5)
            pushed.append(len(macro))
            super().push_np(macro, channel, weight)

    monkeypatch.setattr(fcs_mod, "LiveCorrelations", Slow)
    s = RecordSession.__new__(RecordSession)
    s._correlations, s._corr_held, s._corr_start = None, None, None
    s.decay_window_s = 0.0
    s.experiment = SimpleNamespace(setup=SETUP)
    s.source = SimpleNamespace(info=SimpleNamespace(macro_clock_s=1e-8))
    macro = np.arange(1000, dtype=np.uint64) * 50
    t0 = time.perf_counter()
    for k in range(40):   # the worker is stuck: the queue fills, then batches are skipped
        s._correlate(macro + k * 50000, np.zeros(1000, int))
    assert time.perf_counter() - t0 < 1.0            # never waited for the correlator
    assert s.correlation_gaps > 0
    gate.set()
    s.finish_correlations()
    assert len(pushed) == 40 - s.correlation_gaps     # every queued batch correlated
    # batches handed over while the worker was behind were thinned (a random subset) and count
    # their photons scaled back: about 1000 each
    got = s._correlation_snapshot()["all"]["photons"]
    assert abs(got / (1000 * len(pushed)) - 1) < 0.05


def test_the_legend_table_shows_every_curve_and_a_click_toggles_it(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    tau = np.logspace(-6, -1, 60)
    curve = {"tau_s": tau, "g": 0.2 / (1 + tau / 3e-4), "count_rate_hz": 100e3, "photons": 1}
    model.snapshot = {"correlations": {"all": curve, "G": curve, "GVV × GVH": curve, "G (1) × R (2)": curve}}
    assert model.corr_combinations == "setup"                  # the setup's curves by default
    assert model.shown_correlations() == ["GVV × GVH"]          # the pair's cross first
    rows = {r["id"]: r for r in model.correlation_rows()}
    assert abs(rows["G"]["n"] - 5.0) < 0.5 and abs(rows["G"]["cpm"] - 100.0 / rows["G"]["n"]) < 1e-9   # N ~5 from the plateau, CPM = rate / N
    model.toggle_correlation(rows["G"])
    assert set(model.shown_correlations()) == {"GVV × GVH", "G"} and model.focus_correlation() == "G"
    model.toggle_correlation(rows["G"])
    assert model.shown_correlations() == ["GVV × GVH"]
    model.toggle_correlation(rows["GVV × GVH"])                # the last one stays shown
    assert model.shown_correlations() == ["GVV × GVH"]
    model.close()


def test_settings_are_saved_as_they_change(tmp_path, monkeypatch):
    """The tool's state is saved whenever it changed (checked every 2 s), not only on a clean
    close: a crash keeps what was set."""
    hermetic_env(tmp_path, monkeypatch)
    saved = []
    import chisurf.emtk.state as state

    monkeypatch.setattr(state, "save_settings", lambda pid, s: saved.append(dict(s)) or True)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        app._native_state_id = "acq_test"
        ui = Driver(app, (1500, 950))
        ui.draw(2)
        n0 = len(saved)
        model.corr_n_casc = 21
        model.corr_min_lag_s = 2e-7
        app._autosave_at = 0.0
        ui.draw(1)
        assert len(saved) == n0 + 1 and saved[-1]["corr_n_casc"] == 21 and saved[-1]["corr_min_lag_s"] == 2e-7
        app._autosave_at = 0.0
        ui.draw(1)
        assert len(saved) == n0 + 1          # nothing changed: nothing written
    finally:
        app.close()


def test_the_user_picks_the_correlations_to_compute(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    monkeypatch.setattr(type(model), "_setup_for_correlations", lambda self: SETUP)
    try:
        rows = {r["id"]: r for r in model.corr_choice_rows()}
        assert len(rows) >= 10    # every combination offered (4 inputs: setup curves, each alone, every pair)
        assert rows["GVV × GVH"]["selected"] and not rows["GVV (4)"]["selected"]   # the setup's set
        model.toggle_correlation_choice(rows["GVV (4)"])
        model.toggle_correlation_choice(rows["all"])
        cs = model.correlation_settings()
        assert "GVV (4)" in cs["only"] and "all" not in cs["only"] and cs["combinations"] == "all"
        c = LiveCorrelations(1e-8, SETUP, combinations=cs["combinations"], only=cs["only"])
        assert set(c.defs) == set(cs["only"])
        model.corr_preset_changed()
        assert model.correlation_settings()["only"] is None
    finally:
        model.close()


def test_laser_off_stops_the_driver_and_keeps_the_sync(tmp_path, monkeypatch):
    """The user's Laser off disables the oscillator outputs that trigger the laser's heads (the
    driver stops, and with it its pass-through sync); the oscillator's sync keeps running and
    the soft lock stays open; Laser on re-enables exactly those outputs."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        assert model.connect_instrument_simulator()
        if not model.laser_applied:
            model.apply_laser_program()
        model.laser_emission_on()
        st = model.laser.state()
        own = sorted({h.output for h in st.heads if h.output >= 0})
        outputs, sync = list(st.oscillator.output_enabled), list(st.oscillator.sync_enabled)
        assert own and any(outputs[k] for k in own) and any(sync)
        assert model.laser_toggle() and not model._emission_on            # the user's Laser off
        st = model.laser.state()
        assert not any(st.oscillator.output_enabled[k] for k in own)       # the driver stops
        assert list(st.oscillator.sync_enabled) == sync                    # the sync runs on
        assert not st.emission_blocked                                     # no soft lock
        model.power_poll(force=True)
        assert not model._emission_on                                      # shown as off
        model.laser_toggle()                                               # Laser on
        st = model.laser.state()
        assert list(st.oscillator.output_enabled) == outputs and model._emission_on
        model.laser_off()                                                  # a safety stop
        assert model.laser.state().emission_blocked                        # the soft lock
        model.laser_emission_on()
        model.laser_off_keeps_sync = False                                 # the setting off
        model.laser_toggle()
        assert model.laser.state().emission_blocked
    finally:
        model.close()


def test_laser_on_restarts_heads_a_restart_forgot(tmp_path, monkeypatch):
    """A Laser off before PhAcq restarted leaves the head's output disabled on the unit, and the
    new process does not know it stopped it: Laser on still brings the program's heads back."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        assert model.connect_instrument_simulator()
        if not model.laser_applied:
            model.apply_laser_program()
        model.laser_emission_on()
        model.laser_toggle()                       # the user's Laser off: the heads stop
        model.laser._stopped_outputs = ()          # ... and PhAcq restarts: forgotten
        assert model.laser_emission_on()
        st = model.laser.state()
        want = {h["slot"] for h in model.laser_program["heads"] if h.get("enabled", True)}
        own = [h.output for h in st.heads if h.output >= 0 and h.slot in want]
        assert own and all(st.oscillator.output_enabled[k] for k in own)
    finally:
        model.close()


def test_a_correlator_behind_gets_a_random_subset_with_its_rate_scaled_back():
    """Random thinning keeps the normalised curve and the count rate (scaled back)."""
    import numpy as np

    from chisurf.plugins.core.acq.live.fcs import LiveCorrelations
    from chisurf.plugins.core.acq.live.setups import default_setup

    clock, rng = 2.5e-8, np.random.default_rng(2)
    n, span = 400_000, 1.0
    macro = np.sort(rng.integers(0, int(span / clock), n)).astype(np.uint64)
    ch = rng.integers(0, 4, n).astype(np.int8)
    full = LiveCorrelations(clock, default_setup("pie", 4096), combinations="setup", min_lag_s=1e-6)
    full.push_np(macro, ch)
    pick = rng.random(n) < 0.25
    thin = LiveCorrelations(clock, default_setup("pie", 4096), combinations="setup", min_lag_s=1e-6)
    thin.push_np(macro[pick], ch[pick], weight=4.0)
    for c in (full, thin):
        c.flush()
    a, b = full.snapshot(), thin.snapshot()
    for key in a:
        assert abs(b[key]["count_rate_hz"] / a[key]["count_rate_hz"] - 1) < 0.02
        # uncorrelated photons: both curves flat at 0 within noise
        assert abs(np.nanmean(b[key]["g"])) < 0.05


def test_the_default_shortest_lag_is_5_us_and_an_old_autosave_of_1_us_does_not_keep_it(tmp_path, monkeypatch):
    """5 us keeps the correlation stable at 6 MHz on the instrument PC; an autosave made with the
    first default (1 us, never chosen) takes the new default, a later choice is kept."""
    from chisurf.plugins.core.acq.gui.record_app import RecordApp
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        assert model.corr_min_lag_s == 5e-6 and model.correlation_settings()["min_lag_s"] == 5e-6
        app.restore_settings({"corr_min_lag_s": 1e-6})                    # an old autosave
        assert model.corr_min_lag_s == 5e-6
        app.restore_settings({"corr_min_lag_s": 1e-6, "corr_defaults": 2})  # chosen since
        assert model.corr_min_lag_s == 1e-6
        assert app.export_settings()["corr_defaults"] == 2
    finally:
        app.close()
