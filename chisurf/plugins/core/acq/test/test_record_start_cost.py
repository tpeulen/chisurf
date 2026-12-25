"""Start sends the device only what it does not already hold.

Sending every setting took 0.8 s on the TimeHarp PC's MultiHarp (about 50 USB commands) with
the window frozen at every Start; the unit's own report is what it holds, so an unchanged
setting needs no command.
"""

from chisurf.plugins.core.acq.gui.record_app import RecordModel, _same_setting


class StubDevice:
    def __init__(self):
        self.held = {
            "sync_divider": 2,
            "sync_level_mv": -250.0,
            "sync_offset_ps": 5000.0,
            "binning": 0,
        }
        self.sent = []

    def settings(self):
        return dict(self.held)

    def schema(self):
        return {"params_schema": {"properties": {k: {} for k in self.held}}}

    def apply(self, values):
        self.sent.append(dict(values))
        self.held.update(values)


def test_start_sends_only_what_changed(tmp_path):
    model = RecordModel(output_dir=tmp_path, realtime=False)
    dev = StubDevice()
    model.device_values = {
        "sync_divider": 2.0,
        "sync_level_mv": -250,
        "sync_offset_ps": 5000,
        "binning": 0,
    }
    model.apply_device_settings(dev, None)
    assert dev.sent == []  # all held already: nothing sent
    model.device_values["sync_level_mv"] = -300
    model.apply_device_settings(dev, None)
    assert dev.sent == [{"sync_level_mv": -300}]  # only the change
    assert dev.held["sync_level_mv"] == -300


def test_same_setting_compares_numbers_as_numbers():
    assert _same_setting(5000, 5000.0) and _same_setting("a", "a")
    assert not _same_setting(None, 0) and not _same_setting(2, 4)
