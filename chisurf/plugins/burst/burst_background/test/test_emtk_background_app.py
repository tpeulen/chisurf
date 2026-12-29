"""The native burst background tool: estimate, workspace hand-over, container, drawing, tooltips.

The rates are checked against the background the demo measurement was made with
(``demo_data.BACKGROUND_KHZ``).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
from emtk.testing import PixelPainter, RecordingPainter  # noqa: E402

from chisurf.plugins.burst.burst_background.gui.app import create_app  # noqa: E402
from chisurf.plugins.burst.burst_background.test.demo_data import (  # noqa: E402
    BACKGROUND_KHZ,
    build,
)
from test.gui.emtk_port_parity import (  # noqa: E402
    build_emtk_app,
    emtk_inventory,
    opens_in_fresh_process,
)


@pytest.fixture(scope="module")
def measurement(tmp_path_factory):
    return build(tmp_path_factory.mktemp("bg") / "measurement")


def _draw(app, size=(1200, 800), n=2, painter=RecordingPainter):
    out = None
    for _ in range(n):
        out = painter(*size) if painter is PixelPainter else painter()
        app.draw(out, 0, 0, *size)
    return out


def _frames_until(app, done, timeout=60.0, size=(1200, 800)):
    """Draw frames -- as the host would on request -- until *done*; no manual poll."""
    end = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < end, "not reached by drawing frames"
        time.sleep(0.02)
        _draw(app, size, n=1)


def _estimated(app, path):
    app.controller.add_files([path])
    app.controller.run()
    _frames_until(app, lambda: not app.controller.running and app.model.backgrounds)
    return next(iter(app.model.backgrounds.values()))


# 1. the background the measurement was made with
def test_an_estimate_gives_the_planted_background(measurement):
    app = create_app()
    try:
        rates = _estimated(app, measurement)
        for detector in ("G|G", "R|G"):
            # A Poisson-MLE fit of the inter-photon tail; the statistical error is ~0.5 %.
            assert rates[detector] == pytest.approx(BACKGROUND_KHZ[detector], rel=0.1)
        assert 0.0 < app.model.fit_from_ms < app.model.fit_to_ms <= app.model.max_dt_ms
        assert not app.controller.running
    finally:
        app.close()


# 5. end to end: the measurement picked in the Input section (the Datasets workspace), the
# Estimate button pressed, frames alone -- and no input dialog anywhere
def test_pick_from_the_workspace_and_estimate_by_presses_and_frames(measurement, monkeypatch):
    from chisurf.core.plugin.workspace_input import register_result
    from test.gui.burst_workspace import click, draw, no_input_dialog, pick_row, restore_workspace

    no_input_dialog(monkeypatch)
    size = (800, 600)
    with restore_workspace():
        register_result(str(measurement), kind="photons", name=Path(measurement).name)
        app = create_app()
        try:
            _draw(app, size, painter=PixelPainter)

            def press(key):
                x, y, w, h = app.item_rects[key]
                app.pointer_move(x + w / 2, y + h / 2)
                app.press(x + w / 2, y + h / 2)
                _draw(app, size, n=1, painter=PixelPainter)
                app.release()
                _draw(app, size, n=1, painter=PixelPainter)

            pick_row(app, Path(measurement).name, size)  # select its row in the Input section
            draw(app, size)
            click(app, app.item_rects["workspace_input_use"], size)  # and hand it over
            status = app.controller.input.workspace_input_status
            assert [Path(f).resolve() for f in app.model.files] == [Path(measurement).resolve()], (
                status
            )
            # The pick lands at the end of a frame; the next frame lays out the moved rows.
            _draw(app, size, n=1, painter=PixelPainter)
            step = next(
                i
                for i, st in enumerate(app.bg_gui.tour.steps)
                if st.get("await") and app.bg_gui.tour._target_key(st.get("target")) == "bg_run"
            )
            app.bg_gui.tour.start(step)
            assert app.bg_gui.tour.awaiting  # "Run it" waits for Estimate
            press("bg_run")
            assert not app.bg_gui.tour.awaiting
            _frames_until(
                app, lambda: not app.controller.running and app.model.backgrounds, size=size
            )
            assert set(next(iter(app.model.backgrounds.values()))) >= {"G|G", "R|G"}
        finally:
            app.close()


def test_the_estimate_goes_into_the_datasets_analysis_container(measurement):
    """A workspace stream's background rates are a table of its analysis container in the
    project -- nothing is written beside the photons."""
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.core.project.analysis import container_dir
    from chisurf.plugins.burst.burst_background.gui.app import receive_photons
    from test.gui.burst_workspace import restore_workspace

    beside = Path(measurement).with_suffix(".pto")
    beside.unlink(missing_ok=True)
    with restore_workspace():
        stream = register_result(str(measurement), kind="photons", name=Path(measurement).name)
        app = create_app()
        try:
            receive_photons(
                app, {"files": [str(measurement)], "datasets": [stream.unique_identifier]}
            )
            app.controller.run()
            _frames_until(app, lambda: not app.controller.running and app.model.backgrounds)
            assert list(container_dir(stream.unique_identifier).glob("*.pto"))
            assert not beside.exists()
        finally:
            app.close()


def test_frames_are_requested_while_estimating(measurement, monkeypatch):
    import threading

    from chisurf.plugins.burst.burst_background import view_model

    gate = threading.Event()
    original = view_model.BackgroundViewModel.estimate
    monkeypatch.setattr(
        view_model.BackgroundViewModel,
        "estimate",
        lambda self, cancel_check=None: (gate.wait(10), original(self, cancel_check))[1],
    )
    app = create_app()
    try:
        app.controller.add_files([measurement])
        app.controller.run()
        _draw(app, n=1)
        assert app.controller.running and app.next_frame_in() is not None
        gate.set()
        _frames_until(app, lambda: not app.controller.running)
    finally:
        gate.set()
        app.close()


# 2. actions and errors
def test_only_output_dialogs_remain():
    """The inputs come from the workspace; the one dialog left saves the detector setup."""
    app = create_app()
    try:
        assert set(app.controller.DIALOGS) == {"save_setup"}
        app.controller.browse("save_setup")
        assert (app.controller.dialog.title, app.controller.dialog.mode) == (
            "Save detector setup",
            "save",
        )
    finally:
        app.close()


def test_stop_remove_clear_and_reasons(measurement, tmp_path):
    app = create_app()
    try:
        app.controller.run()
        assert app.controller.status == "Please load TTTR files first."
        app.controller.add_files([measurement])
        app.controller.remove_file(str(measurement))
        assert app.model.files == []
        assert not app.controller.apply_detectors('{"G|G": {"chs": []}}')
        assert "nonempty chs" in app.controller.status
        setup = tmp_path / "detectors.json"
        app.controller.save_setup(setup)
        assert app.controller.load_setup(setup)
        _estimated(app, measurement)
        app.controller.clear()
        assert app.model.files == [] and not app.model.backgrounds
    finally:
        app.close()


def test_an_unreadable_file_is_reported(tmp_path):
    bad = tmp_path / "broken.ptu"
    bad.write_bytes(b"not a measurement")
    app = create_app()
    try:
        app.controller.add_files([bad])
        app.controller.run()
        _frames_until(app, lambda: not app.controller.running)
        assert app.controller.status.startswith("Error:")
        assert any(s.startswith("Error:") for s in _draw(app).strings)
    finally:
        app.close()


# 3. every guide target is drawn
def test_every_guide_target_is_drawn(measurement):
    app = create_app()
    try:
        _estimated(app, measurement)
        _draw(app)
        keys = {app.bg_gui.tour._target_key(s.get("target")) for s in app.bg_gui.tour.steps} - {""}
        assert keys and keys <= set(app.item_rects), keys - set(app.item_rects)
    finally:
        app.close()


# 4. draws, empty and populated, at both sizes; legend, window tag, bar labels, one status
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(measurement, size, monkeypatch):
    from emtk import implot

    app = create_app()
    try:
        strings = _draw(app, size).strings
        assert "Estimate Background" in strings
        _estimated(app, measurement)
        ticks = []
        original = implot.setup_axis_ticks
        monkeypatch.setattr(
            implot,
            "setup_axis_ticks",
            lambda axis, values, n_ticks=None, labels=None, *a, **k: (
                ticks.append(labels),
                original(axis, values, n_ticks, labels, *a, **k),
            )[1],
        )
        strings = _draw(app, size).strings
        assert "Series" not in strings  # a fitted tail is not a legend entry
        assert [s for s in strings if s.startswith("Fit ") and "–" in s] == ["Fit 1.96–3.31 ms"]
        assert ["G|G", "R|G"] in ticks  # the bars are named
        status = app.model.status
        assert " ".join(strings).count(status.split(";")[0]) == 1  # the status once, not twice
    finally:
        app.close()


# 6/7. clean start, tooltips
def test_the_window_opens_in_a_fresh_process():
    result = opens_in_fresh_process("burst_background")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    app = build_emtk_app("burst_background")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()


def test_a_long_file_name_stays_in_its_column(tmp_path):
    """The File text ran over the Detector column; names of one run differ at their end."""
    app = create_app()
    try:
        long = str(tmp_path / ("2026-12-25_a_rather_long_sample_name_of_one_measurement_run" * 2))
        app.model.backgrounds = {f"{long}_{i:03d}.ptu": {"G|G": 1.0 + i} for i in range(2)}
        texts = _draw(app, (900, 600)).strings
        shown = [text for text in texts if "…" in text and text.endswith(".ptu")]
        assert {text[-7:] for text in shown} == {"000.ptu", "001.ptu"}
        assert not any("measurement_run2026" in text for text in texts)
    finally:
        app.close()
