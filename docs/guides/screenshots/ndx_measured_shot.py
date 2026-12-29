"""Pictures of ndX on measured data and of what it hands to ChiSurf: guides 41, 46, 47, 82 and 120.

The bursts are ``sm/cal1/001_…_alex.pto`` and the image is ``imaging/pq/ht3/pq_ht3_clsm.ht3`` of the
shared folder of photon files (``TTTRLIB_DATA``). Both are copied to a scratch folder first: ndX
writes its session into a container. Run from the repository root and name the pictures (none: all)::

    CHISURF_SETTINGS_DIR=$(mktemp -d) TTTRLIB_DATA=<tttr-data> PYTHONPATH=docs/guides:. \
        python docs/guides/screenshots/ndx_measured_shot.py curve_populations
"""

from __future__ import annotations

import os
import pathlib
import runpy
import shutil
import sys
import tempfile
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from emtk_shot import FIG, park  # noqa: E402
from program_window import crop, picture  # noqa: E402

REPO = HERE.parents[2]
PHOTONS = pathlib.Path(os.environ.get("TTTRLIB_DATA") or REPO / "test" / "tttr-data")
CAL1 = PHOTONS / "sm" / "cal1" / "001_60g_25r_cal1_cy3b_8_18_33bp_atto647n_alex.pto"
CLSM = PHOTONS / "imaging" / "pq" / "ht3" / "pq_ht3_clsm.ht3"
MIRROR = PHOTONS / "imaging" / "pq" / "ht3" / "crn_clv_mirror.ht3"


def _scratch(path: pathlib.Path) -> pathlib.Path:
    return pathlib.Path(shutil.copyfile(path, pathlib.Path(tempfile.mkdtemp()) / path.name))


def _open(path, size=(1400, 900)):
    """ChiSurf's ndX with *path* open; ``(app, driver)``."""
    from emtk.testing import Driver

    from chisurf.plugins.ndxplorer.gui.app import make_app, receive_path

    app = make_app(session_autosave=False)
    driver = Driver(app, size)
    driver.frame(3)
    receive_path(app, {"path": str(path)})
    _until(driver, lambda: app.model.has_data, "the table")
    return app, driver


def _until(driver, done, what: str, timeout: float = 300.0) -> None:
    end = time.monotonic() + timeout
    while not done():
        if time.monotonic() > end:
            raise TimeoutError(what)
        time.sleep(0.02)
        driver.frame(1)
    driver.frame(4)


def _feature(app, name: str):
    return next(feature for feature in app.features if feature.name == name)


def _axis(app, which: str, name: str, low=None, high=None, bins=None) -> None:
    app.model.set_parameter(which, name)
    axis = getattr(app.model, which)
    if low is not None:
        axis.lo, axis.hi = low, high
    if bins:
        axis.bins_2d = bins
    app.model.invalidate()


def _write(app, driver, name: str, size) -> None:
    park(driver)
    time.sleep(0.6)  # what follows a clock (the vectors' columns) catches up
    driver.frame(4)
    picture(app, FIG / name, size, 3, away=False)
    print("wrote", name, "|", app.status, flush=True)


def _names(app, *words) -> list[str]:
    return [n for n in app.model.source.parameter_names if all(w.lower() in n.lower() for w in words)]


# -- the burst measurement ---------------------------------------------------------------------------


def _fret_bursts(size=(1400, 900)):
    """cal1 on E and S, its FRET bursts (0.2 < S < 0.8) labelled 0 (E < 0.5) and 1."""
    app, driver = _open(_scratch(CAL1), size)
    _axis(app, "x", EFFICIENCY, -0.1, 1.1, 41)
    _axis(app, "y", STOICHIOMETRY, 0.0, 1.0, 41)
    efficiency = np.asarray(app.model.source.column_values(EFFICIENCY), dtype=float)
    app.model.source.set_column("Population", (efficiency > 0.5).astype(float))
    driver.frame(3)
    return app, driver


EFFICIENCY, STOICHIOMETRY = "FRET efficiency", "Stoichiometry"


def curve_populations() -> None:
    """Guide 46: one overlay equation, one curve per population."""
    from ndxplorer.app.parameter_table import parent_key

    app, driver = _fret_bursts()
    feature = _feature(app, "overlays")
    curve = feature.overlays.add_curve()
    curve.set_text("1/(Omega + Sigma*x)")
    curve.group.get("Omega").value = 1.7
    curve.group.get("Sigma").value = 0.1
    curve.group.set_vector("Omega", [1.6, 2.1], ["0", "1"], column="Population")
    curve.color = "#ff4040"
    driver.frame(3)
    driver.click("Overlays")
    feature.overlays.panels[0].table.expanded.add(parent_key("Omega"))
    _write(app, driver, "ndxplorer_curve_populations.png", (1400, 900))
    app.close()


def gaussian_populations() -> None:
    """Guide 46: one Gaussian with a centre of its own in each of the two populations."""
    app, driver = _fret_bursts()
    app.model.add_interval(STOICHIOMETRY, 0.2, 0.8)
    feature = _feature(app, "analysis")
    feature.toggle_fit_gaussians()
    panel = feature.gaussians
    panel.add((0.5, 0.5), np.diag([0.02, 0.01]))
    panel.group.get("x_1").set_vector([0.3, 0.8], ["0", "1"], column="Population")
    panel.fit()
    driver.frame(5)
    print([(p.name, round(float(p.value), 3)) for p in panel.group.get("x_1").flat()])
    _write(app, driver, "ndxplorer_gaussian_populations.png", (1400, 900))
    app.close()


def background_parameters() -> None:
    """Guide 46: the background rates ndX took from the measurement, the pointer on one of them."""
    app, driver = _open(_scratch(CAL1), (1400, 900))
    _axis(app, "x", EFFICIENCY, -0.1, 1.1, 41)
    _axis(app, "y", STOICHIOMETRY, 0.0, 1.0, 41)
    driver.click("Parameters")
    driver.frame(3)
    values = _feature(app, "overlays").constants.values()
    print({k: v for k, v in values.items() if k.startswith("Bg_")})
    row = next(t for t in driver.frame().texts if t[5].strip() == "Bg_G|G")
    driver.hover((row[0] + 8.0, row[1] + row[3] / 2.0))
    time.sleep(1.0)
    driver.frame(4)
    print(driver.tooltip() if hasattr(driver, "tooltip") else "")
    shot = FIG / "ndxplorer_background_parameters.png"
    picture(app, shot, (1400, 900), 3, away=False)
    crop(shot, (0, 24, 760, 560))
    app.close()


def session_restored() -> None:
    """Guide 46: the measurement opened a second time, with the view it was left in."""
    path = _scratch(CAL1)
    app, driver = _open(path)
    _axis(app, "x", EFFICIENCY, -0.1, 1.1, 61)
    _axis(app, "y", STOICHIOMETRY, 0.0, 1.0, 61)
    photons = next(n for n in ("Number of Photons", "Number of Photons (G|G)") if n in app.model.source.parameter_names)
    app.model.add_interval(photons, 60.0, 600.0)
    app.model.colormap = "magma"
    efficiency = np.asarray(app.model.source.column_values(EFFICIENCY), dtype=float)
    analysis = _feature(app, "analysis")
    labels = (efficiency > 0.5).astype(np.int64)
    analysis.set_clusters(labels, np.ones(len(labels)), {"method": "kmeans", "columns": {EFFICIENCY}})
    analysis.cluster_colours = True
    curve = _feature(app, "overlays").overlays.add_curve()
    curve.set_text("0.5 + 0*x")
    curve.color = "#30e0d0"
    driver.frame(4)
    app.run_action("save_session")
    driver.frame(3)
    print(app.status)
    app.close()
    app, driver = _open(path)
    _write(app, driver, "ndxplorer_session_restored.png", (1400, 900))
    app.close()


def fret_calibration_options() -> None:
    """Guide 41: what FRET > FRET calibration... offers on this measurement."""
    app, driver = _open(_scratch(CAL1), (1400, 900))
    app.run_action("fret_calibration")
    driver.frame(4)
    dialog = _feature(app, "accurate_fret").window
    box = dialog.box
    print(box)
    park(driver)
    shot = FIG / "41_fret_calibration_options.png"
    picture(app, shot, (1400, 900), 3, away=False)
    x, y, w, h = box
    crop(shot, (x, y, x + w, y + h))
    app.close()


def fret_lines_in_ndx() -> None:
    """Guide 82: two lines of the FRET line tool over bursts scattered about the first of them."""
    from chisurf.core.fluorescence.fret.fret_line import find_parameter
    from chisurf.plugins.fret_line.gui.app import make_app

    tool = make_app()
    model = tool.model
    for tau_d0 in (4.0, 3.0):
        find_parameter(model.components[0]["model"], "tau0").value = tau_d0
        model.sweep_label = next(s for s in model.sweep_labels() if "RDA0" in s)
        model.minimum, model.maximum, model.tau_d0 = 20.0, 120.0, tau_d0
        model.add_line()
    from chisurf.plugins.fret_line.core.algorithms import computed_lines_as_overlays

    line = computed_lines_as_overlays(model.lines)[0]
    x, y = np.asarray(line["x"], float), np.asarray(line["y"], float)
    rng = np.random.default_rng(82)
    # three populations on the line: donor only, 60 % and 20 % transfer
    tau, efficiency = [], []
    for e, count in ((0.02, 3000), (0.6, 2500), (0.25, 1500)):
        at = int(np.argmin(np.abs(y - e)))
        tau.append(rng.normal(x[at], 0.18, count))
        efficiency.append(rng.normal(y[at], 0.04, count))
    table = pathlib.Path(tempfile.mkdtemp()) / "bursts.csv"
    np.savetxt(table, np.column_stack([np.concatenate(tau), np.concatenate(efficiency)]), delimiter=",",
               header="Tau (G|G),FRET efficiency", comments="")
    app, driver = _open(table)
    _axis(app, "x", "Tau (G|G)", 0.0, 5.0, 61)
    _axis(app, "y", "FRET efficiency", -0.1, 1.1, 61)
    model.push()
    print(model.status_text if hasattr(model, "status_text") else "", len(_feature(app, "overlays").overlays.curves))
    driver.click("Overlays")
    _write(app, driver, "82_fret_lines_in_ndx.png", (1400, 900))
    app.close()
    tool.close()


# -- handed to ChiSurf -------------------------------------------------------------------------------


def _built(shell) -> bool:
    return all(hosted.build is None for hosted in shell.app.hosted.values())


def _send_from_shell(measurement: pathlib.Path, target: str, tool: str):
    """ndX in ChiSurf's window: the FRET bursts of *measurement* gated and sent; ``(shell, tool's app)``."""
    from manual_shell import ManualShell

    from chisurf.plugins.ndxplorer.gui.app import receive_path

    shell = ManualShell(size=(1600, 1000))
    shell.app.open_plugin("ndxplorer")
    shell.settle(lambda: _built(shell) and "ndxplorer" in shell.app.hosted, "ndX")
    ndx = shell.app.hosted["ndxplorer"].app
    receive_path(ndx, {"path": str(measurement)})
    shell.settle(lambda: ndx.model.has_data, "the bursts")
    ndx.model.set_parameter("x", EFFICIENCY)
    ndx.model.set_parameter("y", STOICHIOMETRY)
    ndx.model.add_interval(STOICHIOMETRY, 0.3, 0.75)
    shell.frames(6)
    selection = _feature(ndx, "selection")
    print("send:", selection.send_state()[0])
    selection.send(target)
    print("status:", ndx.status, flush=True)
    shell.settle(lambda: tool in shell.app.hosted and _built(shell), tool)
    shell.frames(40)
    print("ndX:", ndx.status, "|", shell.app.status if hasattr(shell.app, "status") else "")
    return shell, shell.app.hosted[tool].app


def microtime_histogram() -> None:
    """Guide 47: the FRET bursts of the simulated ALEX measurement as one micro-time decay."""
    shell, tool = _send_from_shell(_alex_demo(), "tcspc", "microtime_histogram")
    tool.model.auto_save, tool.model.binning = False, 32
    tool.compute()
    shell.settle(lambda: not tool.job.running and tool.model.cumulative_parallel is not None, "the histogram")
    print(tool.model.message)
    shell.frames(20)
    picture(shell.app, FIG / "47_ndx_microtime_histogram.png", (1600, 1000), 4)
    print("wrote 47_ndx_microtime_histogram.png", flush=True)
    shell.close()


def _alex_demo() -> pathlib.Path:
    """The simulated measurement of the ALEX Suite, analysed by its Simple mode."""
    from emtk.testing import Driver
    from emtk_shot import app_from, wait

    hub = app_from("alex_suite")
    driver = Driver(hub, (1400, 860))
    driver.frame(5)
    driver.click(hub._target_rect("load_example"))
    driver.frame(3)
    results = hub.children["results"].model
    wait(driver, lambda: not results.running, timeout=600)
    hub.close()
    return next(pathlib.Path(os.environ["CHISURF_SETTINGS_DIR"]).rglob("alex_demo*_alex.pto"))


def burst_ids() -> None:
    """Guide 120: bursts sent to PDA: the tool, the row they are filed under and what it says."""
    from chisurf.emtk.fit_docks import DATASETS_KEY

    shell, tool = _send_from_shell(_alex_demo(), "pda", "pda_histogram")
    picture(tool, FIG / "120_pda_histograms.png", (900, 640), 4)
    print("wrote 120_pda_histograms.png", flush=True)
    shell.app.docks.focus(DATASETS_KEY)
    shell.frames(6)
    texts = shell.driver.frame().texts
    print([t[5] for t in texts if "Burst" in t[5]])
    row = next(t for t in texts if t[5].startswith("Burst IDs:"))
    point = (row[0] + 20.0, row[1] + row[3] / 2.0)
    shell.driver.hover(point)
    time.sleep(1.2)
    shell.frames(6)
    shot = FIG / "120_burst_ids_tooltip.png"
    picture(shell.app, shot, (1600, 1000), 4, away=False)
    crop(shot, (0, row[1] - 130.0, 640, row[1] + 210.0))
    print("wrote 120_burst_ids_tooltip.png", flush=True)
    # what a double-click on the row does
    rows = [row for row in shell.data.datasets.datasets if row.get("kind") == "burst_ids"]
    shell.app.feed_from_workspace("table_viewer", rows)
    shell.settle(lambda: "table_viewer" in shell.app.hosted and _built(shell), "the Table Viewer")
    shell.frames(40)
    viewer = shell.app.hosted["table_viewer"].app
    picture(viewer, FIG / "120_burst_ids_details.png", (1000, 560), 4)
    print("wrote 120_burst_ids_details.png", flush=True)
    shell.close()


# -- the image ---------------------------------------------------------------------------------------


def _image_table() -> pathlib.Path:
    """The pixel table ndX's own tool makes of the scan (one row per pixel and frame)."""
    import ndxplorer

    tool = pathlib.Path(ndxplorer.__file__).resolve().parents[1] / "tools" / "make_image_hdf5.py"
    out = pathlib.Path(tempfile.mkdtemp()) / "image_test.h5"  # nomenclature: ok (ndX reads such a file)
    before = sys.argv
    sys.argv = [tool.name, "--file", str(CLSM), "--out", str(out)]
    try:
        runpy.run_path(str(tool), run_name="__main__")
    except SystemExit as end:
        if end.code:
            raise
    finally:
        sys.argv = before
    return out


def _phasor_axes(app, g: str, s: str) -> None:
    _axis(app, "x", g, 0.0, 1.1, 101)
    _axis(app, "y", s, 0.0, 0.7, 101)


def _overlay(app, name: str, colour: str):
    overlays = _feature(app, "overlays").overlays
    overlays.equation_choice = next(o for o in overlays.equation_options() if o.startswith(name))
    curve = overlays.add_curve()
    curve.color = colour
    return curve


def phasor() -> None:
    """Guide 46: phasor overlays; the reference dialog; the phasor before and after its correction."""
    size = (1500, 950)
    app, driver = _open(_image_table(), size)
    reference = _feature(app, "phasor_reference")
    reference.write_constants({"f_rep": 32.0})
    _phasor_axes(app, "g (G|G)", "s (G|G)")
    _overlay(app, "Universal circle", "#ffffff")
    driver.frame(4)
    _write(app, driver, "ndxplorer_phasor_uncorrected.png", size)
    dialog = reference.open_dialog()
    dialog.irf_file = str(MIRROR)
    driver.frame(2)
    dialog.compute()
    print(dialog.values, dialog.notes)
    _write(app, driver, "ndxplorer_phasor_reference_dialog.png", size)
    dialog.apply()
    driver.frame(3)
    _phasor_axes(app, "g corr (G|G)", "s corr (G|G)")
    driver.frame(4)
    for name in ("g (G|G)", "s (G|G)", "g corr (G|G)", "s corr (G|G)", "tau_phi (G|G)"):
        print(name, round(float(np.nanmedian(app.model.source.column_values(name))), 3))
    _write(app, driver, "ndxplorer_phasor_corrected.png", size)
    _phasor_axes(app, "g (G|G)", "s (G|G)")
    _overlay(app, "Lifetime points", "#ffd020")
    _overlay(app, "FRET trajectory", "#ff4040")
    driver.click("Overlays")
    driver.frame(4)
    _write(app, driver, "ndxplorer_chisurf_phasor.png", size)
    app.close()


#: the pictures, by the name of the function that draws them
SHOTS = {
    name: shot
    for name, shot in list(globals().items())
    if callable(shot) and getattr(shot, "__module__", "") == __name__ and not name.startswith("_")
}

if __name__ == "__main__":
    for shot in sys.argv[1:] or SHOTS:
        SHOTS[shot]()
