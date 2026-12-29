"""The IRF & BG calibration app on real photons.

The micro-time shifter's demo SPC is source and IRF, one detector from channels 0 (parallel) and 8
(perpendicular). The oracle is the photons themselves: micro-time histograms of the two routing channels made
here with numpy are the decay, their mean counts in the background window are the backgrounds, and the IRF is
those histograms prepared with the backgrounds; the published snapshot is the settings that were applied.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from emtk.testing import PixelPainter, RecordingPainter

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
# isort: off
from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory, opens_in_fresh_process  # noqa: E402

from chisurf.plugins.microscopy.img_calibration.gui.app import make_app  # noqa: E402
from chisurf.plugins.tttr.tttr_microtime_shifter.tests.demo_data import build  # noqa: E402
from chisurf.plugins.emtk_layout import action_caption
# isort: on

SETUP = {"detectors": {"green": {"chs": [0, 8], "ch_p": [0], "ch_s": [8]}}}
SPEC = json.loads((HERE.parent / "gui" / "calibration.view.json").read_text())


@pytest.fixture(scope="module")
def spc(tmp_path_factory):
    return str(build(tmp_path_factory.mktemp("cal") / "demo"))


def _draw(app, size=(1200, 800), n=2, painter=RecordingPainter):
    out = None
    for _ in range(n):
        out = painter(*size) if painter is PixelPainter else painter()
        app.draw(out, 0, 0, *size)
    return out


def _binned(app, timeout=60.0):
    end = time.monotonic() + timeout
    _draw(app, n=1)
    while app.busy or app.model.needs_histograms():
        assert time.monotonic() < end, "the histograms were not binned"
        time.sleep(0.02)
        _draw(app, n=1)
    _draw(app, n=1)


def _loaded(spc):
    app = make_app()
    app.apply_setup_settings(SETUP)
    app.apply_pipeline_context({"source": spc})
    app.add_irfs([spc])
    _binned(app)  # by drawn frames alone: the worker bins
    app.model.set_conv_range(500, 3000)
    app.model.set_irf_range(550, 700)
    app.model.set_bg_range(0, 400)
    return app


def _fields(sections):
    for section in sections:
        if section.get("attr"):
            yield section
        yield from _fields(section.get("sections", []))


def photon_histograms(spc):
    """The micro-time histograms of routing channels 0 and 8, binned here from the photons."""
    import tttrlib

    data = tttrlib.TTTR(spc)
    micro, routing = np.asarray(data.micro_times), np.asarray(data.routing_channels)
    return tuple(np.bincount(micro[routing == ch], minlength=4096) for ch in (0, 8))


# 1. the decay, IRF, windows and backgrounds are the photons'
def test_the_decay_irf_and_backgrounds_are_the_photons(spc):
    from chisurf.core.fluorescence.imaging import prepare_irf_hist

    app = _loaded(spc)
    try:
        vv, vh = photon_histograms(spc)
        d = app.model.decay_data()
        assert d["n"] == 4096
        np.testing.assert_array_equal(d["data"], vv + vh)  # the detector sums its two channels
        assert list(d["conv"]) == [500, 3000] and list(d["irf_range"]) == [550, 700]
        for value, counts in ((app.model.sel_bg_vv, vv), (app.model.sel_bg_vh, vh)):
            assert value == pytest.approx(counts[:400].mean())  # the grey region's mean
        prepared = prepare_irf_hist(
            vv,
            vh,
            shift_vv=0.0,
            shift_vh=0.0,
            background_vv=app.model.sel_bg_vv,
            background_vh=app.model.sel_bg_vh,
        )
        np.testing.assert_allclose(d["irf_vv"], prepared["vv"])
        assert (d["irf_vv"] >= 0).all() and d["irf_vv"].sum() == pytest.approx(1.0)
    finally:
        app.close()


# 2. apply: the status, a deep copy of the applied settings, and refusals
def test_apply_publishes_a_snapshot_of_the_applied_settings(spc):
    app = _loaded(spc)
    try:
        published = []
        app.model.publish = published.append
        assert app.apply()
        assert app.model.status_text == "Applied calibration (1 detector(s) set)."
        vv, vh = photon_histograms(spc)
        assert json.loads(json.dumps(published[0])) == {
            "green": {
                "irf": [spc],
                "bg_vv": pytest.approx(vv[:400].mean()),
                "bg_vh": pytest.approx(vh[:400].mean()),
                "shift_vv": 0.0,
                "shift_vh": 0.0,
                "conv_start": 500,
                "conv_stop": 3000,
                "irf_start": 550,
                "irf_stop": 700,
                "bg_start": 0,
                "bg_stop": 400,
            }
        }
        app.model.sel_irf_files = []
        assert published[0]["green"]["irf"] == [spc]  # an edit after Apply stays out
        app.model.set_conv_range(3000, 3000)
        assert not app.apply() and len(published) == 1
        assert app.model.status_text == "Not applied: green: range start must be smaller than stop"
        assert app.model.status_text in _draw(app).strings
    finally:
        app.close()


# 3. one spec: every field drawn with its description; edits reach the model
def test_every_spec_field_is_drawn_with_its_description(spc, monkeypatch):
    from emtk import im, im_widgets
    from emtk.view_form import _commit

    tips = []
    monkeypatch.setattr(im, "set_item_tooltip", tips.append)
    monkeypatch.setattr(im_widgets, "set_item_tooltip", tips.append)
    app = _loaded(spc)
    try:
        _draw(app)
        fields = list(_fields(SPEC["sections"]))
        assert {f["attr"] for f in fields} <= set(app.form.rects)
        assert all(f["description"] in tips for f in fields)
        assert (
            "Conv start" in _draw(app).strings and "Fit start" not in _draw(app).strings
        )  # the spec's labels
        field = next(f for f in fields if f["attr"] == "sel_shift_vv")
        _commit(app.model, field, 12.5, app.form)
        assert app.model.sel_shift_vv == 12.5
    finally:
        app.close()


def test_the_irf_list_adds_removes_and_clears(spc, tmp_path):
    app = _loaded(spc)
    try:
        from chisurf.plugins.microscopy.img_calibration.gui.app import receive_irf

        other = tmp_path / "second.spc"
        other.write_bytes(Path(spc).read_bytes())
        assert receive_irf(app, {"irf": [str(other)]})  # picked in the IRF Input section
        _draw(app, n=1)
        assert app.model.sel_irf_files == [spc, str(other)]
        app.file_selection = 1
        app.remove_irf()
        assert app.model.sel_irf_files == [spc]
        assert receive_irf(app, {"irf": [str(other)]})  # picking it again adds it again
        assert app.model.sel_irf_files == [spc, str(other)]
        app.model.sel_irf_files = []
        assert "No IRF: using raw data" in _draw(app).strings
    finally:
        app.close()


def test_the_plot_shows_the_peaks_and_frames_follow_the_binning(spc, monkeypatch):
    from emtk import implot
    from emtk import implot_internal as I

    app = _loaded(spc)
    try:
        seen = {}
        end = implot.end_plot

        def record():
            plot = I.gp.current_plot
            if plot is not None:
                seen["y"] = (plot.axes[I.AXIS_Y1].range_min, plot.axes[I.AXIS_Y1].range_max)
            return end()

        monkeypatch.setattr(implot, "end_plot", record)
        _draw(app, n=2)
        assert seen["y"][1] >= float(
            np.max(app.model.decay_data()["data"])
        )  # the peaks are not clipped
    finally:
        app.close()
    app = make_app()
    try:
        app.apply_setup_settings(SETUP)
        app.apply_pipeline_context({"source": spc})
        _draw(app, n=1)
        assert app.busy and app.animating()  # binning: frames are requested
        _binned(app)
        assert not app.animating()
    finally:
        app.close()


# guide: every target drawn; Open TTTR and Apply wait for presses
def test_the_guide_points_at_real_controls_and_waits(spc):
    app = _loaded(spc)
    size = (1200, 800)
    try:
        _draw(app, size, painter=PixelPainter)
        steps = app.tour.steps
        keys = {app.tour._target_key(s.get("target")) for s in steps} - {""}
        assert keys == {
            "open_source",
            "display_detector",
            "add_irf",
            "sel_conv_start",
            "sel_bg_vv",
            "decay_conv",
            "apply",
        }
        assert keys <= set(app.item_rects) | set(app.form.rects)

        def press(key):
            x, y, w, h = app.item_rects.get(key) or app.form.rects[key]
            app.pointer_move(x + w / 2, y + h / 2)
            app.press(x + w / 2, y + h / 2)
            _draw(app, size, n=1, painter=PixelPainter)
            app.release()
            _draw(app, size, n=1, painter=PixelPainter)

        published = []
        app.model.publish = published.append
        from chisurf.core.plugin.workspace_input import register_result

        for key in ("open_source", "apply"):
            index = next(
                i for i, s in enumerate(steps) if app.tour._target_key(s.get("target")) == key
            )
            app.tour.start(index)
            assert app.tour.awaiting and steps[index]["title"] in " ".join(
                _draw(app, size, n=1).strings
            )
            _draw(app, size, n=1, painter=PixelPainter)
            if key == "open_source":  # the source is picked in its Input section
                named = app.inputs["source"]
                register_result(spc, kind="photons")
                rows = [r for r in named.workspace_input_rows() if r.get("address") == spc]
                named.workspace_input_selected(rows[-1])
            else:
                press(key)
            assert not app.tour.awaiting, key
        assert len(published) == 1  # the Apply press applied
    finally:
        app.tour.active = False
        app.close()


# 4. draws, empty and populated, at both sizes; every toolbar button inside the dock
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(spc, size, monkeypatch):
    from emtk import im

    empty = make_app()
    try:
        strings = _draw(empty, size).strings
        assert (
            "Configure detector windows in Imaging Tools" in " ".join(strings)
            and action_caption("guide") in strings
        )
    finally:
        empty.close()
    app = _loaded(spc)
    try:
        strings = _draw(app, size).strings
        assert {"Conv start", "Bg VV", "Apply →", "IRF files (this detector)"} <= set(strings)
        cut = []
        original = im.button

        def button(text, *a, **k):  # rects are clipped to the dock: compare with the natural width
            pressed = original(text, *a, **k)
            natural = (
                im.calc_text_size(str(text).split("##")[0])[0] + 2 * im.get_style().frame_padding[0]
            )
            if im.get_item_rect()[2] < natural - 1.0:
                cut.append(text)
            return pressed

        monkeypatch.setattr(im, "button", button)
        _draw(app, size, n=1)
        assert not cut, cut
        bx, by, bw, bh = app.item_rects["controls"]  # and every toolbar button inside the dock
        for key in (
            "guide",
            "help",
            "open_source",
            "refresh",
            "add_irf",
            "remove_irf",
            "clear_irf",
        ):
            x, y, w, h = app.item_rects[key]
            assert x + w <= bx + bw + 0.5, (key, x + w, bx + bw)
    finally:
        app.close()


def test_settings_round_trip(spc):
    app = _loaded(spc)
    state = json.loads(json.dumps(app.export_settings()))
    other = make_app()
    other.restore_settings(state)
    assert other.export_settings() == state
    assert other.model.sel_conv_start == 500 and other.model.sel_irf_files == [spc]


def test_help_opens_with_its_page():
    app = make_app()
    app.help.show()
    assert app.help.open and len(_draw(app).strings) > 10


# 6/7. clean start, tooltips
def test_the_window_opens_in_a_fresh_process():
    result = opens_in_fresh_process("img_calibration")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    app = build_emtk_app("img_calibration")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()
