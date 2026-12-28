"""Fixtures that keep an emtk plugin test off the user's real ChiSurf and MMFDB state.

Import both into a test module (``from chisurf.plugins.emtk_hermetic import hermetic, real_chisurf_untouched``): the first
points ``HOME`` and the settings / database environment at a temporary folder for every test, the second fails the
module if anything in the real ``~/.chisurf`` (apart from what every ChiSurf process writes there) changed. A module
with fixtures of its own compares two :func:`snapshot` with :func:`assert_untouched`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest


def real_home() -> Path:
    """The home folder of the account, also when a test or the caller of the tests has redirected ``HOME``.

    The password database knows it. Windows has none: there it is the home folder of the environment, which this module
    reads once, when it is imported and no test has run yet (:data:`REAL_HOME`).
    """
    if sys.platform == "win32":
        return Path.home()
    import pwd

    return Path(pwd.getpwuid(os.getuid()).pw_dir)


REAL_HOME = real_home()
REAL_CHISURF = REAL_HOME / ".chisurf"

#: Folders at the top of ``~/.chisurf`` that every process importing ChiSurf writes: session logs, bytecode.
_GENERATED = {"logs", "cache"}


def snapshot(root: Path = REAL_CHISURF, words: tuple[str, ...] = ()) -> dict:
    """What is below *root*: ``{path: (size, mtime_ns)}`` for a file, ``{path: None}`` for a folder.

    Left out is what a ChiSurf that is open beside the tests writes by itself: logs, crash logs, bytecode and the
    journal of the MMFDB's SQLite file. A folder counts by its existence only, as a lock file that comes and goes moves
    its time. *words* keeps the paths that contain one of them, for a tool whose neighbours save their own settings
    during the test.
    """
    state: dict[str, tuple[int, int] | None] = {}
    for folder, folders, files in os.walk(root):
        here = Path(folder).relative_to(root)
        generated = _GENERATED if here == Path() else set()
        folders[:] = [d for d in folders if d != "__pycache__" and d not in generated]
        state.update({(here / d).as_posix(): None for d in folders})
        for name in files:
            if name.endswith((".pyc", "-wal", "-shm")) or name.startswith("crash_"):
                continue
            try:
                stat = (Path(folder) / name).stat()
            except OSError:
                continue
            state[(here / name).as_posix()] = (stat.st_size, stat.st_mtime_ns)
    if words:
        state = {p: v for p, v in state.items() if any(w in p.lower() for w in words)}
    return state


def assert_untouched(before: dict, root: Path = REAL_CHISURF, words: tuple[str, ...] = ()) -> None:
    """Fail with the names of what was added, removed or changed below *root* since *before*."""
    now = snapshot(root, words)
    changed = sorted(p for p in before.keys() | now.keys() if before.get(p, "") != now.get(p, ""))
    assert not changed, f"a test changed the real {root}: {changed[:10]}"


@pytest.fixture(scope="module", autouse=True)
def real_chisurf_untouched():
    """Nothing in the real ``~/.chisurf`` changes while the module runs."""
    before = snapshot()
    yield
    assert_untouched(before)


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    """Temporary HOME, settings folder and metadata database for one test."""
    for name in ("settings", "mmfdb", "home"):
        (tmp_path / name).mkdir()
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return tmp_path
