"""The native count-rate app: Calculate, the queue, the results table and Save.

The numbers of a real file are checked against the file itself: with one
channel ``all`` holding every used routing channel, the photon count is the
stream's length, the measurement time is the last macro time times the header's
macro-time resolution, and the mean rate is their ratio.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.tttr.tttr_count_rate_analysis.gui import app as app_module
from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.controller import create_app

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
PTU = REPO / "test" / "data" / "clsm" / "Leica_SP5.ptu"


def _draw(app, size=(1200, 800), times=3):
    painter = RecordingPainter()
    for _ in range(times):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def _channels():
    tttrlib = pytest.importorskip("tttrlib")
    if not PTU.exists():
        pytest.skip("sample PTU not available")
    routing = [int(c) for c in tttrlib.TTTR(str(PTU)).get_used_routing_channels()]
    return {"all": [{"detector_chs": routing, "micro_time_range": None, "window_range": None}]}


def _wait(tool):
    tool.job.future.result(timeout=120)
    tool.job.poll()


def _file_row():
    """Photons, measurement time (s) and mean rate (kHz) read straight from the file."""
    import tttrlib

    data = tttrlib.TTTR(str(PTU))
    # 118288 of the 6714549 events are the line and frame markers of the scan
    photons = int((data.event_types == 0).sum())
    times = data.macro_times[data.event_types == 0]
    # from the first to the last photon: a part of a longer measurement does not start at zero
    time_s = float(times[-1] - times[0]) * data.header.macro_time_resolution
    return {
        "channel": "all",
        "photons": photons,
        "time_s": time_s,
        "mean_khz": photons / time_s / 1e3,
    }


# 1. the Calculate path gives the file's photon count, duration and rate
def test_calculate_gives_the_files_count_duration_and_rate(monkeypatch):
    channels = _channels()
    expected = _file_row()
    app = create_app()
    try:
        monkeypatch.setattr(app.tool, "channels", lambda: channels)
        app.tool.add_paths([PTU])
        assert app.tool.calculate()
        _wait(app.tool)
        rows = app.tool._model.results_rows()
        assert len(rows) == 1
        assert rows[0]["channel"] == expected["channel"]
        assert rows[0]["photons"] == expected["photons"]
        assert rows[0]["mean_khz"] == pytest.approx(expected["mean_khz"], rel=1e-9)
        assert rows[0]["time_s"] == pytest.approx(expected["time_s"], rel=1e-9)
        assert rows[0]["std_khz"] == 0.0  # one file: no spread
        painter = _draw(app)
        for text in (  # the cells' formats: kHz to 2, time to 3 decimals
            f"{expected['mean_khz']:.2f}",
            str(expected["photons"]),
            f"{expected['time_s']:.3f}",
        ):
            assert text in painter.strings
    finally:
        app.close()


# 2. Remove takes the selected file off the queue and refreshes the list
def test_remove_selected_file(tmp_path):
    app = create_app()
    try:
        a, b = tmp_path / "a.ptu", tmp_path / "b.ptu"
        a.write_bytes(b"x")
        b.write_bytes(b"x")
        app.tool.add_paths([a, b])
        gui = app.count_rate_gui
        events = []
        app.tool._model.add_observer(events.append)
        painter = _draw(app)
        assert "Remove" in painter.strings
        gui.selected_file = str(a)
        gui.remove_file(gui.selected_file)
        assert app.tool._model.files == [str(b)]
        assert gui.selected_file is None and "files" in events
        gui.remove_file("/not/queued.ptu")  # nothing happens
        assert app.tool._model.files == [str(b)]
    finally:
        app.close()


def test_calculate_is_a_plain_button():
    """Default style: the button carries no data, so no colour of its own."""
    source = Path(app_module.__file__).read_text(encoding="utf-8")
    assert "push_style_color" not in source


# 3. the results table is the spec's data_table with the five result columns
def test_results_table_is_declared_with_the_result_columns():
    section = app_module.RESULTS_TABLE["sections"][0]
    assert section["key"] == "data_table" and section["description"]
    titles = [c["title"] for c in section["options"]["columns"]]
    assert titles == ["Channel", "Mean (kHz)", "Std (kHz)", "#Photons", "Time (s)"]
    assert all(c.get("description") for c in section["options"]["columns"])


# 4. draws, empty and populated, both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(monkeypatch, size):
    channels = _channels()
    app = create_app()
    try:
        painter = _draw(app, size)
        assert "Nothing queued: pick photon streams above (or Load example)." in painter.strings
        monkeypatch.setattr(app.tool, "channels", lambda: channels)
        app.tool.add_paths([PTU])
        assert app.tool.calculate()
        _wait(app.tool)
        painter = _draw(app, size)
        assert "Leica_SP5.ptu" in painter.strings and "#Photons" in painter.strings
    finally:
        app.close()


# 6. clean start
def test_the_window_opens_in_a_fresh_process():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("tttr_count_rate_analysis")
    assert result["ok"], result["output"]


# 7. tooltips, with every channel-editor section folded and unfolded
def test_every_control_has_a_tooltip():
    sys.path.insert(0, str(REPO))
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    app = build_emtk_app("tttr_count_rate_analysis")
    for opened in (False, True):
        app.tool.channel_editor.open_sections = dict.fromkeys(
            app.tool.channel_editor.open_sections, opened
        )
        inv = emtk_inventory(app)
        assert inv["controls_without_tooltip"] == [], (opened, inv["controls_without_tooltip"])


# 8. persistence
def test_settings_round_trip(tmp_path):
    a = tmp_path / "a.ptu"
    a.write_bytes(b"x")
    app = create_app()
    try:
        app.tool.add_paths([a])
        saved = json.loads(json.dumps(app.export_settings()))
        other = create_app()
        try:
            other.restore_settings(saved)
            assert other.tool._model.files == [str(a)]
        finally:
            other.close()
    finally:
        app.close()


# 9. the input is the workspace: streams (files, container members) and a setup row are handed over
def test_the_workspace_hands_streams_and_a_setup_row_over(tmp_path):
    import json

    from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.controller import receive_photons

    app = create_app()
    try:
        assert not hasattr(app, "files_dropped") and not hasattr(app, "on_files_dropped")
        a = tmp_path / "a.ptu"
        a.write_bytes(b"x")
        setup = tmp_path / "setup.json"
        setup.write_text(
            json.dumps({"setup_name": "two", "detectors": {"g": {"chs": [0]}, "r": {"chs": [1]}}})
        )
        receive_photons(app, {"files": [str(a)], "setup": str(setup)})
        assert [Path(f).name for f in app.tool._model.files] == ["a.ptu"]
        assert app.tool.selected_setup == "two" and "two" in app.tool.available_setups()
    finally:
        app.close()


# 10. the error paths of Calculate and Save, shown on the status line
def test_calculate_and_save_errors_reach_the_status_line(tmp_path):
    app = create_app()
    try:
        tool = app.tool
        assert tool.calculate() is False
        assert tool.message == "Please load TTTR files first."
        a = tmp_path / "a.ptu"
        a.write_bytes(b"x")
        tool.add_paths([a])
        tool.channel_editor.model.get_settings = lambda: {}  # no detector in the setup
        tool.message = ""
        assert tool.calculate() is False
        assert "detector setup" in tool.message
        tool.message = ""
        tool.save_dialog()  # nothing computed yet
        assert tool.message == "There is no data to save." and tool.dialog is None
        painter = _draw(app)
        assert "There is no data to save." in painter.strings
    finally:
        app.close()


# 11. a failing read is reported, not swallowed; Save writes the results table
def test_failing_read_is_reported_and_save_writes_the_table(tmp_path):
    channels = {"all": [{"detector_chs": [0], "micro_time_range": None, "window_range": None}]}

    def broken(path):
        raise OSError("cannot read " + str(path))

    app = create_app(reader=broken)
    try:
        a = tmp_path / "a.ptu"
        a.write_bytes(b"x")
        app.tool.channels = lambda: channels
        app.tool._model.channels_provider = app.tool.channels
        app.tool.add_paths([a])
        assert app.tool.calculate()
        with pytest.raises(OSError):
            app.tool.job.future.result(timeout=30)
        app.tool.job.poll()
        assert "cannot read" in app.tool.message
        assert app.tool._model.results_rows() == []
    finally:
        app.close()
    # Save writes a tab-separated table: kHz to 2 decimals, time to 3
    from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.view_model import CountRateViewModel

    model = CountRateViewModel()
    model.files = ["f.ptu"]
    model._per_file = {"f.ptu": {"all": 44722.9}}
    model._per_file_photons = {"f.ptu": {"all": 6714549}}
    model._meas_times = {"f.ptu": 150.1366}
    model._channel_order = ["all"]
    out = tmp_path / "t.txt"
    app = create_app()
    try:
        app.tool._model = model
        assert app.tool.save(out)
        app.tool.job.future.result(timeout=30)
        app.tool.job.poll()
        lines = out.read_text().splitlines()
        assert lines[0].split("\t")[0] == "Channel"
        assert lines[1] == "all\t44.72\t0.00\t6714549\t150.137"
        assert str(out) in app.tool.message
    finally:
        app.close()


# 12. the guide waits for the buttons it names, and the tour is wired to hear them
def test_guide_waits_for_the_user():
    app = create_app()
    try:
        tour = app.count_rate_gui.tour
        assert tour.wait_for_controls
        steps = tour.steps
        assert len(steps) >= 3 and any(s.get("await") for s in steps)
        for step in steps:
            assert isinstance(step["target"], dict), step["title"]
        _draw(app)
        for step in steps:  # the targets are drawn controls
            key = tour._target_key(step["target"])
            if key != "results":  # the table exists after Calculate
                assert key in app.item_rects, key
        tour.start(0)  # the channels: read, not pressed
        assert not tour.awaiting
        tour.start(1)  # Load example waits for the user
        assert tour.awaiting
        tour.notify_used("calculate")  # another control: still waiting
        assert tour.awaiting
        tour.notify_used("load_example")
        assert not tour.awaiting
    finally:
        app.close()
