"""Figures of the burst-workflow guides (27, 53, 117, 119), made with the current tools, headless.

``hub``      Burst Analysis on the ten BH SPC-132 files of a double-labelled DNA sample that ship with
             the burst-selection tests: 0. Setup Selection, 2. Burst Selection after Next ran the search,
             3. Burst MLE after *Auto IRF/background* and *Fit bursts*, and the same step after a second
             press of *Fit bursts* (nothing changed: the result is kept).
``variance`` Burst Variance and Burst cleanup on the ALEX Suite's simulated demo measurement, and the
             anisotropy variance of simulated static molecules with polarisation-resolved detection.

From the repository root::

    CHISURF_SETTINGS_DIR=$(mktemp -d) IMP_BFF_GPU=off python docs/guides/screenshots/burst_workflow_shot.py [hub|variance]

Every number a caption or a page quotes is printed. Read the PNGs afterwards.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
for _path in (str(HERE), str(HERE.parents[2])):
    if _path not in sys.path:
        sys.path.insert(0, _path)

SETUP_NAME = "BH SPC-130 dsDNA"
#: tab of the Burst Variance window -> figure
TABS = {
    0: "119_burst_variance_bva.png",
    1: "117_sva.png",
    3: "119_burst_variance_map.png",
}
SVA_TAB, AVA_TAB = "Stoichiometry variance (SVA)", "Anisotropy variance (AVA)"


def _busy(hub) -> bool:
    """Whether a step of *hub* still computes, or Next still waits to move on."""
    for child in hub.children.values():
        for obj in (child, *(getattr(child, n, None) for n in ("controller", "job", "model"))):
            if any(getattr(obj, name, False) is True for name in ("running", "busy")):
                return True
    return bool(hub._pending_next)


def hub() -> None:
    """Burst Analysis from the setup to the burst-wise fit."""
    from emtk.testing import Driver
    from emtk_shot import render, wait
    from guides_26_36 import SM_DNA_SETUP, _sm_dna_copy

    from chisurf.plugins.burst.burst_analysis.gui.native import create_app
    from chisurf.plugins.burst.burst_selection.gui.model import save_setup

    data = _sm_dna_copy()
    # The setup is saved and chosen by name, as on step 0: never the one the settings directory holds.
    save_setup(SETUP_NAME, SM_DNA_SETUP)
    app = create_app()
    driver = Driver(app, (1400, 860))
    app.set_advanced(True)
    wait(driver, lambda: "setup" in app.children, timeout=60)
    app.children["setup"].select_setup(SETUP_NAME)
    driver.click(app.item_rects["next"])  # 1. Data Selection
    wait(driver, lambda: "data" in app.children, timeout=60)
    app.on_files_dropped(sorted(str(p) for p in data.glob("*.spc")))
    driver.click(app.item_rects["next"])  # 2. Burst Selection
    wait(driver, lambda: "selection" in app.children, timeout=60)
    driver.click(app.item_rects["next"])  # Next searches every file, then moves on
    wait(driver, lambda: not _busy(app), timeout=400)
    print("search:", app.children["selection"].model.status_text, flush=True)
    app.select("setup")
    render(app, "burst_shared_setup.png", driver=driver)
    app.select("selection")
    render(app, "27_burst_analysis_pipeline.png", driver=driver)
    app.select("mle")
    wait(driver, lambda: "mle" in app.children and not _busy(app), timeout=120)
    # the IRF and background are taken from the photons outside the bursts as the step opens
    driver.click("1. Auto IRF/background")
    wait(driver, lambda: not _busy(app), timeout=400)
    mle = app.children["mle"]
    print("MLE:", mle.model.model_result_text(), "|", mle.model.status_text, flush=True)
    render(app, "burst_shared_mle.png", driver=driver)
    for name in ("", "53_burst_mle_unchanged.png"):  # the second press keeps the first one's rows
        driver.click("2. Fit bursts")
        driver.frame(3)
        wait(driver, lambda: not _busy(app), timeout=900)
        print("Fit bursts:", mle.model.status_text, flush=True)
        if name:
            render(app, name, driver=driver)
    app.close()


def _settings_tab(driver, title: str) -> None:
    """Open the settings tab *title*, the leftmost of the two captions (the other is the plot's)."""
    driver.click(min((t[:4] for t in driver.painter.texts if t[5] == title), key=lambda r: r[0]))


def variance() -> None:
    """Burst Variance (BVA, map, SVA; AVA on polarised data) and Burst cleanup, on simulated bursts."""
    from emtk.testing import Driver
    from emtk_shot import render

    from chisurf.core.fluorescence.burst import variance as engine
    from chisurf.core.fluorescence.burst.simulate import simulate_smfret
    from chisurf.plugins.burst.alex_suite.api.auto import run_auto
    from chisurf.plugins.burst.alex_suite.demo import make_demo
    from chisurf.plugins.burst.burst_cleanup.gui.cleanup_app import create_app as cleanup_app
    from chisurf.plugins.burst.burst_variance.gui.app import create_app

    work = pathlib.Path(tempfile.mkdtemp(prefix="burst-variance-"))
    (work / "alex").mkdir()
    # the ALEX Suite's Simple analysis of its own example (Load example)
    result = run_auto([make_demo(work / "alex")], out_dir=work / "alex")
    run, setup = result.run, result.setup
    print(result.report(), flush=True)

    def show(app, address, stored, size=(1300, 820), **settings):
        app.model.set_run(address, stored)
        for key, value in settings.items():
            setattr(app.model, key, value)
        driver = Driver(app, size)
        driver.frame(2)
        app.model.run()
        app.model.wait(600)
        print(app.model.status_text, "|", app.model.summary_text, flush=True)
        driver.frame(3)
        return driver

    app = create_app()
    # the demo's bursts last about 1 ms: windows of two alternation periods, not the default 1 ms
    driver = show(app, run, setup, sva__window_ms=0.2)
    for tab, name in TABS.items():
        if tab:
            _settings_tab(driver, SVA_TAB)
        driver.click(app.item_rects[f"tab_{tab}"])
        render(app, name, driver=driver)
    for fold in (True, False):  # guide 118: the same windows on the folded and on the raw clock
        results, _ = engine.analyse_run(
            run, setup, {"sva": {"fold_alternation": fold, "window_ms": 0.2}}, store_results=False
        )
        print("SVA, fold", fold, results["sva"][""].summary(), results["sva"][""].dispersion)

    cleanup = cleanup_app()
    driver = show(cleanup, run, setup)
    print(cleanup.model.result.thresholds, flush=True)
    render(cleanup, "117_cleanup.png", driver=driver)

    sim = simulate_smfret(alex=False, polarized=True, n_photons=300_000, rho=1.0, seed=3)
    folder = sim.write_folder(work / "polarised", bursts="truth", min_photons=40)
    app = create_app()
    stored = {"detectors": sim.detectors(), "tttr_reading": {"file_type": "HT3"}}
    driver = show(app, str(folder), stored)
    _settings_tab(driver, AVA_TAB)
    driver.click(app.item_rects["tab_2"])
    render(app, "119_burst_variance_ava.png", driver=driver)
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["hub", "variance"]
    os.chdir(HERE.parents[2])
    if "hub" in wanted:
        hub()
    if "variance" in wanted:
        variance()
    sys.stdout.flush()
    os._exit(0)
