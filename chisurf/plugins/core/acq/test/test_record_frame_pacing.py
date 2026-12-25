"""The Record window draws at a paced rate, not back to back.

On the lab PC (software OpenGL) a frame costs 30-90 ms over two to three cores; drawing them
continuously took the CPU the acquisition needs. The window now asks its host for a frame at the
live rate while a run goes on and a few times a second between runs; input still draws at once.
"""

from __future__ import annotations

import time

from chisurf.plugins.core.acq.gui import record_app as ra
from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def test_the_window_is_paced_idle_and_while_a_run_goes_on(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        ui.draw(3)
        assert not app.animating()
        app._frame_cost_s = 0.0  # a busy machine's slow frame lengthens the pause, on purpose
        assert 0 < app.next_frame_in() <= ra.IDLE_FRAME_INTERVAL_S
        model.test_mode = True
        assert model.start(), model.status_detail
        ui.draw(3)
        assert not app.animating()
        app._frame_cost_s = 0.0
        assert 0 <= app.next_frame_in() <= ra.LIVE_FRAME_INTERVAL_S < ra.IDLE_FRAME_INTERVAL_S
        model.stop()
        end = time.monotonic() + 60
        while model.running:
            ui.draw(1)
            assert time.monotonic() < end
        ui.draw(2)
        assert 0 < app.next_frame_in() <= ra.IDLE_FRAME_INTERVAL_S
    finally:
        app.close()
