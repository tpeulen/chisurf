"""Owner acceptance regressions, independently exercising the delivered GUI."""

import numpy as np


def test_mirrored_trace_keeps_acceptor_below_zero(monkeypatch):
    from emtk import implot

    from chisurf.plugins.core.acq.gui.record_app import _plot_mirrored_trace

    captured = {}
    monkeypatch.setattr(implot, "begin_plot", lambda *a, **k: True)
    for name in (
        "setup_axes",
        "setup_axis_limits",
        "set_next_line_style",
        "set_next_fill_style",
        "plot_shaded",
        "plot_line",
        "end_plot",
    ):
        monkeypatch.setattr(implot, name, lambda *a, **k: None)
    monkeypatch.setattr(implot, "axis_is_log", lambda axis: False)
    monkeypatch.setattr(
        implot, "plot_stairs", lambda name, x, y, **k: captured.update({name: np.asarray(y)})
    )
    trace = {
        "t": np.arange(4.0),
        "bin_s": 1.0,
        "streams": [
            {
                "name": "DD",
                "counts": [1, 4, 8, 2],
                "sign": 1,
                "colour": (0, 1, 0, 1),
                "run_mean_per_bin": 3.0,
            },
            {
                "name": "DA",
                "counts": [2, 3, 5, 1],
                "sign": -1,
                "colour": (1, 0, 0, 1),
                "run_mean_per_bin": 2.0,
            },
        ],
    }
    _plot_mirrored_trace(trace, (600, 200))
    assert np.all(captured["DD"] >= 0)
    assert np.all(captured["DA"] <= 0), "red photons must stay below the baseline"
    assert np.any(captured["DA"] < 0)


def test_power_calibration_is_in_the_record_app(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.microscopy.imaging_emtk.testing import Driver

    app = RecordApp(RecordModel(output_dir=tmp_path, realtime=False))
    try:
        ui = Driver(app, (1500, 950))
        app.focus_dock("power_calibration")
        ui.draw(3)
        assert "add_point" in app.item_rects
        assert "laser_name" in app.item_rects
        assert "rep_rate_mhz" not in app.item_rects
    finally:
        app.close()


def test_sync_is_visible_alongside_running_detector_rates(tmp_path):
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
    from chisurf.plugins.microscopy.imaging_emtk.testing import Driver

    model = RecordModel(output_dir=tmp_path, realtime=False)
    model.device_rates_hz = [20e6, 1234, 0, 5678]
    model.snapshot = {
        "bursts": 0,
        "burst_rate_hz": 0,
        "photons": 10,
        "elapsed_s": 1.0,
        "trace": {
            "bin_width_s": 0.001,
            "first_bin": 0,
            "counts": {"green": np.array([2, 2]), "red": np.array([3, 3])},
        },
    }
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        app.focus_dock("rates")
        ui.draw(3)
        # Tables paint through the shared painter, not the im.text wrapper.
        seen = ui.strings()
        assert any("sync" in text.lower() for text in seen), seen
        assert "20.00" in seen and "MHz" in seen, seen
    finally:
        app.close()
