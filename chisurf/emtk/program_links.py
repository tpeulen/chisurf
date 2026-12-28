"""Follow a link from the documentation into the running program (``chisurf:tool/burst_selection``).

:mod:`chisurf.core.support.program_links` says what a link may be and refuses the rest; this module
does what an accepted one asks for: open a tool, load its example, start its tour, show a page of the
settings or a panel of the main window, choose a model. The way in is
:func:`chisurf.emtk.doc_links.open_link`, which every place that shows help already uses.

A link that names a control points at it: the step of the tool's guided tour about that control is
shown alone, with the control marked (:meth:`chisurf.emtk.help_guide.EmTkGuidedTour.point_at`).

Nothing here takes a command from the link. The verb selects one of the functions below, the name is
looked up in the program's own registers, and the control is compared with the names the tour holds.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path
from typing import Any

from emtk.i18n import tr

from chisurf.core.support import program_links as links
from chisurf.core.support.program_links import ProgramLink

logger = logging.getLogger(__name__)

__all__ = ["follow", "load_example", "run_in_tool"]

#: Where a tool keeps its own example when it is not a method of the app itself.
_EXAMPLE_OWNERS = ("model", "view_model", "vm", "controller", "panel", "gui", "_control")


def follow(url: str, origin: Any = None) -> str:
    """Do what the program link *url* asks for.

    Parameters
    ----------
    url : str
        The link, e.g. ``chisurf:tool/burst_selection#find``.
    origin : object, optional
        The app whose help or tour holds the link. A link to that same tool acts on it, not on a
        second window (a step inside Burst Analysis stays where it is).

    Returns
    -------
    str
        ``""`` when the link was followed, else one sentence for the user why not.
    """
    link = links.parse(url)
    why = links.problem(link)
    if link is None or why:
        logger.warning("refused the link %r: %s", url, why)
        return tr("This link leads nowhere in this version of ChiSurf.")
    if link.verb in ("tool", "example", "guide") and _is_tool(origin, link.name):
        return run_in_tool(origin, link)
    from chisurf.emtk.main_app import active_shell, host_in_shell

    shell = active_shell()
    if shell is None:
        return _in_own_window(link)
    if link.verb == "panel":
        return _show_panel(shell, link)
    if link.verb == "model":
        return _choose_model(shell, link)
    tool = "setup" if link.verb == "settings" else link.name

    def then() -> None:
        hosted = shell.instances(tool)[0]
        app = getattr(hosted.app, "_control", hosted.app)
        said = run_in_tool(app, link)
        if said:
            shell.status = said

    if not host_in_shell(tool, then):
        return tr("This tool is not part of this window.")
    return ""


def _is_tool(app: Any, tool: str) -> bool:
    """Whether *app* is the running *tool*: its guided tour is the one the tool ships."""
    from chisurf.emtk.help_guide import tour_for

    guide = links.guide_file(tool)
    tour = tour_for(app) if app is not None else None
    folder = getattr(tour, "base_dir", None)
    return guide is not None and folder is not None and Path(folder) == guide.parent


def run_in_tool(app: Any, link: ProgramLink) -> str:
    """The part of *link* that happens inside the open tool *app* (``""``, or why it could not)."""
    from chisurf.emtk.help_guide import tour_for

    if link.verb == "settings":
        app.select(link.name)
        app = app.child
    if link.verb == "example":
        return load_example(app)
    tour = tour_for(app)
    if link.verb == "guide" and tour is not None:
        tour.start()
    elif link.control and (tour is None or not tour.point_at(link.control)):
        return tr("The control this link points at is not shown here.")
    return ""


def load_example(app: Any) -> str:
    """Press *Load example* of the tool *app* (``""``, or why it could not)."""
    owners = [app, *(getattr(app, name, None) for name in _EXAMPLE_OWNERS)]
    owners += [v for k, v in getattr(app, "__dict__", {}).items() if k.endswith("_gui")]
    for name in ("load_example", "workspace_input_example"):
        for owner in owners:
            action = getattr(owner, name, None)
            if callable(action):
                action()
                return ""
    return tr("This tool has no example.")


def _show_panel(shell: Any, link: ProgramLink) -> str:
    from chisurf.emtk import fit_docks

    keys = {
        "read_data": fit_docks.READ_KEY,
        "datasets": fit_docks.DATASETS_KEY,
        "analysis": fit_docks.ANALYSIS_KEY,
        "plot_settings": fit_docks.PLOT_KEY,
    }
    # item_rects of a form of the main window are named "<prefix>.<control>".
    prefixes = {"read_data": "read", "datasets": "datasets", "analysis": "analysis"}
    key = keys.get(link.name, link.name)
    shell.docks.show(key)
    shell.docks.focus(key)
    if link.control:
        caption, text = links.panel_controls(link.name)[link.control]
        title = tr(caption or links.MAIN_PANELS[link.name])
        name = f"{prefixes[link.name]}.{link.control}"
        shell.point_at({"title": title, "text": text, "target": name})
    shell.request_frame()
    return ""


def _choose_model(shell: Any, link: ProgramLink) -> str:
    """Choose the model for the selected dataset; without one, the kind of data the model needs."""
    name, path = links.model_table()[link.name]
    datasets = shell.data.datasets
    session = shell.data.session
    if session is None:
        return tr("ChiSurf is still starting; try the link again in a moment.")
    if name not in shell.data.experiments():
        return tr("This link leads nowhere in this version of ChiSurf.")
    from chisurf.core.experiments.bootstrap import resolve_class

    title = str(getattr(resolve_class(path), "name", ""))
    if title and title in datasets.model_names():
        datasets.model = title
        return _show_panel(shell, ProgramLink("panel", "datasets", "model"))
    shell.data.read.experiment = name
    shell.data.read.experiment_changed(name)
    _show_panel(shell, ProgramLink("panel", "read_data", "experiment"))
    shell.data.status = tr("Add {experiment} data first, then choose the model {model}.").format(
        experiment=name, model=title or link.name
    )
    return ""


def _in_own_window(link: ProgramLink) -> str:
    """No main window in this process (a help window of its own): open the tool in a new one."""
    if link.verb in ("panel", "model"):
        return tr("This link works in the main window of ChiSurf: Help, Documentation.")
    tool = "setup" if link.verb == "settings" else link.name
    command = [sys.executable, "-m", "chisurf.emtk", "--plugin", tool, "--link", str(link)]
    try:
        subprocess.Popen(command)
    except OSError as error:
        logger.warning("could not start %s: %s", tool, error)
        return tr("The tool could not be opened.")
    return ""
