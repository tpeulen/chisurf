"""The two pictures of ``README.md`` (``docs/images/``).

``ChiSurf_ParameterGraph.png``  three fits and the links between their parameters as a graph
                                (**Tools → Views → Global View**);
``ChiSurf_Overview.png``        the main window with the global fit that joins the three.

The data are three measurements of Alexa 488 that the repository bundles
(``test/data/fcs/confocor3``; the autocorrelation of detector 1 of each, as the manual's FCS
chapter reads them). Each curve is fitted with 3-D diffusion and one bunching term. The
diffusion time, the shape factor and the bunching time of curves 2 and 3 follow curve 1; the
graph is taken then. A global fit over the three is added and run; the main window is taken
then. From the repository root, headless::

    CHISURF_SETTINGS_DIR=$(mktemp -d) MMFDB_SETTINGS_DIR=$(mktemp -d) IMP_BFF_GPU=off \
        python docs/guides/screenshots/readme_pictures.py [OUT_DIR]

The dataset selected at the end is the global one, so no folder is shown. The numbers of the fits
are printed. Read the PNGs afterwards: they are the first thing a visitor of the repository sees.
"""

from __future__ import annotations

import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, os.getcwd())
sys.path.insert(0, str(HERE))

#: The main window, and the Global View window.
MAIN_SIZE = (1900, 1100)
GRAPH_SIZE = (1400, 960)
#: The parameters of curves 2 and 3 that follow curve 1.
LINKED = ("td", "s", "bt")
#: Global View's **Layout**, **Spread** and **Node size (px)** for the graph. The spring layout
#: keeps the six arrows apart. The small spread makes **Fit view** zoom in, and the name of a
#: fit is cut at a width that grows with the zoom: at this one the three names are whole.
GRAPH_LAYOUT = "spring"
GRAPH_SPREAD = 0.52
GRAPH_NODE_SIZE = 5.0
#: Whether the panels Selection and View stay open beside the graph.
SIDE_PANELS = False
#: Wheel notches after **Fit view**, turned at the top of the graph, in the middle: one notch
#: out moves the graph out from under the small map in the lower right corner.
WHEEL_NOTCHES = -1.0
WHEEL_AT = (GRAPH_SIZE[0] / 2.0, 150.0)


def linked_fits(size=MAIN_SIZE):
    """The main window with the three curves read, fitted and linked; ``(driver, wait, uids)``."""
    import manual_fcs as mf
    import shell_driver as sd

    import chisurf as cs
    from chisurf.emtk.fit_docks import READ_KEY

    driver, wait = sd.shell(size=size)
    app = driver.app
    data = app.data

    # read the three curves through the Read data dock
    app.docks.focus(READ_KEY)
    data.read.experiment = "FCS"
    data.read.experiment_changed("FCS")
    data.read.setup = "Seidel Kristine"
    data.read.setup_changed("Seidel Kristine")
    driver.frame(3)
    for path in mf._a488_kristine_files():
        data.read.path = path
        driver.click("read.load")
        wait(lambda: sd.idle(app))
    app.docks.hide("start")

    # one fit per curve: the same equation and range, each fitted alone first
    uids = [mf._add_fit(driver, wait, f"A488_ACF_{n}", "Parse-Model") for n in (1, 2, 3)]
    x = cs.fits[0].data.x
    last = int(
        abs(x - 100.0).argmin()
    )  # the first point is afterpulsing, the tail past 100 ms noise
    for uid in uids:
        mf._formula(driver, wait, uid)
        mf._range(driver, wait, uid, last)
        sd.run(driver, wait)
        mf._report(app, uid, "alone")

    # curves 2 and 3 follow curve 1 in the diffusion time, the shape factor and the bunching time
    info = data.session.api.get_fit_info(fit_uid=uids[0])
    info = info.get("fit", info)
    parent = {p["name"]: p["uid"] for p in info["model"]["parameters_all"]}
    for uid in uids[1:]:
        sd.tile(app, first=uid)
        sd.show(driver, wait, uid)
        for name in LINKED:
            data.link_model_parameter(mf._row(app, name), parent[name])
            wait(lambda: sd.idle(app))
        sd.run(driver, wait)
        mf._report(app, uid, "linked")
    return driver, wait, uids


def global_view(
    path: pathlib.Path,
    layout: str = GRAPH_LAYOUT,
    spread: float = GRAPH_SPREAD,
    node_size: float | None = GRAPH_NODE_SIZE,
    side_panels: bool = SIDE_PANELS,
    size=GRAPH_SIZE,
    wheel: float = WHEEL_NOTCHES,
):
    """Global View on the session's fits, written to *path*.

    *layout*, *spread* and *node_size* are **Layout**, **Spread** and **Node size (px)** of its
    **View** panel. Without *side_panels* the panels **Selection** and **View** are closed, as
    their × does, and **Fit view** frames the graph in the wider panel. *wheel* notches are
    turned afterwards with the pointer at the top of the graph.
    """
    from emtk.testing import Driver

    import chisurf as cs
    from chisurf.plugins.core.globalview.gui.app import make_app
    from chisurf.plugins.core.globalview.gui.model import GlobalViewModel

    tool = make_app(GlobalViewModel(fits=lambda: list(cs.fits)), remember_layout=False)
    graph = Driver(tool, size)
    graph.frame(6)
    model = tool.model
    model.graph_layout, model.graph_scale = layout, float(spread)
    if node_size is not None:
        model.node_size = float(node_size)
        model.apply_node_size()
    if not side_panels:
        for title in ("Selection", "View"):
            tool.docks.hide(title)
        graph.frame(3)
    model.relayout()
    graph.frame(12)
    model.fit_view()
    graph.frame(6)
    fitted = model.control.editor.canvas.zoom
    if wheel:
        graph.wheel(float(wheel), at=WHEEL_AT)
        graph.frame(6)
    graph.hover((float(size[0]) - 12.0, 8.0))
    graph.frame(10)
    graph.screenshot(path)
    print(
        f"wrote {path.name} | {layout}, spread {spread}, node size {model.node_size:g} | "
        f"zoom {fitted:.2f} -> {model.control.editor.canvas.zoom:.2f} | {model.status} | "
        f"{[o.title for o in model.owners]}",
        flush=True,
    )
    tool.close()


def global_fit(driver, wait, uids) -> str:
    """Add a global fit, put the three fits into it and run it; its uid."""
    import manual_fcs as mf
    import shell_driver as sd

    from chisurf.emtk.fit_docks import DATASETS_KEY

    app = driver.app
    data = app.data
    app.docks.focus(DATASETS_KEY)
    data.datasets.select_dataset(mf._dataset(app, "Global Dataset"))
    data.datasets.model = "Global fit"
    driver.frame(3)
    known = {r["uid"] for r in data.datasets.fits}
    driver.click("datasets.add_fit")
    wait(lambda: sd.idle(app) and len({r["uid"] for r in data.datasets.fits} - known) == 1)
    glob = next(r["uid"] for r in data.datasets.fits if r["uid"] not in known)
    sd.show(driver, wait, glob)
    editor = data.editor
    candidate = editor.control_for("selected_candidate_fit")
    add = editor.action_for("press", "add_selected_fit")
    names = {r["uid"]: r["name"] for r in data.datasets.fits}
    for uid in uids:
        setattr(editor, candidate, names[uid])
        wait(lambda: sd.idle(app))
        driver.click(f"editor.{add}")
        wait(lambda: sd.idle(app))
    sd.run(driver, wait)
    mf._report(app, glob, "global")
    for uid in uids:
        mf._report(app, uid, "joint")
    return glob


def main(out: pathlib.Path) -> None:
    import shell_driver as sd

    import chisurf as cs

    out.mkdir(parents=True, exist_ok=True)
    driver, wait, uids = linked_fits()
    global_view(out / "ChiSurf_ParameterGraph.png")

    app = driver.app
    glob = global_fit(driver, wait, uids)
    joint = next(f for f in cs.fits if hasattr(f.model, "global_parameters_all"))
    members = len(joint.model.fits)
    assert members == len(uids), f"the global fit holds {members} of {len(uids)} fits"
    sd.tile(app, first=glob)
    for uid in uids:
        app.data.show_fit(uid)
        driver.frame(3)
    sd.show(driver, wait, glob)
    driver.hover((float(MAIN_SIZE[0]) - 300.0, float(MAIN_SIZE[1]) - 60.0))
    driver.frame(3)
    driver.screenshot(out / "ChiSurf_Overview.png")
    print("wrote ChiSurf_Overview.png", flush=True)
    os._exit(0)  # the shell's worker threads would keep the process


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "images")
