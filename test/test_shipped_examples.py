"""The examples that are shipped can be opened, and what they import exists.

*File, Open Notebook* of the code editor lists ``examples/notebooks``. A module that moves
leaves an example behind that stops at its first line, and no other test imports it.
"""

from __future__ import annotations

import ast
import importlib
import json
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

#: Examples that cannot run, and why (known-issues: "Six shipped examples use modules that are
#: gone"). An entry goes when its example is repaired or removed.
GONE = {
    "fdb_burst_selection_roundtrip.py": "chisurf.core.mmfdb has no FluorescenceDatabase",
    "fret_examples.py": "chisurf.plugins.modelling.fret has no docking and no bootstrap",
    "notebooks/fdb_burst_selection_roundtrip.ipynb": "chisurf.core.mmfdb has no FluorescenceDatabase",
    "notebooks/mem_sampling_minimal.ipynb": "maxent_decay.fmem is gone",
    "notebooks/old/FRET-BVA_int.ipynb": "written for modules that are gone",
    "notebooks/Reaction_SSA_Example.ipynb": "not a readable notebook",
}


def _sources(path: Path) -> list[str]:
    """The Python code of a script, or of the code cells of a notebook without its ``%`` lines."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        return [text]
    return [
        "\n".join(
            "" if line.lstrip().startswith(("%", "!")) else line
            for line in "".join(cell["source"]).splitlines()
        )
        for cell in json.loads(text)["cells"]
        if cell["cell_type"] == "code"
    ]


def _imports(source: str) -> list[tuple[str, str | None]]:
    """``(module, name)`` of what *source* imports from ChiSurf."""
    wanted: list[tuple[str, str | None]] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            wanted += [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            wanted += [(node.module, alias.name) for alias in node.names]
    return [(module, name) for module, name in wanted if module.split(".")[0] == "chisurf"]


def _missing(path: Path) -> list[str]:
    """What the example imports from ChiSurf and does not get."""
    missing = []
    for source in _sources(path):
        for module, name in _imports(source):
            try:
                found = importlib.import_module(module)
                if name and name != "*" and not hasattr(found, name):
                    importlib.import_module(f"{module}.{name}")
            except ImportError:
                missing.append(f"{module}.{name}" if name else module)
    return missing


def _examples() -> list[str]:
    files = [p for kind in ("*.py", "*.ipynb") for p in EXAMPLES.rglob(kind)]
    return sorted(
        p.relative_to(EXAMPLES).as_posix() for p in files if ".ipynb_checkpoints" not in p.parts
    )


@pytest.mark.parametrize("name", [n for n in _examples() if n not in GONE])
def test_the_example_opens_and_finds_what_it_imports(name):
    assert _missing(EXAMPLES / name) == []


@pytest.mark.parametrize("name", sorted(GONE))
def test_the_list_of_broken_examples_is_true(name):
    """An example that was repaired or removed leaves the list."""
    try:
        assert _missing(EXAMPLES / name)
    except json.JSONDecodeError:
        pass
