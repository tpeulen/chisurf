"""The standalone emtk burst-MLE app (cards ML0-ML5): real input on the in-repository BH SPC-132 sample.

The sample (``burst_selection/tests/data``, copied to a temp folder by ``conftest``) is added by a host file drop, the
IRF and background are estimated by a click on Auto IRF/background, bursts are fitted by a click on Fit bursts. Every
number drawn is compared with the engine's session (itself checked in ``test_mle_engine.py``).
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import numpy as np
import pytest
from emtk import implot, keys

from chisurf.emtk.channel_definition import ChannelDefinitionWidget
from chisurf.plugins.burst.burst_mle_analysis import engine
from chisurf.plugins.burst.burst_mle_analysis.gui import fit_view
from chisurf.plugins.burst.burst_mle_analysis.gui.native import create_app
from chisurf.plugins.emtk_test_input import SMALL, Driver

from .conftest import BURST_TABLE, CHANNEL_SETTINGS
from .test_emtk_mle_no_invented_data import PlotSpy, texts

GUI = Path(__file__).parents[1] / "gui"
TABS = ("Decay and fit", "Inspected burst", "Lifetime table")


def feed(app, *paths) -> bool:
    """Hand burst runs over as the workspace does (Input section / Open in… / a drag); False when
    nothing new was taken."""
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import receive_bursts

    try:
        receive_bursts(app, {"files": [str(p) for p in paths], "datasets": []})
    except ValueError:
        return False
    app.draw(
        __import__("emtk.testing", fromlist=["RecordingPainter"]).RecordingPainter(),
        0,
        0,
        1200,
        800,
    )
    return True


def wait(drv, timeout=240.0):
    end = time.monotonic() + timeout
    drv.draw(1)
    while drv.app.job.busy and time.monotonic() < end:
        time.sleep(0.05)
        drv.draw(1)
    assert not drv.app.job.busy, "the job did not finish"
    drv.draw(2)


@pytest.fixture(scope="module")
def burst_table(pto_bursts):
    return pto_bursts


@pytest.fixture
def app(hermetic_env):
    window = create_app()
    yield window
    window.close()


@pytest.fixture(scope="module")
def fitted(hermetic_env, burst_table):
    """One app with the sample dropped in and Auto IRF/background clicked (module-wide: the fit is the slow part)."""
    window = create_app()
    drv = Driver(window)
    window.editor.model.data["detectors"] = json.loads(json.dumps(CHANNEL_SETTINGS["detectors"]))
    window.model.set_setup(CHANNEL_SETTINGS)
    assert feed(drv.app, burst_table / "m000.pto")
    drv.draw()
    drv.click_name("auto")
    wait(drv)
    assert window.model.fit_curves is not None, window.model.status_text
    yield window, drv
    window.close()


def test_empty_state_draws_no_data_at_both_sizes(monkeypatch, app):
    spy = PlotSpy(monkeypatch)
    shown = set()
    for size in ((1200, 800), SMALL):
        drv = Driver(app, size)
        shown.update(" ".join(texts(drv.draw())).split(". "))
        for tab in TABS:
            drv.click_text(tab)
            shown.update(" ".join(texts(drv.draw())).split(". "))
    assert spy.calls == []
    text = " ".join(shown)
    for message in (
        "No fit yet",
        "No bursts loaded",
        "No lifetime table yet",
        "Add burst tables (.pto) to begin",
    ):
        assert message in text, message


def test_a_dropped_burst_table_loads_the_analysis_and_lists_the_file(app, burst_table):
    drv = Driver(app)
    assert feed(drv.app, burst_table)
    assert app.model.n_bursts == 2980 and [p.name for p in app.model.session.bur_files] == [
        f"m{i:03d}.pto" for i in range(10)
    ]
    shown = texts(drv.draw(2))
    assert "m000.pto" in shown
    assert not feed(drv.app, burst_table), "a table already listed is not added twice"
    assert not feed(drv.app, "/no/such/file.txt")


def test_auto_irf_background_click_equals_the_engine_and_draws_its_curves(monkeypatch, fitted):
    window, drv = fitted
    session = window.model.session
    reference = engine.MleSession()
    reference.set_detectors(CHANNEL_SETTINGS["detectors"], CHANNEL_SETTINGS["file_type"])
    reference.add_burst_files(list(session.bur_files))
    reference.current_detector = "G|G"
    reference.auto_extract()
    assert window.model.tau_result == pytest.approx(reference.outcome.x[0], rel=1e-9)
    np.testing.assert_array_equal(session.decay, reference.decay)
    assert 0.5 < window.model.tau_result < 5.0
    spy = PlotSpy(monkeypatch)
    drv.click_text("Decay and fit")
    for _ in range(2):
        spy.clear()
        drv.draw(1)
    curves = window.model.fit_curves
    # all the data is drawn; the model only in the fit window (one segment per half)
    np.testing.assert_array_equal(spy.named("Data (VV|VH)")[2][1], curves.data_full)
    assert curves.data_full.size > curves.data.size
    # all the data: the decay with every channel, not the one cut to the fit window
    uncut = window.model.session.decay_all(window.model.session.decay)
    assert uncut is not None
    np.testing.assert_array_equal(curves.data_full, uncut)
    drawn = np.concatenate([c[2][1] for c in spy.calls if c[1] == "Model (fit)"])
    np.testing.assert_allclose(drawn, curves.model[curves.model > 0])
    # the fit window and the IRF range are highlighted, each once in the legend, per half
    bands = [c[1] for c in spy.calls if c[0] == "plot_shaded"]
    assert bands == [
        "Fit window##Fit window0",
        "##Fit window1",
        "IRF range##IRF range0",
        "##IRF range1",
    ]
    lines = sorted({c[1] for c in spy.calls if c[0] != "plot_shaded" and not c[1].startswith("##")})
    assert lines == ["Background (fit)", "Data (VV|VH)", "IRF", "Model (fit)", "w.res."]
    # in the strip over the decay, the weighted residuals of the fit windows: (data - model) /
    # sqrt(model), one trace on the decay's x, NaN (a gap) outside the windows
    drawn = np.concatenate([c[2][1] for c in spy.calls if c[1] == "w.res."])
    np.testing.assert_allclose(drawn[np.isfinite(drawn)], curves.residuals)
    inside = curves.model > 0
    np.testing.assert_allclose(
        curves.residuals[inside],
        (curves.data[inside] - curves.model[inside]) / np.sqrt(curves.model[inside]),
    )
    assert np.isfinite(curves.chi2r) and 0.2 < curves.chi2r < 20.0
    assert "##zero" in [c[1] for c in spy.calls]


def test_the_data_points_reach_the_painter_small(fitted):
    """The decay's data are painted, not only handed to implot: a screenshot showed the legend's
    "Data (VV|VH)" and no point (the realistic painter recorded the markers and never drew them,
    emtk tests/test_testing_realistic.py). Each point a small dot, so the model stays visible."""
    window, drv = fitted
    drv.click_text("Decay and fit")
    painter = drv.draw(2)
    curves = window.model.fit_curves
    positive = int(np.count_nonzero(curves.data_full > 0))
    markers = [c for c in painter.calls if c[0] == "markers"]
    assert markers, "no marker series was painted"
    count, radius = max((c[1], c[5]) for c in markers)
    assert count >= 0.9 * positive  # every positive bin on the log axis is a point
    assert radius <= 2.5


def test_typing_the_window_refits_and_changes_the_curves(fitted):
    window, drv = fitted
    _start, stop = window.model.micro_time_start, window.model.micro_time_stop
    n = window.model.fit_curves.data.size
    drv.type_into_name("micro_time_stop", str(stop - 20))
    assert window.model.micro_time_stop == stop - 20 and window.model.fit_curves.data.size < n
    drv.type_into_name("micro_time_stop", str(stop))
    assert window.model.fit_curves.data.size == n


def window_table(window):
    return window.form.tables["parameter_records"].control


def test_the_parameter_table_edits_a_start_value_and_a_fixed_flag(fitted):
    window, drv = fitted
    shown = texts(drv.draw(2))
    assert "tau" in shown and "gamma" in shown
    # double click the Start cell of tau (the first '4' under the Start column), type, Enter
    rec = {r["name"]: r for r in window.model.parameter_records()}
    assert rec["tau"]["start"] == 4.0 and rec["gamma"]["fixed"] is False
    # the table sits under the Input section and the detector: scroll its rows on screen
    for _ in range(3):
        drv.app.wheel(200, 400, -3.0)
        drv.draw(1)
    # the '4' in the Start column (the residual strip's ticks over the decay hold a '4' too)
    painter = drv.draw(2)
    start = drv.text_rect(painter, "Start")
    cell = [
        t[:4]
        for t in painter.texts
        if t[5] == "4"
        and t[0] < start[0] + start[2] + 40
        and t[0] + t[2] > start[0] - 80
        and t[1] > start[1]
    ][0]
    drv.click((cell[0], cell[1], cell[2], cell[3]), clicks=2)
    assert window_table(window).editing is not None, (
        "a double click on the Start cell did not open it"
    )
    for _ in range(8):  # empty the open cell with the keyboard: End, then Backspace
        drv.app.key(keys.KEY_END, "")
        drv.app.key(keys.KEY_BACKSPACE, "")
        drv.draw(1)
    drv.type("3")
    drv.enter()
    assert window.model.tau == 3.0, "typing into the Start cell did not reach the model"
    before = window.model.session.outcome
    assert before is not None and before.x[0] != 4.0
    window.model.tau = 4.0
    # the Input section sits on top of the pane: scroll it until the table's rows are on screen
    for _ in range(6):
        drv.app.wheel(200, 400, -3.0)
        drv.draw(1)
    # the Fixed check box of gamma: a click on its cell flips the flag (real pointer press at the drawn cell)
    painter = drv.draw(2)
    header = drv.text_rect(painter, "Fixed")
    row = drv.text_rect(painter, "gamma")
    assert window.model.fix_gamma is False  # the scatter fraction is fitted unless fixed
    drv.click((header[0] + 4, row[1], 20.0, row[3]))
    assert window.model.fix_gamma is True and window.model.parameter_records()[1]["fixed"] is True
    # the refit's new numbers do not move the table under the pointer
    assert drv.text_rect(drv.draw(2), "gamma")[1] == row[1]
    drv.click((header[0] + 4, row[1], 20.0, row[3]))
    assert window.model.fix_gamma is False
    for _ in range(12):  # back to the top: the module's next tests click the buttons there
        drv.app.wheel(200, 400, 3.0)
        drv.draw(1)


def test_the_binning_choice_re_estimates_the_patterns_and_refits(fitted):
    window, drv = fitted
    old = window.model.binning
    window.model.binning = old * 2
    assert window.model.session.irf_np["G|G"].size == window.model.session.decay.size
    assert window.model.fit_curves is not None
    window.model.binning = old
    assert window.model.session.irf_np["G|G"].size == window.model.session.decay.size


@pytest.fixture(scope="module")
def batch(fitted):
    window, drv = fitted
    for det in ("G|G", "R|G"):
        window.model.current_detector = det
        window.model.auto_extract()
    window.model.current_detector = "G|G"
    drv.draw(2)
    drv.click_name("toolAction_run")
    wait(drv)
    assert window.model.burst_results, window.model.status_text
    return window, drv


def test_fit_bursts_click_gives_the_engines_rows_and_table(batch, fitted):
    """No lifetime histogram (it cost ~0.1 s a frame over thousands of bursts): the table."""
    window, drv = batch
    rows = window.model.burst_results
    lifetimes = fit_view.burst_lifetimes(rows)
    assert {"G|G", "R|G"} <= set(lifetimes) and lifetimes["G|G"].size > 100
    assert not any(t[5] == "Burst lifetimes" for t in drv.draw(1).texts)
    table = {r["series"]: r for r in window.model.lifetime_rows()}
    assert table["G|G"]["median"] == f"{np.median(lifetimes['G|G']):.3f}"
    drv.click_text("Lifetime table")
    shown = texts(drv.draw(2))
    assert table["G|G"]["median"] in shown and table["R|G"]["n"] in shown


def test_the_batch_rows_equal_the_engines_batch(batch):
    window, _drv = batch
    session = window.model.session
    again = session.run_batch()
    mine = np.sort(
        np.array(
            [r["Tau (G|G)"] for r in again if "Tau (G|G)" in r and np.isfinite(r["Tau (G|G)"])]
        )
    )
    theirs = np.sort(
        np.array(
            [
                r["Tau (G|G)"]
                for r in window.model.burst_results
                if "Tau (G|G)" in r and np.isfinite(r["Tau (G|G)"])
            ]
        )
    )
    np.testing.assert_allclose(mine, theirs, rtol=1e-12)


def test_save_results_click_writes_the_fits_into_the_containers(batch, burst_table):
    """Save results writes each fit as a run of its measurement's container; the b4
    companions are the Burst folder export plugin's business (it maps burst_lifetime_fitting)."""
    from chisurf.plugins.core.formats.fluorescence.burst_folder_export import (
        COMPANIONS,
        plan_burst_folder,
    )

    window, drv = batch
    drv.click_name("save_results")
    drv.draw(2)
    assert "file(s) written" in window.model.status_text, window.model.status_text
    run_name = window.model.session.bur_files[0].name  # e.g. m000.pto
    plan = {row["run"]: row for row in plan_burst_folder(burst_table / run_name)}
    fits = [r for r in plan.values() if r["operation"] == "burst_lifetime_fitting"]
    assert fits and {r["run"] for r in fits} == {"mle G|G", "mle R|G"}
    ending = "/".join(sorted(COMPANIONS["burst_lifetime_fitting"].values()))
    assert all(r["ending"] == ending for r in fits)


def test_the_inspected_burst_follows_the_burst_field(monkeypatch, batch):
    window, drv = batch
    spy = PlotSpy(monkeypatch)
    drv.click_text("Inspected burst")
    drv.draw(2)
    drv.type_into_name("nav_burst", "12")
    assert window.model.nav_burst == 12
    spy.clear()
    drv.draw(1)
    expected = window.model.session.inspect_burst(12)
    lines = {c[1]: c for c in spy.calls if c[0] == "plot_line"}
    assert sorted(lines) == sorted(expected)
    for det, hist in expected.items():
        np.testing.assert_array_equal(lines[det][2][1], hist)


def test_the_detector_setup_is_the_shared_editor_and_its_edits_reach_the_session(app):
    drv = Driver(app)
    _shown = texts(drv.draw(2)) + texts(drv.draw(1))
    drv.click_text("Detector setup")
    shown = texts(drv.draw(2))
    # the detector table, under its full or narrow-host name header
    assert "Channels" in shown and set(ChannelDefinitionWidget.DETECTOR_TITLES["name"]) & set(shown)
    rec = next(r for r in app.editor.detector_rows() if r["name"] == "R|G")
    app.editor.edit_detector(rec, "chs", "8, 9, 10")
    assert app.model.session.detectors["R|G"]["chs"] == [8, 9, 10]


def test_settings_round_trip_through_the_file_dialog(app, tmp_path):
    drv = Driver(app)
    app.model.tau = 2.5
    app.model.micro_time_stop = 99
    app.browse("save_settings")
    drv.draw(3)
    app.dialog.directory = str(tmp_path)
    app.dialog.filename = "s.json"
    drv.click_text("Save")
    assert (tmp_path / "s.json").exists()
    from chisurf.plugins.burst.burst_mle_analysis.gui.native import receive_settings
    from chisurf.plugins.core.formats.classify import classify

    assert classify(str(tmp_path / "s.json")) == "setup"  # back through the workspace
    app.model.tau = 1.0
    receive_settings(app, {"settings": str(tmp_path / "s.json")})
    assert app.model.tau == 2.5 and app.model.micro_time_stop == 99


def test_the_inputs_come_from_the_workspace_not_dialogs_or_drops(app):
    """No Add files / Add folder / database buttons and no drop hook: three Input sections list the
    workspace's burst runs and photon streams (the measured IRF and background)."""
    drv = Driver(app)
    shown = texts(drv.draw(2))
    for gone in ("Add files", "Add folder", "From database"):
        assert gone not in shown, gone
    assert "workspace_input_rows" in app.item_rects
    assert not hasattr(app, "files_dropped") and not hasattr(app, "on_paths_dropped")
    assert not {"add_files", "add_folder", "add_irf_files", "add_bg_files"} & set(app.DIALOGS)
    drv.click_text("IRF/BG files")
    shown = texts(drv.draw(3))
    assert "Measured IRF" in shown and "Measured background" in shown
    assert "irf_measurement:workspace_input_rows" in app.item_rects


def test_guide_targets_are_drawn_and_the_awaited_steps_are_released_by_presses(app, burst_table):
    drv = Driver(app)
    assert feed(drv.app, burst_table)
    drv.draw(2)
    steps = json.loads((GUI / "guide.json").read_text())["steps"]
    for step in steps:
        key = app.tour._target_key(step.get("target"))
        if key and key not in (
            "decay",
            "results",
            "irf_measurement:workspace_input_rows",
            "irf_from",
        ):  # in the plot tabs / the files tab / the IRF tab (drawn when its step shows it)
            assert key in app.item_rects or key in app.form.rects, key
    irf_step = next(
        i for i, step in enumerate(steps) if step.get("target", {}).get("name") == "irf_from"
    )
    app.start_guide()
    app.tour.start(irf_step)  # the step shows the IRF tab, where the selector is
    drv.draw(3)
    assert "irf_from" in app.item_rects
    app.tour.active = False
    app.docks.focus("controls")
    auto_step = next(
        i
        for i, step in enumerate(steps)
        if step.get("await") and step.get("target", {}).get("name") == "auto"
    )
    app.start_guide()
    app.tour.step_idx = auto_step
    drv.draw(2)
    assert app.tour.awaiting
    drv.click_name("auto")
    wait(drv)
    assert not app.tour.awaiting


def test_the_app_imports_no_qt():
    import subprocess
    import sys

    code = (
        "import sys; import chisurf.plugins.burst.burst_mle_analysis.gui.native as n; "
        "bad=[m for m in sys.modules if m.split('.')[0] in ('PyQt5','PyQt6','PySide2','PySide6','qtpy')]; "
        "print(bad); raise SystemExit(1 if bad else 0)"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_fit_step_of_the_guide_waits_for_the_real_press_of_fit_bursts(monkeypatch, fitted):
    """The press is real; the batch behind it is not the point, so it is replaced by a counter."""
    window, drv = fitted
    calls = []
    monkeypatch.setattr(window, "fit_bursts", lambda: calls.append(1))
    steps = json.loads((GUI / "guide.json").read_text())["steps"]
    fit_step = next(
        i
        for i, step in enumerate(steps)
        if step.get("await") and step.get("target", {}).get("name") == "toolAction_run"
    )
    window.start_guide()
    # Earlier steps await their own presses (Demo, fit model); jump to the one before Fit.
    window.tour.step_idx = fit_step - 1
    window.tour.next()
    assert window.tour.step_idx == fit_step
    drv.draw(2)
    assert window.tour.awaiting
    drv.click_name("toolAction_run")
    assert calls == [1] and not window.tour.awaiting


def test_a_dropped_folder_adds_the_burst_tables_under_it(app, pto_bursts):
    """A folder is expanded to the ``.pto`` containers below it (and only those); other files are ignored."""
    (pto_bursts / "note.txt").write_text("ignored")
    assert app.model.add_files([pto_bursts]) >= 1
    names = {p.name for p in app.model.session.bur_files}
    assert "m000.pto" in names and all(p.suffix == ".pto" for p in app.model.session.bur_files)
    assert app.model.add_files([pto_bursts]) == 0, "tables already listed are not added twice"


def test_each_input_section_feeds_its_own_input(monkeypatch, app, burst_table):
    """What each hand-off delivers goes where its section says: burst runs, IRF, background."""
    from chisurf.plugins.burst.burst_mle_analysis.gui import native

    added = []
    monkeypatch.setattr(
        app.model, "add_files", lambda paths: added.append(("bur", list(paths))) or 1
    )
    monkeypatch.setattr(
        app.model, "add_irf_files", lambda paths: added.append(("irf", list(paths))) or 1
    )
    monkeypatch.setattr(
        app.model, "add_bg_files", lambda paths: added.append(("bg", list(paths))) or 1
    )
    for receive in (native.receive_bursts, native.receive_irf, native.receive_background):
        receive(app, {"files": [str(burst_table)], "datasets": []})
    assert [kind for kind, _ in added] == ["bur", "irf", "bg"]


def test_the_detector_calibration_and_the_anisotropies_are_drawn(fitted):
    """The compact summary is visible and its detailed values remain available for a tooltip."""
    window, drv = fitted
    shown = " ".join(texts(drv.draw(3)))
    assert "G 1.0000" in shown
    assert "background" in shown and "kHz" in shown
    assert "r scatter" in window.model.model_result_text()
    assert "Background rate:" in window.model.calibration_text()
    assert "l1 0.0308, l2 0.0368" in window.model.calibration_text()


def test_the_current_file_and_the_inspected_bursts_file_are_named(fitted):
    """The app names the file whose decay is on screen, under the plot."""
    window, drv = fitted
    drv.click_text("Decay and fit")
    shown = texts(drv.draw(3))
    assert "Current file: m000.pto (1 of 1)" in shown
    assert window.model.inspected_file_name() == "m000.spc"
    drv.click_text("Inspected burst")
    assert any(t.startswith("burst ") and t.endswith("- m000.spc") for t in texts(drv.draw(3)))
    drv.click_text("Decay and fit")


def test_the_window_fields_and_the_dragged_lines_move_the_fit_window(fitted):
    """Every input shows in the decay plot: Window stop narrows the green band (also inside a gate),
    and letting go of a dragged line writes the field and fits again."""
    window, drv = fitted
    drv.click_text("Decay and fit")
    drv.draw(1)
    model = window.model
    lo, hi = model.fit_curves.fit_windows[0]
    model.micro_time_stop = hi - 5
    assert model.fit_curves.fit_windows[0] == (lo, hi - 5)
    # a fit-window line let go at the edge two bins further in
    window._dragging = {("micro_time_stop", 0): hi - 7 - 0.5}
    drv.draw(1)
    assert model.micro_time_stop == hi - 7 and model.fit_curves.fit_windows[0] == (lo, hi - 7)
    # the same line in the VH half moves the same field
    half = model.fit_curves.data_full.size // 2
    window._dragging = {("micro_time_start", 1): lo + 2 - 0.5}
    drv.draw(1)
    assert model.micro_time_start == lo + 2 and model.fit_curves.fit_windows[1][0] == half + lo + 2
    # the IRF range is shown, not dragged: the IRF's settings are the IRF tool's
    irf_before = (model.irf_start, model.irf_stop)
    window._dragging = {("irf_stop", 0): model.fit_curves.irf_windows[0][1] - 1.5}
    drv.draw(1)
    assert (model.irf_start, model.irf_stop) == irf_before
