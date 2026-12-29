"""Pictures of single tools in one state each: the ones the scripts named after a guide do not draw.

Every function draws the picture of its name with the program's own window (see ``program_window``)
from data that ship with ChiSurf, from the example a tool makes itself, or from the shared folder of
photon files (``TTTRLIB_DATA``, default ``test/tttr-data``). Run from the repository root with a
scratch settings folder and name the pictures (none: all)::

    CHISURF_SETTINGS_DIR=$(mktemp -d) PYTHONPATH=docs/guides:. python docs/guides/screenshots/tool_windows.py audifier

Read the PNGs afterwards: a caption quotes numbers of its picture.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from emtk_shot import FIG, app_from, hand_over, park, render, wait  # noqa: E402
from program_window import crop, picture  # noqa: E402

REPO = HERE.parents[2]
#: ten files of a double-labelled DNA (Becker & Hickl SPC-132), with a burst table of the first one
SM_DNA = REPO / "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna"
#: the shared folder of photon files
PHOTONS = pathlib.Path(os.environ.get("TTTRLIB_DATA") or REPO / "test" / "tttr-data")
#: the detectors of those files: green 0/8, red 1/9 (acceptor excitation in the second half)
SPC_SETUP = {
    "windows": {"prompt": [0, 2048], "delayed": [2048, 4095]},
    "detectors": {
        "G|G": {"chs": [0, 8], "micro_time_ranges": [[0, 4095]]},
        "R|G": {"chs": [1, 9], "micro_time_ranges": [[0, 2047]]},
        "R|R": {"chs": [1, 9], "micro_time_ranges": [[2048, 4094]]},
    },
    "tttr_reading": {"file_type": "SPC-130", "micro_time_binning": 1},
}


def _folder() -> pathlib.Path:
    return pathlib.Path(tempfile.mkdtemp())


def _driver(app, size):
    from emtk.testing import Driver

    driver = Driver(app, size)
    driver.frame(3)
    return driver


def _measured_run() -> str:
    """The address of a run of 152 bursts in a container: ``m000.spc`` and its burst table."""
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.classify import container_entries
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts

    folder = _folder()
    photons = pathlib.Path(shutil.copy(SM_DNA / "m000.spc", folder))
    table = read_bur_file(SM_DNA / "burst_analysis_handoff" / "bi4_bur" / "m000.bur")
    container = write_container(
        photons,
        deinterleave_bursts(table),
        parameters={"run": 1},
        out_dir=folder,
        run="bursts#1",
        raw_data="sidecar",
    )
    return next(address for kind, address in container_entries(container) if kind == "bursts")


# -- bursts ------------------------------------------------------------------------------------------


def burst_2cde_native_primary_window() -> None:
    """Guide 1: FRET-2CDE of measured bursts with a 50 µs kernel."""
    app = app_from("burst_2cde")
    driver = _driver(app, (1100, 720))
    app.model.tau_us = 50.0
    hand_over(app, "burst_2cde", _measured_run(), kind="bursts")
    wait(driver, lambda: app.model.folder and not app.controller.running)
    if app.model.df is None:
        app.controller.run()
        wait(driver, lambda: not app.controller.running, timeout=300)
    print(app.model.status_text)
    render(app, "burst_2cde_native_primary_window.png", driver=driver)
    app.controller.close()


def burst_browser_native_columns() -> None:
    """Guide 28: the table of one file's bursts, scrolled to its last column."""
    app = app_from("burst_browser")
    driver = _driver(app, (1200, 800))
    hand_over(app, "burst_browser", _measured_run(), kind="bursts")
    wait(driver, lambda: (app.controller.poll(), not app.controller.running)[1])
    app.model.hist_column = "E"
    app.model.e_min, app.model.e_max = -0.059, 0.941
    app.model.refresh()
    driver.frame(3)
    for _ in range(60):
        driver.wheel(0.0, at=(700.0, 400.0), dx=-40.0)
    print(app.model.status_text())
    render(app, "burst_browser_native_columns.png", driver=driver)
    app.close()


def burst_gs_native_primary_window() -> None:
    """Guide 49: the simulated two states with all extras, on the *FRET states* tab."""
    app = app_from("burst_gs")
    driver = _driver(app, (900, 650))
    model = app.model
    model.use_simulation = True
    model.scan_transition_time = model.decode_states = model.cross_check_h2mm = True
    app.controller.run()
    wait(driver, lambda: (app.controller.poll(), not app.controller.running)[1], timeout=900)
    print(" ".join(model.results_text.split())[:900])
    driver.click("FRET states")
    render(app, "burst_gs_native_primary_window.png", driver=driver)
    app.close()


def burst_irf_bg_native_primary_window() -> None:
    """Guide 21: the IRF and the background of the tool's own example."""
    app = app_from("burst_irf_bg")
    driver = _driver(app, (1100, 720))
    driver.click("workspace_input_example")
    wait(driver, lambda: app.model.files, timeout=300)
    app.controller.run()
    wait(driver, lambda: not app.controller.running, timeout=300)
    render(app, "burst_irf_bg_native_primary_window.png", driver=driver)
    app.close()


def burst_native_selection_verified() -> None:
    """Guide 13: the bursts of two of the measured files."""
    folder = _folder()
    files = [shutil.copy(SM_DNA / name, folder) for name in ("m000.spc", "m001.spc")]
    app = app_from("burst_selection")
    app.apply_setup(SPC_SETUP, "BH SPC-130 dsDNA")
    driver = _driver(app, (1200, 800))
    hand_over(app, "burst_selection", *files)
    app.model.select_file(0)
    assert app.run(force=True), app.model.status_text
    wait(driver, lambda: not app.job.busy, timeout=400)
    app.model.window_length_s = 0.0  # the whole file, so the histogram has all of its bursts
    app.model.load_diagnostics()
    app.model.hist_feature = "Proximity Ratio"
    print(app.model.status_text)
    render(app, "burst_native_selection_verified.png", driver=driver)
    app.close()


def accurate_fret_native_identification() -> None:
    """Guide 41: a run without a donor-only or acceptor-only population."""
    app = app_from("accurate_fret")
    driver = _driver(app, (1100, 720))
    hand_over(app, "accurate_fret", _measured_run(), kind="bursts")
    driver.frame(3)
    app.controller.run()
    wait(driver, lambda: (app.controller.poll(), not app.controller.running)[1], timeout=600)
    print(app.model.results_text)
    render(app, "accurate_fret_native_identification.png", driver=driver)
    app.close()


def mfd_prepare_native_primary_window() -> None:
    """Guide 85: MFD Prepare on the one-file folder."""
    from chisurf.plugins.burst.mfd_prepare.gui.app import receive_bursts

    folder = _folder() / "bh_spc132_sm_dna"
    folder.mkdir()
    shutil.copy(SM_DNA / "m000.spc", folder)
    shutil.copytree(SM_DNA / "burst_analysis_handoff", folder / "burst_analysis_handoff")
    app = app_from("mfd_prepare")
    driver = _driver(app, (1100, 720))
    receive_bursts(app, {"folder": str(folder / "burst_analysis_handoff")})
    driver.frame(3)
    app.start_prepare()
    wait(driver, lambda: not app.job.busy, timeout=600)
    print(app.panel.status_line)
    render(app, "mfd_prepare_native_primary_window.png", driver=driver)
    app.close()


# -- photons -----------------------------------------------------------------------------------------


def _audifier():
    app = app_from("tttr_audifier")
    driver = _driver(app, (1200, 800))
    app.load(str(PHOTONS / "bh" / "bh_spc132.spc"))
    wait(driver, lambda: app.source_data is not None and not app.job.running)
    app.compute_waterfall()
    wait(driver, lambda: not app.job.running)
    return app, driver


def audifier_waterfall() -> None:
    """Guide 94: the micro-time waterfall of a measurement."""
    app, driver = _audifier()
    app.docks.focus("waterfall_parameters")
    render(app, "94_audifier_waterfall.png", driver=driver)
    app.close()


def audifier_native_window() -> None:
    """Guide 94: the same file with the detectors in front, after the sound was made."""
    app, driver = _audifier()
    app.render_audio()
    wait(driver, lambda: not app.job.running, timeout=300)
    app.docks.focus("setup")
    render(app, "audifier_native_window.png", driver=driver)
    app.close()


def excitation_windows_donor_only() -> None:
    """Guide 115: the demo without its acceptor pulse."""
    from chisurf.core.fluorescence.simulation.pie_demo import make_demo, wrong_setup
    from chisurf.plugins.core.excitation_windows.gui.app import make_app

    app = make_app(setup=wrong_setup())
    app.setup_text = "Setup: SPC-130 setup (50 ps, prompt 0–2048, delayed 2048–4095)"
    app.review.set_measurement(str(make_demo(_folder(), donor_only=True)))
    app.review.poll(wait=True)
    picture(app, FIG / "115_excitation_windows_donor_only.png", size=(860, 900), frames=4)


#: the pictures, by the name of the function that draws them
SHOTS = {
    name: shot
    for name, shot in list(globals().items())
    if callable(shot) and getattr(shot, "__module__", "") == __name__ and not name.startswith("_")
}

if __name__ == "__main__":
    for shot in sys.argv[1:] or SHOTS:
        SHOTS[shot]()
