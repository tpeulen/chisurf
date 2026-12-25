"""Tail-window editing is available in Advanced, with a safe Simple default."""

from types import SimpleNamespace

from chisurf.core.fluorescence.burst.fused_pipeline import _fit_entry
from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app


def test_tail_window_controls_are_advanced_only(monkeypatch):
    app = create_app()
    try:
        app.pipeline = True
        app._measured = True
        app.model.session.settings.model = "tail"
        calls = []
        monkeypatch.setattr(app, "_drag_edges", lambda *args, **kwargs: calls.append(args))
        curves = SimpleNamespace(fit_windows=[(30, 100)])
        app.model.advanced = False
        assert "micro_time_start" not in str(app._fields())
        app._drag_ranges(curves, 128)
        assert not calls
        app.model.advanced = True
        assert "micro_time_start" in str(app._fields())
        app._drag_ranges(curves, 128)
        assert calls
        app.model.micro_time_start = 42
        assert app.model.session.settings.model_values["tail"]["tail_start"] == 42
    finally:
        app.close()


def test_explicit_tail_start_reaches_native_burst_fitter():
    cfg = {
        "model": "tail",
        "sb": 0,
        "eb": 100,
        "min_photons": 5,
        "fit_window": (0, 100),
        "tail_start": 35,
    }
    entry, fitter = _fit_entry("G|G", cfg, 100, 0, (0.032, 12.8))
    assert entry["tail_start"] == 35 and fitter is None
