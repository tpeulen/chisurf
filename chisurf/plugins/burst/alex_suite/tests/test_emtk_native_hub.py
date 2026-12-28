"""The native ALEX Suite hub (card AS4): the simple workflow walked with real input.

Two walks. On the simulated µs-ALEX measurement of :mod:`..demo` (written into a temporary folder by the files
step's own Load example button), Next presses alone take it from the files to an E–S histogram: the alternation
step converts on arrival, the burst search runs on the converted container with the detected setup, the background
is estimated, Accurate FRET calibrates, and ndX shows E against S. On copies of the in-repository BH SPC-132 PIE files
the alternation step leaves the data alone and the burst search finds the 198 bursts the standalone Burst Search
finds on these files (``burst_selection/tests``).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.core.formats.address import canonical_address
from chisurf.plugins.emtk_test_input import Driver

PLUGIN = Path(__file__).parents[1]
GUI = PLUGIN / "gui"
PIE = PLUGIN.parent / "burst_selection" / "tests" / "data" / "bh_spc132_sm_dna"
PROBE = {
    "detectors": {
        "G|G": {"chs": [0, 1], "micro_time_ranges": []},
        "R|G": {"chs": [8, 9], "micro_time_ranges": []},
    },
    "windows": {},
    "tttr_reading": {"file_type": "SPC-130"},
}


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for key in ("CHISURF_SETTINGS_DIR", "MMFDB_SETTINGS_DIR", "NDXPLORER_SETTINGS_DIR"):
        (tmp_path / key).mkdir()
        monkeypatch.setenv(key, str(tmp_path / key))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    return tmp_path


@pytest.fixture
def hub(settings):
    from chisurf.plugins.burst.alex_suite.gui.native import create_app

    app = create_app()
    app.set_advanced(True)  # the step-by-step walk (Simple: test_simple_mode.py)
    yield app
    app.close()


def settle(drv, timeout=240.0) -> None:
    """Draw until no step is busy and no Next is pending."""
    end = time.monotonic() + timeout
    drv.draw(2)
    while (drv.app._busy() or drv.app._pending_next) and time.monotonic() < end:
        time.sleep(0.05)
        drv.draw(1)
    drv.draw(2)


def press_next(drv) -> None:
    drv.click(drv.app.item_rects["next"])
    settle(drv)


def walk_to(drv, role, presses=8) -> None:
    """Press Next until *role* is open."""
    for _ in range(presses):
        if drv.app.selected == role:
            return
        press_next(drv)
    assert drv.app.selected == role


def wait_for(drv, condition, timeout=60.0) -> None:
    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        time.sleep(0.05)
        drv.draw(1)
    drv.draw(2)


def test_the_rail_is_the_pipeline_then_the_side_tools():
    """Burst Analysis's steps, picked by role, with the alternation in front of the search.

    Seven numbered steps (Setup first, then Files); BVA, 2CDE and SVA are background sub-steps of
    the search and Fusion an optional one, as in Burst Analysis. No Burst MLE / H2MM / IRF step
    (the µs-ALEX micro time is a phase, not a lifetime), and no ALEX-Suite CSV export step (the
    pipeline stores the analysis in the ``.pto`` container; ``csc alex-suite export-legacy``).
    """
    from chisurf.emtk.tool_hub import number_steps
    from chisurf.plugins.burst.alex_suite.gui.native import STEPS
    from chisurf.plugins.burst.burst_analysis.gui import native as burst

    native = [p["role"] for p in STEPS if not p.get("separator")]
    assert native == [
        "setup",
        "data",
        "results",
        "alternation",
        "selection",
        "fusion",
        "variance",
        "two_cde",
        "accurate_fret",
        "es",
        "cleanup",
        "browser",
        "background",
        "titration",
    ]
    assert not {"mle", "h2mm", "irf_bg", "more", "legacy_export"} & set(native)
    numbered = [
        p["name"]
        for p in number_steps([dict(p) for p in STEPS])
        if p["name"][:1].isdigit() and "." not in p["name"].split()[0][:-1]
    ]
    assert [int(n.split(".")[0]) for n in numbered] == list(range(1, 8))
    assert numbered[0] == "1. Setup" and numbered[1] == "2. Files"
    optional = {p["role"] for p in STEPS if p.get("optional")}
    assert optional == {"alternation", "titration", "fusion"}
    assert "(optional)" in next(p["name"] for p in STEPS if p.get("role") == "alternation")
    # the steps both pipelines share are Burst Analysis's own definitions, not copies
    shared = {p["role"]: p for p in burst.STEPS if p.get("role")}
    for panel in STEPS:
        if panel.get("role") in shared and panel.get("plugin"):
            assert panel["plugin"] == shared[panel["role"]]["plugin"]


def test_every_step_opens_and_draws_empty(hub):
    drv = Driver(hub, (1200, 800))
    for panel in hub.tools:
        hub.select(panel["role"])
        drv.draw(2)
        assert hub.errors.get(panel["role"]) is None, (panel["role"], hub.errors.get(panel["role"]))
        assert hub.child is not None
    Driver(hub, (800, 600)).draw(2)


def test_next_alone_takes_the_demo_from_files_to_an_es_histogram(hub, settings):
    drv = Driver(hub, (1200, 800))
    drv.draw(3)
    assert hub.selected == "setup"
    assert "Pick your setup" in hub.status

    press_next(drv)  # 1. Setup -> 2. Files (nothing to run)
    assert hub.selected == "data"
    data = hub.children["data"]
    drv.click(hub._target_rect("load_example"))  # the files step's own Load example button
    drv.draw(2)
    demo = [Path(p) for p in hub.context.raw_files]
    assert [p.name for p in demo] == ["alex_demo.spc"]

    press_next(drv)  # -> 3. Alternation, which converts on arrival (Next waited for it)
    assert hub.selected == "alternation"
    alternation = hub.children["alternation"].model
    wait_for(drv, lambda: not alternation.running)
    assert alternation.decision == "convert"
    assert alternation.period == 8000, alternation.status_text  # the planted 100 µs alternation
    assert (alternation.donor_text, alternation.acceptor_text) == ("0", "1")
    assert 0 <= alternation.windows["green"][0] < alternation.windows["green"][1] <= 3900
    assert 4000 <= alternation.windows["red"][0] < alternation.windows["red"][1] <= 7900
    assert alternation.phase_hist["donor"].sum() > 0
    ctx = hub.context
    assert ctx.setup_name == "ALEX Suite (auto)"
    assert [p.suffix for p in ctx.raw_files] == [".pto"], (
        "the later steps analyse the converted container"
    )
    assert ctx.channel_settings["windows"] == {
        "prompt": alternation.windows["green"],
        "delayed": alternation.windows["red"],
    }
    assert data.model.paths() == demo, "the files step keeps the measurement the user chose"

    press_next(drv)  # -> 4. Burst search (holds the container and the ALEX setup)
    assert hub.selected == "selection"
    selection = hub.children["selection"]
    assert [p.name for p in selection.model.files] == ["alex_demo_alex.pto"]
    assert selection.model.setup_name == "ALEX Suite (auto)"
    assert list(selection.model.detectors) == ["G|G", "R|G", "R|R"]

    press_next(
        drv
    )  # Next runs the search, waits, then opens 4.1 Fusion (Advanced shows the sub-steps)
    assert selection.model.n_bursts > 300, selection.model.status_text
    assert hub.selected == "fusion"
    walk_to(drv, "accurate_fret")  # Fusion (optional), burst variance, 2CDE: each runs on Next
    variance = hub.children["variance"].model
    assert variance.result is not None and "sva" in variance.result, variance.status_text
    assert hub.selected == "accurate_fret"
    assert (
        ctx.burst_folder is not None and ctx.burst_folder.parent.suffix == ".pto"
    )  # the run in it
    background = hub.children["background"]  # estimated by itself once the bursts are there
    wait_for(drv, lambda: bool(background.model.diagnostics))
    assert [Path(p).name for p in background.model.files] == ["alex_demo_alex.pto"]
    assert background.model.diagnostics, "estimated when the bursts arrived"
    fret = hub.children["accurate_fret"]
    wait_for(drv, lambda: not fret.controller.running)
    assert "sliding_window" in fret.model.filename
    assert fret.model.column_i_dd.startswith("S prompt G|G")
    assert fret.model.column_i_aa.startswith("S delayed R|R")

    press_next(drv)  # Next calibrates, then opens 6. E–S histogram
    assert fret.model.result is not None, fret.controller.status
    assert hub.selected == "es"
    es = hub.children["es"]
    wait_for(drv, lambda: es.model.has_data)
    assert es.model.has_data, es.model.error
    drv.draw(3)
    assert "FRET efficiency" in es.model.x.name and "Stoichiometry" in es.model.y.name
    assert es.model.source.size > 300

    press_next(drv)  # -> 7. Burst cleanup, holding the run and the ALEX setup
    assert hub.selected == "cleanup"
    cleanup = hub.children["cleanup"]
    assert cleanup.model.run_path == canonical_address(ctx.burst_folder)
    assert cleanup.model.setup.get("setup_name") == "ALEX Suite (auto)"
    press_next(
        drv
    )  # Next cleans up (SVA computed and stored when it did not run), stays on the cleanup
    assert cleanup.model.result is not None, cleanup.model.status_text
    assert 0.5 < cleanup.model.result.kept_of_selected <= 1.0
    from chisurf.core.fluorescence.burst import variance as burst_variance
    from chisurf.core.fluorescence.burst.cleanup import read_cleanup_mask

    assert read_cleanup_mask(str(ctx.burst_folder)).sum() == cleanup.model.result.keep.sum()
    assert burst_variance.column("sva", "classes") in burst_variance.read(
        "sva", str(ctx.burst_folder)
    )
    assert hub.finish_ready()

    # the side tools read the same bursts; the old CSV export step is gone (pto e2e — the
    # converter command `csc alex-suite export-legacy` writes those files instead)
    hub.select("titration")
    drv.draw(2)
    assert len(hub.children["titration"].model.rows) == 1
    assert hub.children["titration"].model.gamma == pytest.approx(hub._calibration()["gamma"])
    assert "legacy_export" not in hub.children
    assert all(panel.get("role") != "legacy_export" for panel in hub.tools)
    hub.select("browser")
    settle(drv)
    assert hub.children["browser"].model.table is not None
    hub.select("variance")
    settle(drv)
    assert hub.errors.get("variance") is None


def test_a_second_conversion_keeps_the_bursts_or_lets_go_of_them(hub, settings):
    """**Detect alternation and convert** after a search wrote the container anew: the bursts were
    lost, the later steps still asked for them ("holds no burst table")."""
    from chisurf.plugins.burst.alex_suite import demo as example
    from chisurf.plugins.burst.alex_suite.api.convert import alex_to_pto
    from chisurf.plugins.core.formats.analysis_path import list_runs
    from chisurf.plugins.core.formats.pto import Measurement

    stream = example.make_demo(settings / "data")
    container = alex_to_pto(stream, alex_period=example.PERIOD)
    with Measurement.open(container, writable=True) as measurement:
        measurement.put_table(
            "search",
            {"photons": [60.0, 70.0]},
            artifact_kind="burst_table",
            operation_type="burst_selection",
            row_grain="burst",
            derived_from=measurement.instrument_uid,
        )
    [run] = list_runs(container)
    hub.adopt_alex_conversion({}, [container])
    hub.context.set_burst_folder(container / run)

    hub.adopt_alex_conversion({}, [alex_to_pto(stream, alex_period=example.PERIOD)])
    assert hub.context.burst_folder == container / run and hub.step_done("selection")
    assert list_runs(container) == [run], "the same alternation: nothing is lost"

    hub.adopt_alex_conversion({}, [alex_to_pto(stream, alex_period=example.PERIOD + 8)])
    assert hub.context.burst_folder is None and not hub.step_done("selection")
    assert "search the bursts again" in hub.status
    [aside] = container.parent.glob("*.stale-*.pto")
    assert list_runs(aside) == [run]


def test_pie_data_is_left_alone_and_searched_as_before(hub, settings):
    data = settings / "data"
    data.mkdir()
    for name in ("m000.spc", "m001.spc"):
        shutil.copy(PIE / name, data / name)
    from chisurf.plugins.burst.burst_selection.gui.model import save_setup

    save_setup("probe", PROBE)
    drv = Driver(hub, (1200, 800))
    drv.draw(3)
    hub.children["setup"].select_setup("probe")
    drv.draw(2)
    press_next(drv)
    from chisurf.plugins.burst.burst_analysis.gui.native import receive_photons

    # The Files step takes the photon streams from the workspace (Open in…, or its Input section).
    receive_photons(hub, {"files": [str(data / "m000.spc"), str(data / "m001.spc")]})
    drv.draw(2)
    press_next(drv)
    assert hub.selected == "alternation"
    alternation = hub.children["alternation"].model
    assert alternation.decision == "pie" and not alternation.converted
    assert "already has a micro-time" in alternation.status_text
    assert [p.name for p in hub.context.raw_files] == ["m000.spc", "m001.spc"]
    assert hub.context.setup_name == "probe"
    press_next(drv)
    press_next(drv)  # runs the search
    assert hub.children["selection"].model.n_bursts == 198
    assert hub.selected == "fusion"


def test_a_long_status_does_not_cover_back_and_next(hub):
    """A status wider than its room was one hovered item over the buttons: Next stopped taking clicks."""
    drv = Driver(hub, (1200, 800))
    drv.draw(3)
    hub.status = "Bursts for the later steps: " + "/very/long/path" * 30
    drv.draw(2)
    drv.click(hub.item_rects["next"])
    settle(drv)
    assert hub.selected == "data"
    assert hub.status.endswith("…") or len(hub.status) < 120


def test_bursts_found_ahead_ask_for_no_step_the_suite_has_not(hub):
    """The burst hub fits ahead of Next; without a Burst MLE step the status showed a ValueError."""
    from emtk.testing import Driver

    selection = hub.ensure_child("selection")
    selection.ahead_bursts = lambda: ("key", {"m.ptu": object()})
    hub.status = "Ready"
    Driver(hub, (1100, 720)).frame(2)
    assert "mle" not in hub.status and "Error" not in hub.status
    assert "mle" not in hub.children


def test_guide_steps_point_at_real_controls(hub):
    steps = json.loads((GUI / "guide.json").read_text(encoding="utf-8"))["steps"]
    drv = Driver(hub, (1200, 800))
    where = {"load_example": "data", "phase_plot": "alternation"}
    for step in steps:
        key = hub.tour._target_key(step.get("target"))
        if not key:
            continue
        hub.select(where.get(key, hub.selected))
        drv.draw(2)
        assert hub._target_rect(key), key
    assert sum(1 for s in steps if s.get("await")) >= 8, (
        "the tour waits for the user at the real buttons"
    )


def test_the_guide_waits_for_the_real_next_button(hub):
    drv = Driver(hub, (1200, 800))
    drv.draw(2)
    hub.tour.start()
    first = next(
        i for i, s in enumerate(hub.tour.steps) if hub.tour._target_key(s.get("target")) == "next"
    )
    hub.tour.step_idx = first
    hub.tour._step_used = False
    drv.draw(1)
    assert hub.tour.awaiting
    drv.click(hub.item_rects["next"])
    assert not hub.tour.awaiting


def test_alex_controls_have_tooltips(hub):
    sys.modules.pop("test", None)
    from test.gui.emtk_port_parity import emtk_inventory

    for role in ("setup", "data", "alternation", "titration", "variance", "cleanup"):
        hub.select(role)
        inventory = emtk_inventory(hub)
        assert inventory["controls_without_tooltip"] == [], role


def test_settings_round_trip(hub):
    drv = Driver(hub, (1200, 800))
    hub.select("titration")
    drv.draw(2)
    state = hub.export_settings()
    assert state["selected"] == "titration"
    from chisurf.plugins.burst.alex_suite.gui.native import create_app

    again = create_app()
    again.set_advanced(True)
    try:
        again.restore_settings(state)
        # without its files (the hub keeps settings, not data) the workflow starts at its first step
        assert again.selected == "setup"
        again.restore_settings(
            {**state, "workflow": {**state.get("workflow", {}), "raw_files": ["a.ptu"]}}
        )
        assert again.selected == "titration"
    finally:
        again.close()


def test_the_demo_is_deterministic_and_labelled():
    from chisurf.plugins.burst.alex_suite import demo

    t1, c1, k1 = demo.photon_stream()
    t2, c2, _k2 = demo.photon_stream()
    np.testing.assert_array_equal(t1, t2)
    np.testing.assert_array_equal(c1, c2)
    assert set(np.unique(c1)) == {demo.DONOR_CHANNEL, demo.ACCEPTOR_CHANNEL}
    assert np.all(np.diff(t1.astype(np.int64)) >= 0)
    assert set(np.unique(k1)) == set(range(len(demo.SPECIES)))


def test_every_step_of_the_hub_opens_without_qt(settings):
    """Each child app the rail opens is made and drawn in an interpreter that forbids Qt."""
    repo = Path(__file__).resolve().parents[5]
    script = """
import importlib.abc, sys
class BlockQt(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'qtpy', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6'}:
            raise RuntimeError('Qt imported: ' + fullname)
sys.meta_path.insert(0, BlockQt())
from emtk.testing import RecordingPainter
from chisurf.plugins.burst.alex_suite.gui.native import create_app
hub = create_app()
for panel in hub.tools:
    hub.select(panel['role'])
    for _ in range(2):
        hub.draw(RecordingPainter(), 0, 0, 1200, 800)
    assert panel['role'] not in hub.errors, (panel['role'], hub.errors[panel['role']])
bad = sorted(m for m in sys.modules if m == 'chisurf.gui' or m.startswith('chisurf.gui.'))
assert not bad, 'chisurf.gui imported: ' + ', '.join(bad[:5])
hub.close()
print('QT-FREE OK')
"""
    env = dict(os.environ)
    done = subprocess.run(
        [sys.executable, "-c", script], cwd=repo, env=env, capture_output=True, text=True
    )
    assert done.returncode == 0 and "QT-FREE OK" in done.stdout, (done.stdout + done.stderr)[-3000:]


def test_manifest_opens_the_native_hub():
    manifest = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["entrypoints"]["emtk"] == "chisurf.plugins.burst.alex_suite.gui.native:make_app"


def test_the_setup_step_has_no_second_help_guide_or_way_on(hub):
    """The shared setup step drew Guide, Help and *Proceed to …* below the workflow's own; the way
    on is the workflow's *Next*."""
    drv = Driver(hub, (1200, 800))
    hub.set_advanced(True)
    hub.select("setup")
    strings = drv.draw(3).strings
    assert not [s for s in strings if s.startswith("Proceed to")]
    assert sum(s.endswith("  Help") for s in strings) == 1
    assert sum(s.endswith("  Guide") for s in strings) == 1
    assert "Next" in strings


def test_the_tour_names_the_example_button_by_its_caption(hub):
    """The tour, the step description and the status line said **Demo**; the button reads *Load example*."""
    import json
    import re

    from chisurf.plugins.burst.alex_suite.gui import native

    drv = Driver(hub, (1200, 800))
    hub.select("data")
    painter = drv.draw(3)
    rect = hub._target_rect("load_example")
    assert rect is not None
    x, y, w, h = rect
    inside = [t[5] for t in painter.texts if x - 1 <= t[0] <= x + w and y - 1 <= t[1] <= y + h]
    assert any("Load example" in c for c in inside), inside
    steps = json.loads((Path(native.__file__).parent / "guide.json").read_text())["steps"]
    step = next(s for s in steps if (s.get("target") or {}).get("name") == "load_example")
    named = re.findall(r"<b>([^<]+)</b>", step["await"]["hint"])
    assert named == ["Load example"]
    assert "Demo" not in hub.panel.get("description", "") and "Demo" not in hub.status
