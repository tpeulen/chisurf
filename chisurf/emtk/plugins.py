"""Native plugin discovery that does not import the Qt application or plugins."""

from __future__ import annotations

import copy
import importlib
import json
from pathlib import Path

_launch_options: dict = {}


#: The shipped plugin tree's manifests, read once per process: walking ``chisurf/plugins`` costs ~100 ms, and a hub
#: resolves a tool through :func:`load_plugin` on its first frame. User plugins live outside this tree.
_shipped: dict[str, dict] | None = None


def manifests(root: str | Path | None = None) -> dict[str, dict]:
    """Every plugin manifest under *root* (default: the shipped ``chisurf/plugins``), by id; a fresh copy."""
    global _shipped
    if root is None:
        if _shipped is None:
            _shipped = _read_manifests(Path(__file__).resolve().parents[1] / "plugins")
        return copy.deepcopy(_shipped)
    return _read_manifests(Path(root))


def manifest(plugin_id: str) -> dict | None:
    """One shipped plugin's manifest (a fresh copy), without copying every other manifest.

    :func:`manifests` deep-copies the whole catalogue (~50 ms): fine once, not from a frame.
    """
    global _shipped
    if _shipped is None:
        manifests()
    entry = _shipped.get(plugin_id) if _shipped is not None else None
    return copy.deepcopy(entry) if entry is not None else None


#: Folders that hold no plugin manifest: walking them (test data, caches) was most of the cost of
#: the first frame of a hub (0.6 s under load), which reads the catalogue for one manifest.
_NOT_PLUGINS = frozenset(
    {"__pycache__", "tests", "test", "data", "docs", "node_modules", "build", "dist"}
)


def _manifest_paths(root: Path) -> list[Path]:
    import os

    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [
            d
            for d in dirs
            if d not in _NOT_PLUGINS and not d.startswith(".") and "cookiecutter" not in d
        ]
        if "manifest.json" in files:
            found.append(Path(folder) / "manifest.json")
    return sorted(found)


def _read_manifests(root: Path) -> dict[str, dict]:
    found = {}
    for path in _manifest_paths(root):
        if "cookiecutter" in str(path):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("id") or not data.get("version"):
            continue
        key = data["id"]
        if key in found:
            raise ValueError(f"Duplicate plugin id: {key}")
        found[key] = data
    return found


def native_factory(plugin_id: str, root: str | Path | None = None) -> str:
    entry = manifest(plugin_id) if root is None else manifests(root).get(plugin_id)
    if entry is None:
        raise KeyError(f"Unknown plugin: {plugin_id}")
    spec = entry.get("entrypoints", {}).get("emtk")
    if not spec:
        raise ValueError(f"Plugin {plugin_id!r} has no verified native factory declaration yet")
    return spec


def load_plugin(
    plugin_id: str,
    *,
    locale: str | None = None,
    root: str | Path | None = None,
    persist: bool = True,
    restore_files: bool = True,
):
    """Construct a declared EMTK control, preserving source identities in translation.

    *restore_files* ``False``: the settings of the last opening come back, its data files do not
    (the shell opens every tool without the files it had).
    """
    from .frame_modules import import_frame_modules
    from .i18n import install

    # Before the app can start a worker (a no-op on the shell's build thread, which has them).
    import_frame_modules()
    spec = native_factory(plugin_id, root)
    install(locale)
    module, attribute = spec.split(":", 1)
    app = getattr(importlib.import_module(module), attribute)()
    if persist:
        entry = manifest(plugin_id) if root is None else manifests(root).get(plugin_id)
        statefulness = (entry or {}).get("statefulness")
        if statefulness is False or (
            isinstance(statefulness, dict) and not statefulness.get("enabled", True)
        ):
            persist = False
    if persist:
        from .state import attach_native_state

        attach_native_state(plugin_id, app, restore_files=restore_files)
    return app


def configure_launch(
    plugin_id: str,
    locale: str | None = None,
    path: str | None = None,
    anchor: str | None = None,
    link: str | None = None,
) -> None:
    _launch_options.update(plugin_id=plugin_id, locale=locale, path=path, anchor=anchor, link=link)


def make_selected_app():
    app = load_plugin(_launch_options["plugin_id"], locale=_launch_options.get("locale"))
    path = _launch_options.get("path")
    if path:
        model = app.model
        if _launch_options["plugin_id"] == "help":
            if not model.open_page(path, anchor=_launch_options.get("anchor")):
                raise ValueError(f"Could not open document: {path}")
        elif _launch_options["plugin_id"] == "code_editor":
            anchor = _launch_options.get("anchor")
            line = int(anchor) if anchor and anchor.isdecimal() else None
            if model.open_file(path, line=line) is None:
                raise ValueError(f"Could not open source: {path}")
        else:
            raise ValueError("--path is supported for help and code_editor")
    if _launch_options.get("link"):
        from chisurf.core.support import program_links
        from chisurf.emtk.program_links import run_in_tool

        link = program_links.parse(_launch_options["link"])
        if link is not None and not program_links.problem(link):
            run_in_tool(app, link)
    return app
