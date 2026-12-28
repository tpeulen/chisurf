"""The drawn count-rate app, driven with simulated pointer and keyboard events.

Every control (the file list with Files / Folder / Database / Remove / Clear / drop,
Calculate, Save, the results table and plot, Help / Guide, the channel editor's section and refresh
controls) is used the way a person uses it, and each test asserts what the next frame shows.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest

from chisurf.plugins.emtk_layout import action_caption
from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.controller import create_app
from chisurf.plugins.tttr.tttr_count_rate_analysis.tests.pointer import KEY_ESCAPE, Pointer

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
PTU = REPO / "test" / "data" / "clsm" / "Leica_SP5.ptu"


def file_cells():
    """The results row of PTU as the table prints it, read straight from the file.

    One channel holding every routing channel: photons = events that are no marker of the scan, time = last
    macro time x the header's macro-time resolution, rate = photons / time.
    """
    import tttrlib

    data = tttrlib.TTTR(str(PTU))
    photons = int((data.event_types == 0).sum())  # without the markers of the scan
    time_s = float(data.macro_times[-1]) * data.header.macro_time_resolution
    return ["all", f"{photons / time_s / 1e3:.2f}", "0.00", str(photons), f"{time_s:.3f}"]


ALL = {"all": [{"detector_chs": None, "micro_time_range": None, "window_range": None}]}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("a.ptu", "b.ptu"):
        (tmp_path / name).write_bytes(b"x")
    return tmp_path


@pytest.fixture
def ui(folder):
    app = create_app()
    pointer = Pointer(app)
    yield pointer
    app.close()


def settle(ui, limit=120.0):
    t0 = time.time()
    tool = ui.app.tool
    while tool.job.running and time.time() - t0 < limit:
        if tool.job.future is not None:
            try:
                tool.job.future.result(timeout=0.5)
            except Exception:  # noqa: BLE001
                pass
        ui.frame()
    ui.frame(3)


def add_through_the_dialog(ui, *names):
    """Queue *names* (files of the working folder) as the Input section's Use selected does."""
    from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.controller import receive_photons

    receive_photons(ui.app, {"files": [str(Path.cwd() / name) for name in names]})
    ui.frame(2)


def real_state(ui, monkeypatch, folder):
    """The Leica file queued by clicks, with one channel holding every routing channel."""
    import tttrlib

    if not PTU.exists():
        pytest.skip("sample PTU not available")
    (folder / "leica.ptu").symlink_to(PTU)
    monkeypatch.chdir(folder)
    routing = [int(c) for c in tttrlib.TTTR(str(PTU)).get_used_routing_channels()]
    channels = {"all": [{"detector_chs": routing, "micro_time_range": None, "window_range": None}]}
    monkeypatch.setattr(ui.app.tool, "channels", lambda: channels)
    add_through_the_dialog(ui, "leica.ptu")


# -- the file list ------------------------------------------------------------------------------------
def test_streams_handed_from_the_workspace_are_queued(ui, folder, monkeypatch):
    monkeypatch.chdir(folder)
    assert ui.drawn("Nothing queued: pick photon streams above (or Load example).")
    add_through_the_dialog(ui, "a.ptu", "b.ptu")
    assert [Path(p).name for p in ui.app.tool._model.files] == ["a.ptu", "b.ptu"]
    assert ui.drawn("a.ptu") and ui.drawn("b.ptu") and ui.drawn("Remove")


def test_there_is_no_input_dialog_no_database_and_no_drop_hook(ui):
    for label in ("Add files", "Folder…", "Database…", "Open setup library…"):
        assert not ui.drawn(label), label
    for name in ("files_dropped", "on_files_dropped", "dataset_picker", "browse_setups"):
        assert not hasattr(ui.app, name) and not hasattr(ui.app.tool, name), name
    assert ui.drawn("Use selected")  # the Input section


def test_selecting_a_row_enables_remove_and_remove_takes_it_off(ui):
    add_through_the_dialog(ui, "a.ptu", "b.ptu")
    events = []
    ui.app.tool._model.add_observer(events.append)
    ui.click("Remove")  # nothing selected: greyed
    assert len(ui.app.tool._model.files) == 2
    ui.click("a.ptu")
    assert Path(ui.app.count_rate_gui.selected_file).name == "a.ptu"
    ui.click("Remove")
    assert [Path(p).name for p in ui.app.tool._model.files] == ["b.ptu"] and "files" in events
    assert not ui.drawn("a.ptu") and ui.app.count_rate_gui.selected_file is None


def test_right_click_on_a_row_offers_remove_from_queue(ui):
    add_through_the_dialog(ui, "a.ptu", "b.ptu")
    ui.right_click("b.ptu")
    assert ui.drawn("Remove from queue")
    ui.click("Remove from queue")
    assert [Path(p).name for p in ui.app.tool._model.files] == ["a.ptu"]


def test_clear_button_empties_the_queue_and_the_results(ui, monkeypatch, folder):
    real_state(ui, monkeypatch, folder)
    ui.click("Calculate")
    settle(ui)
    assert ui.drawn(file_cells()[3])
    ui.click("Clear")
    assert (
        ui.app.tool._model.files == []
        and not ui.drawn(file_cells()[3])
        and ui.drawn("Nothing queued: pick photon streams above (or Load example).")
    )
    assert ui.drawn("No results yet — press Calculate.")


# -- Calculate, Save, Stop ----------------------------------------------------------------------------------
def test_calculate_button_fills_the_table_and_the_plot_with_the_files_row(ui, monkeypatch, folder):
    real_state(ui, monkeypatch, folder)
    assert ui.drawn("Press Calculate to draw the count rates.")
    ui.click("Calculate")
    settle(ui)
    cells = file_cells()
    assert ui.app.tool._model.results_rows()[0]["photons"] == int(cells[3])
    for cell in cells:
        assert ui.drawn(cell), cell
    assert not ui.drawn("Press Calculate to draw the count rates.") and ui.drawn(
        "Analyzed 1 files."
    )


def test_calculate_without_files_says_so(ui):
    ui.click("Calculate")
    assert ui.app.tool.message == "Please load TTTR files first." and ui.drawn(
        "Please load TTTR files first."
    )


def test_calculate_with_an_unreadable_file_reports_the_reason(ui):
    add_through_the_dialog(ui, "a.ptu")
    ui.click("Calculate")
    settle(ui)
    assert ui.app.tool.message and ui.app.tool._model.results_rows() == []
    assert any(
        ui.app.tool.message[:20] in s or s in ui.app.tool.message for s in ui.strings if len(s) > 10
    )


def test_calculate_with_no_detector_channel_asks_for_a_setup(ui, monkeypatch):
    add_through_the_dialog(ui, "a.ptu")
    monkeypatch.setattr(ui.app.tool, "channels", lambda: {})
    ui.click("Calculate")
    assert ui.app.tool.message == "Select or edit a detector setup first." and ui.drawn(
        ui.app.tool.message
    )


def test_save_button_before_and_after_a_calculation(ui, monkeypatch, folder):
    ui.click(action_caption("save"), nth=1)  # the tool's
    assert ui.app.tool.message == "There is no data to save." and ui.app.tool.dialog is None
    real_state(ui, monkeypatch, folder)
    ui.click("Calculate")
    settle(ui)
    ui.click(action_caption("save"), nth=1)
    assert ui.app.tool.dialog is not None
    ui.click("file name")
    ui.type("rates.txt")
    ui.click("Save", nth=-1)  # the dialog's own Save (drawn last)
    settle(ui)
    lines = (folder / "rates.txt").read_text().splitlines()
    assert lines[0].split("\t")[0] == "Channel" and lines[1] == "\t".join(file_cells())
    assert ui.app.tool.message == f"Saved {folder / 'rates.txt'}" or ui.app.tool.message.startswith(
        "Saved"
    )


def test_stop_analysis_button_discards_the_incomplete_run(folder):
    gate, started = threading.Event(), threading.Event()

    def slow_reader(path):
        started.set()
        assert gate.wait(60)
        raise RuntimeError("never published")

    app = create_app(reader=slow_reader)
    app.tool.channels = lambda: ALL
    ui = Pointer(app)
    add_through_the_dialog(ui, "a.ptu")
    ui.click("Calculate")
    assert started.wait(30)
    ui.frame(3)
    assert ui.drawn("Stop analysis") and ui.drawn("0/1 files")
    ui.click("Stop analysis")
    assert app.tool.message == "Stopped analysis; incomplete results will be discarded."
    gate.set()
    settle(ui)
    assert app.tool._model.results_rows() == []
    app.close()


# -- Guide, Help, drops ------------------------------------------------------------------------------------------
def test_help_button_opens_and_closes_the_help_window(ui):
    ui.click(action_caption("help"))
    # emtk 9753aeb: the help window closes via its title-bar glyph (drawn last).
    assert ui.app.count_rate_gui.help_window.open and ui.drawn("×")
    ui.click("×", nth=-1)
    assert not ui.app.count_rate_gui.help_window.open


def test_guide_button_starts_the_tour_which_waits_for_each_awaited_button(ui):
    tour = ui.app.count_rate_gui.tour
    ui.app.count_rate_gui.load_example = lambda: None  # the tour, not the demo, is under test
    ui.click(action_caption("guide"))
    assert tour.active and not tour.awaiting and ui.drawn("Step 1 of 5: Define the channels")
    ui.click("Next ►")
    ui.frame(2)
    assert tour.awaiting and ui.drawn("Step 2 of 5: Load the example")
    ui.click(action_caption("example"))  # the awaited button
    assert not tour.awaiting
    tour.start(2)
    ui.frame(2)
    assert tour.awaiting
    ui.click("Calculate")
    assert not tour.awaiting
    tour.start(4)
    ui.frame(2)
    assert tour.awaiting
    ui.click(action_caption("save"), nth=1)
    assert not tour.awaiting
    ui.click("Close Tour")
    assert not tour.active


def test_the_tour_next_and_prev_buttons_can_be_clicked(ui):
    ui.app.count_rate_gui.tour.start(3)  # step 3 does not wait for the user
    ui.frame(3)
    ui.click("Next ►")
    assert ui.app.count_rate_gui.tour.step_idx == 4
    ui.frame(3)
    ui.click("◄ Prev")
    assert ui.app.count_rate_gui.tour.step_idx == 3


# -- the channel editor (the shared detector-channel widget) -----------------------------------------------------------
def _window_table_drawn(ui):
    """The PIE window table's header is drawn.

    Its name column says "Name" when the page is compact, and so does the Detectors table's
    (49e773134), so a bare "Name" says nothing; "Start" and "End" are the window table's own.
    """
    return ui.drawn("Start") and ui.drawn("End")


def test_the_editor_section_headers_fold_and_unfold(ui):
    editor = ui.app.tool.channel_editor
    assert ui.drawn("File Type:") and not _window_table_drawn(ui)
    ui.click("▼ TTTR Reading routine")  # folds the section
    assert editor.open_sections["reading"] is False and not ui.drawn("File Type:")
    ui.click("▶ TTTR Reading routine")
    assert ui.drawn("File Type:")
    ui.click("▶ PIE Windows")  # folded at first
    assert editor.open_sections["windows"] is True and _window_table_drawn(ui)


def test_the_detector_setup_combo_lists_the_setups_and_a_pick_selects_it(ui):
    editor = ui.app.tool.channel_editor
    editor.model.setups = {
        "Leica": {
            "detectors": {"G|G": {"chs": [0], "micro_time_ranges": [[0, 4095]]}},
            "windows": {"all": [0, 4095]},
        }
    }
    ui.frame(2)
    ui.click("Unsaved")  # the detector setup combo
    assert ui.drawn("Leica")  # the saved setup is listed
    ui.click("Leica")
    assert editor.model.current_name == "Leica" and ui.app.tool.channels() and ui.drawn("Leica")


def test_the_public_check_box_is_available_for_a_saved_setup(ui):
    editor = ui.app.tool.channel_editor
    editor.model.setups = {"Leica": {"detectors": {}, "windows": {}}}
    ui.frame(2)
    ui.click("Public")  # nothing saved is selected: inert
    assert editor.public is False
    ui.click("Unsaved")
    ui.click("Leica")
    ui.click("Public")
    assert editor.public is True
    ui.click("Public")
    assert editor.public is False
