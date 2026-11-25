"""The alignment view: rates 30 times a second, a mean to beat, keys, sound pitch."""

import time

from emtk import Key

from chisurf.plugins.core.acq.gui.record_alignment import AlignmentSound, FRAME_S
from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def test_the_alignment_view(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=True)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1400, 900))
        model.load_example()
        model.ui_mode = "simple"
        model.ui_mode_changed()
        ui.draw(2)
        assert "bar_align" not in app.form.rects          # Standard: no alignment
        model.ui_mode = "test"
        model.ui_mode_changed()
        ui.draw(2)
        assert model.start()
        time.sleep(1.5)
        ui.click("bar_align")
        assert model.alignment_open and model.rates_interval_s() == 0.05
        assert app.next_frame_in() <= FRAME_S + 1e-9          # 30 frames a second
        for _ in range(40):
            ui.draw(1)
            time.sleep(0.03)
        assert "align_pin" in app.form.rects and model._alignment_state()["history"]
        ui.key(Key.SPACE)
        assert model._alignment_state()["pinned"]
        log = model.alignment_log
        ui.key(ord("l"))
        assert model.alignment_log is (not log)
        ui.key(Key.ESCAPE)
        assert not model.alignment_open and model.rates_interval_s() == 1.0
    finally:
        model.close_alignment()
        model.stop()
        app.close()


def test_the_tone_rises_with_the_rate():
    s = AlignmentSound()
    assert s.pitch(0) == 0 and s.pitch(100) == 220 and s.pitch(2e6) == 1760
    assert s.pitch(1e3) < s.pitch(1e4) < s.pitch(1e5)
