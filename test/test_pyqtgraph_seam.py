"""Guard: pyqtgraph and chiplot are gone; plots are drawn with ``emtk.implot``.

**The rule: only emtk.** pyqtgraph was dropped first (W8), then chiplot, the plotting
layer that had stood in front of it: every plot is drawn in immediate mode with
``emtk.implot`` -- fit-window pages through :mod:`chisurf.emtk.fit_pages.pages.native`,
data-with-residuals through :mod:`chisurf.emtk.residual_plot`. Concretely:

* no file under ``chisurf/`` may import pyqtgraph or ``chisurf.chiplot``, and there is
  no allow-list to add yourself to;
* the ``chisurf/chiplot`` package does not exist;
* ``pixi.toml``, ``pyproject.toml`` and the conda recipe do not declare pyqtgraph;
* **if emtk cannot draw it, add it to emtk** (with tests, committed there).
"""

from __future__ import annotations

import ast
import pathlib
import re

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_PKG = _ROOT / "chisurf"
_IMPORT_RE = re.compile(r"^\s*(?:import\s+pyqtgraph|from\s+pyqtgraph)", re.MULTILINE)
_CHIPLOT_RE = re.compile(
    r"^\s*(?:from\s+chisurf\s+import\s+chiplot|(?:import|from)\s+chisurf\.chiplot)", re.MULTILINE
)
_DOCKAREA_RE = re.compile(
    r"^\s*(?:import\s+pyqtgraph\.dockarea|from\s+pyqtgraph\.dockarea\s+import|"
    r"from\s+pyqtgraph\s+import\s+dockarea)",
    re.MULTILINE,
)


def _current_importers() -> set[str]:
    found = set()
    for path in _PKG.rglob("*.py"):
        if _IMPORT_RE.search(path.read_text(encoding="utf-8", errors="ignore")):
            found.add(path.relative_to(_ROOT).as_posix())
    return found


def test_nothing_imports_pyqtgraph():
    """No file under ``chisurf/`` imports pyqtgraph; there is no allow-list."""
    offenders = sorted(_current_importers())
    assert not offenders, (
        "pyqtgraph was removed -- plot with emtk.implot instead:\n  " + "\n  ".join(offenders)
    )
    assert not (_ROOT / "test" / "pyqtgraph_import_allowlist.txt").exists(), (
        "the import allow-list is retired with the dependency"
    )


def test_nothing_imports_chiplot_and_it_is_gone():
    """chiplot was retired: no importer, no package, no ``.native`` allow-list."""
    offenders = sorted(
        path.relative_to(_ROOT).as_posix()
        for path in _PKG.rglob("*.py")
        if _CHIPLOT_RE.search(path.read_text(encoding="utf-8", errors="ignore"))
    )
    offenders += sorted(
        path.relative_to(_ROOT).as_posix()
        for path in (_ROOT / "test").rglob("*.py")
        if _CHIPLOT_RE.search(path.read_text(encoding="utf-8", errors="ignore"))
    )
    assert not offenders, "chiplot was retired -- plot with emtk.implot:\n  " + "\n  ".join(
        offenders
    )
    assert not (_PKG / "chiplot").exists(), "chisurf/chiplot is retired"
    assert not (_ROOT / "test" / "chiplot_native_allowlist.txt").exists()


@pytest.mark.parametrize("manifest", ["pixi.toml", "pyproject.toml", "rattler-recipe/recipe.yaml"])
def test_the_dependency_is_not_declared(manifest):
    """pyqtgraph is in no dependency list: the build files do not pull it in."""
    text = (_ROOT / manifest).read_text(encoding="utf-8")
    declared = [
        line.strip()
        for line in text.splitlines()
        if "pyqtgraph" in line.lower() and not line.strip().startswith("#")
    ]
    assert not declared, f"{manifest} still declares pyqtgraph: {declared}"


def test_no_pyqtgraph_dockarea():
    """``pyqtgraph.dockarea`` is deprecated repo-wide — use the chisurf DockArea.

    Replaced by ``chisurf.gui.widgets.dock_area.dock_area`` (DockArea /
    DockSplitter). This guard forbids reintroducing the pyqtgraph dock system.
    """
    offenders = sorted(
        path.relative_to(_ROOT).as_posix()
        for path in _PKG.rglob("*.py")
        if _DOCKAREA_RE.search(path.read_text(encoding="utf-8", errors="ignore"))
    )
    assert not offenders, (
        "pyqtgraph.dockarea is deprecated — use chisurf.gui.widgets.dock_area "
        "(DockArea / DockSplitter) instead:\n  " + "\n  ".join(offenders)
    )


def test_no_setting_or_ui_string_names_pyqtgraph():
    """No settings key and no user-facing string names the removed renderer.

    A setting that names pyqtgraph is a control that changes nothing -- Settings ▸ Plots
    showed a "pyqtgraph Configuration" section and a renderer choice with one option for
    as long as the keys were in ``settings_chisurf.yaml``. Shipped settings, view specs,
    guided tours and help pages are checked; the retired keys live on only in the
    migration that removes them from old settings files (``settings_utils.RETIRED_KEYS``).
    """
    import yaml

    offenders = []

    def keys(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if "pyqtgraph" in str(key).lower():
                    offenders.append(f"{path}/{key}")
                keys(value, f"{path}/{key}")
        elif isinstance(node, list):
            for value in node:
                keys(value, path)

    for settings in sorted((_PKG / "core" / "settings").glob("*.yaml")):
        keys(yaml.safe_load(settings.read_text(encoding="utf-8")), settings.name)
    ui_files = [
        *_PKG.rglob("*.view.json"),
        *_PKG.rglob("guide.json"),
        *_PKG.rglob("*guide*.json"),
        *_PKG.rglob("help.md"),
        *_PKG.rglob("*_help.md"),
        *_PKG.rglob("manifest.json"),
    ]
    for path in sorted(set(ui_files)):
        if "pyqtgraph" in path.read_text(encoding="utf-8", errors="ignore").lower():
            offenders.append(path.relative_to(_ROOT).as_posix())
    assert not offenders, "the removed renderer is still named in settings / UI text:\n  " + (
        "\n  ".join(offenders)
    )
