"""Every used input's trigger -- level, edge, offset -- in one table, editable, as SymPhoTime's
channel block shows them; not hidden in one fold per input."""

from __future__ import annotations

import pytest

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.gui.record_settings import trigger_columns
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

phacq = pytest.importorskip("phacq")  # the acquisition package is not public

VALUES = {
    "sync_level_mv": -250,
    "sync_edge": 0,
    "sync_offset_ps": 5000,
    **{f"input_level_mv[{c}]": -350 for c in range(4)},
    **{f"input_edge[{c}]": 1 for c in range(4)},
    **{f"input_offset_ps[{c}]": 0 for c in range(4)},
}


def test_rows_name_the_used_inputs_and_an_edit_reaches_the_device(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        model.device = object()
        model.device_values = dict(VALUES)
        monkeypatch.setattr(
            model,
            "setup_editor_setup",
            lambda: {
                "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
                "polarization_resolved": True,
            },
        )
        rows = model.trigger_rows()
        assert [r["input"] for r in rows] == [
            "Sync",
            "Input 1 (GVH)",
            "Input 2 (RVH)",
            "Input 3 (RVV)",
            "Input 4 (GVV)",
        ]
        assert rows[0]["edge"] == 0 and rows[1]["edge"] == 1 and rows[1]["level_mv"] == -350
        sent = {}
        monkeypatch.setattr(model, "update_device_parameter", lambda k, v: sent.update({k: v}))
        model.edit_trigger(rows[1], "edge", 0)
        model.edit_trigger(rows[0], "offset_ps", "4800")
        assert sent == {"input_edge[0]": 0, "sync_offset_ps": 4800}
        assert [c["key"] for c in trigger_columns(VALUES)] == [
            "input",
            "level_mv",
            "edge",
            "offset_ps",
        ]
        # a number is drawn on the right, and there "Falling" lay under the selector's arrow
        assert trigger_columns(VALUES)[2]["align"] == "left"
        assert [c["key"] for c in trigger_columns({"sync_divider": 1})] == ["input"]
    finally:
        model.device = None
        model.close()


def test_the_table_is_drawn_on_the_sync_and_inputs_page(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        dev = phacq.DriverRegistry.instance().driver("fake").open("FAKE-0001")
        dev.initialize(phacq.MeasurementMode.T3, phacq.ReferenceClock.Internal)
        model.device, model.device_index = dev, "fake:FAKE-0001"
        model._device_form_from_device()
        if len(trigger_columns(model.device_values)) < 2:
            pytest.skip("the fake device has no triggers")
        ui = Driver(app, (1500, 950))
        ui.draw(2)
        app.open_settings()
        app.settings_panel.category = "sync_inputs"
        ui.draw(3)
        strings = ui.strings()
        assert "Edge" in strings and "Input 1" in strings
    finally:
        model.device = None
        app.close()
