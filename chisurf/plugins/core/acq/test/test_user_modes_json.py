"""The user modes are data (gui/user_modes.json): the code reads their properties, never their
names, so a mode is added or changed in the JSON file alone."""

from __future__ import annotations

import json

from chisurf.plugins.core.acq.gui import user_modes
from chisurf.plugins.core.acq.gui.record_app import RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import hermetic_env


def test_the_shipped_modes_and_their_properties():
    modes = user_modes.modes()
    assert list(user_modes.order())[:3] == ["simple", "advanced", "test"]
    assert not modes["simple"].instrument_detail and modes["simple"].laser_follows_run
    assert not modes["test"].writes_photons and modes["test"].modal
    assert modes["simple"].title == "Standard" and modes["simple"].requires_references
    assert "guided" not in modes  # the guided wizard is gone; Standard's references guide


def test_a_mode_defined_only_in_json_drives_the_model(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    doc = json.loads(user_modes.FILE.read_text(encoding="utf-8"))
    doc["modes"]["quiet"] = {
        "title": "Quiet",
        "instrument_detail": False,
        "expert": True,
        "writes_photons": False,
        "modal": True,
    }
    doc["order"].append("quiet")
    path = tmp_path / "modes.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(user_modes, "FILE", path)
    monkeypatch.setattr(user_modes.get, "__defaults__", (path,))
    monkeypatch.setattr(user_modes.modes, "__defaults__", (path,))
    monkeypatch.setattr(user_modes.order, "__defaults__", (path,))
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        assert ("quiet", "Quiet") in model.ui_mode_options()
        model.ui_mode = "quiet"
        assert model.ui_mode_changed()
        assert model.advanced and model.test_mode and model.simple_ui
        model.ui_mode = "nonsense"
        assert model.ui_mode_changed() and model.ui_mode == "simple"
    finally:
        model.close()
