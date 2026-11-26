"""The Record tool's *Detector setup*: a page of the Settings, the detector-setup editor on the
setup the run reads.

Opened from the Acquisition panel's button (so in Simple mode too) or the Settings' list, it starts on the setup in use (here
the timeharp profile's: PIE, G on inputs 3+0, R on 2+1) and every edit becomes that setup.
No hardware is involved: the profile's experiment section is taken, its device and laser not.
"""

from __future__ import annotations

from pathlib import Path

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.gui.record_settings import SETTINGS_SETUP
from chisurf.plugins.core.acq.live import settings_file
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SIZE = (1500, 950)
SHOTS = Path(__file__).resolve().parents[5] / "test" / "native_emtk" / "screenshots"


def _timeharp_experiment() -> dict:
    path = next(p for p, n in settings_file.shipped_profiles() if n.startswith("TimeHarp PC"))
    return settings_file.load(path)["experiment"]


def test_the_detector_setup_page_edits_the_setup_the_run_reads(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.ui_mode = "advanced"   # Detector setup...: not in Simple
    app = RecordApp(model)
    try:
        exp = _timeharp_experiment()
        model.settings_setup, model.setup_address = dict(exp["setup"]), SETTINGS_SETUP
        model.preset = exp["preset"]
        assert not model.advanced                     # Simple mode: the Acquisition panel's button
        ui = Driver(app, SIZE)
        ui.draw(2)
        ui.click("edit_setup")
        ui.draw(3)
        assert app.setup_editor.is_open and app.settings_panel.category == "setup"
        assert any("Detector setup" in t for t in ui.strings())   # the Settings' own entry
        shown = app.setup_editor.editor.model
        dets = shown.get_settings()["detectors"]
        assert sorted(dets["G|G"]["chs"]) == [0, 3] and sorted(dets["R|G"]["chs"]) == [1, 2]

        # an edit in the editor is the run's setup from now on
        edited = {**shown.get_settings(), "windows": {"prompt": [20, 250], "delayed": [250, 490]}}
        app.setup_editor.editor.load_definition(edited)   # as the editor's own JSON apply does
        app.setup_editor._edited(edited)
        experiment = model.make_experiment(500, 80e-12)
        assert experiment.setup["windows"]["prompt"] == [20, 250]
        assert experiment.preset == "pie"

        # another settings file loaded meanwhile: the editor follows it
        model.settings_setup = dict(exp["setup"])
        ui.draw(2)
        assert app.setup_editor.editor.model.get_settings()["windows"]["prompt"] == [10, 250]

        SHOTS.mkdir(parents=True, exist_ok=True)
        from emtk import testing

        painter = testing.PixelPainter(*SIZE)
        app.draw(painter, 0, 0, *SIZE)
        (SHOTS / "record_detector_setup.png").write_bytes(
            testing.png_encode(painter.width, painter.height, painter.px))
    finally:
        app.close()
