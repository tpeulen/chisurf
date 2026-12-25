"""Changing the burst search during a run takes effect for the photons that arrive next.

tttrlib's analyzer takes its rule once, so the live analysis restarts on the new rule; the
recording goes on, and the histogram dock says from when its bursts are.
"""

from __future__ import annotations

import time

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def _pump(ui, until, timeout=120.0):
    end = time.monotonic() + timeout
    while not until():
        ui.draw(1)
        assert time.monotonic() < end, "the waited-for state never arrived"


def test_a_burst_search_edit_during_a_run_restarts_the_live_analysis(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        assert model.start(), model.status_detail
        session = model.session
        _pump(ui, lambda: session._received[0] > 0)
        received = session._received[0]
        model.min_photons = 60
        model.burst_search_changed()
        _pump(ui, lambda: session.analysis_restarts)
        assert session.experiment.burst.min_photons == 60
        assert model.session is session and model.running  # the run went on
        _pump(
            ui,
            lambda: (
                model.poll(force=True)
                or (model.snapshot or {}).get("analysis_restarted_s") is not None
            ),
        )
        _pump(ui, lambda: session._received[0] > received)
        app.focus_dock("plot_hist")
        ui.draw(2)
        assert any("Burst search changed at" in s for s in ui.strings())
        # the same rule again changes nothing
        model.burst_search_changed()
        ui.draw(3)
        assert len(session.analysis_restarts) == 1
        model.stop()
        _pump(ui, lambda: not model.running)
    finally:
        app.close()
