"""The running trace: lines alone by default (fill on request); on a log y axis nothing is drawn
at or below zero -- every stream upward, no coincidence, no baseline."""

import emtk
import numpy as np
from emtk import implot
from emtk.testing import RecordingPainter

from chisurf.plugins.core.acq.gui import record_app


def _trace():
    t = np.linspace(-1.0, 0.0, 200)
    return {
        "t": t,
        "bin_s": 0.005,
        "window_s": 1.0,
        "streams": [
            {
                "name": "DD",
                "sign": 1,
                "colour": (0.2, 0.8, 0.2, 1.0),
                "counts": 5 + 0 * t,
                "run_mean_per_bin": 5.0,
            },
            {
                "name": "DA",
                "sign": -1,
                "colour": (0.9, 0.2, 0.2, 1.0),
                "counts": 3 + 0 * t,
                "run_mean_per_bin": 3.0,
            },
        ],
    }


def _draw(monkeypatch, fill=False, log=False):
    calls = {"shaded": 0, "ys": []}
    real_stairs = implot.plot_stairs
    monkeypatch.setattr(
        implot, "plot_shaded", lambda *a, **k: calls.__setitem__("shaded", calls["shaded"] + 1)
    )
    monkeypatch.setattr(
        implot,
        "plot_stairs",
        lambda label, x, y, *a, **k: (
            calls["ys"].append(np.asarray(y)),
            real_stairs(label, x, y, *a, **k),
        ),
    )
    monkeypatch.setattr(implot, "axis_is_log", lambda axis: log)
    with emtk.frame(RecordingPainter(), (0, 0, 800, 600), io=emtk.IO(), storage={}):
        emtk.begin("w")
        record_app._plot_mirrored_trace(_trace(), (600.0, 300.0), fill=fill)
        emtk.end()
    return calls


def test_lines_alone_by_default_and_fill_on_request(monkeypatch):
    assert _draw(monkeypatch)["shaded"] == 0
    assert _draw(monkeypatch, fill=True)["shaded"] >= 2


def test_a_log_axis_draws_nothing_at_or_below_zero(monkeypatch):
    calls = _draw(monkeypatch, fill=True, log=True)
    assert calls["shaded"] == 0
    assert all((y > 0).all() for y in calls["ys"])
