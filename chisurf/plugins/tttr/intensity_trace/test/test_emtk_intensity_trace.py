"""The native intensity-trace tool: its numbers on a real file, and real input (presses at drawn rects, typed keys, dialogs).

Data: the tool's own demo (a molecule switching between two FRET states, dwell 20 / 80 ms, two detectors) and a temp
copy of BH_SPC132.spc (Compute HMM writes beside the file, so never on the repository's copy), whose trace is checked
against the file: one bin per window from time 0 to the last photon, holding every photon of the channel.
Hermetic: temp settings and HOME.
"""

from __future__ import annotations

import math
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from emtk import keys
from emtk.testing import RecordingPainter

from chisurf.plugins.tttr.intensity_trace.gui.app import make_app
from chisurf.plugins.tttr.intensity_trace.model import IntensityTraceModel

REPO = next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
SPC = REPO / "test/data/tttr/BH/132/BH_SPC132.spc"
CTRL_A = 0x04000000
SIZES = [(1200, 800), (800, 600)]


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "s"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "m"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "m.sqlite"))
    monkeypatch.setenv("HOME", str(tmp_path))


class Ui:
    def __init__(self, app, size=(1200, 800)):
        self.app, self.size, self.last = app, size, None
        self.draw(3)

    def draw(self, n=2):
        for _ in range(n):
            self.last = RecordingPainter()
            self.app.draw(self.last, 0, 0, *self.size)
        return self.last

    def settle(self, timeout=300):
        end = time.monotonic() + timeout
        while self.app.busy:
            assert time.monotonic() < end, "the work did not finish"
            time.sleep(0.02)
            self.draw(1)
        return self.draw(2)

    def click_at(self, x, y):
        self.app.pointer_move(x, y)
        self.draw(1)
        self.app.press(x, y)
        self.draw(1)
        self.app.release()
        return self.draw(2)

    def reveal(self, key, dock="controls"):
        """Wheel *dock* until the control is inside it (as a user scrolls to it); its rectangle."""
        for _ in range(30):
            self.draw(1)
            x, y, w, h = self.app.item_rects[key]
            bx, by, bw, bh = self.app.docks.windows[dock].content
            if by <= y and y + h <= by + bh:
                return x, y, w, h
            cx, cy = bx + 4, by + bh / 2
            self.app.pointer_move(cx, cy)
            self.draw(1)
            self.app.wheel(cx, cy, -2 if y + h > by + bh else 2)
            self.draw(1)
        raise AssertionError(f"{key} cannot be scrolled into view in {dock}")

    def click(self, key, fx=0.5, fy=0.5):
        dock = "results" if key.startswith("result.") else "controls"
        x, y, w, h = self.reveal(key, dock)
        return self.click_at(x + w * fx, y + h * fy)

    def press_text(self, label, nth=0):
        hits = [t[:4] for t in self.draw(1).texts if t[5] == label]
        assert hits, f"{label!r} not drawn"
        x, y, w, h = hits[nth]
        return self.click_at(x + w / 2, y + h / 2)

    def type_into(self, key, text):
        self.click(key, fx=0.3)
        assert self.app.io.want_capture_keyboard, f"{key} did not take the keyboard"
        self.app.key(0x41, "a", CTRL_A)
        self.draw(1)
        for ch in text:
            self.app.key(ord(ch), ch)
            self.draw(1)
        self.app.key(keys.KEY_RETURN, "\r")
        return self.draw(2)

    def shown(self, text):
        strings = self.draw(1).strings
        return any(text in s for s in strings) or text in " ".join(s.strip() for s in strings)


@pytest.fixture
def spc(tmp_path):
    if not SPC.exists():
        pytest.skip("SPC test data not available")
    dst = tmp_path / "data" / SPC.name
    dst.parent.mkdir()
    shutil.copy(SPC, dst)
    return dst


# ---- a real file -----------------------------------------------------------------------------------------------------


def test_the_trace_holds_every_photon_of_the_channel_and_the_hmm_writes_its_outputs(spc):
    """Binned with no setup and Ch0 ticked: one 10 ms bin per window up to the last photon."""
    import tttrlib

    data = tttrlib.TTTR(str(SPC), "SPC-130")
    routing = np.asarray(data.routing_channels)
    duration_s = float(data.macro_times[-1]) * data.header.macro_time_resolution
    m = IntensityTraceModel(selected=["routing_0"])
    assert m.window_ms == 10.0 and m.load(spc)
    assert m.labels == ["Ch0"]
    assert m.counts.shape[0] == math.floor(duration_s / 0.010) + 1  # 62.3 s: 6233 bins
    assert m.counts.sum(axis=0).tolist() == [float(np.sum(routing == 0))]
    m.n_states = 3
    m.run_hmm()
    assert len(m.states) == m.counts.shape[0] and set(np.unique(m.states)) == {0, 1, 2}
    np.testing.assert_allclose(np.asarray(m.transmat).sum(axis=1), 1.0, atol=1e-9)
    base = m.export()
    assert base.name == "BH_SPC132_HMM#3_10ms"  # <stem>_HMM#<states>_<window>ms
    written = sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file())
    assert written == sorted(
        [f"bst/BH_SPC132_state_{i}.bst" for i in range(3)]
        + ["hist/BH_SPC132_hist_Ch0.csv", "hist/BH_SPC132_hist_sum.csv"]
        + ["traces/BH_SPC132_state_traj.csv", "traces/BH_SPC132_traces.csv"]
    )


def test_without_a_setup_every_channel_the_file_uses_is_offered(spc):
    m = IntensityTraceModel()
    m.load(spc)
    assert m.choices() == [
        "routing_0",
        "routing_1",
        "routing_8",
        "routing_9",
    ]  # the routing channels the file uses, 8 and 9 included
    assert m.labels == ["Ch0", "Ch1", "Ch8", "Ch9"]


# ---- real input -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", SIZES, ids=lambda s: f"{s[0]}x{s[1]}")
def test_example_hmm_and_results_by_pointer_and_keyboard(size):
    ui = Ui(make_app(), size)
    m = ui.app.model
    ui.click("load_example")
    ui.settle()
    assert m.labels == ["Ch0", "Ch1"] and m.window_ms == 2.0
    ui.type_into("window_ms", "5")
    ui.settle()
    assert m.window_ms == 5.0 and m.counts.shape[0] == 4001  # 20 s in 5 ms bins
    ui.click("det.routing_1")
    ui.settle()
    assert m.labels == ["Ch0"]
    ui.click("det.routing_1")
    ui.settle()
    assert m.labels == ["Ch0", "Ch1"]
    ui.type_into("n_bins", "60")
    assert m.n_bins == 60
    ui.click("tab_HMM")
    ui.type_into("n_states", "2")
    ui.click("request_hmm")
    ui.settle()
    assert m.states is not None and len(np.unique(m.states)) == 2
    assert ui.shown("Written to intensity_trace_demo_HMM#2_5ms/")
    fret = sorted(float(np.mean(v)) for v in m.fret_by_state().values())
    assert fret[0] == pytest.approx(0.3, abs=0.05) and fret[1] == pytest.approx(0.7, abs=0.05)
    for button, result in (
        ("request_dwell", "Dwell Times"),
        ("request_matrix", "HMM Matrix"),
        ("request_fret", "FRET Distributions"),
    ):
        ui.click(button)
        assert ui.app.result == result
    ui.click("result.Dwell Times")
    assert ui.shown("Save Histograms and Fits") and ui.shown("τ =")
    ui.app.close()


@pytest.mark.slow  # scans 15 HMM state counts over the whole example trace: about 200 s, over the 120 s default timeout
# The 1-15 state BIC scan is CPU-bound and waited for within 300 s: on the gate box at load 49
# (2026-10-26) it ran past that. Wall-clock dependent, so it runs with the serial timing tests.
@pytest.mark.timing
def test_bic_elbow_and_the_save_dialogs(tmp_path):
    ui = Ui(make_app())
    ui.click("load_example")
    ui.settle()
    ui.click("tab_HMM")
    ui.click("request_bic")
    ui.settle(600)
    assert len(ui.app.bics) == 15 and ui.app.result == "BIC Elbow"
    ui.app.model.n_states = 2
    ui.click("request_hmm")
    ui.settle()
    ui.click("tab_Processing")
    ui.click("request_save_traces")
    assert ui.app.dialog is not None
    ui.app.dialog.enter(str(tmp_path))
    ui.draw(2)
    ui.press_text("Save")
    rows = np.loadtxt(tmp_path / "traces.csv", delimiter=",", skiprows=1)
    assert rows.shape == (ui.app.model.counts.shape[0], 4)  # time, Ch0, Ch1, state
    ui.click("result.Dwell Times")
    ui.press_text("Save Histograms and Fits")
    ui.app.dialog.enter(str(tmp_path))
    ui.draw(2)
    ui.press_text("Save")
    text = (tmp_path / "dwell_times.csv").read_text()
    assert text.startswith("State,BinCenter,Count") and ",tau," in text
    ui.app.close()


def _no_input_dialog(monkeypatch):
    """The input comes from the workspace: any dialog but a save dialog fails the test."""
    from chisurf.plugins.tttr.intensity_trace.gui import app as app_module

    real = app_module.FileDialog

    def guarded(title, mode="open", **kwargs):
        assert mode == "save", f"an input dialog opened: {title!r}"
        return real(title, mode=mode, **kwargs)

    monkeypatch.setattr(app_module, "FileDialog", guarded)


def test_the_input_is_picked_from_the_workspace_and_the_traces_go_back(spc, tmp_path, monkeypatch):
    from chisurf.core.api import dataset_container, dataset_objects
    from chisurf.core.plugin.workspace_input import register_result

    held = dataset_container()
    before = list(held)  # restored at the end: the session list is process-wide
    _no_input_dialog(monkeypatch)
    ui = Ui(make_app())
    assert not hasattr(ui.app, "on_files_dropped") and "request_load" not in ui.app.item_rects
    assert ui.shown("The workspace has no photons yet: drop the files on the ChiSurf window")
    photons = register_result(str(spc), kind="photons")  # what the shell's drop does
    ui.draw(2)
    assert ui.shown("Click a row to work on it.")
    ui.press_text(spc.name)  # the row of the Input section
    ui.settle()
    assert ui.app.model.labels == ["Ch0", "Ch1", "Ch8", "Ch9"]
    assert ui.app.source_uid == photons.unique_identifier and ui.shown(f"Using {spc.name}")
    ui.app.save_traces(str(tmp_path / "traces.csv"))
    traces = [
        d for d in dataset_objects() if getattr(d, "result_of", "") == photons.unique_identifier
    ]
    assert [(d.name, d.data_kind) for d in traces] == [("traces.csv", "trace")]
    ui.app.close()
    held[:] = before


def test_setup_choice(spc, monkeypatch):
    _no_input_dialog(monkeypatch)
    ui = Ui(make_app())
    ui.app.open_file(str(spc))
    ui.settle()
    assert ui.app.model.labels == ["Ch0", "Ch1", "Ch8", "Ch9"]
    # a detector setup: green = 0, 8; red = 1, 9
    setup = {
        "detectors": {
            "green": {"chs": [0, 8], "micro_time_ranges": []},
            "red": {"chs": [1, 9], "micro_time_ranges": []},
        }
    }
    ui.app.setups = {"setups": {"Bench": setup}}
    ui.click("setup_name")
    ui.press_text("Bench")
    ui.settle()
    assert ui.app.model.labels == ["green", "red"] and ui.shown("green")
    totals = ui.app.model.counts.sum(axis=0)
    assert totals[0] > 0 and totals[1] > 0
    ui.app.close()


def test_edit_setups_opens_the_shared_detector_editor_and_a_change_rebins(spc):
    ui = Ui(make_app())
    ui.app.open_file(str(spc))
    ui.settle()
    ui.click("request_edit_setup")
    assert ui.app.docks.selected["results"] == "setup"
    assert ui.shown("PIE windows") or ui.shown("Detectors")  # the shared editor is drawn
    setup = {
        "detectors": {
            "green": {"chs": [0, 8], "micro_time_ranges": []},
            "red": {"chs": [1, 9], "micro_time_ranges": []},
        }
    }
    ui.app.setup_edited(setup)  # what the editor calls on every change
    ui.settle()
    assert ui.app.model.labels == ["green", "red"]
    assert ui.app.setup_name == "Edited setup" and ui.shown("Edited setup")
    ui.click("tab_HMM")
    ui.app.model.states = np.zeros(ui.app.model.counts.shape[0], dtype=int)
    ui.click("request_dwell")
    assert ui.app.docks.selected["results"] == "results"  # a result brings the results tab back
    ui.app.close()


def test_help_and_the_tour_waits_for_the_user():
    ui = Ui(make_app())
    ui.click("help")
    assert ui.app.help.open
    # emtk 9753aeb: the help window closes via its title-bar glyph (drawn last).
    ui.press_text("×", nth=-1)
    ui.click("guide")
    tour = ui.app.tour
    assert tour.active and len(tour.steps) >= 5
    ui.press_text("Next ►")
    assert tour.awaiting
    ui.click("load_example")
    ui.settle()
    assert not tour.awaiting
    ui.app.close()


def test_the_native_app_loads_without_qt():
    import subprocess

    code = (
        "import sys; import chisurf.plugins.tttr.intensity_trace.gui.app; "
        "print(any(m.split('.')[0] in ('qtpy', 'PyQt5') for m in sys.modules))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=REPO,
        env={**__import__("os").environ},
    ).stdout.strip()
    assert out == "False"
