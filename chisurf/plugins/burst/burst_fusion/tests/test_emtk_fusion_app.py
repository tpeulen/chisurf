"""The native burst fusion app: fusing the demo, the run's states, the plots, the guide, drawing.

The demo declares how many molecules made its bursts, so a fusion is checked against that count; the
before/after table is checked against the fusion's own counts and what fusing fragments must do.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
from emtk.testing import RecordingPainter  # noqa: E402

from chisurf.plugins.burst.burst_fusion.gui.app import create_app  # noqa: E402
from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory, qt_free  # noqa: E402


def _draw(app, size=(1200, 800), n=2):
    painter = RecordingPainter()
    for _ in range(n):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def _frames_until(app, done, timeout=120.0):
    end = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < end, "not reached by drawing frames"
        time.sleep(0.02)
        _draw(app, n=1)
    _draw(app, n=1)


def _settle(app):
    _frames_until(app, lambda: not app.controller.running)


def _demo(app):
    app.controller.demo()
    _settle(app)
    return app


def _check_summary(model):
    """The before/after table against the fusion's own counts and the physics of fusing one molecule's bursts.

    Fragments of one molecule share its proximity ratio, so the mean barely moves, and the fused bursts carry more
    photons, so the shot-noise width narrows and the photons per burst grow.
    """
    rows = {r["quantity"]: r for r in model.summary_rows()}
    assert list(rows) == [
        "Bursts",
        "PR mean",
        "PR width (std)",
        "Photons (mean)",
        "Photons (med)",
        "Duration (ms)",
        "Rate (kHz)",
        "Fused groups",
        "Largest fused",
        "Bursts fused",
        "Window (ms)",
    ]
    stats = model.analysis.statistics
    assert rows["Bursts"]["before"] == str(stats["n_bursts_before"])
    assert rows["Bursts"]["after"] == str(stats["n_bursts_after"])
    assert rows["Fused groups"]["after"] == str(stats["n_fused_groups"])
    pr = {k: float(rows["PR mean"][k]) for k in ("before", "after")}
    assert pr["after"] == pytest.approx(pr["before"], abs=0.01)
    assert float(rows["PR width (std)"]["after"]) < float(rows["PR width (std)"]["before"])
    for name in ("Photons (mean)", "Photons (med)", "Duration (ms)"):
        assert float(rows[name]["after"]) > float(rows[name]["before"]), name


# 1. the demo fused: a run of the threshold's name, its tables, towards the declared molecule count
def test_the_demo_fuses_towards_the_declared_molecules(tmp_path, monkeypatch):
    import functools

    from chisurf.plugins.burst.burst_fusion import demo

    # A demo of its own: the cached one already holds fused folders from earlier runs, and the
    # writer then picks a new name ("…_0") instead of overwriting.
    monkeypatch.setattr(
        demo, "make_demo", functools.partial(demo.make_demo, folder=tmp_path / "own")
    )
    from chisurf.core.project import analysis

    monkeypatch.setenv("CHISURF_ANALYSIS_DIR", str(tmp_path / "analysis"))
    monkeypatch.setattr(analysis, "_SESSION", None)
    app = _demo(create_app())
    try:
        truth = app.model._demo["truth"]
        app.controller.run()
        _settle(app)
        # The fused bursts are a run named after the threshold in the source's analysis container.
        written = app.model.written_folder
        assert written == f"{app.model.folder} fused p0.50"
        from chisurf.plugins.core.formats.pto import Measurement

        with Measurement.open(Path(written).parent, writable=False) as m:
            names = {str(o.name) for o in m.artifacts()}
        run = Path(written).name
        assert {f"{run}/bursts", f"{run}/assembly", f"{run}/membership"} <= names
        assert app.model._status == f"Fused bursts written to {written}"
        _check_summary(app.model)
        stats = app.model.analysis.statistics
        before, after = stats["n_bursts_before"], stats["n_bursts_after"]
        assert abs(after - truth["n_molecules"]) < abs(
            before - truth["n_molecules"]
        )  # towards the 300 molecules
    finally:
        app.close()


# 2. the run's states
def test_stop_before_writing_keeps_the_previous_results(monkeypatch):
    import threading

    from chisurf.plugins.burst.burst_fusion.gui import view_model

    app = _demo(create_app())
    gate = threading.Event()
    original = view_model.FusionViewModel.analyze
    monkeypatch.setattr(
        view_model.FusionViewModel,
        "analyze",
        lambda self, cancel_check=None: (gate.wait(10), original(self, cancel_check))[1],
    )
    try:
        app.controller.run()
        _draw(app, n=1)
        assert app.controller.running and app.next_frame_in() is not None  # frames while running
        app.controller.stop()
        gate.set()
        _settle(app)
        assert (
            app.controller.status == "Fusion cancelled before writing; previous results retained."
        )
        assert not app.model.written_folder
    finally:
        gate.set()
        app.close()


def test_the_status_line_is_drawn_once():
    app = _demo(create_app())
    try:
        app.controller.estimate()
        _settle(app)
        strings = " ".join(_draw(app).strings)
        # the result once (the controller repeated it); the count itself follows the demo data
        assert len(re.findall(r"\d+ → \d+ bursts", strings)) == 1
    finally:
        app.close()


def test_settings_round_trip_and_report(tmp_path):
    app = _demo(create_app())
    try:
        app.model.settings.threshold = 0.7
        path = tmp_path / "fusion.json"
        app.controller.save_settings(path)
        app.model.settings.threshold = 0.5
        app.controller.load_settings(path)
        assert app.model.settings.threshold == 0.7
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({**json.loads(path.read_text()), "threshold": 3.0}))
        with pytest.raises(ValueError):
            app.controller.load_settings(bad)
        with pytest.raises(ValueError):
            app.controller.export_summary(tmp_path / "early.json")  # nothing estimated yet
        app.controller.estimate()
        _settle(app)
        report = tmp_path / "report.json"
        app.controller.export_summary(report)
        assert json.loads(report.read_text())["settings"]["threshold"] == 0.7
    finally:
        app.close()


def test_errors_reach_the_window(tmp_path):
    app = create_app()
    try:
        app.controller.run()
        assert app.controller.status == app.model.can_run()
        from chisurf.plugins.burst.burst_fusion.gui.app import receive_bursts

        stray = tmp_path / "notes.txt"
        stray.write_text("x")
        with pytest.raises(ValueError):
            receive_bursts(app, {"folder": str(stray)})
        assert app.controller.status == "Burst fusion reads a burst run; notes.txt is not one."
        assert not app.model.folder
        assert "is not one" in " ".join(_draw(app).strings)
    finally:
        app.close()


# 5. the settings dialogs, and the run handed over by the workspace
def test_the_settings_dialogs_and_a_workspace_run(tmp_path):
    from chisurf.plugins.burst.burst_fusion.gui.app import receive_bursts

    app = create_app()
    try:
        for action, (title, mode) in {
            "save": ("Save fusion settings", "save"),
            "export": ("Export fusion report", "save"),
        }.items():
            app.controller.browse(action)
            assert (app.controller.dialog.title, app.controller.dialog.mode) == (title, mode), (
                action
            )
        app.controller.dialog = None
        run = tmp_path / "m000.pto" / "burstwise_All 0.1000#15"
        receive_bursts(app, {"folder": str(run), "datasets": ["uid-1"]})
        assert app.model.folder == str(run) and app.source_uid == "uid-1"
    finally:
        app.close()


def _y_ranges(monkeypatch):
    """The y range each plot ends its frame with, by title (what is drawn, not what was asked)."""
    from emtk import implot
    from emtk import implot_internal as I

    seen = {}
    original = implot.end_plot

    def end_plot():
        plot = I.gp.current_plot
        if plot is not None:
            axis = plot.axes[I.AXIS_Y1]
            seen[plot.title] = (float(axis.range_min), float(axis.range_max))
        return original()

    monkeypatch.setattr(implot, "end_plot", end_plot)
    return seen


# 4. the fragments histogram shows every bar -- on a plot already drawn before the data came
def test_the_fragments_axis_holds_every_bar(monkeypatch):
    from emtk import implot

    ticks = []
    tik = implot.setup_axis_ticks
    monkeypatch.setattr(
        implot,
        "setup_axis_ticks",
        lambda axis, values, n_ticks=None, labels=None, *a, **k: (
            ticks.append(labels),
            tik(axis, values, n_ticks, labels, *a, **k),
        )[1],
    )
    seen = _y_ranges(monkeypatch)
    app = create_app()
    try:
        app.fusion_gui.selected_tab = "Fragments"
        _draw(app)  # the plot exists, empty
        _demo(app)
        app.controller.estimate()
        _settle(app)
        _draw(app, n=2)
        counts = [int(v) for s in app.model.group_size_series() for v in s["y"]]
        lo, hi = seen["Fragments per fused burst"]
        assert lo < min(counts) and hi > max(counts), (lo, hi, counts)
        sizes = sorted({int(v) for s in app.model.group_size_series() for v in s["x"]})
        assert [str(n) for n in sizes] in ticks
    finally:
        app.close()


# 3. every guide target is drawn
def test_every_guide_target_is_drawn():
    app = _demo(create_app())
    try:
        app.controller.estimate()
        _settle(app)
        keys = {
            app.fusion_gui.tour._target_key(s.get("target")) for s in app.fusion_gui.tour.steps
        } - {""}
        drawn = set(app.item_rects) | set(app.fusion_gui.form_state.rects)
        assert keys and keys <= drawn, keys - drawn
    finally:
        app.close()


# 4. draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(size):
    app = create_app()
    try:
        _draw(app, size)
        _demo(app)
        app.controller.estimate()
        _settle(app)
        strings = _draw(app, size).strings
        assert "Same-molecule probability" in strings and "Fragments per fused burst" in strings
    finally:
        app.close()


# 6/7. no Qt, tooltips
def test_port_is_qt_free():
    result = qt_free("burst_fusion")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    app = build_emtk_app("burst_fusion")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()
