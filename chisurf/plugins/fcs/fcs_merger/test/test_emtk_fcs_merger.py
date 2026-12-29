"""The native FCS curve merger: its table, merge, save and controls on real repeats.

Real repeats: BH_SPC132.spc cut into six 10 s chunks and cross-correlated with tttrlib
(``make_chunks.py`` beside this file). The app loads the folder, leaves chunk 3 out with a
pointer press on its Use check box and saves. The oracle is the input itself: each chunk's
``.cor`` file read here gives the table's rows, and the merge is their plain average
(standard error ``std / sqrt(n)``, durations summed, count rate duration-weighted).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.emtk_layout import action_caption
from chisurf.plugins.fcs.fcs_merger.gui.app import MergerApp
from chisurf.plugins.fcs.fcs_merger.test.make_chunks import build

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())

SPEC = json.loads((HERE.parent / "gui" / "fcs_merger.view.json").read_text(encoding="utf-8"))


@pytest.fixture
def folder(tmp_path):
    """A fresh copy per test (saving writes beside the folder)."""
    pytest.importorskip("tttrlib")
    return build(tmp_path / "BH_SPC132")


def _draw(app, size=(1200, 800), n=2):
    painter = None
    for _ in range(n):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def _wait(app, timeout=60.0):
    end = time.monotonic() + timeout
    while app.job.running and time.monotonic() < end:
        _draw(app, n=1)
        time.sleep(0.01)
    assert not app.job.running
    _draw(app, n=1)


def _press(app, x, y, clicks=1, size=(1200, 800)):
    app.pointer_move(x, y)
    app.press(x, y, clicks=clicks)
    _draw(app, size, n=1)
    app.release()
    _draw(app, size, n=1)


def _click(app, key, size=(1200, 800)):
    # Click where the control stays: after a longer status text the table above it takes a few
    # frames to give the lines back, and how many depends on the length of the path in it.
    rect = None
    for _ in range(30):
        _draw(app, size)
        if app.item_rects[key] == rect:
            break
        rect = app.item_rects[key]
    x, y, w, h = app.item_rects[key]
    _press(app, x + w / 2, y + h / 2, size=size)


def _cell(app, row, key):
    """Centre of a drawn table cell (from the control's last draw)."""
    control = app.form.tables["curve_rows"].control
    bx, by, bw, bh = control._body_box
    y = by + (row + 0.5) * control._row_h
    x = next(
        px
        for px in np.arange(bx + 1, bx + bw, 2.0)
        if (column := control.column_at(px)) is not None and column.key == key
    )
    while (column := control.column_at(x + 2)) is not None and column.key == key:
        x += 2  # walk to the column's middle
        if control.column_at(x + 12) is None or control.column_at(x + 12).key != key:
            break
    return x - 4, y


def _curve_files(folder):
    """The folder's curves as the workspace lists them (.json.gz first, then .cor)."""
    folder = Path(folder)
    return [str(p) for p in sorted(folder.glob("*.json.gz")) + sorted(folder.glob("*.cor"))]


def _picked(app, folder):
    """Pick the folder's curves in the Input section (the workspace hands them over)."""
    from chisurf.plugins.fcs.fcs_merger.gui.app import receive_curves

    return receive_curves(app, {"files": _curve_files(folder)})


def _loaded(folder, **kwargs):
    app = MergerApp(**kwargs)
    _picked(app, folder)
    _wait(app)
    return app


def _chunk(path):
    """A chunk's ``.cor`` columns: lag, G, and (duration, per-channel count rate) in rows 0 and 1."""
    arr = np.loadtxt(path)
    return {"x": arr[:, 0], "y": arr[:, 1], "duration": arr[0, 2], "count_rate": arr[1, 2]}


# 1. the chunks' rows, the target beside the folder, the average of the used chunks and its file
def test_rows_merge_and_file_follow_from_the_chunks(folder):
    files = sorted(folder.glob("chnk-*.cor"))
    chunks = [_chunk(p) for p in files]
    assert len(chunks) == 6
    app = _loaded(folder)
    try:
        rows = app.model.curve_rows()
        assert [Path(r["path"]).name for r in rows] == [p.name for p in files]
        for r, c, p in zip(rows, chunks, files):
            assert r["file"] == p.stem
            assert (r["cr_a"], r["cr_b"]) == (pytest.approx(c["count_rate"]),) * 2
            assert r["duration"] == pytest.approx(c["duration"]) == pytest.approx(10.0)
        assert Path(app.model.output) == folder.parent / "BH_SPC132.cor"
        _draw(app)
        x, y = _cell(app, 2, "use")
        _press(app, x, y)  # the Use check box of chunk 3
        assert app.model.use == [True, True, False, True, True, True]
        assert app.model.curve_rows()[2]["muted"]
        used = [c for i, c in enumerate(chunks) if i != 2]
        ys = np.array([c["y"] for c in used])
        mean = app.model.mean_correlation
        # the files start at the first tick: no point is lost (only a zero-lag bin would be)
        assert min(c["x"][0] for c in used) > 0.0
        np.testing.assert_allclose(mean["x"], np.mean([c["x"] for c in used], axis=0), rtol=1e-12)
        np.testing.assert_allclose(mean["y"], ys.mean(axis=0), rtol=1e-12)
        # standard error of the mean of five curves, from the sample deviation (n - 1)
        np.testing.assert_allclose(mean["ey"], ys.std(axis=0, ddof=1) / np.sqrt(5), rtol=1e-12)
        assert mean["duration"] == 50.0
        assert mean["count_rate"] == pytest.approx(np.mean([c["count_rate"] for c in used]))
        assert mean["count_rate"] > 1.0
        _click(app, "request_save")
        _wait(app)
        saved = np.loadtxt(app.model.output)
        np.testing.assert_allclose(saved[:, 0], mean["x"], rtol=1e-4)
        np.testing.assert_allclose(saved[:, 1], mean["y"], rtol=1e-4)
        assert saved[0, 2] == 50.0 and saved[1, 2] == pytest.approx(mean["count_rate"], rel=1e-4)
        assert "Saved the merge of 5 curves" in app.model.status
    finally:
        app.close()


# 2. the table: a double click toggles, Delete removes, the highlighted curve is thicker
def test_double_click_toggles_and_delete_removes(folder):
    app = _loaded(folder)
    try:
        _draw(app)
        x, y = _cell(app, 1, "file")
        _press(app, x, y)
        assert app.model.selected == 1
        _press(app, x, y, clicks=2)
        assert app.model.use[1] is False
        from emtk.keys import KEY_DELETE

        app.key(KEY_DELETE, "")
        _draw(app)
        assert len(app.model.correlations) == 5 and len(app.model.curve_rows()) == 5
        assert app.model.use == [True] * 5
    finally:
        app.close()


def test_curves_carry_their_pens(folder, monkeypatch):
    from chisurf.plugins.fcs.fcs_merger.gui import app as app_module

    app = _loaded(folder)
    try:
        app.use = [i != 2 for i in range(6)]
        app.selected = 1
        styles = []
        monkeypatch.setattr(
            app_module.implot,
            "set_next_line_style",
            lambda colour=None, weight=None, dash=None: styles.append((colour, weight, dash)),
        )
        _draw(app, n=1)
        assert [w for _, w, _ in styles] == [1.0, 3.0, 1.0, 1.0, 1.0, 1.0]  # the highlighted one
        assert (
            styles[2][0] == app_module.UNUSED and styles[2][2] is not None
        )  # unused: grey, dashed
        assert styles[0][0] == app.palette[0] and styles[0][2] is None
    finally:
        app.close()


# 3. no curve ticked: the merge of all; errors are shown
def test_none_ticked_merges_all_and_errors_show(folder, tmp_path):
    app = _loaded(folder)
    try:
        app.use = [False] * 6
        assert app.model.n_used() == 6
        assert any("averages all of them" in s for s in _draw(app).strings)
        app.load_folder(tmp_path / "empty")
        _wait(app)
        assert (
            "Could not read" in app.model.error and len(app.model.correlations) == 6
        )  # the list stays
        assert any("Could not read" in s for s in _draw(app).strings)
        app.model.output = ""
        assert not app.save() and "target" in app.model.error
    finally:
        app.close()


def test_buttons_follow_the_state(folder):
    app = MergerApp()
    try:
        _click(app, "request_save")
        assert not app.job.running  # nothing loaded: disabled
        assert not app.form_model.enabled("request_save") and not app.form_model.enabled(
            "request_clear"
        )
        _draw(app)
        assert not app.animating()  # at rest: no frames
        _picked(app, folder)
        assert app.job.running and not app.form_model.enabled("request_save")
        assert app.form_model.busy and app.animating()
        _wait(app)
        assert not app.animating() and app.form_model.enabled("request_add")
        _click(app, "request_clear")
        assert app.model.correlations == [] and app.model.folder == ""
    finally:
        app.close()


# 4. the workspace's curves, Save as, Add to ChiSurf
def test_open_save_as_and_add(folder, tmp_path):
    added = []
    app = MergerApp(add_dataset=added.append)
    try:
        _picked(app, folder)
        _wait(app)
        assert len(app.model.correlations) == 6
        _click(app, "request_save_as")
        assert app.dialog_mode == "save"
        app.path_chosen(str(tmp_path / "elsewhere.cor"))
        _wait(app)
        assert (tmp_path / "elsewhere.cor").exists() and app.model.output == str(
            tmp_path / "elsewhere.cor"
        )
        _click(app, "request_add")
        _wait(app)
        # Failed only under the 12-way parallel gate and never alone: say which half failed --
        # the click (no job, status unchanged) or the save (error set) -- instead of a bare [].
        assert added == [str(tmp_path / "elsewhere.cor")] or added == [
            tmp_path / "elsewhere.cor"
        ], (
            f"added={added!r} error={app.model.error!r} status={app.model.status!r} "
            f"enabled={app.form_model.enabled('request_add')} rect={app.item_rects.get('request_add')}"
        )
    finally:
        app.close()


# 5. guide: every target drawn; the folder step waits for a folder, the save step for the button
def test_the_guide_points_at_real_controls_and_waits(folder, tmp_path, monkeypatch):
    monkeypatch.setattr("chisurf.plugins.demo_cache.cache_folder", lambda plugin: tmp_path / plugin)
    app = MergerApp()
    try:
        _draw(app)
        steps = app.tour.steps
        keys = {app.tour._target_key(s.get("target")) for s in steps} - {""}
        assert keys == {"load_example", "lineEdit", "tableWidget", "toolButton_3"}
        assert all(app.tour.get_target_rect(k) is not None for k in keys)
        first = next(i for i, s in enumerate(steps) if s.get("await"))
        app.tour.start(first)
        assert app.tour.awaiting
        app.form.used("folder")  # a typed path is not a loaded folder
        assert app.tour.awaiting
        _click(app, "load_example")  # pressed, but the curves are not read yet
        assert app.tour.awaiting
        _wait(app)
        assert not app.tour.awaiting and len(app.model.correlations) == 4
        last = max(i for i, s in enumerate(steps) if s.get("await"))
        app.tour.start(last)
        _click(app, "request_save")
        assert not app.tour.awaiting
        _wait(app)
    finally:
        app.tour.active = False
        app.close()


def test_help_opens():
    app = MergerApp()
    try:
        _click(app, "help")
        assert app.help.open
    finally:
        app.close()


@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_inside_the_window(folder, size):
    app = _loaded(folder)
    try:
        strings = _draw(app, size).strings
        for text in (
            action_caption("save"),
            "Use",
            "File",
            "Rate A (kHz)",
            "Duration (s)",
            "chnk-0000",
            "FCS",
            "FCS Merged",
        ):
            assert text in strings, text
        x0, y0, w0, h0 = app.item_rects["files"]
        for name in (
            "workspace_input_rows",
            "help",
            "folder",
            "curve_rows",
            "output",
            "request_save",
            "request_add",
        ):
            x, y, w, h = app.item_rects[name]
            assert x >= x0 - 0.5 and x + w <= x0 + w0 + 0.5 and y + h <= y0 + h0 + 0.5, name
    finally:
        app.close()


# 6. clean start, tooltips (inventory, spec sections, buttons and columns)
def test_the_window_opens_in_a_fresh_process():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("fcs_merger")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    app = build_emtk_app("fcs_merger")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()

    def walk(sections):
        for section in sections:
            yield section
            yield from walk(section.get("sections") or [])

    sections = list(walk(SPEC["sections"]))
    assert all(s.get("description") for s in sections)
    assert all(b.get("description") for s in sections for b in s.get("buttons") or [])
    table = next(s for s in sections if s.get("key") == "data_table")
    assert all(c.get("tooltip") for c in table["options"]["columns"])


def test_the_table_marks_the_curve_the_plot_highlights(folder):
    """The first curve is drawn thick after loading; its row was not marked."""
    app = _loaded(folder)
    try:
        table = app.form.tables["curve_rows"].control
        assert app.model.selected == 0
        assert table.selected_indices() == [0]
        x, y = _cell(app, 3, "file")
        _press(app, x, y)
        assert app.model.selected == 3 and table.selected_indices() == [3]
        app.selected = 1  # the host may choose too
        _draw(app)
        assert table.selected_indices() == [1]
        app.model.toggle_curve(app.model.curve_rows()[1])  # new rows keep the mark
        _draw(app)
        assert table.selected_indices() == [1] and not app.model.use[1]
    finally:
        app.close()
