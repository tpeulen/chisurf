"""Spectra tool, Förster calculator and MFD Prepare screenshots."""
import os, sys, pathlib, tempfile
# Scratch settings, set before chisurf reads them: a capture never touches the user's preferences.
os.environ.setdefault("CHISURF_SETTINGS_DIR", tempfile.mkdtemp(prefix="chisurf_grab_settings_"))
import chisurf.core.settings  # noqa

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import program_window  # noqa: E402,F401  (fonts, theme and painters of the program's window)
S = pathlib.Path(__import__("tempfile").mkdtemp(prefix="chisurf_grab_"))
FIG = pathlib.Path(__file__).resolve().parents[1] / "figures"
BURST = "chisurf/plugins/burst/burst_selection/tests/data/bh_spc132_sm_dna/burstwise_All 0.1000#15"

def _grab_spectra_tool():
    # A copy of the database in the user's settings folder: opening one can change it. The scratch
    # settings of this script have none. The tool is an emtk app, drawn offscreen.
    import shutil

    import numpy as np
    from emtk.native import NativeHost
    from PIL import Image

    from chisurf.plugins.spectra_downloader.gui.app import create_app
    from chisurf.plugins.spectra_downloader.mmfdb_adapter import FluorophoreDatabase

    shutil.copy2(pathlib.Path.home() / ".chisurf" / "spectra.db", S / "spectra_copy.db")
    db = FluorophoreDatabase(S / "spectra_copy.db"); db.connect()
    for panel, name in (("Overview", "spectra_overview.png"), ("Browse", "spectra_browse.png")):
        app = create_app(db)
        app.panel = panel
        if panel == "Browse":
            app.model.search = "ATTO-647N"
            rows = app.model.filtered()
            if rows:
                app.model.select(rows[0]["probe_id"])
        host = NativeHost(app, size=(1300, 820), backend="offscreen")
        for _ in range(2):
            pixels = host.draw_frame()
        Image.fromarray(np.asarray(pixels)).save(str(FIG / name)); print("wrote", name)
        host.close()


def _grab_forster_calculator():
    """The Förster radius calculator (emtk dialog) on the seed MMFDB: Alexa488 -> Alexa594, n = 1.33 (guide 83)."""
    from emtk.app import ImApp
    from emtk.testing import Driver
    from PIL import Image, ImageChops

    from chisurf.core.fluorescence.fret.forster_calculator import ForsterCalculatorModel
    from chisurf.emtk.forster_calculator import ForsterCalculatorDialog

    model = ForsterCalculatorModel()
    donors = {name: pid for pid, name in model.donor_options()[1:]}
    acceptors = {name: pid for pid, name in model.acceptor_options()[1:]}
    model.set_donor(donors["Alexa488"])
    model.set_acceptor(acceptors["Alexa594"])
    model.refractive_index = 1.33
    model.changed()
    dialog = ForsterCalculatorDialog(on_close=lambda r0: None, model=model)
    size = (720, 330)
    holder = {}

    def gui() -> None:
        dialog.draw((0, 0, *size))
        holder["app"]._item_rects.update(dialog.rects)

    holder["app"] = ImApp(gui)
    driver = Driver(holder["app"], size)
    driver.frame(3)
    print("calc: R0", round(model.r0, 1), "QY", model.donor_qy, "eps", model.acceptor_emax, flush=True)
    print(model.spectra_text(), flush=True)
    target = FIG / "forster_calculator.png"
    driver.screenshot(target)
    image = Image.open(target).convert("RGB")
    box = ImageChops.difference(image, Image.new("RGB", image.size, image.getpixel((0, 0)))).getbbox()
    if box:
        pad = 6
        image.crop((max(box[0] - pad, 0), max(box[1] - pad, 0),
                    min(box[2] + pad, image.width), min(box[3] + pad, image.height))).save(target)
    print("wrote forster_calculator.png", flush=True)

def _grab_mfd_prepare():
    """The native MFD Prepare window after *Prepare* on the shipped sm-DNA burst folder (guide 85)."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from emtk.testing import Driver
    from emtk_shot import app_from, wait

    app = app_from("mfd_prepare")
    # tall: the window first lists a warning for each of the ten files, then the tables and the report
    driver = Driver(app, (1400, 1240))
    driver.frame(2)
    from chisurf.plugins.burst.mfd_prepare.gui.app import receive_bursts

    # Handed over as the tool's own test does. A folder of the old format is no dataset of the
    # workspace (only a run of a container is), so the Input table of the window stays empty.
    receive_bursts(app, {"folder": str(pathlib.Path(BURST).resolve())})
    driver.frame(3)
    app.start_prepare()
    wait(driver, lambda: not app.job.busy, timeout=600)
    print("mfd prepare:", app.panel.status_line, flush=True)
    driver.screenshot(FIG / "mfd_prepare_report.png")
    print("wrote mfd_prepare_report.png", flush=True)
    app.close()

if __name__ == "__main__":
    for name in sys.argv[1:]:
        globals()[name]()
