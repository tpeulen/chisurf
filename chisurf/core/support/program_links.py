"""Links from the documentation into the program: ``chisurf:tool/burst_selection#load_example``.

A help page, a manual page or a guide may name a part of the program and lead there. The link says
*what* is to be shown, never *how*: it holds a verb from the closed list :data:`VERBS`, the name of
one thing of that kind the program knows (a tool of the plugin manifests, a page of the settings, a
panel of the main window, a model of the register) and, after ``#``, the name of a control. Nothing
in it is evaluated, imported or passed on as a command, and a link with an unknown verb, name or
extra text is refused (:func:`parse`, :func:`problem`), so a page cannot carry code.

=====================================  =========================================================
``chisurf:tool/<tool>[#<control>]``    open the tool; point at a control its guided tour names
``chisurf:example/<tool>``             open the tool and load its example data
``chisurf:guide/<tool>``               open the tool and start its guided tour
``chisurf:settings/<page>[#<control>]``  open the settings on a page
``chisurf:panel/<panel>[#<control>]``  bring a panel of the main window to the front
``chisurf:model/<model>``              choose the experiment and the model in the main window
=====================================  =========================================================

This module knows the grammar, what exists, and the words a reader sees; it imports no toolkit, so
the web pages (``docs/_ext/program_links.py``) and the tests use the same table as the program.
Following a link is :mod:`chisurf.emtk.program_links`.
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

__all__ = [
    "MAIN_PANELS",
    "ProgramLink",
    "SCHEME",
    "VERBS",
    "caption",
    "control_names",
    "describe",
    "is_program_link",
    "has_example",
    "model_table",
    "panel_controls",
    "parse",
    "problem",
    "settings_pages",
    "tool_path",
    "tools",
]

SCHEME = "chisurf"
#: What a link may ask for, with the kind of thing its name must be.
VERBS = {
    "tool": "tool",
    "example": "tool",
    "guide": "tool",
    "settings": "settings page",
    "panel": "panel",
    "model": "model",
}
#: Verbs that may name a control after ``#``.
_WITH_CONTROL = frozenset({"tool", "settings", "panel"})
#: Panels of the main window a link may bring to the front, with their titles.
MAIN_PANELS = {
    "tools": "Tools",
    "read_data": "Read data",
    "datasets": "Datasets",
    "analysis": "Analysis",
    "plot_settings": "Plot settings",
    "log": "Log",
    "console": "Console",
}
_LINK = re.compile(r"^chisurf:([a-z]+)/([A-Za-z0-9][\w.-]*)(?:#([^#]{1,80}))?$")
_PACKAGE = Path(__file__).resolve().parents[2]
_PLUGINS = _PACKAGE / "plugins"
#: The forms of the main window's panels; their controls are what ``chisurf:panel/...#`` may name.
_PANEL_VIEWS = _PACKAGE / "emtk" / "views"


@dataclass(frozen=True)
class ProgramLink:
    """One parsed link: the verb, the thing it names and, optionally, a control of it."""

    verb: str
    name: str
    control: str = ""

    def __str__(self) -> str:
        return f"{SCHEME}:{self.verb}/{self.name}" + (f"#{self.control}" if self.control else "")


def is_program_link(url: object) -> bool:
    """Whether *url* is written in the program's own scheme (well formed or not)."""
    return str(url or "").strip().lower().startswith(SCHEME + ":")


def parse(url: object) -> ProgramLink | None:
    """The link *url* spells, or ``None`` when it is not a well-formed one with a known verb."""
    found = _LINK.match(str(url or "").strip())
    if found is None or found.group(1) not in VERBS:
        return None
    control = unquote(found.group(3) or "").strip()
    if control and (found.group(1) not in _WITH_CONTROL or not control.isprintable()):
        return None
    return ProgramLink(found.group(1), found.group(2), control)


@functools.lru_cache(maxsize=1)
def _manifests() -> dict[str, dict]:
    """The shipped tools' manifests by id, each with the folder it lies in (``"_folder"``)."""
    from chisurf.emtk.plugins import _manifest_paths

    found = {}
    for path in _manifest_paths(_PLUGINS):
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("id"):
            found[str(data["id"])] = {**data, "_folder": path.parent}
    return found


def tools() -> dict[str, dict]:
    """The tools that open a window, by plugin id (their manifests; do not change them)."""
    return {
        key: data
        for key, data in _manifests().items()
        if (data.get("entrypoints") or {}).get("emtk")
    }


@functools.lru_cache(maxsize=1)
def settings_pages() -> dict[str, str]:
    """The pages of the settings window: ``{key: title}``."""
    from chisurf.plugins.core.setup.gui.model import all_panels

    return {panel.key: panel.label for panel in all_panels()}


@functools.lru_cache(maxsize=1)
def model_table() -> dict[str, tuple[str, str]]:
    """The fit models of the register: ``{key: (name of the experiment, dotted path)}``.

    The key is the last part of the path the register names the model by
    (``tcspc_polarized``, ``GeneralFCSModel``): it does not change with the name a user sees.
    """
    from chisurf.core.experiments import packaged_experiment_config

    found = {}
    register = packaged_experiment_config() or {}
    shown = register.get("experiment_types") or {}
    for section, config in register.items():
        if not isinstance(config, dict):
            continue
        for path in config.get("models") or ():
            name = (shown.get(section) or {}).get("name") or config.get("name") or section
            found[str(path).rpartition(".")[2]] = (str(name), str(path))
    return found


def guide_file(tool: str) -> Path | None:
    """The guided tour of *tool* (``guide.json``), or ``None`` when it ships none."""
    return _resource(tool, "guide.json")


def help_file(tool: str) -> Path | None:
    """The help page of *tool* (``help.md``), or ``None`` when it ships none."""
    return _resource(tool, "help.md")


def _resource(tool: str, name: str) -> Path | None:
    data = _manifests().get(tool)
    if data is None:
        return None
    module = str((data.get("entrypoints") or {}).get("emtk") or "").partition(":")[0]
    folders = []
    if module.startswith("chisurf.plugins."):
        folders.append(_PLUGINS.joinpath(*module.split(".")[2:-1]))
    folders += [data["_folder"] / sub for sub in ("", "gui", "gui_parts")]
    return next((folder / name for folder in folders if (folder / name).is_file()), None)


@functools.cache
def control_names(tool: str) -> frozenset[str]:
    """The controls of *tool* a link may point at: those its guided tour names.

    The tour is the register because it is the one that is checked: the sweep over the tours
    proves for each name that the control is drawn (``test_guided_tour_reaches_its_last_step``).
    """
    path = guide_file(tool)
    if path is None:
        return frozenset()
    data = json.loads(path.read_text(encoding="utf-8"))
    names = set()
    for step in data.get("steps", []) if isinstance(data, dict) else data:
        target = step.get("target")
        if isinstance(target, dict):
            keys = ("name", "action", "key", "attr", "tab", "title", "panel")
            target = next((target[key] for key in keys if target.get(key)), "")
        if target:
            names.add(str(target))
    return frozenset(names)


@functools.cache
def panel_controls(panel: str) -> dict[str, tuple[str, str]]:
    """The controls of a panel of the main window: ``{name: (caption, description)}``.

    Read from the panel's form (``chisurf/emtk/views/<panel>.view.json``): a button by its action,
    a field by its attribute, a table by its source.
    """
    path = _PANEL_VIEWS / f"{panel}.view.json"
    if panel not in MAIN_PANELS or not path.is_file():
        return {}
    found: dict[str, tuple[str, str]] = {}

    def walk(item: object) -> None:
        if isinstance(item, list):
            for one in item:
                walk(one)
        elif isinstance(item, dict):
            name = item.get("action") or item.get("attr") or item.get("source")
            if name and item.get("description"):
                caption = str(item.get("label") or item.get("title") or "")
                found.setdefault(str(name), (caption, str(item["description"])))
            for key in ("sections", "buttons", "fields", "items"):
                walk(item.get(key))

    walk(json.loads(path.read_text(encoding="utf-8")).get("sections"))
    return found


@functools.cache
def has_example(tool: str) -> bool:
    """Whether *tool* offers *Load example* (its own, or the one of its Input section)."""
    data = _manifests().get(tool) or {}
    if any((a.get("from_workspace") or {}).get("example") for a in data.get("accepts") or ()):
        return True
    if "load_example" in control_names(tool):  # the tour points at the button
        return True
    return any(
        "def load_example(" in path.read_text(encoding="utf-8")
        for path in sorted(data["_folder"].rglob("*.py") if data else ())
        if not {"test", "tests"} & set(path.relative_to(data["_folder"]).parts)
    )


def problem(link: ProgramLink | None) -> str:
    """Why *link* cannot be followed (``""`` when it can): an unknown tool, page, panel or control."""
    if link is None:
        return "not a link of the form chisurf:<verb>/<name>"
    known: object
    controls: object = ()
    if link.verb == "settings":
        known = settings_pages()
        controls = control_names(_settings_tool(link.name))
    elif link.verb == "panel":
        known, controls = MAIN_PANELS, panel_controls(link.name)
    elif link.verb == "model":
        known = model_table()
    else:
        known, controls = tools(), control_names(link.name)
    if link.name not in known:
        return f"there is no {VERBS[link.verb]} {link.name!r}"
    if link.verb == "guide" and guide_file(link.name) is None:
        return f"{link.name} has no guided tour"
    if link.verb == "example" and not has_example(link.name):
        return f"{link.name} has no example"
    if link.control and link.control not in controls:  # type: ignore[operator]
        return f"{link.name} shows no control {link.control!r}"
    return ""


def _settings_tool(page: str) -> str:
    """The tool a page of the settings shows (``"updates"`` -> ``"updater"``), ``""`` without one."""
    from chisurf.plugins.core.setup.gui.model import all_panels

    path = next((panel.plugin for panel in all_panels() if panel.key == page), None)
    if not path:
        return ""
    folder = _PLUGINS / str(path)
    return next((key for key, data in _manifests().items() if data["_folder"] == folder), "")


def tool_path(tool: str) -> list[str]:
    """Where a user finds *tool*: the menu path, ending -- for a step of another tool -- in the step.

    ``["Spectroscopy", "Single-Molecule", "Burst Analysis", "H2MM"]``.
    """
    data = _manifests().get(tool) or {}
    name = [part.strip() for part in str(data.get("display_name") or tool).split(":")]
    host = str(data.get("opened_from") or "")
    if data.get("menu_hidden"):
        return [*tool_path(host), name[-1]] if host in _manifests() else name[-1:]
    return name


def caption(link: ProgramLink) -> str:
    """The words of a button that follows *link*: the name the program shows for its target."""
    if link.verb == "example":
        return "Load example"
    if link.verb == "guide":
        return "Guide"
    if link.verb == "settings":
        return settings_pages().get(link.name, link.name)
    if link.verb == "panel":
        return MAIN_PANELS.get(link.name, link.name)
    if link.verb == "model":
        return "Choose this model"
    return tool_path(link.name)[-1]


def describe(link: ProgramLink, translate: Callable[[str], str] = str) -> str:
    """One sentence for a tooltip and for the web page: what following *link* does in ChiSurf."""
    where = " → ".join(translate(part) for part in tool_path(link.name))
    text = {
        "tool": "In ChiSurf: opens {where}.",
        "example": "In ChiSurf: opens {where} and loads its example.",
        "guide": "In ChiSurf: opens {where} and starts its guided tour.",
        "settings": "In ChiSurf: opens the page {where} of the settings.",
        "panel": "In ChiSurf: shows the panel {where}.",
        "model": "In ChiSurf: chooses this model for {where} data.",
    }[link.verb]
    if link.verb == "settings":
        where = translate(settings_pages().get(link.name, link.name))
    elif link.verb == "panel":
        where = translate(MAIN_PANELS.get(link.name, link.name))
    elif link.verb == "model":
        where = model_table().get(link.name, ("", ""))[0]
    return translate(text).format(where=where)
