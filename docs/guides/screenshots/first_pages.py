"""Window pictures of the pages a reader meets first: Getting started and Settings.

These pictures had no script; they were made by hand in October and show buttons that have been
renamed since. This script makes them again, and two new ones for the first hour:

``start_page``     the Start page of the empty window            getting_started/figures/start_page.png
``first_fit``      Load example, Add fit, Fit: the first result  getting_started/figures/first_fit.png
``task_colors``    five tools open, one colour per task          images/native_window_task_colors.png
``theme_light``    the light theme with a lifetime fit           images/settings_theme_light.png
``fonts_zoom125``  the window at a magnification of 125 %        images/settings_fonts_zoom125.png

From the repository root::

    IMP_BFF_GPU=off python docs/guides/screenshots/first_pages.py [name ...]

Without a name all five are made. ``CHISURF_SHOT_ROOT`` names another folder than ``docs/`` to write
into (for a trial run that leaves the documentation as it is). The window shows where its data lies,
so the settings and the sample decay are put into a folder with a neutral name first
(``CHISURF_SHOT_DATA``, by default ``/tmp/chisurf-pictures``): no picture shows a user's folder.
Read every PNG afterwards.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _path in (str(REPO), str(HERE)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

DATA = pathlib.Path(os.environ.get("CHISURF_SHOT_DATA", "/tmp/chisurf-pictures"))
shutil.rmtree(DATA, ignore_errors=True)
(DATA / "settings").mkdir(parents=True)
os.environ["CHISURF_SETTINGS_DIR"] = str(DATA / "settings")

import manual_shell  # noqa: E402  (after the settings folder is named)
from manual_shell import ManualShell  # noqa: E402

shutil.copytree(manual_shell.IBH, DATA / "ibh_sample")
manual_shell.IBH = DATA / "ibh_sample"

ROOT = pathlib.Path(os.environ.get("CHISURF_SHOT_ROOT", REPO / "docs"))
SIZE = (1440, 900)
#: The tools of the task-colour picture, in the order they are opened; the last one is in front.
TASK_TOOLS = ("lltf", "hmm", "imaging_tools", "help", "batch_analysis")


def _write(shell: ManualShell, relative: str) -> pathlib.Path:
    """Write the whole window to ``ROOT / relative``."""
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    shell.driver.frame(4)
    shell.driver.screenshot(path)
    print("wrote", relative, flush=True)
    return path


def _tools_built(shell: ManualShell) -> bool:
    return all(hosted.build is None for hosted in shell.app.hosted.values())


def start_page() -> None:
    """The empty window as it opens: the Start page in the workspace."""
    shell = ManualShell(SIZE)
    shell.app.docks.confine = True
    shell.frames(6)
    _write(shell, "getting_started/figures/start_page.png")
    shell.close()


def first_fit() -> None:
    """The first hour's first result: the example curve read, a fit added and run."""
    shell = ManualShell(SIZE)
    shell.app.docks.confine = True
    shell.frames(4)
    count = len(shell.data.datasets.datasets)
    shell.driver.click("start.load_example")  # the button Load example of the Start page
    shell.settle(
        lambda: shell.idle() and len(shell.data.datasets.datasets) > count, "the example curve"
    )
    row = shell.data.datasets.datasets[-1]
    print("example:", row.get("name"), row.get("experiment"), flush=True)
    shell.add_fit(shell.data.datasets.model, row)
    shell.show_analysis()
    shell.run_fit()
    shell.app.docks.hide("start")  # closed with its ×: the fit window alone in the workspace
    shell.app.tile_windows()
    fit = shell.fit()
    print("first fit: model", fit.model.name, "chi2r %.3f" % float(fit.chi2r), flush=True)
    for parameter in fit.model.parameters:
        print("   %-12s %.5g" % (parameter.name, float(parameter.value)), flush=True)
    _write(shell, "getting_started/figures/first_fit.png")
    shell.close()


def task_colors() -> None:
    """Five tools of five tasks open as docks; Batch Analysis in front."""
    shell = ManualShell(SIZE)
    shell.app.docks.confine = True
    for tool in TASK_TOOLS:
        shell.app.open_plugin(tool)
        shell.settle(lambda: _tools_built(shell), tool, timeout=300.0)
    shell.frames(6)
    _write(shell, "images/native_window_task_colors.png")
    shell.close()


def theme_light() -> None:
    """The light theme with a lifetime fit of the IBH sample decay, the fit window filling the workspace."""
    from emtk import theme

    shell = ManualShell(SIZE)
    shell.app.docks.confine = True
    shell.ibh_fit(free=("t0",))
    shell.app.docks.hide("start")  # closed with its ×, as a user does once a fit is there
    shell.app.tile_windows()
    before = theme.current_theme()
    theme.apply_theme("light")  # not saved: the scratch settings folder is thrown away anyway
    shell.frames(6)
    _write(shell, "images/settings_theme_light.png")
    theme.apply_theme(before)
    shell.close()


def fonts_zoom125() -> None:
    """The window at a magnification of 125 %, the Documentation dock open.

    The plain test driver draws at 100 % whatever the setting says; the realistic one follows the
    interface magnification as a real window does, so this picture uses it.
    """
    import time

    from emtk import fonts
    from emtk.testing_realistic import RealisticDriver

    from chisurf.emtk.main_app import EmtkShellApp
    from chisurf.emtk.session import start_session
    from chisurf.server.session import SessionState

    app = EmtkShellApp()
    app.data.adopt(
        start_session(state=SessionState())
    )  # a window with its session, as a user has it
    driver = RealisticDriver(app, SIZE, real_painter=True)
    driver.frame(3)
    before = fonts.zoom()
    fonts.update(zoom=1.25)
    app.open_plugin("help")
    end = time.monotonic() + 300.0
    while not all(hosted.build is None for hosted in app.hosted.values()):
        if time.monotonic() > end:
            raise TimeoutError("the Documentation dock")
        driver.frame(1)
        time.sleep(0.02)
    driver.frame(8)
    print("magnification:", fonts.zoom(), flush=True)
    path = ROOT / "images" / "settings_fonts_zoom125.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    driver.screenshot(path)
    print("wrote images/settings_fonts_zoom125.png", flush=True)
    fonts.update(zoom=before)
    app.close()


SHOTS = {
    "start_page": start_page,
    "first_fit": first_fit,
    "task_colors": task_colors,
    "theme_light": theme_light,
    "fonts_zoom125": fonts_zoom125,
}


def main(names: list[str]) -> None:
    """Make the pictures named (all without a name)."""
    for name in names or list(SHOTS):
        SHOTS[name]()


if __name__ == "__main__":
    main(sys.argv[1:])
