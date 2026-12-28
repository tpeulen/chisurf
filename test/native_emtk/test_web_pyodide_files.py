"""The page's own copy of Pyodide (``chisurf.web.pyodide_files``): complete, checked, no more."""

from __future__ import annotations

import hashlib
import json

import pytest

from chisurf.web import pyodide_files


@pytest.fixture
def source(tmp_path, monkeypatch):
    """A small stand-in for a Pyodide release: scipy needs numpy, numpy needs a library."""
    folder = tmp_path / "release"
    folder.mkdir()
    packages = {}
    for name, depends in (("libm", []), ("numpy", ["libm"]), ("scipy", ["numpy"]), ("other", [])):
        data = f"the files of {name}".encode()
        (folder / f"{name}.whl").write_bytes(data)
        packages[name] = {
            "file_name": f"{name}.whl",
            "sha256": hashlib.sha256(data).hexdigest(),
            "depends": depends,
        }
    core = {}
    for name in pyodide_files.CORE:
        text = json.dumps({"packages": packages}) if name.endswith(".json") else f"// {name}"
        (folder / name).write_text(text, encoding="utf-8")
        core[name] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
    monkeypatch.setattr(pyodide_files, "CORE", core)
    return folder


def test_the_packages_come_with_what_they_need_and_nothing_else(source, tmp_path):
    out = tmp_path / "out"
    size = pyodide_files.collect(out, ["SciPy"], str(source))
    names = {path.name for path in out.iterdir()}
    assert names == {*pyodide_files.CORE, "libm.whl", "numpy.whl", "scipy.whl"}
    assert size == sum(path.stat().st_size for path in out.iterdir())


def test_a_changed_file_is_refused(source, tmp_path):
    (source / "numpy.whl").write_bytes(b"something else")
    with pytest.raises(ValueError, match="numpy.whl.*checksum"):
        pyodide_files.collect(tmp_path / "out", ["scipy"], str(source))
    assert not (tmp_path / "out" / "numpy.whl").exists()


def test_a_package_pyodide_does_not_have_is_named(source, tmp_path):
    with pytest.raises(KeyError, match="chisurf"):
        pyodide_files.collect(tmp_path / "out", ["chisurf"], str(source))


def test_it_is_the_release_the_page_asks_for():
    """emtk names the release; another one would not load the wheels built for this one."""
    from emtk.web.serve import DEFAULT_PYODIDE_URL

    assert DEFAULT_PYODIDE_URL == pyodide_files.SOURCE + "pyodide.js"
