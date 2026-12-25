"""SymPhoTime's count display: the sync and each detector the setup uses, always in view
in the run bar (no row of its own) -- not the unused inputs."""

from __future__ import annotations

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def test_the_strip_shows_the_sync_and_only_the_used_detectors(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        assert model.strip_rates() == []  # no device: no strip
        ui = Driver(app, (1500, 950))
        ui.draw(2)
        assert "count_strip" not in app.form.rects
        model.device_rates_hz = [25e6, 650.0, 330.0, 370.0, 490.0, 0.0, 0.0, 0.0, 0.0]
        monkeypatch.setattr(model, "_update_rates", lambda force=False: None)
        monkeypatch.setattr(
            model,
            "setup_editor_setup",
            lambda: {
                "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
                "polarization_resolved": True,
            },
        )
        assert [n for n, _ in model.strip_rates()] == [
            "Sync",
            "GVH (1)",
            "RVH (2)",
            "RVV (3)",
            "GVV (4)",
        ]
        ui.draw(2)
        strings = ui.strings()
        assert "count_strip" in app.form.rects
        assert "Sync" in strings and "25.0M" in strings and "GVH" in strings
        assert "Ch. 5" not in strings  # unused inputs stay out
    finally:
        app.close()
