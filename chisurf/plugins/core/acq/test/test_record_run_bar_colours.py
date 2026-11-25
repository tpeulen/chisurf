"""The run bar says what each button does by its colour: Start green, Pause amber, Stop red;
the laser button is red only while the laser emits (a green one read as a second Start). The
status text is red while photons are recorded and amber in a test run."""

from __future__ import annotations

import time

from emtk import im

from chisurf.plugins.core.acq.gui import record_app as ra
from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def _roles(monkeypatch):
    seen = {}
    small, full = im.small_button, im.button

    def spy_small(label, role=None):
        seen[label.split("##")[-1]] = role
        return small(label, role=role)

    def spy_full(label, size=None, role=None):   # Start, Stop and Laser are full-size
        seen[label.split("##")[-1]] = role
        return full(label, size, role=role)

    monkeypatch.setattr(im, "small_button", spy_small)
    monkeypatch.setattr(im, "button", spy_full)
    return seen


def test_the_run_bar_colours_start_pause_stop_and_the_laser(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        roles = _roles(monkeypatch)
        ui = Driver(app, (1500, 950))
        ui.app.model.load_example(); ui.draw(2)  # Advanced/Test only (Simple has no button)
        model.laser_off()                                     # the example's laser may emit
        ui.draw(2)
        assert roles["bar_start_pause"] == "success"
        assert roles["bar_stop"] is None                     # disabled: no colour
        assert roles["bar_laser_toggle"] is None              # not emitting: neutral
        assert ra._status_colour(model) is None
        assert model.start(), model.status_detail
        ui.draw(3)
        assert roles["bar_start_pause"] == "warning" and roles["bar_stop"] == "danger"
        assert ra._status_colour(model) == ra._LIGHT_COLOURS["red"]
        model.test_mode = True
        assert ra._status_colour(model) == ra._LIGHT_COLOURS["amber"]
        model.test_mode = False
        model.stop()
        end = time.monotonic() + 60
        while model.running:
            ui.draw(1)
            assert time.monotonic() < end
    finally:
        app.close()
