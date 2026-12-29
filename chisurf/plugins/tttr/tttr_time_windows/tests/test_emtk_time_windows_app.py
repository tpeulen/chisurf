"""The native time-window app: processing, status line, layout, persistence and the queue.

Processing a real file is checked against the file: windows of a fixed duration
cut the measurement (last macro time x the header's macro-time resolution) into
``ceil(duration / window)`` windows that tile the photon stream without a gap
or a shared photon.
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.tttr.tttr_time_windows.gui.controller import create_app

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
PTU = REPO / "test" / "data" / "clsm" / "Leica_SP5.ptu"
PICTOGRAM = re.compile("[\U0001f000-\U0001ffff☀-➿️]")


def _draw(app, size=(1200, 800), times=3):
    painter = RecordingPainter()
    for _ in range(times):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


@pytest.fixture
def app():
    app = create_app()
    yield app
    app.close()


# 1. processing cuts the measurement into windows that tile every photon
def test_process_writes_windows_that_tile_the_photon_stream(app, tmp_path):
    """The ``time_window`` run in the container: one inclusive first/last row per window."""
    import numpy as np

    from chisurf.core.datastore import row_count
    from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table

    tttrlib = pytest.importorskip("tttrlib")
    if not PTU.exists():
        pytest.skip("sample PTU not available")
    # work on a copy: the tool writes the container beside the input, and the
    # fixture PTU lives in the repository
    ptu = tmp_path / PTU.name
    ptu.write_bytes(PTU.read_bytes())
    tool = app.tool
    tool.add_paths([ptu])
    tool.time_window_ms = 10000.0
    tool._process_all()  # pressed while the preview of the added file loads
    assert tool.process_pending or tool._job_kind == "process"
    for _ in range(600):  # frames, as the app runs them
        if tool.job.future is not None:
            tool.job.future.result(timeout=300)
        _draw(app, times=1)
        if not tool.job.running and not tool.process_pending:
            break
    data = tttrlib.TTTR(str(PTU))
    duration_s = float(data.macro_times[-1]) * data.header.macro_time_resolution
    n_windows = math.ceil(duration_s / 10.0)  # 150.1 s in 10 s windows: 16
    container = ptu.with_suffix(".pto")
    assert container.is_file()
    table = read_burst_table(container)
    assert table is not None and row_count(table) == n_windows
    rows = np.asarray(
        [tuple(r) for r in zip(table["first photon"], table["last photon"])],
        dtype=np.int64,
    ).reshape(-1, 2)
    # inclusive on both ends, and consecutive windows tile without sharing a photon
    assert (rows[1:, 0] == rows[:-1, 1] + 1).all()
    assert rows[0, 0] == 0 and rows[-1, 1] == len(data) - 1  # every photon is in a window
    assert not sorted(tmp_path.rglob("*.bst")), "no loose .bst any more"
    assert any(f"{n_windows} windows" in line for line in tool._log_lines)
    # no folder was chosen: none is shown, and the next run does not write into one named "None"
    assert not tool.output_dir_text


# 2. a status message is a line in the window, not a window over it
def test_a_status_message_does_not_cover_the_tool(app):
    app.tool.notify("Processing complete")
    painter = _draw(app)
    assert "Processing complete" in painter.strings
    for label in ("Process", "Photon streams", "Processing log", "Time window (ms)"):
        assert label in painter.strings, label


def test_the_job_and_file_windows_are_sized(app):
    app.tool._choose_dir()  # the one dialog left: where a new container goes
    _draw(app)
    x, y, w, h = app._file_window.box
    assert w < 1200 and h < 800  # not the whole viewport
    app.tool.dialog = None


# 3/4. labels, both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_labels_have_no_pictograms_and_draw_at_both_sizes(app, size):
    from chisurf.core.api import dataset_container

    # Kind icons of the workspace rows are data, not labels; an earlier test may have left rows.
    held = dataset_container()
    before = list(held)
    held[:] = []
    try:
        painter = _draw(app, size)
    finally:
        held[:] = before
    from chisurf.plugins.emtk_layout import ACTIONS, action_caption

    shared = {action_caption(key) for key in ACTIONS}  # the shared vocabulary draws its own icons
    assert [s for s in painter.strings if s not in shared and PICTOGRAM.search(s)] == []
    assert "Time window (ms)" in painter.strings


def test_process_is_a_plain_button():
    source = (HERE.parent / "gui" / "app.py").read_text(encoding="utf-8")
    assert "push_style_color" not in source


# 6. clean start
def test_the_window_opens_in_a_fresh_process():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("tttr_time_windows")
    assert result["ok"], result["output"]


# 7. tooltips
def test_every_control_has_a_tooltip():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    inv = emtk_inventory(build_emtk_app("tttr_time_windows"))
    assert inv["controls_without_tooltip"] == []


# 8. persistence: the dock layout, written only when it changed
def test_dock_layout_is_kept_only_when_changed(tmp_path, monkeypatch):
    import chisurf.core.settings as settings

    monkeypatch.setattr(settings, "chisurf_settings_path", tmp_path, raising=False)
    target = tmp_path / "tttr_time_windows_layout.json"
    app = create_app()
    _draw(app)
    app.close()
    assert not target.exists()  # opened and closed: nothing written
    app = create_app()
    _draw(app)
    docks = app.time_window_gui.docks
    docks.focus("summary")
    monkeypatch.setattr(docks, "state", lambda: {"changed": True})
    saved = []
    monkeypatch.setattr(docks, "save", lambda: saved.append(1) or True)
    app.close()
    assert saved == [1]


def test_window_boundaries_are_drawn_only_when_they_can_be_told_apart(app, monkeypatch):
    """15 014 boundaries (10 ms over 150 s) filled the preview and hid the trace."""
    import numpy as np
    from emtk import implot

    from chisurf.plugins.tttr.tttr_time_windows.gui import app as app_module

    drawn = []
    original = implot.plot_inf_lines
    monkeypatch.setattr(
        implot,
        "plot_inf_lines",
        lambda name, values, **k: (drawn.append(len(values)), original(name, values, **k)),
    )
    t = np.linspace(0.0, 150.0, 15014)
    gui = app.time_window_gui
    gui.preview = {"counts": np.ones_like(t), "time_axis": t, "time_window_ms": 10.0}
    _draw(app)
    assert drawn == []
    gui.preview = {"counts": np.ones_like(t), "time_axis": t, "time_window_ms": 10000.0}
    _draw(app)
    assert drawn and max(drawn) == 15 and max(drawn) <= app_module.MAX_BOUNDARY_LINES


class _FakeClient:
    """A client that answers like the backend, or fails on request."""

    def __init__(self, fail_preview=False, fail_analyze=False):
        self.fail_preview, self.fail_analyze = fail_preview, fail_analyze
        self.analyzed = []

    def load_preview(self, path, window_ms):
        if self.fail_preview:
            raise OSError("preview broke")
        return {"counts": [1.0, 2.0, 3.0], "time_axis": [0.1, 0.2, 0.3]}

    def analyze_files(self, files, time_window_ms, output_dir=None):
        self.analyzed.append((list(files), time_window_ms, output_dir))
        if self.fail_analyze:
            raise OSError("analysis broke")
        return {
            "files": [str(f) for f in files],
            "n_windows": {str(files[0]): 3},
            "output_paths": {},
            "metadata": {"output_dir": "/out", "total_windows": 3},
        }


def _settle(app, times=400):
    tool = app.tool
    for _ in range(times):
        if tool.job.future is not None:
            try:
                tool.job.future.result(timeout=60)
            except Exception:  # noqa: BLE001 - the error is the job's to publish
                pass
        _draw(app, times=1)
        if not tool.job.running and not tool.process_pending:
            return
    raise AssertionError("job did not finish")


# 9. the input is the workspace: no drop hook; a hand-off queues addresses and their sources
def test_the_workspace_hands_streams_over_and_nothing_is_dropped_here(app, tmp_path):
    from chisurf.plugins.tttr.tttr_time_windows.gui.controller import receive_files

    for name in ("files_dropped", "on_files_dropped", "on_paths_dropped"):
        assert not hasattr(app, name), name
    a, b = tmp_path / "a.ptu", tmp_path / "b.ht3"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    app.tool._client = _FakeClient()
    receive_files(app, {"files": [str(a), str(b)], "datasets": ["u-a", "u-b"]})
    assert [p.name for p in app.tool._file_paths] == ["a.ptu", "b.ht3"]
    assert app.tool._sources == {str(a): "u-a", str(b): "u-b"}
    assert app.tool.time_window_ms == 10.0  # no window_ms in the payload: the tool's own
    receive_files(app, {"files": str(a), "window_ms": 2.5})  # one address; already queued
    assert len(app.tool._file_paths) == 2 and app.tool.time_window_ms == 2.5
    with pytest.raises(FileNotFoundError):
        receive_files(app, {"files": [str(tmp_path / "gone.ptu")]})


def test_a_processed_stream_comes_back_as_its_burst_run(app, tmp_path, monkeypatch):
    """The windows written into a container register as a bursts row, a child of the stream."""
    from chisurf.core.plugin import workspace_input

    registered = []
    monkeypatch.setattr(
        workspace_input, "register_result", lambda r, **kw: registered.append((r, kw))
    )
    a = tmp_path / "a.ptu"
    a.write_bytes(b"x")
    app.tool._sources = {str(a): "u-a"}
    app.tool._register_runs({str(a): str(tmp_path / "a.pto")}, 10.0)
    assert registered == [
        (f"{tmp_path / 'a.pto'}/time_window 10 ms", {"kind": "bursts", "result_of": "u-a"})
    ]


# 10. the error paths: the status line says what failed, the log says why
def test_a_failing_process_is_reported_not_left_as_processing(tmp_path):
    app = create_app(client=_FakeClient(fail_analyze=True))
    try:
        tool = app.tool
        f = tmp_path / "a.ptu"
        f.write_bytes(b"x")
        tool.add_paths([f])
        _settle(app)
        tool._process_all()
        _settle(app)
        assert tool.message == "Processing failed"
        assert any("analysis broke" in line for line in tool._log_lines)
        assert tool._last_result is None
        painter = _draw(app)
        assert "Processing failed" in painter.strings
    finally:
        app.close()


def test_a_failing_preview_is_reported(tmp_path):
    app = create_app(client=_FakeClient(fail_preview=True))
    try:
        f = tmp_path / "a.ptu"
        f.write_bytes(b"x")
        app.tool.add_paths([f])
        _settle(app)
        assert app.tool.message == "Preview failed"
        assert any("preview broke" in line for line in app.tool._log_lines)
        assert app.tool.preview_data is None
    finally:
        app.close()


def test_process_without_files_says_so_and_a_good_run_logs_the_windows(tmp_path):
    client = _FakeClient()
    app = create_app(client=client)
    try:
        tool = app.tool
        tool._process_all()
        assert tool._log_lines[-1] == "No TTTR files to process. Add files first."
        assert client.analyzed == []
        f = tmp_path / "a.ptu"
        f.write_bytes(b"x")
        tool.add_paths([f])
        _settle(app)
        tool.time_window_ms = 25.0
        tool.output_dir_text = str(tmp_path / "out")
        tool._process_all()
        _settle(app)
        assert client.analyzed == [([f], 25.0, tmp_path / "out")]
        assert tool.message == "Processing complete" and tool.output_dir_text == "/out"
        assert any(
            l.startswith("Processing 1 file(s) with time window = 25.000 ms")
            for l in tool._log_lines
        )
        assert any("Done: 1 file(s), 3 windows" in line for line in tool._log_lines)
    finally:
        app.close()


# 11. Remove and Clear
def test_remove_and_clear(tmp_path):
    app = create_app(client=_FakeClient())
    try:
        tool = app.tool
        a, b = tmp_path / "a.ptu", tmp_path / "b.ptu"
        a.write_bytes(b"x")
        b.write_bytes(b"x")
        tool.add_paths([a, b])
        _settle(app)
        assert app.time_window_gui.preview_index == 0 and tool.preview_data is not None
        tool._remove_preview_file()
        _settle(app)
        assert tool._file_paths == [b] and app.time_window_gui.preview_index == 0
        tool._clear_all()
        assert tool._file_paths == [] and tool.preview_data is None and tool._log_lines == []
        assert tool.message == "Cleared"
        assert "Nothing queued: pick photon streams above (or Load example)." in _draw(app).strings
    finally:
        app.close()


# 12. the guide waits for the controls it names, and the tour hears them
def test_guide_waits_for_the_user(app):
    tour = app.time_window_gui.tour
    assert tour.wait_for_controls
    assert len(tour.steps) >= 3 and any(s.get("await") for s in tour.steps)
    _draw(app)
    for step in tour.steps:
        assert isinstance(step["target"], dict), step["title"]
        assert tour._target_key(step["target"]) in app.item_rects, step["title"]
    tour.start(0)
    assert not tour.awaiting  # what the Input section is for, read, not pressed
    tour.next()
    assert tour.awaiting
    tour.notify_used("process")  # another control: still waiting
    assert tour.awaiting
    tour.notify_used("load_example")
    assert not tour.awaiting
    tour.next()
    app.time_window_gui.tool.time_window_ms = 10.0
    _draw(app)
    assert tour.awaiting and tour.steps[tour.step_idx]["target"] == {"action": "time_window"}
