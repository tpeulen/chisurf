"""The native BVA tool: its run, states, companions, drawing and tooltips.

The answer is the one planted in the demo folder (``burst_2cde.tests.demo_folder.build``):
a static burst's proximity-ratio Std is the binomial one, sqrt(p (1 - p) / n) for n photons
per slice, and the dynamic bursts (every fourth) spread far above it.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
from emtk.testing import RecordingPainter  # noqa: E402

from chisurf.plugins.burst.burst_2cde.tests.demo_folder import build  # noqa: E402
from chisurf.plugins.burst.burst_bva.core import computation as core  # noqa: E402
from chisurf.plugins.burst.burst_bva.gui.app import create_app  # noqa: E402
from test.gui.emtk_port_parity import (  # noqa: E402  (before tttrlib's `test`)
    build_emtk_app,
    emtk_inventory,
    opens_in_fresh_process,
)


@pytest.fixture(autouse=True)
def _scratch_settings(tmp_path, monkeypatch):
    """The defaults INI (window length, last folder ...) lives in a scratch settings folder."""
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))


@pytest.fixture
def folder(tmp_path):
    return build(tmp_path / "measurement")


def _app(folder=None, auto_update=False):
    app = create_app()
    app.model.auto_update = auto_update
    app.model.donor_channels_text, app.model.acceptor_channels_text = "0", "1"
    if folder is not None:
        app.model.set_folder(folder)
    return app


def _draw(app, size=(1200, 800), n=2):
    painter = RecordingPainter()
    for _ in range(n):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def _frames_until(app, done, timeout=60.0):
    end = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < end, "not reached by drawing frames"
        time.sleep(0.02)
        _draw(app, n=1)
    _draw(app, n=1)


def _settle(app):
    _frames_until(app, lambda: not app.controller.running)


def _std(df):
    """The per-burst Std of the proximity ratio (DataStore ``columns`` are Column objects: use the names)."""
    from chisurf.core.datastore import column_names

    return (
        np.asarray(df["SD(Proximity Ratio)"], float)
        if "SD(Proximity Ratio)" in column_names(df)
        else None
    )


STATUS = "Done \u2013 60 of 60 bursts tested, 17 dynamic (28.3 %) at the 95 % static bound"  # 15 planted + 2 of 45 static


def assert_planted_bva(std, photons_per_slice=10):
    """The demo's 60 bursts: static ones at the binomial Std of their acceptor fraction
    (0.15 for odd, 0.8 for even bursts), the dynamic ones (every fourth) far above."""
    std = np.asarray(std, float)
    assert std.shape == (60,) and np.isfinite(std).all()
    index = np.arange(std.size)
    static = index % 4 != 3
    for parity, p in ((1, 0.15), (0, 0.8)):
        expected = np.sqrt(p * (1 - p) / photons_per_slice)
        assert np.median(std[static & (index % 2 == parity)]) == pytest.approx(expected, abs=0.02)
    assert np.median(std[~static]) > 2 * np.median(std[static])


def assert_planted_classes(df):
    """BVA Class: every planted dynamic burst (each fourth) is 0, the static ones 1 (the 95 %
    bound lets about one in twenty static bursts through as dynamic; the demo is seeded)."""
    cls = np.asarray(df["BVA Class"], float)
    index = np.arange(cls.size)
    assert np.all(cls[index % 4 == 3] == 0)
    assert np.mean(cls[index % 4 != 3] == 1) >= 0.9


# 1. the planted answer; the companion written beside the measurement
def test_a_run_gives_the_planted_bva_and_writes_one_companion(tmp_path):
    ours_a = build(tmp_path / "a")
    app = _app(ours_a)
    try:
        app.controller.run()
        _settle(app)
        assert_planted_bva(_std(app.model.df), app.model.photons_per_slice)
        assert_planted_classes(app.model.df)
        assert sorted(p.name for p in ours_a.parent.glob("*.pto")) == ["m000.pto"]
        assert not (ours_a / "bv4").exists()
        assert app.model.status_text == STATUS
    finally:
        app.close()


# 1. a new folder is computed on its own bursts (the read table was reused across folders)
def test_a_new_folder_is_computed_on_its_own_bursts(tmp_path):
    a, b = build(tmp_path / "a"), build(tmp_path / "b", seed=9)
    fresh = _app(b)
    try:
        fresh.controller.run()
        _settle(fresh)
        expected = _std(fresh.model.df)
    finally:
        fresh.close()
    app = _app(a)
    try:
        app.controller.run()
        _settle(app)
        app.model.set_folder(b)
        app.controller.run()
        _settle(app)
        assert _std(app.model.df) == pytest.approx(expected, nan_ok=True)
    finally:
        app.close()


# 2. the run's states
def test_auto_update_recomputes_without_writing_and_run_writes(folder, monkeypatch):
    reads = []
    original = core.read_burst_analysis
    monkeypatch.setattr(
        core, "read_burst_analysis", lambda *a, **k: (reads.append(1), original(*a, **k))[1]
    )
    app = _app(folder, auto_update=True)
    try:
        app.model.set_folder(folder)  # auto update: computes, writes nothing
        _settle(app)
        assert app.model.df is not None and not (folder / "bv4").exists()
        app.model.photons_per_slice = 12
        app.model.notify("param")
        _settle(app)
        assert reads == [1]  # the table is read once and reused
        app.controller.run()  # an explicit Run writes
        _settle(app)
        assert (folder / "Info" / "bva.stamp.json").exists()
        assert (folder.parent / "m000.pto").exists() and not (folder / "bv4").exists()
        app.controller.run()
        assert (
            app.model.status_text
            == "Unchanged — kept the previous BVA result (Restart recomputes it)"
        )
        assert app.model.restart_attention and not app.controller.running
        app.controller.restart()
        _settle(app)
        assert not app.model.restart_attention
    finally:
        app.close()


def test_stop_then_an_explicit_run_computes(folder, monkeypatch):
    import threading

    gate = threading.Event()
    original = core.compute_bva
    monkeypatch.setattr(core, "compute_bva", lambda *a, **k: (gate.wait(10), original(*a, **k))[1])
    app = _app(folder)
    try:
        app.controller.run()
        _draw(app, n=1)
        assert app.controller.running and app.next_frame_in() is not None  # frames while running
        app.controller.stop()
        gate.set()
        _settle(app)
        assert app.model.df is None and app.model.status_text == "BVA cancelled."
        app.controller.run()
        _settle(app)
        assert app.model.df is not None
    finally:
        gate.set()
        app.close()


def test_a_failed_bv4_write_keeps_the_result(folder, monkeypatch):
    monkeypatch.setattr(
        core, "write_bva_container", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full"))
    )
    app = _app(folder)
    try:
        app.controller.run()
        _settle(app)
        assert app.model.df is not None
        assert "could not write the BVA result: disk full" in app.model.status_text
    finally:
        app.close()


def test_errors_reach_the_window(tmp_path, monkeypatch):
    app = _app()
    try:
        app.controller.run()
        assert app.model.status_text == "Pick a burst run in the Input section first."
        empty = tmp_path / "empty"
        empty.mkdir()
        app.model.set_folder(empty)
        monkeypatch.setattr(
            core,
            "read_burst_analysis",
            lambda *a, **k: (_ for _ in ()).throw(ValueError("no bursts")),
        )
        app.controller.run()
        _settle(app)
        assert app.model.status_text == "BVA failed: no bursts"
        assert "BVA failed: no bursts" in _draw(app).strings
    finally:
        app.close()


# 5. the plot saved as a picture of the window (the input comes from the workspace)
def test_save_plot(folder, tmp_path):
    app = _app()
    try:
        _draw(app)
        app.model.set_folder(folder)
        app.controller.run()
        _settle(app)
        app.controller.save_plot()
        assert app.controller.dialog.title == "Save Plot"
        target = tmp_path / "bva_plot.png"
        app.controller.dialog.draw = lambda: [str(target)]
        _frames_until(app, lambda: target.exists())
        assert target.read_bytes().startswith(b"\x89PNG")
        assert app.model.status_text == f"Plot saved: {target}"
    finally:
        app.close()


# 3. every guide target is drawn
def test_every_guide_target_is_drawn(folder):
    app = _app(folder)
    try:
        app.controller.run()
        _settle(app)
        keys = {app.bva_gui.tour._target_key(s.get("target")) for s in app.bva_gui.tour.steps} - {
            ""
        }
        assert keys and keys <= set(app.item_rects), keys - set(app.item_rects)
    finally:
        app.close()


# 4. draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(folder, size):
    app = _app()
    try:
        assert "Burst run: none picked" in _draw(app, size).strings
        pane_right = app.item_rects["controls"][0] + app.item_rects["controls"][2]
        for name in (
            "run",
            "restart",
            "stop",
            "guide",
            "help",
        ):  # the row wraps, nothing is cut
            x, _y, w, _h = app.item_rects[name]
            assert x + w <= pane_right, name
        app.model.set_folder(folder)
        app.controller.run()
        _settle(app)
        strings = _draw(app, size).strings
        assert "Done – 60 of 60 bursts tested" in " ".join(strings)
        assert {"Shot noise (mean)", "Bursts", "Profile mean"} <= set(strings)
    finally:
        app.close()


# 6/7. clean start, tooltips
def test_the_window_opens_in_a_fresh_process():
    result = opens_in_fresh_process("burst_bva")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    app = build_emtk_app("burst_bva")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()
