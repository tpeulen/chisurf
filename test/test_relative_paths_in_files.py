"""A relative path in a file is written with ``/`` and found again on every system.

A project, a container or a file of ratings is written on Windows and opened on macOS, or the other
way round. ``str(path)`` spells ``data\\m000.ptu`` on Windows; elsewhere no such file exists, and the
data, the ratings or the image of a point were not found.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

#: Relative paths that go to no file, by module: why the separator of the system is right there.
KEPT = {
    "chisurf/core/project/link_repair.py": "shown in the window; `..` is compared with os.sep",
    "chisurf/plugins/core/code_editor/gui/editor_app.py": "Copy path: pasted on this computer",
    "chisurf/core/support/paths.py": "the shared function itself",
}


def _makes_relative(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("relative_to", "relpath")
    )


def _system_spelled(tree: ast.AST) -> list[int]:
    """Lines where a relative path becomes text with the separator of the system."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "str" and node.args and _makes_relative(node.args[0]):
                found.append(node.lineno)
        elif isinstance(node, ast.FormattedValue) and _makes_relative(node.value):
            found.append(node.lineno)
    inside = {  # Path(os.path.relpath(...)).as_posix() is what it should be
        id(node.args[0])
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Path"
        and node.args
    }
    for node in ast.walk(tree):
        if _makes_relative(node) and node.func.attr == "relpath" and id(node) not in inside:
            found.append(node.lineno)
    return sorted(set(found))


def test_no_module_writes_a_relative_path_with_the_separator_of_the_system():
    wrong = []
    for path in sorted((ROOT / "chisurf").rglob("*.py")):
        name = path.relative_to(ROOT).as_posix()
        if name in KEPT or "/test" in name or "cookiecutter" in name:
            continue
        source = path.read_text(encoding="utf-8")
        if "relative_to(" in source or "relpath(" in source:
            wrong += [f"{name}:{line}" for line in _system_spelled(ast.parse(source))]
    assert not wrong, (
        "relative paths go into files with `/`: use .as_posix() or "
        f"chisurf.core.support.paths.relative_text: {wrong}"
    )


@pytest.fixture
def folder(tmp_path):
    """A file in a subfolder, as a project or a measurement folder holds it."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "m000.ptu").write_bytes(b"photons")
    return tmp_path


@pytest.mark.parametrize("written", ["data/m000.ptu", "data\\m000.ptu"])
def test_both_spellings_name_the_file(folder, written):
    from chisurf.core.support.paths import from_relative, relative_text

    found = from_relative(folder, written)
    assert found.read_bytes() == b"photons"
    assert relative_text(found, folder) == "data/m000.ptu"
    assert relative_text(folder, folder / "data") == ".."


def test_a_name_with_a_backslash_is_left_alone(tmp_path):
    from chisurf.core.support.paths import from_relative, with_relative_keys

    try:
        (tmp_path / "a\\b.ptu").write_bytes(b"x")
    except OSError:
        pytest.skip("this system has no such file names")
    assert from_relative(tmp_path, "a\\b.ptu").is_file()
    assert with_relative_keys({"a\\b.ptu": 1}, tmp_path) in ({"a\\b.ptu": 1}, {"a/b.ptu": 1})


@pytest.mark.parametrize("separator", ["/", "\\"])
def test_a_project_finds_its_linked_file(folder, separator):
    from chisurf.core.project import links

    link = links.relativize(links.add_link(folder / "data" / "m000.ptu"), folder)
    assert link["relative"] == "data/m000.ptu"
    assert dict((n, v) for n, _t, v in links.object_tags(link, folder))["pto.link.path"] == (
        "data/m000.ptu"
    )
    moved = {**link, "container": "/gone/m000.ptu", "relative": f"data{separator}m000.ptu"}
    assert links.resolve(moved, folder).found == (folder / "data" / "m000.ptu").resolve()


@pytest.mark.parametrize("separator", ["/", "\\"])
def test_a_docking_project_finds_its_structures(folder, separator):
    from chisurf.plugins.modelling.fret.api import project

    base, structure = str(folder), str(folder / "data" / "m000.ptu")
    assert project._relativize(base, structure) == "data/m000.ptu"
    assert project._resolve(base, f"data{separator}m000.ptu") == structure
    outside = str(folder.parent / "elsewhere.pdb")
    assert project._relativize(base, outside) == outside


@pytest.mark.parametrize("separator", ["/", "\\"])
@pytest.mark.parametrize("browser", ["trace_browser", "tttr_image_browser"])
def test_ratings_of_files_in_subfolders_are_found(folder, browser, separator):
    from importlib import import_module

    metadata = import_module(f"chisurf.plugins.tttr.{browser}.core.metadata")
    records = {f"data{separator}m000.ptu": {"rating": 4}, "m001.ptu": {"rating": 1}}
    metadata.meta_path(folder).write_text(json.dumps(records), encoding="utf-8")
    assert metadata.load_meta(folder) == {
        "data/m000.ptu": {"rating": 4},
        "m001.ptu": {"rating": 1},
    }


def test_the_newer_of_two_spellings_counts(folder):
    from chisurf.core.support.paths import with_relative_keys

    records = {"data/m000.ptu": "new", "data\\m000.ptu": "old"}
    assert with_relative_keys(records, folder) == {"data/m000.ptu": "new"}


@pytest.mark.parametrize("separator", ["/", "\\"])
def test_a_container_finds_its_raw_file(folder, separator):
    from chisurf.plugins.core.formats import pto

    found = pto._follow_link(folder, Path(f"data{separator}m000.ptu"))
    assert found.read_bytes() == b"photons"


def test_names_of_tables_become_names_every_system_accepts():
    from chisurf.core.support.paths import valid_file_name

    assert valid_file_name("lifetimes G|G") == "lifetimes G_G"
    assert valid_file_name('a<b>:"/\\|?*c. ') == "a_b________c"
    assert valid_file_name("m000.bur") == "m000.bur"


def test_a_windows_command_keeps_its_folders(monkeypatch):
    from chisurf.core.support import paths

    line = r'"C:\Program Files\tool.exe" --out=C:\data "--name=a b"'
    # os.name belongs to the whole process: it is back before the fixtures touch a path again
    with monkeypatch.context() as patch:
        patch.setattr(paths.os, "name", "posix")
        posix = paths.split_command("run 'a b' c\\ d")
        patch.setattr(paths.os, "name", "nt")
        windows = paths.split_command(line)
    assert posix == ["run", "a b", "c d"]
    assert windows == [
        r"C:\Program Files\tool.exe",
        r"--out=C:\data",
        "--name=a b",
    ]


def test_an_argument_with_a_blank_stays_one_word(monkeypatch):
    from chisurf.core.support import paths

    with monkeypatch.context() as patch:
        patch.setattr(paths.os, "name", "posix")
        posix = paths.quote_argument("/a b/t.py")
        patch.setattr(paths.os, "name", "nt")
        windows = [paths.quote_argument(p) for p in (r"C:\Program Files\python.exe", r"C:\t.py")]
    assert posix == "'/a b/t.py'"
    assert windows == [r'"C:\Program Files\python.exe"', r"C:\t.py"]
