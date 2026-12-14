"""The running trace's plot range is the user's to set: the program scales it every frame, until
the wheel, a drag or the axis menu (Min, Max) moves it; a double-click gives it back."""

import time

import pytest

from chisurf.plugins.core.acq.gui import record_app
from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env


def test_the_running_trace_s_range_is_set_by_the_user(tmp_path, monkeypatch):
    from emtk import implot
    from emtk.implot_internal import gp

    hermetic_env(tmp_path, monkeypatch)
    seen = {}
    real = record_app._plot_mirrored_trace

    def plot(*a, **k):
        real(*a, **k)
        seen["y"] = gp.last_plot.axes[implot.AXIS_Y1]

    monkeypatch.setattr(record_app, "_plot_mirrored_trace", plot)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1280, 950))
        model.load_example()
        model.stop_after, model.duration_s = True, 3.0
        assert model.start()
        ui.draw(1)
        app.focus_dock("plot_trace")
        end = time.monotonic() + 60
        while "y" not in seen:
            ui.draw(1)
            assert time.monotonic() < end

        def limits():
            return seen["y"].range_min, seen["y"].range_max

        ui.draw(2)
        x0, y0, x1, y1 = seen["y"].hover_rect
        px, py = (x0 + x1) / 2, (y0 + y1) / 2
        ui.wheel(px, py, 3.0)
        ui.draw(1)
        zoomed = limits()
        auto = record_app._trace_y_limits(model.snapshot["live_trace"])
        assert zoomed[1] - zoomed[0] < 0.9 * (auto[1] - auto[0])
        ui.draw(5)
        assert limits() == pytest.approx(zoomed)                 # it stays as the run goes on
        ui.drag((px, py), (px, py + 40))
        ui.draw(2)
        assert limits()[1] > zoomed[1]
        seen["y"].follow = True                                  # what a double-click does
        ui.draw(2)
        assert limits() == pytest.approx(record_app._trace_y_limits(model.snapshot["live_trace"]))
    finally:
        app.close()
