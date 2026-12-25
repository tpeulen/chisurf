"""Simple mode: Start also switches the laser on, the run's end switches it off -- one button
for a measurement. Advanced leaves the laser to its own controls."""

from __future__ import annotations

import time

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def _run(model, ui):
    assert model.start(), model.status_detail
    ui.draw(3)
    on = model._emission_on
    model.stop()
    end = time.monotonic() + 120
    while model.running:
        ui.draw(1)
        assert time.monotonic() < end
    ui.draw(2)
    return on, model._emission_on


def test_start_and_stop_drive_the_laser_in_simple_mode_only(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.laser_kind = "simulated"
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        assert (
            model.laser_connected or model.connect_laser()
        )  # the simulated instrument brings its laser
        model.laser_off()
        ui.draw(2)
        assert model.ui_mode == "simple"
        assert _run(model, ui) == (True, False)
        model.ui_mode = "advanced"
        model.ui_mode_changed()
        on, after = _run(model, ui)
        assert after == on  # Advanced: the run's end leaves the laser as it was
        model.laser_off()
    finally:
        app.close()
