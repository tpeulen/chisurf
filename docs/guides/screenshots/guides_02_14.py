"""Screenshot grabs for guides 02, 03, 04, 05, 08, 12, 13, 14 (make_screenshots.py style).

Run as::

    CHISURF_SETTINGS_DIR=<scratch> \
    PYTHONPATH="modules/mmfdb/src:modules/chinet:." \
    python docs/guides/screenshots/guides_02_14.py

Two things these grabs must not do to a real installation:

* **write beside the bundled data** — Burst Selection, Burst Fusion and BVA all
  write their output folders next to the files they read, so every grab works
  on a temporary copy of the test data;
* **write a detector setup into the user's settings** — Burst Selection and BVA
  read the setup from the settings store, so ``_bh_setup()`` refuses to run
  unless ``CHISURF_SETTINGS_DIR`` points somewhere explicit.
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys
import tempfile

os.environ.setdefault("MPLBACKEND", "Agg")


import chisurf.core.settings  # noqa: E402,F401

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import program_window  # noqa: E402,F401  (fonts, theme and painters of the program's window)

FIG = pathlib.Path(__file__).resolve().parents[1] / "figures"
if "SHOTS_FIG" in os.environ:
    FIG = pathlib.Path(os.environ["SHOTS_FIG"])
FIG.mkdir(exist_ok=True)
_SPC_FILE = pathlib.Path("test") / "data" / "tttr" / "BH" / "132" / "BH_SPC132.spc"
_SM_DNA = pathlib.Path("chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna")
_BH_SETUP = "BH SPC-132"


def _sm_dna_copy() -> pathlib.Path:
    """A throw-away copy of the ten SPC-132 dsDNA files (tools write beside them)."""
    work = pathlib.Path(tempfile.mkdtemp(prefix="sm_dna_"))
    for spc in sorted(_SM_DNA.glob("m00*.spc")):
        shutil.copy(spc, work)
    shutil.copytree(_SM_DNA / "burstwise_All 0.1000#15", work / "burstwise_All 0.1000#15")
    return work


def _bh_setup() -> None:
    """Write the SPC-132 detector setup (green 0/8, red 1/9) into the settings store.

    """
    if not os.environ.get("CHISURF_SETTINGS_DIR"):
        raise RuntimeError("set CHISURF_SETTINGS_DIR to a scratch dir: this writes a setup")
    from chisurf.core.data_io.detector_setups import DETECTOR_SETUPS_FILE

    def det(chs):
        return {"chs": chs, "micro_time_ranges": [[0, 4096]], "g_factor": 1.0, "l1": 0.0, "l2": 0.0}

    setup = {
        "setup_name": _BH_SETUP,
        "windows": {"prompt": [0, 4096]},
        "detectors": {"green": det([0, 8]), "red": det([1, 9])},
        "tttr_reading": {"file_type": "SPC-130", "micro_time_binning": 1},
    }
    DETECTOR_SETUPS_FILE.parent.mkdir(parents=True, exist_ok=True)
    DETECTOR_SETUPS_FILE.write_text(json.dumps({"setups": {_BH_SETUP: setup}, "last_used": _BH_SETUP}))


# ── guide 13: burst identification ──────────────────────────────────────


def _grab_13_burst_selection(work: pathlib.Path | None = None, grab: bool = True) -> pathlib.Path:
    """Burst Selection (emtk app) on the ten SPC-132 dsDNA files, searched; returns the burst folder."""
    from emtk.testing import Driver

    from emtk_shot import app_from, hand_over, render, wait

    _bh_setup()
    work = work or _sm_dna_copy()
    app = app_from("burst_selection")
    app.apply_setup({}, _BH_SETUP)  # the setup _bh_setup() just stored
    driver = Driver(app, (1600, 1000))
    driver.frame(3)
    hand_over(app, "burst_selection", *sorted(work.glob("m00*.spc")))
    app.model.select_file(0)
    assert app.run(force=True), app.model.status_text
    wait(driver, lambda: not app.job.busy, timeout=400)
    meta = app.model.result["metadata"]
    print("burst selection:", {k: meta[k] for k in ("n_files", "n_bursts", "n_photons", "n_selected")})
    app.model.window_start_s, app.model.window_length_s = 0.0, 10.0
    app.model.load_diagnostics()
    if grab:
        app.docks.focus("settings")
        app.docks.focus("dt")
        render(app, "13_burst_selection_filter.png", size=(1600, 1000), driver=driver)
        app.docks.focus("trace")
        render(app, "13_burst_selection_mcs.png", size=(1600, 1000), driver=driver)
    folder = pathlib.Path(app.model.result["output_paths"]["output_folder"])
    app.close()
    return folder


# ── guide 08: BVA ───────────────────────────────────────────────────────


def _grab_08_bva_tool(work: pathlib.Path | None = None) -> None:
    """BVA (native app) on a burst run of m000.pto, picked from the workspace as after a drop."""
    from emtk.testing import Driver

    from chisurf.core.plugin.workspace_input import register_result
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from emtk_shot import FIG, app_from, wait

    _bh_setup()
    work = work or _sm_dna_copy()
    # a relative path: the window prints the run's path, and a temporary folder says nothing
    here = pathlib.Path.cwd()
    os.chdir(work)
    bursts = read_bur_file(sorted(pathlib.Path("burstwise_All 0.1000#15/bi4_bur").glob("m000*.bur"))[0])
    container = write_container(pathlib.Path("m000.spc"), bursts, parameters={}, run="All 0.1000#15")
    (_, photons), (_, run) = container_entries(container)
    stream = register_result(photons, kind="photons")
    register_result(run, kind="bursts", result_of=stream.unique_identifier)
    app = app_from("burst_bva")
    driver = Driver(app, (1300, 820))
    driver.frame(3)
    app.controller.set_folder(str(run))
    app.controller.run(force=True)
    wait(driver, lambda: not app.controller.running and "Done" in app.model.status_text, timeout=600)
    driver.hover((12.0, 800.0))
    driver.frame(2)
    driver.screenshot(FIG / "08_bva_tool.png")
    print("wrote 08_bva_tool.png:", app.model.status_text, flush=True)
    app.close()
    os.chdir(here)


# ── guide 02: RASP ──────────────────────────────────────────────────────


def _grab_02_rasp_p_same(work: pathlib.Path | None = None) -> None:
    """Burst Fusion's P_same curve over the bundled ten-file burst folder."""
    try:
        from screenshots.emtk_shot import app_from, render
    except ImportError:  # run standalone from this folder
        from emtk_shot import app_from, render

    work = work or _sm_dna_copy()
    app = app_from("burst_fusion")
    app.set_folder(str(work / "burstwise_All 0.1000#15"))
    app.model.threshold = 0.5
    app.model.analyze()  # estimate + preview only; writing needs a reading manifest
    render(app, "02_rasp_p_same.png", size=(1250, 800))
    app.close()


# ── guide 03: polymer distance distributions ────────────────────────────


# ── guide 04: PCH / FIDA ────────────────────────────────────────────────


def _grab_04_pch_tool() -> None:
    """The PCH app with the histogram of BH_SPC132 (green, 50 us bins) computed."""
    try:
        from screenshots.emtk_shot import app_from, render, wait
    except ImportError:  # run standalone from this folder
        from emtk_shot import app_from, render, wait

    from chisurf.plugins.pch.gui.app import receive_file
    from chisurf.plugins.tttr.workspace_io import example_into_workspace

    app = app_from("pch")
    model = app.model
    model.channels = "0,8"
    model.bin_time_us = 50.0
    from emtk.testing import Driver

    driver = Driver(app, (1400, 850))
    driver.frame(2)
    # through the workspace, as a dropped file: the Data table of the window lists it
    example_into_workspace(_SPC_FILE.resolve(), receive_file, app, key="file")
    wait(driver, lambda: bool(model.filename) and not app.job.busy)
    app.job.start("compute_now")
    wait(driver, lambda: not app.job.busy and model.result is not None)
    print("PCH:", model.status_line())
    render(app, "04_pch_tool.png", size=(1400, 850), driver=driver)


# ── guide 05: Enderlein MDF ─────────────────────────────────────────────


# ── guide 12: TTTR files ────────────────────────────────────────────────


def _grab_12_tttr_to_pto() -> None:
    """TTTR <-> .pto (native app): three split SPC files packed into one .pto, then unpacked."""
    from emtk.testing import Driver

    from emtk_shot import app_from, hand_over, wait

    work = pathlib.Path(tempfile.mkdtemp(prefix="pto_"))
    for i in range(3):
        shutil.copy(_SM_DNA / f"m00{i}.spc", work)
    app = app_from("tttr_to_pto")
    driver = Driver(app, (1000, 420))
    driver.frame(3)

    def idle():
        app.poll()
        return not app.job.running and not app.pending

    hand_over(app, "tttr_to_pto", *(work / f"m00{i}.spc" for i in range(3)))
    wait(driver, idle)
    hand_over(app, "tttr_to_pto", work / "m000.pto")
    wait(driver, idle)
    driver.hover((12.0, 408.0))
    driver.frame(2)
    driver.screenshot(FIG / "12_tttr_to_pto.png")
    for row in app.rows:
        print("row", row, flush=True)
    print("wrote 12_tttr_to_pto.png", flush=True)
    app.close()


# ── guide 14: E-S and correction factors ────────────────────────────────


def _grab_14_accurate_fret() -> None:
    """Accurate FRET (native app) on a simulated ALEX burst table with known factors, E-S tab.

    There is no ALEX/PIE measurement among the test data, so the populations are
    simulated (alpha 0.08, delta 0.06, gamma 0.65, beta 1.4).
    """
    from emtk_shot import FIG, accurate_fret_calibrated, show_tabs, simulated_alex_table

    table = simulated_alex_table(
        pathlib.Path(tempfile.mkdtemp(prefix="es_")) / "alex_bursts.csv",
        gamma=0.65, alpha=0.08, beta=1.4, delta=0.06,
    )
    app, driver = accurate_fret_calibrated(table, size=(1500, 900))
    show_tabs(driver, "Correction factors", "E–S populations")
    driver.screenshot(FIG / "14_accurate_fret.png")
    print("wrote 14_accurate_fret.png", flush=True)
    app.close()


def main(names=()):
    """Run the grabs of this file named in *names* (all when empty)."""
    import sys

    work = _sm_dna_copy()
    grabs = {
        "13": lambda: _grab_13_burst_selection(work),
        "08": lambda: _grab_08_bva_tool(work),
        "02": lambda: _grab_02_rasp_p_same(work),
        "04_pch": _grab_04_pch_tool,
        "12": _grab_12_tttr_to_pto,
        "14": _grab_14_accurate_fret,
    }
    for name, grab in grabs.items():
        if names and name not in names:
            continue
        try:
            grab()
        except Exception as exc:
            print(f"SKIP {name}: {type(exc).__name__}: {exc}")
        sys.stdout.flush()


if __name__ == "__main__":
    import sys

    main(tuple(sys.argv[1:]))
    os._exit(0)
