"""Pictures of single tools in one state each: the ones the scripts named after a guide do not draw.

Every function draws the picture of its name with the program's own window (see ``program_window``)
from data that ship with ChiSurf, from the example a tool makes itself, or from the shared folder of
photon files (``TTTRLIB_DATA``, default ``test/tttr-data``). Run from the repository root with a
scratch settings folder and name the pictures (none: all)::

    CHISURF_SETTINGS_DIR=$(mktemp -d) PYTHONPATH=docs/guides:. python docs/guides/screenshots/tool_windows.py audifier

Read the PNGs afterwards: a caption quotes numbers of its picture.
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time

import numpy as np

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

#: three detectors for the editor's pictures, on the routing channels of the BH SPC-132 test file
DETECTOR_SETUP = {
    "windows": {"prompt": [0, 2048], "delayed": [2048, 4095]},
    "detectors": {
        "G|G": {
            "chs": [8, 0, 3],
            "micro_time_ranges": [[0, 4095]],
            "g_factor": 1.0,
            "l1": 0.0,
            "l2": 0.0,
            "g_factor_channels": [850, 1850],
        },
        "R|G": {
            "chs": [9, 1, 2],
            "micro_time_ranges": [[0, 2048]],
            "g_factor": 1.0,
            "l1": 0.0,
            "l2": 0.0,
        },
        "R|R": {
            "chs": [9, 1, 2],
            "micro_time_ranges": [[2048, 4095]],
            "g_factor": 1.0,
            "l1": 0.0,
            "l2": 0.0,
        },
    },
    "tttr_reading": {
        "file_type": "SPC-130",
        "macro_time_resolution": 13.5,
        "micro_time_resolution": 3.3,
        "micro_time_binning": 2,
    },
    "channel_shifts": {"0": 2},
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
    app.editor.model.data.setdefault("tttr_reading", {})["file_type"] = "SPC-130"
    app.load(str(shutil.copy(PHOTONS / "bh" / "bh_spc132.spc", _folder())))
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


# -- images ------------------------------------------------------------------------------------------


def _pixel_tool(plugin_id: str):
    """One of the pixel-by-pixel tools on a simulated scan; ``(app, driver)``.

    32 x 32 pixels in 12 frames, brighter towards the bottom and in the middle; the left half of the
    image decays with 1 ns, the right half with 3 ns.
    """
    from chisurf.plugins.microscopy.imaging_emtk.pixel_testing import flim_ptu

    app = app_from(plugin_id)
    driver = _driver(app, (1200, 800))
    hand_over(app, plugin_id, flim_ptu(_folder() / "flim.ptu"))
    wait(driver, lambda: not app.job.busy and not app.model.busy, timeout=600)
    driver.click("run")
    wait(driver, lambda: not app.job.busy and not app.model.busy, timeout=600)
    driver.frame(4)
    return app, driver


def _view(app, tab: str) -> None:
    app.model.view_tab = tab
    app.model.show_tab()


def intensity_tool() -> None:
    """Guide 24: the summed photons of a scan."""
    app, driver = _pixel_tool("img_pixel_intensity")
    render(app, "24_intensity_tool.png", driver=driver)
    app.close()


def micro_time_tool() -> None:
    """Guide 24: the mean arrival time of the same scan."""
    app, driver = _pixel_tool("img_pixel_micro_time")
    _view(app, "Mean micro-time (ns)")
    render(app, "24_micro_time_tool.png", driver=driver)
    app.close()


def phasor_tool() -> None:
    """Guide 24: the phasor plot of the same scan, an ellipse round the 1 ns half."""
    from chisurf.core.roi.roi import EllipseROI

    app, driver = _pixel_tool("img_pixel_phasor")
    app.model.cursors.add(EllipseROI(0.9, 0.38, 0.12, 0.10, name="Ellipse"))
    app.model.regions_changed()
    _view(app, "Phasor plot")
    driver.frame(3)
    driver.click("Analysis regions")
    render(app, "24_phasor_tool.png", driver=driver)
    app.close()


def psf_determination() -> None:
    """Guide 93: the example stack, all of its beads fitted."""
    app = app_from("psf_determination")
    driver = _driver(app, (1200, 800))
    app.load_example()
    app.start("detect_beads")
    wait(driver, lambda: not app.job.busy, timeout=300)
    beads = [tuple(round(float(v)) for v in point[1:3]) for point in app.model.detected_beads]
    app.bead_index = beads.index((20, 20))
    for step in ("fit_all", "fit_selected"):
        app.start(step)
        wait(driver, lambda: not app.job.busy, timeout=300)
    render(app, "psf_determination.png", driver=driver)


def clsm_generator() -> None:
    """Guide 98: the scan simulated from the example's lifetime maps."""
    app = app_from("clsm_generator")
    driver = _driver(app, (1200, 800))
    app.load_example()
    driver.frame(3)
    app.generate()
    wait(driver, lambda: not app.animating(), timeout=300)
    render(app, "98_clsm_generator.png", driver=driver)


def spot_finder_native_wide_counts() -> None:
    """Guide 84: the regions found in the example, before anything is written."""
    app = app_from("spot_finder")
    driver = _driver(app, (1100, 720))
    driver.click("load_example")
    wait(driver, lambda: app.model.files and not app.job.busy)
    app.start("preview")
    wait(driver, lambda: not app.job.busy, timeout=300)
    print(app.model.status_text)
    render(app, "spot_finder_native_wide_counts.png", driver=driver)


# -- decays ------------------------------------------------------------------------------------------


def microtime_shifter() -> None:
    """Guide 88: two detectors 400 bins apart, brought onto the target bin."""
    app = app_from("microtime_shifter")
    driver = _driver(app, (1200, 800))
    app.load_example()
    wait(driver, lambda: not app.animating(), timeout=120)
    app.auto_align()
    driver.frame(3)
    render(app, "88_microtime_shifter.png", driver=driver)
    app.close()


def _lltf_fit(app, driver) -> None:
    driver.frame(3)
    app.start()
    wait(driver, lambda: not app.animating(), timeout=600)
    driver.frame(3)
    driver.click("Results")
    print(app.model.status)


def lltf_vvvh() -> None:
    """Guide 76: the example's VV and VH decays fitted together, then r(t)."""
    app = app_from("lltf")
    driver = _driver(app, (1100, 720))
    driver.click("load_example")
    _lltf_fit(app, driver)
    render(app, "lltf_vvvh_results.png", driver=driver)
    driver.click("r(t)")
    render(app, "lltf_vvvh_rt.png", driver=driver)
    app.close()


def lltf_native_optimizer_warning() -> None:
    """Guide 76: the measured donor decay that ships with the tool, two lifetimes."""
    files = _folder() / "example"
    shutil.copytree(REPO / "chisurf/plugins/fluorescence_decay/lltf/example", files)
    app = app_from("lltf")
    driver = _driver(app, (1100, 720))
    model = app.model
    model.decay_file, model.irf_file = str(files / "5-44_D0.dat"), str(files / "IRF_D0.dat")
    model.config_file, model.output_dir = str(files / "config.yml"), str(files / "fit")
    model.n_lifetimes = 2
    _lltf_fit(app, driver)
    render(app, "lltf_native_optimizer_warning.png", driver=driver)
    app.close()


def maxent_native_amplitudes() -> None:
    """Guide 62: a measured donor-only decay with its measured response."""
    folder = _folder()
    data = REPO / "test" / "data" / "tcspc" / "EasyTau300"
    for name in ("215-268 D0.dat", "215-268 D0 irf.dat"):
        shutil.copy(data / name, folder)
    app = app_from("maxent_decay")
    driver = _driver(app, (1100, 720))
    app.model.load_file(str(folder / "215-268 D0.dat"))
    app.model.load_file(str(folder / "215-268 D0 irf.dat"), irf=True)
    settings = app.model.settings
    settings.tau_min, settings.tau_max, settings.tau_bins = 0.4, 8.0, 24
    settings.nu = 0.001
    driver.frame(2)
    driver.click("run")
    wait(driver, lambda: app.jobs.process is None, timeout=600)
    print(app.model.status)
    render(app, "maxent_native_amplitudes.png", driver=driver)
    app.close()


def fret_calculator() -> None:
    """Guide 107: the HeteroFRET fields and the two distributions."""
    app = app_from("fret_calculator")
    driver = _driver(app, (1100, 700))
    render(app, "107_fret_calculator.png", driver=driver)


# -- the program -------------------------------------------------------------------------------------


def about_application_details() -> None:
    """Guide 103: the *About* window."""
    app = app_from("about")
    render(app, "about_application_details.png", driver=_driver(app, (380, 420)))


def number_quest() -> None:
    """Guide 95: Number Quest in a round."""
    app = app_from("number_quest")
    render(app, "games_number_quest_header.png", driver=_driver(app, (560, 420)))


# -- acquisition: points and surveys of a simulated scanner -------------------------------------------


def _record(scan_done: bool = True):
    """The Record tool on the simulator's scan of single molecules; ``(app, model, driver)``."""
    from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel

    model = RecordModel(output_dir=_folder(), realtime=False)
    app = RecordApp(model)
    driver = _driver(app, (1500, 950))
    model.mode = "image"
    model.mode_changed()
    model.load_example()
    if model.laser is not None:
        model.laser.set_head(200, intensity_pct=100)
        model.laser.set_emission(True)
    driver.frame(2)
    if scan_done:
        assert model.start(), model.status_detail
        _record_until(driver, lambda: not model.running)
    _side_by_side(app, driver)
    return app, model, driver


def _side_by_side(app, driver) -> None:
    """The image, the points beside it and the trace below, as a user pulls the tabs apart."""
    docks = app.docks
    docks.split_region("main", "bottom", "below", ratio=0.38)
    docks.split_region("main", "right", "beside", ratio=0.42)
    docks.dock("plot_trace", "below")
    docks.dock("points", "beside")
    for key in ("plot_image", "plot_trace", "points"):
        docks.focus(key)
    driver.frame(6)


def _record_until(driver, done, timeout: float = 300.0) -> None:
    end = time.monotonic() + timeout
    while not done():
        if time.monotonic() > end:
            raise TimeoutError("the simulated instrument")
        driver.frame(1)
        time.sleep(0.02)


def _recorded_s(model, index: int | None = None) -> float:
    """How much of the live trace of the point (of point *index*) there is, in seconds."""
    trace = (model.snapshot or {}).get("point_trace") if model.points_running else None
    if not trace or not trace["counts"] or (index is not None and trace["index"] != index):
        return 0.0
    return max(len(counts) for counts in trace["counts"].values()) * trace["bin_s"]


def _picture_held(app, model, name: str) -> None:
    """The picture of a running measurement: its display stands still while it is drawn."""

    class Held:  # the point may end while the picture is drawn
        running = True

        def __getattr__(self, name):
            return getattr(sequence, name)

    sequence, poll = model.sequence, model.poll
    model.sequence, model.poll = Held(), lambda force=False: None
    try:
        picture(app, FIG / name, (1500, 950), 3)
        print("wrote", name, flush=True)
    finally:
        model.sequence, model.poll = sequence, poll


def points_picked() -> None:
    """Guide 65: one molecule clicked on the image, the others found by Auto-pick."""
    app, model, driver = _record()
    model.autopick()
    first = model.points[0]
    model.clear_points()
    model.add_point(first["x_um"], first["y_um"])
    model.autopick()
    print(len(model.points), "points")
    render(app, "65_points_picked.png", driver=driver)
    app.close()


def points_running() -> None:
    """Guide 65: the third of three points being recorded; then the finished sequence."""
    app, model, driver = _record()
    model.autopick_max = 3
    model.autopick()
    model.realtime, model.speed = True, 0.4  # slow enough for a computer that draws in software
    model.point_time_s = 2.0
    assert model.measure_points()

    _record_until(driver, lambda: _recorded_s(model, 2) > 0.6)
    _picture_held(app, model, "65_points_running.png")
    model.realtime = False
    _record_until(driver, lambda: not model.running and model._sequence_finished)
    steps = {index: molecule.steps for index, molecule in model.molecules.items()}
    print("steps", steps)
    model.selected_point = max(steps, key=lambda index: (steps[index] == 2, -index))
    render(app, "65_points_done.png", driver=driver)
    app.close()


def survey_running() -> None:
    """Guide 65: a survey of 4 x 4 tiles in progress, and finished."""
    from chisurf.plugins.core.acq.live.scanner import ScanSettings

    app, model, driver = _record(scan_done=False)
    model.set_scan(
        ScanSettings(
            pixels_x=48,
            pixels_y=48,
            area_x_um=6.4,
            area_y_um=6.4,
            x0_um=30.0,
            y0_um=30.0,
            dwell_ms=0.1,
            frames=2,
        )
    )
    model.img_beads = 4
    model.survey_area_kind = "custom"
    model.survey_x0_um = model.survey_y0_um = 20.0
    model.survey_w_um = model.survey_h_um = 25.6
    model.autopick_max, model.point_time_s = 2, 1.0
    model.realtime, model.speed = True, 0.5
    app.form.folds.update({"Survey": True, "Auto-pick": False, "Measurement": False})
    driver.frame(2)
    step, held = model.survey_step, []

    def step_up_to_the_fifth_tile() -> None:
        passed = sum(tile.state in ("done", "empty") for tile in model.survey_tiles)
        if held or (passed >= 4 and model.survey_active and model._survey["phase"] == "points"):
            held.append(True)  # the survey waits here until its picture is taken
        else:
            step()

    model.survey_step = step_up_to_the_fifth_tile
    driver.click("survey_start")
    _record_until(driver, lambda: held and _recorded_s(model) > 0.5)
    print(model.survey_text)
    _picture_held(app, model, "65_survey_running.png")
    model.survey_step = step
    model.realtime = False
    _record_until(driver, lambda: not model.survey_active, timeout=600)
    print(model.survey_text)
    render(app, "65_survey_done.png", driver=driver)
    app.close()


# -- the detector editor ----------------------------------------------------------------------------


def _detector_editor():
    """The detector editor with the BH SPC-132 test file read; ``(app, driver, folder)``."""
    from chisurf.plugins.core.setup_channel_definition.gui.app import make_app

    folder = _folder()
    shutil.copy(REPO / "test/data/tttr/BH/132/BH_SPC132.spc", folder / "BH_SPC132.spc")
    app = make_app(autoload=False)
    model = app.model
    model.data.update(json.loads(json.dumps(DETECTOR_SETUP)))
    model.file_path = folder / "setups.json"
    driver = _driver(app, (1200, 850))
    return app, driver, folder


def channel_definition_json() -> None:
    """Guide 87: the whole definition as text."""
    app, driver, _folder_ = _detector_editor()
    driver.click("edit_json")
    render(app, "channel_definition_json_editor.png", driver=driver)
    app.close()


def channel_definition_reference() -> None:
    """Guide 87: G from a reference file inside the editor, then the mixing factors below it."""
    app, driver, folder = _detector_editor()
    cells = app.page._detector_buttons.cells()
    driver.click(next(box for _t, row, key, box in cells if row == 0 and key == "calc"))
    app.page.dialog.directory = str(folder)
    driver.frame(3)
    driver.click("BH_SPC132.spc")
    driver.click("Open")
    wait(driver, lambda: app.page._reference_future is None)
    driver.frame(3)
    driver.click("calibration_interactive")
    driver.frame(4)
    model = app.page.reference_app.model
    print("G", model.g_factor, "region", model.region)
    render(app, "channel_definition_reference_calibration.png", driver=driver)
    model.manual_l = True
    model.l_override = 0.12
    driver.wheel(-60, (300.0, 600.0))
    render(app, "channel_definition_reference_mixing.png", driver=driver)
    app.close()


# -- correlation ------------------------------------------------------------------------------------


def _rh110_decay(path, photons=2.4e7, tau=4.0, seed=11) -> None:
    """A decay of Rh110 (4.0 ns, 73.5 MHz) as a TAC with uneven codes records it: widths that
    scatter by 5 %, every 16th code missing, a slow trend, and an end that widens by 60 %."""
    import tttrlib

    rng = np.random.default_rng(seed)
    width_ns, period = 4.069e-3, 13.596
    codes = np.arange(int(period / width_ns))
    widths = (1 + 0.05 * rng.standard_normal(codes.size)) * (codes % 16 != 7)
    widths *= np.exp(-0.04 * codes * width_ns) * (
        1 + 0.6 * np.exp((codes - codes[-1]) * width_ns / 0.35)
    )
    edges = np.concatenate([[0.0], np.cumsum(widths)]) * period / widths.sum()
    time = np.linspace(0.0, period, 200000, endpoint=False)
    step = time[1]
    decay = np.exp(-((time - 3.0) % period) / tau)
    response = np.exp(-0.5 * (np.arange(-1200, 1201) * step / 0.08) ** 2)
    decay = np.convolve(
        np.concatenate([decay[-1200:], decay, decay[:1200]]), response / response.sum(), "valid"
    )
    decay = 0.99 * decay / decay.sum() + 0.01 / time.size
    recorded = np.diff(np.interp(edges, np.append(time, period), np.append(0.0, np.cumsum(decay))))
    micro = np.repeat(codes, rng.poisson(recorded * photons)).astype(np.uint16)
    rng.shuffle(micro)
    stream = tttrlib.TTTR()
    stream.append_events(
        np.arange(micro.size, dtype=np.uint64) * 60,
        micro,
        np.zeros(micro.size, np.int8),
        np.zeros(micro.size, np.int8),
    )
    stream.header.set_macro_time_resolution(13.596e-9)
    stream.header.set_micro_time_resolution(width_ns * 1e-9)
    stream.header.set_number_of_micro_time_channels(4096)
    if not stream.write(str(path), "SPC-130", stream.header):
        raise OSError(f"could not write {path}")


def lut_reference() -> None:
    """Guide 37: the LUT from the decay of a reference dye, when no flat light was recorded."""
    app = app_from("tttr_lut_tools")
    driver = _driver(app, (1200, 900))
    path = _folder() / "rh110_day1.spc"
    _rh110_decay(path)
    model = app.model
    model.add_files([str(path)])
    wait(driver, lambda: not app.job.busy and model.ws.compute.available_channels)
    compute = model.ws.compute
    compute.code_width_ns, compute.period_ns, compute.split_repeats = 4.069e-3, 13.596, 2
    compute.ntac_required, compute.noffset = 4096, 0  # the first recorded code starts channel 0
    model.source_name = "Reference-dye decay (no flat light)"
    model.source_changed()
    print(model.info_text, model.status_text, compute.error, flush=True)
    render(app, "lut_reference_decay.png", driver=driver)
    app.close()
    path.unlink()


def fcs_merger() -> None:
    """Guide 75: six repeats of a measurement, the third left out."""
    from chisurf.plugins.fcs.fcs_merger.test.make_chunks import build

    folder = build(_folder() / "BH_SPC132")
    for name, size, selected in (
        ("fcs_merger_primary_window.png", (1100, 720), 2),
        ("fcs_native_bh132_merger.png", (1200, 800), 0),
    ):
        app = app_from("fcs_merger")
        driver = _driver(app, size)
        app.load_folder(str(folder))
        wait(driver, lambda: not app.job.busy)
        app.use = [index != 2 for index in range(6)]
        app.selected = selected
        driver.frame(3)
        render(app, name, driver=driver)
        app.close()


def _correlator_hub(size=(1200, 800)):
    from emtk.testing import Driver

    from chisurf.plugins.fcs.fcs_correlator.gui.app import make_app

    app = make_app()
    driver = Driver(app, size)
    driver.settle()
    return app, driver


def _hub_picture(app, driver, name: str) -> None:
    from chisurf.emtk.background_build import join_all

    for _ in range(3):
        join_all()
        driver.frame(3)
    render(app, name, driver=driver)


def fcs_filter() -> None:
    """Guide 75: the photon filter on a complete measurement."""
    app, driver = _correlator_hub()
    app.select("files")
    driver.settle()
    app.files_step.add_paths(
        [str(shutil.copy(REPO / "test/data/tttr/BH/132/BH_SPC132.spc", _folder()))]
    )
    driver.frame(3)
    app.files_step.use_filter = True
    app.select("filter")
    model = app.filter_model
    model.channel_numbers = "0, 1, 8, 9"
    model.filter_mode, model.min_ph, model.cr_tw = "burst", 10, 5
    model.max_dmt = 1.5
    _hub_picture(app, driver, "fcs_native_bh132_filter.png")
    print(getattr(model, "summary", ""), getattr(model, "status_text", ""))
    app.close()


def fcs_regions() -> None:
    """Guide 75: the example with two regions drawn on its count rate."""
    app, driver = _correlator_hub()
    app.load_example()
    driver.settle()
    step = app.files_step
    step.add_region(0.25, 2.0)
    step.add_region(2.75, 4.5)
    _hub_picture(app, driver, "fcs_toolbox_regions.png")
    app.close()


# -- containers and the database --------------------------------------------------------------------


def _inspected_container() -> str:
    """A container with photons, a burst table derived from them and an imported measured decay."""
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file
    from chisurf.plugins.core.formats.pto import Measurement

    raw = pathlib.Path(shutil.copy(SM_DNA / "m000.spc", _folder()))
    table = read_bur_file(SM_DNA / "burst_analysis_handoff" / "bi4_bur" / "m000.bur")
    counts = np.loadtxt(REPO / "test/data/tcspc/ibh_sample/Decay_577D.txt", skiprows=10)
    counts = counts[:, -1] if counts.ndim == 2 else counts
    with Measurement.create(raw) as measurement:
        measurement.put_table(
            "bursts",
            table,
            artifact_kind="burst_table",
            operation_type="burst_selection",
            row_grain="burst",
            parameters={"M": 10, "T": 0.0005, "N": 20},
            derived_from=measurement.instrument_uid,
        )
        measurement.put_curve(
            "measured_decay",
            np.arange(len(counts)) * 0.0141,
            counts.astype(float),
            artifact_kind="analysis_result",
            operation_type="import",
            x_units="nanoseconds",
            y_units="counts",
        )
    return str(raw.with_suffix(".pto"))


def pto_inspector() -> None:
    """Guide 63: a wide table scrolled sideways, and an imported decay."""
    address = _inspected_container()
    app = app_from("pto_inspector")
    driver = _driver(app, (1200, 800))
    model = app.model
    model.set_filename(address)
    driver.frame(3)
    rows = {str(row.get("name")): row for row in model.artifact_rows()}
    print(list(rows))
    model.select_uid(int(rows["measured_decay"]["uid"]))
    render(app, "pto_inspector_native_curve.png", driver=driver)
    model.select_uid(int(rows["bursts"]["uid"]))
    driver.frame(3)
    x, y, w, h = app.item_rects["Data"]
    driver.wheel(0.0, (x + w / 2, y + h / 2), dx=-6.0)
    render(app, "pto_inspector_readable_data.png", driver=driver)


def mmfdb_admin() -> None:
    """Guide 102: the samples of a seeded database."""
    from chisurf.plugins.core.mmfdb_admin.gui.app import MMFDBAdminApp
    from chisurf.plugins.core.mmfdb_admin.gui.native.runner import InlineRunner
    from chisurf.plugins.core.mmfdb_admin.test import seeded_admin

    folder = seeded_admin.use_folder(_folder() / "mmfdb")
    seeded_admin.seed(folder, seeded_admin.admin_client())
    with sqlite3.connect(os.environ["MMFDB_DATABASE_PATH"]) as database:
        # the samples of the demo carry its author's login: a neutral one for the manual
        for (table,) in database.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall():
            for column in (
                c[1] for c in database.execute(f'PRAGMA table_info("{table}")').fetchall()
            ):
                if column == "measured_by_user_id":
                    database.execute(f'UPDATE "{table}" SET {column} = ?', ("operator_demo",))
    app = MMFDBAdminApp(client=seeded_admin.admin_client(), runner=InlineRunner())
    app.model.user = "admin"
    driver = _driver(app, (1200, 800))
    app.model.select("sample")
    driver.frame(4)
    row = next(t for t in driver.frame().texts if t[5].startswith("148L_65_141"))
    driver.click((row[0] + 10.0, row[1] + row[3] / 2.0))
    render(app, "102_mmfdb_admin.png", driver=driver)
    app.close()


# -- the ALEX suite ---------------------------------------------------------------------------------


def alex_suite() -> None:
    """Guide 66: Simple on the demo, then the seven steps of Advanced on its result."""
    hub = app_from("alex_suite")
    driver = _driver(hub, (1400, 860))
    driver.frame(4)
    driver.click(hub._target_rect("load_example"))
    driver.frame(3)
    model = hub.children["results"].model
    wait(driver, lambda: not model.running, timeout=600)
    print(hub.status)
    render(hub, "66_alex_simple_results.png", driver=driver)
    hub.set_advanced(True)
    driver.frame(3)
    hub.select("cleanup")
    driver.settle()
    render(hub, "66_alex_advanced_rail.png", driver=driver)
    hub.close()


def h2mm_fold() -> None:
    """Guide 118: the settings of H2MM, scrolled to the folding of an alternation."""
    app = app_from("burst_h2mm")
    driver = _driver(app, (1400, 900))
    render(app, "118_h2mm_fold_setting.png", driver=driver)


# -- readers of the Read data dock ------------------------------------------------------------------


def _reader(experiment: str, setup: str, path, name: str, height: int, change=None) -> None:
    """The Read data dock with the settings of one reader, the file at *path* read."""
    from manual_shell import ManualShell

    from chisurf.emtk.fit_docks import READ_KEY

    shell = ManualShell(size=(1500, 1250))
    shell.app.docks.focus(READ_KEY)
    read = shell.data.read
    read.experiment = experiment
    read.experiment_changed(experiment)
    read.setup = setup
    if change is not None:
        change(read.reader())
    shell.load(path, experiment, setup)
    shell.app.docks.focus(READ_KEY)
    shell.crop_dock(
        READ_KEY, f"../../reference/file_formats/figures/{name}", (10, 125, 620, height)
    )
    shell.close()


def reader_structure() -> None:
    """Structure files: the reader after 148L was read."""
    _reader(
        "Modelling",
        "Structure (PDB/mmCIF)",
        REPO / "test/data/atomic_coordinates/pdb_files/148l.pdb",
        "structure_reader_native.png",
        460,
    )


def reader_csv() -> None:
    """Decay files: the TXT/CSV reader on the IBH sample decay."""

    def change(reader) -> None:
        reader.skiprows, reader.dt = 10, 0.0141

    _reader(
        "TCSPC",
        "TXT/CSV",
        REPO / "test/data/tcspc/ibh_sample/Decay_577D.txt",
        "tcspc_csv_native.png",
        680,
        change,
    )


def reader_sdt() -> None:
    """Decay files: the Becker-SDT reader, the second curve in the preview."""

    def change(reader) -> None:
        reader.filename = str(REPO / "test/data/tcspc/BH_SDT/140507p.sdt")
        reader.curve_nbr = 2

    _reader(
        "TCSPC",
        "Becker-SDT",
        REPO / "test/data/tcspc/BH_SDT/140507p.sdt",
        "tcspc_sdt_native.png",
        500,
        change,
    )


# -- the program's own windows ----------------------------------------------------------------------


def settings_theme() -> None:
    """The manual's Settings -> Theme page."""
    from chisurf.plugins.core.setup.gui.app import make_app

    hub = make_app(settings_dir=os.environ["CHISURF_SETTINGS_DIR"])
    driver = _driver(hub, (1048, 560))
    hub.select("theme")
    driver.settle()
    render(hub, "../../images/settings_theme.png", driver=driver)
    hub.close()


def settings_fonts() -> None:
    """The manual's Settings -> Fonts page."""
    from chisurf.plugins.core.setup.gui.app import make_app

    hub = make_app(settings_dir=os.environ["CHISURF_SETTINGS_DIR"])
    driver = _driver(hub, (1048, 700))
    hub.select("fonts")
    driver.settle()
    render(hub, "../../images/settings_fonts.png", driver=driver)
    hub.close()


def trace_browser_handoff() -> None:
    """Guide 22: *Intensity trace* of the Trace Browser, opened as a dock beside it."""
    from manual_shell import ManualShell

    folder = _folder()
    files = [str(shutil.copy(SM_DNA / f"m00{index}.spc", folder)) for index in range(4)]
    shell = ManualShell(size=(1600, 1000))
    shell.app.open_plugin("trace_browser")
    shell.settle(
        lambda: all(h.build is None for h in shell.app.hosted.values()), "the Trace Browser"
    )
    browser = shell.app.hosted["trace_browser"].app
    browser.model.accept_setup(
        {
            "detectors": SPC_SETUP["detectors"],
            "windows": {},
            "tttr_reading": {"file_type": "SPC-130"},
        }
    )
    hand_over(browser, "trace_browser", *files)
    shell.settle(lambda: browser.model.trace is not None and not browser.job.busy, "the traces")
    browser.model.open_intensity_trace()
    shell.frames(10)
    print(list(shell.app.hosted))
    shell.settle(
        lambda: (
            len(shell.app.hosted) > 1 and all(h.build is None for h in shell.app.hosted.values())
        ),
        "Intensity trace",
    )
    shell.frames(60)
    picture(shell.app, FIG / "22_trace_browser_handoff.png", (1600, 1000), frames=4)
    shell.close()


def img_calibration() -> None:
    """Guide 99: the decay of a simulated scan with its IRF, the three windows set."""
    from chisurf.plugins.microscopy.imaging_emtk.pixel_testing import flim_ptu, irf_ptu

    folder = _folder()
    source, irf = flim_ptu(folder / "scan.ptu", n_channels=2), irf_ptu(folder / "irf.ptu")
    app = app_from("img_calibration")
    driver = _driver(app, (1200, 800))
    app.apply_setup_settings(
        {
            "detectors": {"G|G": {"chs": [0, 1], "micro_time_ranges": [[0, 255]]}},
            "windows": {},
            "tttr_reading": {"file_type": "PTU"},
        }
    )
    model = app.model
    model.apply_pipeline_context({"source": source})
    app.add_irfs([irf])
    wait(driver, lambda: not app.animating())
    model.sel_conv_start, model.sel_conv_stop = 15, 245
    model.sel_irf_start, model.sel_irf_stop = 16, 25
    driver.frame(3)
    wait(driver, lambda: not app.animating())
    render(app, "img_calibration.png", driver=driver)
    app.close()


#: the cells of the notebook in guide 64
NOTEBOOK = (
    (
        "markdown",
        "# Photon-stream demo\n\nThis notebook shows a decay: a few numbers, a printed table and a plot.",
    ),
    (
        "code",
        "import numpy as np\n\nt = np.linspace(0, 10, 512)\ndecay = np.exp(-t / 2.4)\ndecay[:4]",
    ),
    (
        "code",
        "for name, value in (('tau', 2.4), ('n', decay.size), ('peak', decay.max())):\n"
        "    print(f'{name} = {value}')",
    ),
    ("markdown", "## The figure\n\nA plot stays directly under the cell that made it."),
    (
        "code",
        "import matplotlib.pyplot as plt\n\nfig, ax = plt.subplots(figsize=(4.2, 2.6))\n"
        "ax.semilogy(t, decay, lw=2)\nax.set_xlabel('time / ns')\nax.set_ylabel('intensity')\n"
        "fig.tight_layout()\nfig",
    ),
)


def notebook_editor() -> None:
    """Guide 64: a notebook run in the Code Editor."""
    folder = _folder() / "notebooks"
    folder.mkdir()
    cells = [
        {"cell_type": kind, "metadata": {}, "source": source}
        | ({"outputs": [], "execution_count": None} if kind == "code" else {})
        for kind, source in NOTEBOOK
    ]
    path = folder / "demo.ipynb"
    path.write_text(
        json.dumps({"cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 5})
    )
    os.chdir(folder)
    app = app_from("code_editor")
    driver = _driver(app, (1180, 1480))
    document = app.model.open_file(path)
    driver.frame(4)
    notebook = document.notebook
    notebook.run_all()
    wait(
        driver,
        lambda: (
            not app.animating()
            and all(cell.execution_count for cell in notebook.cells if cell.cell_type == "code")
        ),
        timeout=120,
    )
    render(app, "notebook_editor.png", driver=driver)
    app.close()


def fret_pair_entry() -> None:
    """Guide 82: the FRET line tool as it opens, and its expert tabs."""
    from PIL import Image

    from chisurf.plugins.fret_line.gui.app import make_app

    def shot(size, tab: str = "", example: bool = True):
        app = make_app()
        driver = _driver(app, size)
        if example:
            driver.click("load_example")
            driver.frame(3)
            app.model.add_line()
        if tab:
            app.show_advanced(tab)
        driver.frame(4)
        path = _folder() / "shot.png"
        picture(app, path, size, 3)
        app.close()
        return Image.open(path).convert("RGB")

    size = (640, 480)
    images = [shot(size, example=False), shot((420, 480), example=False)]
    images += [shot(size, tab) for tab in ("components", "sweep", "lines", "editor")]
    gap, columns = 24, 3
    rows = [images[i : i + columns] for i in range(0, len(images), columns)]
    width = max(sum(i.width for i in row) + gap * (len(row) - 1) for row in rows)
    height = sum(max(i.height for i in row) for row in rows) + gap * (len(rows) - 1)
    sheet = Image.new("RGB", (width, height), (24, 24, 24))
    top = 0
    for row in rows:
        left = 0
        for image in row:
            sheet.paste(image, (left, top))
            left += image.width + gap
        top += max(i.height for i in row) + gap
    sheet.save(FIG / "fret_pair_entry.png")
    print("wrote fret_pair_entry.png")


#: the pictures, by the name of the function that draws them
SHOTS = {
    name: shot
    for name, shot in list(globals().items())
    if callable(shot) and getattr(shot, "__module__", "") == __name__ and not name.startswith("_")
}

if __name__ == "__main__":
    for shot in sys.argv[1:] or SHOTS:
        SHOTS[shot]()
