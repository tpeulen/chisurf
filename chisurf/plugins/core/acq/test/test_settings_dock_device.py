"""The Settings dock (Advanced) shows the connected device's own settings, per category.

Two-sided like ChiSurf's Settings hub: the categories on the left, on the right the device's
settings generated from its driver's schema -- so a unit's own inputs, edges and binning (each
step labelled with the resolution it gives) instead of a fixed set of fields.
"""

from __future__ import annotations

from pathlib import Path

import pytest

phacq = pytest.importorskip("phacq")

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel  # noqa: E402
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env  # noqa: E402

SIZE = (1500, 950)
SHOTS = Path(__file__).resolve().parents[5] / "test" / "native_emtk" / "screenshots"


def test_the_settings_dock_draws_the_device_s_own_settings(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        dev = phacq.DriverRegistry.instance().driver("fake").open("FAKE-0001")
        dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
        model.device, model.device_index = dev, "fake:FAKE-0001"
        model._device_form_from_device()
        model.ui_mode = "advanced"
        model.ui_mode_changed()
        ui = Driver(app, SIZE)
        ui.draw(2)
        app.focus_dock("settings")
        panel = app.settings_panel
        panel.category = "timing"
        ui.draw(3)
        strings = ui.strings()
        assert "Timing" in strings and any("ps per micro-time bin" in s for s in strings)
        # another category's group (the count strip's own "Sync" cell aside)
        assert strings.count("Sync") == (1 if model.strip_rates() else 0)
        panel.category = "sync_inputs"
        ui.draw(3)
        strings = ui.strings()
        assert "Sync" in strings and "Input 1" in strings and "Timing" not in strings
        panel.category = "timing"
        ui.draw(2)
        SHOTS.mkdir(parents=True, exist_ok=True)
        from emtk import testing

        painter = testing.PixelPainter(*SIZE)
        app.draw(painter, 0, 0, *SIZE)
        (SHOTS / "record_settings_device.png").write_bytes(
            testing.png_encode(painter.width, painter.height, painter.px)
        )
        # Simple mode keeps the dock away
        model.ui_mode = "simple"
        model.ui_mode_changed()
        ui.draw(2)
        assert not app.docks.is_shown("settings")
    finally:
        model.device = None
        app.close()


def test_a_device_connected_before_any_listing_is_listed(tmp_path, monkeypatch):
    """Connected on start (a settings file) before the chooser listed anything: the chooser
    names the connected unit, not "No TCSPC device found"."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        dev = phacq.DriverRegistry.instance().driver("fake").open("FAKE-0001")
        dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
        model.device, model.device_index = dev, "fake:FAKE-0001"
        rows = model.device_options()
        assert rows[0][0] == "fake:FAKE-0001" and "FAKE-0001" in rows[0][1]
    finally:
        model.device = None
        model.close()


def test_the_settings_dialog_has_the_burst_search(tmp_path, monkeypatch):
    """Burst search and analysis (the search, its numbers, the measurement type) are
    a Settings page, so Simple mode reaches them through the gear button."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.draw(2)
        app.open_settings()
        app.settings_panel.category = "analysis"
        window = {"window_photons", "window_time_ms"}
        for algorithm in dict(model.burst_algorithm_options()):
            model.burst_algorithm = algorithm
            app.form.rects.clear()
            ui.draw(3)
            assert {"burst_algorithm", "min_photons"} <= set(app.form.rects)
            # each search shows its own numbers only
            assert window & set(app.form.rects) == (
                window if algorithm == "sliding_window" else set()
            )
        assert model.ui_mode == "simple"
    finally:
        app.close()
