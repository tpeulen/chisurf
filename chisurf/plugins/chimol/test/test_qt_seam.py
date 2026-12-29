"""chimol imports no Qt, anywhere.

The rule
--------
chimol runs in hosts that have no Qt: a toolkit-free desktop window on GLFW,
ChiSurf's emtk surface, a notebook and a browser canvas. A module that imports
Qt is a module no host can use -- and the failure is rarely a clean
``ImportError``: where Qt is installed, it is a viewer that constructs a
``QWidget`` with no ``QApplication`` and takes a **SIGABRT**, or a reader that
opens a file dialog on a machine with no display. Pass the toolkit object in
from the host, or hand the data over as a NumPy array and let the host convert.

Why this is parsed rather than grepped
--------------------------------------
A comment about a dependency is not a dependency; the import graph is what
matters, so the import graph is what is read.
"""

from __future__ import annotations

import ast
import inspect
import pathlib

import pytest

#: The package root: the relocated engine (top-level ``chimol``, installed
#: from ``modules/chimol`` / ``~/dev/chimol``). Resolved through the import
#: system so the test follows the installation the host actually uses.
PACKAGE = pathlib.Path(inspect.getfile(__import__("chimol"))).resolve().parent


def _imports_qt(path: pathlib.Path) -> bool:
    """Whether *path* really imports Qt, by reading its import statements.

    Docstrings and comments do not count. Neither do ``TYPE_CHECKING``
    imports: they never execute, so they cannot pull a toolkit into a host
    that has none -- the same rule ``test_chisurf_seam.py`` applies to the
    chisurf dependency.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:  # pragma: no cover - a broken file is a different test
        return False
    for node in _runtime_nodes(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in ("qtpy", "PyQt5", "PyQt6", "PySide2", "PySide6"):
                    return True
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in ("qtpy", "PyQt5", "PyQt6", "PySide2", "PySide6"):
                return True
    return False


def _runtime_nodes(tree: ast.AST) -> list[ast.AST]:
    """Every node except the contents of ``if TYPE_CHECKING:`` blocks.

    ``ast.walk`` cannot prune, so the excluded nodes are collected from each
    ``TYPE_CHECKING`` guard's body and filtered out by identity.
    """
    excluded: set[int] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
        ):
            for child in node.body + node.orelse:
                for sub in ast.walk(child):
                    excluded.add(id(sub))
    return [n for n in ast.walk(tree) if id(n) not in excluded]


def _modules() -> list[pathlib.Path]:
    return sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)


def test_no_module_imports_qt():
    offenders = sorted(str(p.relative_to(PACKAGE)) for p in _modules() if _imports_qt(p))
    assert not offenders, "these modules import Qt:\n  " + "\n  ".join(offenders)


@pytest.mark.parametrize(
    "module",
    [
        "viewport/canvas.py",
        "hosts/native/canvas.py",
        "render/backend.py",
        "render/scene.py",
        "render/pack.py",
        "io/structure.py",
        "io/mesh_export.py",
        "core/colors.py",
        "core/settings/config.py",
    ],
)
def test_the_toolkit_free_core_stays_toolkit_free(module):
    """Named individually, because these are the ones that regress.

    The draw path, the renderer interface and the structure reader are used by
    every host; naming the files says which one broke.
    """
    path = PACKAGE / module
    # An assertion, not a skip: after a rename a stale entry would otherwise
    # pass silently for ever, and the file it names would be unguarded.
    assert path.is_file(), f"{module} does not exist -- update this list to the file's new path"
    assert not _imports_qt(path), f"{module} must not import Qt"
