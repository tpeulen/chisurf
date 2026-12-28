"""Real-input coverage of the native BVA tool: every control is operated with simulated pointer, keyboard and host events.

Only ``pointer_move`` / ``press`` / ``release`` / ``drag`` / ``wheel`` / ``key`` reach the window (its input is picked
from the Datasets workspace, never a file dialog or a drop), at the rectangles the controls were drawn in (``app.item_rects``) or at the text a button drew; the assertions read
the visible outcome (the model, the status line, the drawn strings, the files written).
"""

from __future__ import annotations

import threading
import time

import numpy as np
import pytest
from emtk import keys
from emtk.testing import RecordingPainter

from chisurf.plugins.burst.burst_2cde.tests.demo_folder import build
from chisurf.plugins.burst.burst_bva.core import computation as core
from chisurf.plugins.burst.burst_bva.gui.app import create_app
from chisurf.plugins.core.formats.address import canonical_address
from chisurf.plugins.emtk_layout import help_close_caption

from .test_emtk_bva_app import STATUS, _std, assert_planted_bva

SIZE = (1200, 800)
SMALL = (800, 600)
CTRL_A = 0x04000000


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))


@pytest.fixture
def measurement(tmp_path):
    return build(tmp_path / "measurement")  # <tmp>/measurement/burstwise


@pytest.fixture(autouse=True)
def workspace():
    """The session's dataset list, restored afterwards (it is process-wide)."""
    from chisurf.core.api import dataset_container

    held = dataset_container()
    before = list(held)
    yield held
    held[:] = before


@pytest.fixture
def burst_run(measurement, workspace):
    """The demo's bursts as a run of its measurement container, in the workspace as the drop puts
    it: the photon stream, and the run as its child row."""
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file

    bur = sorted((measurement / "bi4_bur").glob("*.bur"))[0]
    container = write_container(
        measurement.parent / "m000.spc",
        read_bur_file(bur),
        parameters={"run": 1},
        run="runBursts#1",
    )
    (_, photons), (_, run) = container_entries(container)
    stream = register_result(photons, kind="photons")
    return register_result(run, kind="bursts", result_of=stream.unique_identifier)


@pytest.fixture
def app():
    window = create_app()
    window.model.auto_update = False
    window.model.donor_channels_text, window.model.acceptor_channels_text = "0", "1"
    yield window
    window.close()


def draw(app, size=SIZE, frames=2):
    painter = None
    for _ in range(frames):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    return painter


def settle(app, size=SIZE, timeout=90.0):
    """Draw frames until the computation (and a queued second one) has been delivered."""
    end = time.monotonic() + timeout
    draw(app, size, frames=1)
    while app.controller.running and time.monotonic() < end:
        time.sleep(0.02)
        draw(app, size, frames=1)
    assert not app.controller.running
    return draw(app, size, frames=1)


def click(app, rect, size=SIZE, fx=0.5, clicks=1):
    """Press and release the pointer on *rect* (a frame is drawn between, as a host does)."""
    x, y, w, h = rect
    app.pointer_move(x + w * fx, y + h / 2)
    draw(app, size, frames=1)
    app.press(x + w * fx, y + h / 2, clicks=clicks)
    draw(app, size, frames=1)
    app.release()
    draw(app, size, frames=1)


def text_rect(painter, label, last=True):
    hits = [t[:4] for t in painter.texts if t[5] == label]
    assert hits, f"{label!r} is not drawn: {[t[5] for t in painter.texts][:60]}"
    return hits[-1] if last else hits[0]


def press(app, name, size=SIZE):
    draw(app, size)
    click(app, app.item_rects[name], size)


def type_into(app, name, text, size=SIZE, enter=True):
    """Click the field, select its content, type, and press Enter."""
    draw(app, size)
    click(app, app.item_rects[name], size, fx=0.3)
    assert app.io.want_capture_keyboard, f"{name} did not take the keyboard"
    app.key(0x41, "a", CTRL_A)
    draw(app, size, frames=1)
    for ch in text:
        app.key(ord(ch), ch)
        draw(app, size, frames=1)
    if enter:
        app.key(keys.KEY_RETURN, "\r")
        draw(app, size, frames=2)


def type_number(app, name, text, size=SIZE):
    """Click a number field, select all, type *text*, Enter."""
    from chisurf.plugins.emtk_test_input import Driver

    drv = Driver(app, size)
    drv.draw(1)
    drv.type_into_name(name, str(text))


def drag_field(app, name, dx, size=SIZE, steps=6):
    """Press on a drag field and move the pointer sideways by *dx* pixels in *steps* moves."""
    draw(app, size)
    x, y, w, h = app.item_rects[name]
    cx, cy = x + w / 2, y + h / 2
    app.pointer_move(cx, cy)
    draw(app, size, frames=2)
    app.press(cx, cy)
    draw(app, size, frames=1)
    for step in range(1, steps + 1):
        app.drag(cx + dx * step / steps, cy)
        draw(app, size, frames=1)
    app.release()
    draw(app, size, frames=2)


def run_and_wait(app, folder):
    app.model.set_folder(folder)
    press(app, "run")
    return settle(app)


def tab(app, name, size=SIZE):
    draw(app, size)
    click(app, app.item_rects[name], size)


# -- the action row --------------------------------------------------------------------------------------------- #


def test_run_click_computes_the_planted_bva_and_writes_the_companion(app, measurement):
    """Folder typed into its field, Run clicked: the per-burst Std is the demo's planted one."""
    app.model.set_folder(measurement)  # a burst folder by path (the API keeps paths)
    assert app.model.analysis_folder == measurement
    press(app, "run")
    assert app.model.is_running and "Reading burst data …" in draw(app).strings
    settle(app)
    assert_planted_bva(_std(app.model.df), app.model.photons_per_slice)
    assert app.model.status_text == STATUS
    # the status wraps in the panel: its words are drawn in order
    assert " ".join(STATUS.split()) in " ".join(" ".join(draw(app).strings).split())
    assert sorted(p.name for p in measurement.parent.glob("*.pto")) == ["m000.pto"]


def test_run_without_a_folder_says_so_in_the_window(app):
    press(app, "run")
    assert app.model.df is None
    assert "Pick a burst run in the Input section first." in draw(app).strings


def test_a_second_run_is_unchanged_and_points_at_restart_whose_click_recomputes(app, measurement):
    run_and_wait(app, measurement)
    first = app.model.df
    press(app, "run")
    assert "Unchanged — kept the previous BVA result" in " ".join(
        draw(app).strings
    )  # the status wraps
    assert app.model.restart_attention and app.model.df is first and not app.controller.running
    press(app, "restart")
    assert app.model.is_running
    settle(app)
    assert app.model.df is not first and not app.model.restart_attention
    assert app.model.status_text.startswith("Done – 60 of 60 bursts tested")


def test_stop_click_cancels_the_running_computation_and_run_then_computes(
    app, measurement, monkeypatch
):
    gate = threading.Event()
    original = core.compute_bva
    monkeypatch.setattr(core, "compute_bva", lambda *a, **k: (gate.wait(20), original(*a, **k))[1])
    app.model.set_folder(measurement)
    press(app, "run")
    draw(app, frames=1)
    assert app.controller.running
    assert app.next_frame_in() is not None  # frames keep coming while it runs
    press(app, "stop")
    assert app.model.status_text == "Stopping the BVA analysis …"
    gate.set()
    settle(app)
    assert app.model.df is None and app.model.status_text == "BVA cancelled."
    assert "BVA cancelled." in draw(app).strings
    press(app, "run")
    settle(app)
    assert app.model.df is not None


def test_stop_does_nothing_when_idle_and_run_and_restart_do_nothing_while_running(
    app, measurement, monkeypatch
):
    before = app.model.status_text
    press(app, "stop")  # idle: no computation to stop
    assert app.model.status_text == before and not app.controller.running
    gate = threading.Event()
    original = core.compute_bva
    monkeypatch.setattr(core, "compute_bva", lambda *a, **k: (gate.wait(20), original(*a, **k))[1])
    app.model.set_folder(measurement)
    press(app, "run")
    draw(app, frames=1)
    future = app.controller._future
    press(app, "restart")  # running: ignored
    press(app, "run")
    assert app.controller._future is future
    gate.set()
    settle(app)
    assert app.model.df is not None


def test_a_failed_run_shows_its_error_in_the_window(app, tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    app.model.set_folder(empty)
    monkeypatch.setattr(
        core, "read_burst_analysis", lambda *a, **k: (_ for _ in ()).throw(ValueError("no bursts"))
    )
    press(app, "run")
    settle(app)
    assert "BVA failed: no bursts" in draw(app).strings


def test_clear_click_removes_the_result_and_the_scatter(app, measurement):
    run_and_wait(app, measurement)
    assert {"Bursts", "Profile mean"} <= set(draw(app).strings)
    press(app, "clear")
    assert app.model.df is None and app.model.status_text == "Plot cleared"
    strings = draw(app).strings
    assert "Plot cleared" in strings and "Bursts" not in strings and "Shot noise (mean)" in strings
    press(app, "run")  # the cache was invalidated: a Run recomputes
    settle(app)
    assert app.model.df is not None


def test_save_defaults_click_writes_the_ini_and_a_new_window_restores_it(app, measurement):
    type_number(app, "photons_per_slice", 30)
    pps = app.model.photons_per_slice
    assert pps != 10
    app.model.set_folder(measurement)
    press(app, "save_defaults")
    assert app.model.status_text == "Settings saved" and "Settings saved" in draw(app).strings
    ini = app.controller.settings_path
    assert ini.is_file() and f"photons_per_slice = {pps}" in ini.read_text()
    other = create_app()
    try:
        assert other.model.photons_per_slice == pps and other.model.analysis_folder == measurement
    finally:
        other.close()


# -- the input, from the workspace ------------------------------------------------------------------------------- #


def _no_input_dialog(monkeypatch):
    """The input comes from the workspace: any dialog but a save dialog fails the test."""
    import emtk.file_dialog

    real = emtk.file_dialog.FileDialog

    def guarded(title, mode="open", **kwargs):
        assert mode == "save", f"an input dialog opened: {title!r}"
        return real(title, mode=mode, **kwargs)

    monkeypatch.setattr(emtk.file_dialog, "FileDialog", guarded)


def test_there_is_no_folder_button_field_or_drop_hook(app):
    draw(app)
    assert not {"folder"} & set(app.item_rects) and not hasattr(app, "files_dropped")
    assert not hasattr(app.controller, "browse")
    # the hint wraps
    assert "drop the files on the ChiSurf window, or use File, Add data…" in " ".join(
        draw(app).strings
    )


def test_a_burst_run_picked_in_the_input_section_runs_and_its_result_goes_back(
    app, burst_run, monkeypatch
):
    from chisurf.core.api import dataset_objects

    _no_input_dialog(monkeypatch)
    strings = draw(app).strings
    assert "runBursts#1" in strings and "m000.spc" not in strings  # bursts only, no photon stream
    click(app, text_rect(draw(app), "runBursts#1"))  # the row of the Input section
    assert canonical_address(app.model.analysis_folder) == burst_run.address
    assert app.source_uid == burst_run.unique_identifier
    assert "Using runBursts#1" in draw(app).strings
    press(app, "run")
    settle(app)
    assert app.model.df is not None and app.model.status_text.startswith("Done")
    # the BVA table is a companion of the run in its container, read with the run by ndX's reader --
    # not a workspace row of its own
    assert not [
        d for d in dataset_objects() if getattr(d, "result_of", "") == burst_run.unique_identifier
    ]
    from test.gui.burst_workspace import run_columns

    assert {"Proximity Ratio Mean", "SD(Proximity Ratio)"} <= set(run_columns(burst_run.address))


def test_open_in_hands_the_run_over_as_the_input_section_does(app, burst_run):
    from chisurf.core.plugin.handoff import specs_of
    from chisurf.core.plugin.workspace_input import build_payload, spec_for
    from chisurf.emtk.plugins import manifests

    handoff, inputs = spec_for(manifests()["burst_bva"])
    assert [s.name for s in specs_of(manifests()["burst_bva"])] == ["bursts"]
    row = {
        "uid": burst_run.unique_identifier,
        "kind": "bursts",
        "filename": burst_run.address,
        "name": burst_run.name,
        "link_status": "ok",
    }
    from chisurf.plugins.burst.burst_bva.gui.app import receive_bursts

    receive_bursts(app, build_payload(inputs, [row]))
    assert canonical_address(app.model.analysis_folder) == burst_run.address


# -- save plot ---------------------------------------------------------------------------------------------------- #


def test_save_plot_click_opens_the_dialog_and_a_typed_name_writes_a_png_of_the_window(
    app, measurement, tmp_path, monkeypatch
):
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.chdir(out)
    run_and_wait(app, measurement)
    press(app, "save_plot")
    strings = draw(app).strings
    assert "Save Plot" in strings and "bva_plot.png" in strings and "Cancel" in strings
    click(app, text_rect(draw(app), "bva_plot.png"), fx=0.3)
    app.key(0x41, "a", CTRL_A)
    for ch in "my_bva.png":
        app.key(ord(ch), ch)
        draw(app, frames=1)
    click(app, text_rect(draw(app), "Save"))
    draw(app, frames=3)  # the picture is written on the next frame
    written = out / "my_bva.png"
    assert written.is_file(), list(out.iterdir())
    assert written.read_bytes().startswith(b"\x89PNG")
    assert app.model.status_text == f"Plot saved: {written}"
    assert "Cancel" not in draw(app).strings


def test_save_plot_dialog_cancel_writes_nothing(app, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    press(app, "save_plot")
    click(app, text_rect(draw(app), "Cancel"))
    draw(app, frames=3)
    assert "Cancel" not in draw(app).strings and not list(tmp_path.glob("*.png"))


# -- the settings tab: four drag fields, two checkboxes ------------------------------------------------------------- #


@pytest.mark.parametrize(
    "name,start,typed",
    [
        ("window_length", 0.01, "50"),  # typed in ms, kept in s
        ("photons_per_slice", 10, "30"),
        ("bins_x", 51, "80"),
        ("bins_y", 51, "120"),
    ],
)
def test_each_number_field_takes_a_typed_value_and_draws_it(app, name, start, typed):
    """The parameters are spinboxes now: keyboard entry works, the value lands."""
    assert getattr(app.model, name) == pytest.approx(start)
    type_number(app, name, typed)
    value = getattr(app.model, name)
    scale = 1e3 if name == "window_length" else 1.0  # the window length is shown in ms
    assert value * scale == pytest.approx(float(typed)), (name, value)
    shown = f"{value * scale:.2f} ms" if name == "window_length" else f"{value:.0f}"
    assert shown in draw(app).strings  # the field shows the new value


@pytest.mark.parametrize(
    "name,low,high",
    [
        ("window_length", 0.0001, 10.0),
        ("photons_per_slice", 1, 500),
        ("bins_x", 10, 500),
        ("bins_y", 10, 500),
    ],
)
def test_a_typed_value_stops_at_the_field_range_limits(app, name, low, high):
    type_number(app, name, 0)
    assert getattr(app.model, name) == pytest.approx(low)
    type_number(app, name, 100000)
    assert getattr(app.model, name) == pytest.approx(high)


def test_a_bins_drag_redraws_the_profile_without_a_recompute(app, measurement):
    run_and_wait(app, measurement)
    before = app.model.get_plot_data()
    result = app.model.df
    type_number(app, "bins_x", 30)
    after = app.model.get_plot_data()
    assert (
        app.model.bins_x < 51
        and after["profile_x"].tolist() != before["profile_x"].tolist()
        and app.model.df is result
    )
    assert not app.controller.running


def test_show_static_line_checkbox_toggles_the_line_in_the_plot(app):
    assert "Shot noise (mean)" in draw(app).strings
    press(app, "show_static_line")
    assert app.model.show_static_line is False and "Shot noise (mean)" not in draw(app).strings
    press(app, "show_static_line")
    assert app.model.show_static_line is True and "Shot noise (mean)" in draw(app).strings


def test_auto_update_checkbox_and_a_parameter_drag_recompute_without_writing(app, measurement):
    press(app, "auto_update")
    assert app.model.auto_update is True
    app.model.set_folder(measurement)  # auto update computes on a new folder
    settle(app)
    first = app.model.df
    assert first is not None and not (measurement / "bv4").exists()
    type_number(app, "photons_per_slice", 30)
    settle(app)
    assert (
        app.model.df is not first and not (measurement / "bv4").exists()
    )  # recomputed, nothing written
    assert app.model.photons_per_slice > 10
    press(app, "auto_update")
    assert app.model.auto_update is False
    result = app.model.df
    type_number(app, "photons_per_slice", 45)
    assert not app.controller.running and app.model.df is result  # off: typing recomputes nothing


def test_the_static_line_belongs_to_the_run_that_is_shown(app, measurement):
    """A changed field does not move the line under the points of the last run."""
    app.model.auto_update = False
    run_and_wait(app, measurement)
    used = app.model.photons_per_slice
    line = app.model.get_plot_data()["static_y"].max()
    assert line == pytest.approx(0.5 / used**0.5)
    type_number(app, "photons_per_slice", 4 * used)
    assert app.model.get_plot_data()["static_y"].max() == pytest.approx(line)
    press(app, "run")
    settle(app)
    assert app.model.get_plot_data()["static_y"].max() == pytest.approx(line / 2)


def test_slices_of_a_fixed_time_are_reachable(app, measurement):
    """Slice by photons off: the window length sets the slices, the line their median photons."""
    app.model.auto_update = False
    run_and_wait(app, measurement)
    by_photons = _std(app.model.df)
    press(app, "slice_by_photons")
    assert app.model.slice_by_photons is False
    app.model.window_length = 5e-4
    press(app, "run")
    settle(app)
    run = app.model.df.bva_diagnostics
    assert run["mode"] == "time" and run["window_ms"] == pytest.approx(0.5)
    assert not np.allclose(_std(app.model.df), by_photons, equal_nan=True)
    assert app.model.static_line_photons() == run["median_slice_photons"] > 0


# -- the channel definitions tab ------------------------------------------------------------------------------------ #


def test_the_tabs_are_clickable_and_each_shows_its_own_controls(app):
    strings = draw(app).strings
    assert "Analysis Parameters" in strings and "Detector Routing" not in strings
    tab(app, "Detector setup")
    strings = draw(app).strings
    assert "Detector Routing" in strings and "Analysis Parameters" not in strings
    assert app.bva_gui.selected_settings_tab == "Detector setup"
    tab(app, "BVA Settings")
    assert (
        "Analysis Parameters" in draw(app).strings
        and app.bva_gui.selected_settings_tab == "BVA Settings"
    )


def test_donor_and_acceptor_channels_are_typed_and_reach_the_analysis_settings(app):
    tab(app, "Detector setup")
    type_into(app, "donor_channels", "0,8", enter=False)
    type_into(app, "acceptor_channels", "1, 9", enter=False)
    settings = app.model.bva_settings()
    assert settings["donor_channels"] == [0, 8] and settings["acceptor_channels"] == [1, 9]
    assert "0,8" in draw(app).strings


def test_microtime_gates_are_typed_and_a_bad_range_is_refused_with_a_message(app):
    tab(app, "Detector setup")
    type_into(app, "donor_microtime", "10:20, 30:40", enter=False)
    assert app.model.bva_settings()["donor_micro_time_ranges"] == [(10, 20), (30, 40)]
    assert "Invalid microtime range" not in " ".join(
        draw(app).strings
    )  # typing "1", "10", "10:" was invalid on the way
    assert "10:20, 30:40" in draw(app).strings
    type_into(app, "acceptor_microtime", "100:50", enter=False)
    assert app.model.acceptor_micro_time_ranges == [(0, 32768)]
    assert "Invalid microtime range; use increasing start:end pairs." in draw(app).strings


def test_the_file_type_field_is_typed_and_drops_the_read_burst_table(app, measurement):
    run_and_wait(app, measurement)
    assert app.model.burst_df is not None
    tab(app, "Detector setup")
    type_into(app, "file_type", "PTU", enter=False)
    assert app.model.file_type == "PTU" and app.model.burst_df is None and app.model.df is None


def test_a_channel_edit_with_auto_update_recomputes(app, measurement):
    press(app, "auto_update")
    app.model.set_folder(measurement)
    settle(app)
    first = app.model.df
    tab(app, "Detector setup")
    type_into(app, "donor_microtime", "0:16384", enter=False)
    settle(app)
    assert app.model.df is not first


# -- the plot ------------------------------------------------------------------------------------------------------- #


def tick_labels(painter):
    return [s for s in painter.strings if s.replace(".", "").replace("-", "").isdigit()]


def test_the_region_rectangle_is_dragged_by_its_edge(app):
    draw(app)
    x, y, w, h = app.item_rects["bva_plot"]
    start = list(app.bva_gui.region_rect)
    left = text_rect(draw(app), "E: 0.20")  # the tag sits at the left edge of the region
    px, py = left[0] + left[2] / 2, y + h / 2
    app.pointer_move(px, py)
    draw(app, frames=2)
    app.press(px, py)
    draw(app, frames=1)
    for step in range(1, 8):
        app.drag(px + 12 * step, py)
        draw(app, frames=1)
    app.release()
    draw(app, frames=2)
    assert app.bva_gui.region_rect != start, "dragging the region edge did not move it"
    assert app.bva_gui.region_rect[0] > start[0]


def test_a_drag_in_the_plot_pans_it(app):
    draw(app)
    before = tick_labels(draw(app))
    x, y, w, h = app.item_rects["bva_plot"]
    cx, cy = x + w * 0.7, y + h * 0.2  # away from the region rectangle
    app.pointer_move(cx, cy)
    draw(app, frames=2)
    app.press(cx, cy)
    draw(app, frames=1)
    for step in range(1, 8):
        app.drag(cx - 20 * step, cy)
        draw(app, frames=1)
    app.release()
    assert tick_labels(draw(app, frames=2)) != before


def test_the_wheel_zooms_the_plot(app):
    draw(app)
    before = tick_labels(draw(app))
    x, y, w, h = app.item_rects["bva_plot"]
    app.pointer_move(x + w * 0.7, y + h * 0.2)
    draw(app, frames=2)
    app.wheel(x + w * 0.7, y + h * 0.2, 3.0)
    assert tick_labels(draw(app, frames=2)) != before


def test_the_plot_tab_is_clickable_and_the_plot_stays_drawn(app):
    tab(app, "Plot")
    assert "Proximity Ratio Mean" in draw(app).strings


# -- Guide and Help ------------------------------------------------------------------------------------------------- #


def test_guide_click_starts_the_tour_whose_buttons_work(app):
    press(app, "guide")
    tour = app.bva_gui.tour
    assert tour.active and tour.step_idx == 0
    assert not tour.awaiting
    click(app, text_rect(draw(app), "Next ►"))
    assert tour.step_idx == 1
    click(app, text_rect(draw(app), "Close Tour"))
    assert not tour.active


def test_the_tour_waits_for_the_input_pick_and_run_and_is_walked_to_the_end(
    app, burst_run, monkeypatch
):
    tour = app.bva_gui.tour
    press(app, "guide")
    waited = []
    guard = 0
    while tour.active and guard < 30:
        guard += 1
        draw(app)
        key = tour._target_key(tour.steps[tour.step_idx].get("target"))
        if tour.awaiting:
            waited.append(key)
            if key == "workspace_input_rows":  # the user picks the highlighted row
                click(app, text_rect(draw(app), burst_run.name))
            else:
                click(app, app.item_rects[key])  # the user operates the highlighted control
                app.controller.stop()
                settle(app)
            assert not tour.awaiting, f"using {key} did not release the step"
        draw(app)
        if tour.step_idx == len(tour.steps) - 1:
            tour.next()  # the last step closes the tour
        else:
            click(app, text_rect(draw(app), "Next ►"))
    assert waited == ["workspace_input_rows", "run"] and not tour.active


def test_the_tour_next_button_is_disabled_until_the_awaited_control_is_used(app):
    tour = app.bva_gui.tour
    press(app, "guide")
    click(app, text_rect(draw(app), "Next ►"))  # step 1 awaits the Folder button
    assert tour.step_idx == 1 and tour.awaiting
    click(app, text_rect(draw(app), "Next ►"))
    assert tour.step_idx == 1  # greyed: the click moved nothing


def test_help_click_opens_the_window_whose_buttons_and_escape_close_it(app):
    press(app, "help")
    window = app.bva_gui.help_window
    assert window.open
    painter = draw(app)
    from chisurf.plugins.emtk_layout import action_caption

    close = help_close_caption()  # the dialog header glyph since emtk 9753aeb
    assert {"Start Guided Tour", close} <= set(painter.strings)
    click(app, text_rect(painter, "Start Guided Tour"))
    assert not window.open and app.bva_gui.tour.active
    app.bva_gui.tour.stop()
    press(app, "help")
    click(app, text_rect(draw(app), close))
    assert not window.open
    press(app, "help")
    app.key(keys.KEY_ESCAPE, "")
    draw(app)
    assert not window.open


# -- the small window ----------------------------------------------------------------------------------------------- #


def test_the_flow_works_in_the_small_window_too(app, measurement):
    draw(app, SMALL)
    app.model.set_folder(measurement)
    draw(app, SMALL)
    click(app, app.item_rects["run"], SMALL)
    settle(app, SMALL)
    assert app.model.df is not None and "Done – 60 of 60 bursts tested" in " ".join(
        draw(app, SMALL).strings
    )
    type_number(app, "bins_x", 90, SMALL)
    assert app.model.bins_x > 51
    click(app, app.item_rects["clear"], SMALL)
    assert app.model.df is None
    tab(app, "Detector setup", SMALL)
    assert "Detector Routing" in draw(app, SMALL).strings
