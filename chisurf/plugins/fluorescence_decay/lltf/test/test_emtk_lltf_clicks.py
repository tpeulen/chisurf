"""Click coverage of the native Lazy Lifetime Analysis: every control operated with pointer, keys, wheel and host drops.

Only ``press`` / ``release`` / ``pointer_move`` / ``wheel`` / ``key`` (the decay and IRF picked in the Input section from
the Datasets workspace -- no input dialog, no drop hook) reach
the window; the fit is the real LLTF command line on the shipped example (a subprocess, ~15 s), the assertions read what is
drawn, the model and the files written.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

REPO = next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
# isort: off
from test.gui.emtk_port_parity import opens_in_fresh_process  # noqa: E402,F401  (before the plugin import)
from chisurf.plugins.traj.traj_save_topology.test.real_input import Ui as _Ui, hermetic as _hermetic  # noqa: E402,F401
from emtk import keys  # noqa: E402

from chisurf.plugins.fluorescence_decay.lltf.gui.app import LLTFApp  # noqa: E402
from chisurf.plugins.emtk_hermetic import assert_untouched, snapshot
from chisurf.plugins.emtk_layout import help_close_caption
# isort: on

EXAMPLE = Path(__file__).parent.parent / "example"
DECAY, IRF, CONFIG = EXAMPLE / "5-44_D0.dat", EXAMPLE / "IRF_D0.dat", EXAMPLE / "config.yml"
SIZE = (1200, 800)


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("MPLBACKEND", "Agg")


@pytest.fixture(autouse=True)
def workspace():
    """The session's dataset list, restored afterwards (it is process-wide)."""
    from chisurf.core.api import dataset_container

    held = dataset_container()
    before = list(held)
    yield held
    held[:] = before


def no_input_dialog(monkeypatch):
    """Any dialog but a save or the output-directory dialog fails the test."""
    from chisurf.plugins.fluorescence_decay.lltf.gui import app as app_module

    real = app_module.FileDialog

    def guarded(title, mode="open", **kwargs):
        assert mode == "save" or title == "Output directory", f"an input dialog opened: {title!r}"
        return real(title, mode=mode, **kwargs)

    monkeypatch.setattr(app_module, "FileDialog", guarded)


class Ui(_Ui):
    def give(self, *paths):
        """Hand data over as a user does: curves into the workspace (what the shell's drop does),
        selected in the Input section, *Use selected*; a configuration and an output folder through
        the model (the editor and *Select...*)."""
        from chisurf.core.plugin.workspace_input import register_result

        curves = []
        for path in map(Path, paths):
            if path.is_dir():
                self.app.model.output_dir = str(path)
            elif path.suffix in (".yml", ".yaml"):
                self.app.error(lambda p=path: self.app.model.load_config(str(p)))
            else:
                curves.append(register_result(str(path), kind="decay").unique_identifier)
        if curves:
            self.draw(2)
            rows = {r["uid"]: r for r in self.app.input.workspace_input_rows()}
            self.app.input.workspace_input_selection = [rows[uid] for uid in curves]
            self.click("workspace_input_use")
        return self.draw(3)

    def settle(self, timeout=300.0):
        end = time.monotonic() + timeout
        self.draw(1)
        while self.app.model.process is not None:
            assert time.monotonic() < end, "the fit did not finish"
            time.sleep(0.05)
            self.draw(1)
        return self.draw(4)

    def type_into(self, key, text, enter=True, replace=True, fx=0.3):
        self.draw(1)
        self.click(key, fx=fx)
        assert self.app.io.want_capture_keyboard, f"{key} did not take the keyboard"
        self.type_text(text, replace)
        if enter:
            self.key(keys.KEY_RETURN, "\r")
        return self.draw(2)

    def pick(self, key, option):
        self.click(key)
        self.press_text(option)
        return self.draw(2)


@pytest.fixture
def ui(tmp_path):
    ui = Ui(LLTFApp(), SIZE)
    ui.out = tmp_path / "out"
    ui.out.mkdir()
    yield ui
    ui.app.close()


@pytest.fixture
def ready(ui):
    ui.give(DECAY, IRF)
    ui.app.model.output_dir = str(ui.out)
    ui.draw(2)
    return ui


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """One real fit through the UI, shared by the tests that read its result."""
    os.environ["MPLBACKEND"] = "Agg"
    out = tmp_path_factory.mktemp("lltf_fit")
    ui = Ui(LLTFApp(), SIZE)
    ui.give(DECAY, IRF)
    ui.app.model.output_dir = str(out)
    ui.type_into("n_lifetimes", "2")
    ui.click("Fit")
    ui.settle()
    ui.out = out
    yield ui
    ui.app.close()


def test_the_idle_window_offers_only_what_can_act(ui):
    assert ui.shown("Pick the decay and its IRF in the Input section, configure the fit, then run")
    ui.click("Fit")
    assert ui.app.model.process is None and ui.app.model.result is None
    assert ui.shown("Fit plots appear after a successful analysis.")
    assert not ui.app.model.enabled("max_lifetimes") and not ui.app.model.enabled("prob_threshold")
    ui.click("stop")
    assert ui.app.model.process is None


def test_guide_and_help_buttons_are_pressed(ui):
    ui.click("guide")
    steps = len(ui.app.tour.steps)
    assert ui.app.tour.active and ui.shown(f"Step 1 of {steps}")
    ui.press_text("Next ►")
    assert ui.app.tour.step_idx == 1
    ui.app.tour.start(3)
    ui.draw(2)
    ui.press_text("◄ Prev")
    assert ui.app.tour.step_idx == 2
    ui.press_text("Close Tour")
    assert not ui.app.tour.active
    ui.click("help")
    assert ui.app.help_window.open
    ui.press_text(help_close_caption(), nth=-1)
    assert not ui.app.help_window.open


def test_no_tour_card_button_is_dead_on_any_step():
    from chisurf.plugins.traj.traj_save_topology.test.real_input import dead_tour_buttons

    assert dead_tour_buttons(LLTFApp, SIZE) == []


def test_the_decay_and_irf_come_from_the_workspace_not_a_dialog_or_a_drop(ui, monkeypatch):
    no_input_dialog(monkeypatch)
    assert not hasattr(ui.app, "on_paths_dropped")
    assert not {"Load...", "load_irf", "load_vh", "load_irf_vh"} & set(ui.app.item_rects)
    assert ui.shown("yet: drop the files on the ChiSurf window")
    ui.give(DECAY, IRF)
    m = ui.app.model
    assert (m.decay_file, m.irf_file) == (str(DECAY), str(IRF))
    assert ui.shown("Using 5-44_D0.dat, IRF_D0.dat")
    decay_uid = next(
        r["uid"] for r in ui.app.input.workspace_input_rows() if r["name"] == DECAY.name
    )
    assert ui.app.source_uid == decay_uid


def test_a_curve_that_lives_in_the_session_is_written_for_the_command_line(ui, tmp_path):
    from chisurf.core.data import DataCurve
    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.plugins.fluorescence_decay.lltf.gui.app import receive_decays

    x = np.linspace(0, 10, 64)
    curve = DataCurve(x=x, y=np.exp(-x), name="simulated", load_filename_on_init=False)
    curve.data_kind = "decay"
    register_result(curve)
    receive_decays(ui.app, {"decays": [f"@{curve.unique_identifier}", str(IRF)]})
    written = np.loadtxt(ui.app.model.decay_file)
    assert written.shape == (64, 2) and np.allclose(written[:, 1], np.exp(-x))
    assert ui.app.model.irf_file == str(IRF)
    # The tool works on the workspace curve: it keeps the address, the file is only for the fit.
    assert ui.app.input_addresses == {
        "decay": f"@{curve.unique_identifier}",
        "irf": str(IRF),
    }


def _from_file(path, x, y):
    """A decay as a reader leaves it in the workspace: points in ns and counts, and its file."""
    from chisurf.core.data import DataCurve
    from chisurf.core.plugin.workspace_input import register_result

    curve = DataCurve(x=x, y=y, name=path.stem, load_filename_on_init=False)
    curve.filename = str(path)
    curve.data_kind = "decay"
    register_result(curve)
    return f"@{curve.unique_identifier}"


def test_a_file_with_a_header_and_channel_numbers_is_fitted_as_the_workspace_has_it(ui, tmp_path):
    from chisurf.plugins.fluorescence_decay.lltf.gui.app import receive_decays

    channel, counts = np.arange(64.0), np.round(1e4 * np.exp(-np.arange(64) / 9.0))
    header = tmp_path / "ibh.txt"
    header.write_text(
        "Time calibration 0.0141 ns\nChan  Data\n"
        + "\n".join(f"{int(c)} {int(n)}" for c, n in zip(channel, counts, strict=True))
    )
    plain = tmp_path / "plain.dat"
    np.savetxt(plain, np.column_stack([channel * 0.0141, counts]))
    decay, prompt = (_from_file(f, channel * 0.0141, counts) for f in (header, plain))
    m = ui.app.model
    m.output_dir = ""
    receive_decays(ui.app, {"decays": [decay, prompt]})
    written = np.loadtxt(m.decay_file)  # the time axis of the reader, not channel numbers
    assert np.allclose(written, np.column_stack([channel * 0.0141, counts]))
    assert m.decay_file != str(header) and m.irf_file == str(plain)
    assert m.output_dir == str(tmp_path)  # beside the measurement


def test_a_file_with_vv_and_vh_goes_whole_into_the_polarised_fit(ui, tmp_path):
    from chisurf.plugins.fluorescence_decay.lltf.core.polarized import read_polarized
    from chisurf.plugins.fluorescence_decay.lltf.gui.app import _set_files, receive_decays

    t = np.arange(64) * 0.05
    three = tmp_path / "three.txt"
    np.savetxt(three, np.column_stack([t, 100 * np.exp(-t), 60 * np.exp(-t)]))
    total = _from_file(three, t, 100 * np.exp(-t) + 2 * 60 * np.exp(-t))
    m = ui.app.model
    receive_decays(ui.app, {"decays": [total]})
    assert np.allclose(np.loadtxt(m.decay_file)[:, 1], 220 * np.exp(-t))  # the curve picked
    m.mode = "VV/VH"
    _set_files(ui.app)
    assert m.decay_file == str(three) and np.allclose(
        read_polarized(m.decay_file).vh, 60 * np.exp(-t)
    )


def test_the_output_directory_dialog_chooses_a_folder(ui):
    ui.click("Select...")
    assert ui.dialog_open and ui.shown("Output directory")
    ui.app.dialog.directory = str(ui.out.parent)
    ui.draw(3)
    ui.press_text(ui.out.name)
    ui.press_text("Choose")
    assert ui.app.model.output_dir == str(ui.out)


def test_picked_curves_route_by_name(ui):
    ui.give(DECAY)
    assert ui.app.model.decay_file == str(DECAY) and not ui.app.model.irf_file
    ui.give(IRF)
    assert ui.app.model.irf_file == str(IRF)
    ui.give(CONFIG)
    assert ui.app.model.config_file == str(CONFIG) and "find_optimal" in ui.app.model.config_text
    ui.give(ui.out)
    assert ui.app.model.output_dir == str(ui.out)
    assert ui.shown("5-44_D0.dat") and ui.shown("IRF_D0.dat")


def test_the_path_fields_of_data_files_do_not_take_typing(ready):
    ready.click("decay_file", fx=0.3)
    ready.type_text("/etc/passwd")
    ready.key(keys.KEY_RETURN, "\r")
    assert ready.app.model.decay_file == str(DECAY)


def test_the_configuration_editor_opens_edits_saves_and_closes(ready, tmp_path):
    ready.give(CONFIG)
    ready.click("Edit...")
    assert (
        ready.app.config_open and ready.shown("Save configuration") and ready.shown("Close editor")
    )
    ready.click_at(*[v for v in (ready.size[0] * 0.5, ready.size[1] * 0.4)])
    ready.type_text("\n# edited in the window", replace=False)
    assert "# edited in the window" in ready.app.model.config_text and ready.app.model.config_dirty
    ready.press_text("Save configuration")
    assert ready.dialog_open
    target = tmp_path / "saved_config.yml"
    ready.draw(2)
    ready.click(ready.text_rect(ready.app.dialog.filename), fx=0.3)
    ready.type_text(str(target))
    ready.press_text("Save")
    assert target.exists() and "# edited in the window" in target.read_text()
    ready.press_text("Close editor")
    assert not ready.app.config_open


def test_a_yaml_that_is_not_a_mapping_is_refused_in_the_window(ready, tmp_path):
    bad = tmp_path / "bad.yml"
    bad.write_text("- a\n- b\n")
    ready.give(bad)
    assert "mapping" in ready.app.model.status or ready.shown("mapping")
    assert ready.app.model.config_file != str(bad)


def test_the_find_optimal_toggle_greys_and_ungreys_the_fields(ready):
    m = ready.app.model
    assert m.enabled("n_lifetimes") and not m.enabled("max_lifetimes")
    ready.click("find_optimal")
    assert (
        m.find_optimal
        and not m.enabled("n_lifetimes")
        and m.enabled("max_lifetimes")
        and m.enabled("prob_threshold")
    )
    before = m.n_lifetimes
    ready.click("n_lifetimes", fx=0.3)
    ready.type_text("5")
    assert m.n_lifetimes == before  # greyed: the click did not take the keyboard
    ready.type_into("max_lifetimes", "5")
    ready.type_into("prob_threshold", "0.9")
    assert m.max_lifetimes == 5 and m.prob_threshold == pytest.approx(0.9)
    ready.click("find_optimal")
    assert m.enabled("n_lifetimes") and not m.enabled("max_lifetimes")


def test_the_lifetime_count_is_typed_clamped_and_stepped(ready):
    m = ready.app.model
    ready.type_into("n_lifetimes", "3")
    assert m.n_lifetimes == 3
    ready.type_into("n_lifetimes", "99")
    assert m.n_lifetimes == 6
    ready.type_into("n_lifetimes", "0")
    assert m.n_lifetimes == 1
    ready.arrow("n_lifetimes", +1)
    assert m.n_lifetimes == 2
    ready.arrow("n_lifetimes", -1)
    assert m.n_lifetimes == 1


def test_the_wheel_steps_the_lifetime_count(ready):
    x, y, w, h = ready.app.item_rects["n_lifetimes"]
    ready.app.pointer_move(x + w / 2, y + h / 2)
    ready.draw(2)
    ready.wheel_over("n_lifetimes", 1)
    assert ready.app.model.n_lifetimes != 1


def test_verbose_toggle(ready):
    assert ready.app.model.verbose
    ready.click("verbose")
    assert not ready.app.model.verbose
    assert "-v" not in ready.app.model.build_command()


def test_stop_ends_a_running_fit(ready):
    ready.click("Fit")
    ready.draw(3)
    assert (
        ready.app.model.running and ready.app.enabled
        if False
        else ready.app.model.process is not None
    )
    assert not ready.app.model.enabled("n_lifetimes")  # the options are greyed while it runs
    ready.click("stop")
    ready.settle()
    assert ready.app.model.process is None and ready.app.model.result is None
    assert ready.app.tab == "Analysis Output" or ready.shown("Analysis Output")


def test_the_real_fit_through_the_buttons_gives_the_examples_two_lifetimes(fitted):
    r = fitted.app.model.result
    assert r and r["n_lifetimes"] == 2
    taus = sorted(row["lifetime"] for row in r["lifetimes"])
    assert 3.7 < taus[-1] < 4.1 and 0.4 < taus[0] < 1.6
    assert sum(row["amplitude"] for row in r["lifetimes"]) == pytest.approx(1.0, abs=1e-6)
    assert 1.0 < r["reduced_chi_square"] < 2.0
    assert (fitted.out / "5-44_D0_fit.json").exists() and (fitted.out / "5-44_D0_fit.png").exists()


def test_the_fit_goes_back_to_the_workspace_as_a_child_of_its_decay(fitted):
    from chisurf.core.api import dataset_objects

    source = fitted.app.source_uid
    fits = [d for d in dataset_objects() if source and getattr(d, "result_of", "") == source]
    assert [(d.name, d.data_kind) for d in fits] == [("LLTF fit · 5-44_D0", "decay")]
    assert len(fits[0].x) == len(fitted.app.arrays["fit"])


def test_the_results_tab_shows_the_table_and_the_summary(fitted):
    fitted.press_text("Results")
    assert (
        fitted.shown("Component")
        and fitted.shown("Lifetime (ns)")
        and fitted.shown("Reduced chi-square: ")
    )
    rows = fitted.app.model.lifetime_rows()
    assert fitted.shown(f"{rows[0]['lifetime']:.3f}")


def test_the_tabs_switch_and_clear_output_empties_the_log(fitted):
    fitted.press_text("Analysis Output")
    assert fitted.app.model.output and fitted.shown("Clear output")
    fitted.press_text("Clear output")
    assert fitted.app.model.output == []
    fitted.press_text("Information")
    assert fitted.shown("Pick the measured decay and its IRF")


def test_export_result_json_writes_the_fit(fitted, tmp_path):
    fitted.press_text("Results")
    fitted.click("export_json")
    assert fitted.dialog_open and fitted.shown("Export fit results")
    fitted.press_text("Cancel")
    assert not fitted.dialog_open
    fitted.click("export_json")
    fitted.draw(2)
    fitted.click(fitted.text_rect(fitted.app.dialog.filename), fx=0.3)
    target = tmp_path / "exported.json"
    fitted.type_text(str(target))
    fitted.press_text("Save")
    assert json.loads(target.read_text())["n_lifetimes"] == 2


def test_the_plot_tabs_and_the_wheel(fitted):
    assert fitted.shown("Decay and fit") and fitted.shown("Time (ns)")
    assert fitted.shown("w.res."), "the residual strip sits above the decay, not in a tab"
    x, y, w, h = (
        fitted.app.item_rects["Decay and fit"]
        if "Decay and fit" in fitted.app.item_rects
        else (400, 400, 300, 200)
    )
    before = [s for s in fitted.last.strings if s.replace(".", "", 1).isdigit()]
    fitted.app.wheel(800, 560, 1)
    fitted.draw(2)
    assert [s for s in fitted.last.strings if s.replace(".", "", 1).isdigit()] != before


def test_a_full_session_leaves_the_real_chisurf_folder_untouched(ready):
    before = snapshot()
    ready.click("Edit...")
    ready.press_text("Close editor")
    ready.app.export_settings()
    assert_untouched(before)


def test_the_window_opens_in_a_fresh_process():
    result = opens_in_fresh_process("lltf")
    assert result["ok"], result["output"]


def test_vv_vh_example_is_loaded_fitted_and_shown(ui):
    """Load example → Fit: the joint VV/VH fit, its rotation table and the r(t) plot tab."""
    from chisurf.plugins.fluorescence_decay.lltf.core.polarized import DEMO

    ui.click("load_example")
    m = ui.app.model
    assert m.mode == "VV/VH" and Path(m.decay_file).is_file()
    assert "Anisotropy (VV/VH)" in ui.last.strings and "VH File (optional)" in ui.last.strings
    assert "fit-vvvh" in m.build_command("c.yml")
    ui.click("Fit")
    ui.settle()
    assert m.result["mode"] == "vv_vh", m.status
    assert m.result["calibration_source"]["g_factor"] == "data"
    assert m.g_factor == DEMO["g_factor"]  # the greyed field shows the G that was used
    (row,) = m.rotation_rows()
    assert row["rho"] == pytest.approx(DEMO["rho"], abs=0.06)
    ui.press_text("Results")
    assert {"Rotation", "ρ (ns)"} <= set(ui.last.strings)
    assert any(s.startswith("r0: ") for s in ui.last.strings)
    ui.press_text("r(t)")
    assert "r(t) data" in ui.last.strings and "r(t) fit" in ui.last.strings
    # the whole summary, below two tables, still fits an 800x600 window
    ui.size = (800, 600)
    ui.draw(4)
    summary = [s for s in ui.last.strings if s.startswith("Time range")]
    assert summary and "rotations: 1" in summary[0]
    _, y, _, h = ui.last.texts[[t[5] for t in ui.last.texts].index(summary[0])][:4]
    assert y + h <= 0.55 * 600


def test_magic_angle_hides_the_vv_vh_controls(ui):
    assert "Anisotropy (VV/VH)" not in ui.last.strings
    assert "VH File (optional)" not in ui.last.strings
