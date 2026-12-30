"""Shared fixtures for the chimol suite: keep tests off the user's real prefs.

App-level fixtures build the real ``MolViewPluginWindow``, which enables
window-state persistence -- so without isolation a test *reads* whatever
layout the user's last live session saved (a closed density window made seven
body-press tests fail), and the first drag in a test *rewrites* the user's
real preferences. Both directions are wrong, so every chimol test runs
against a throwaway settings directory unless the caller already pinned one.

Two things about *how* this is done are load-bearing, and both were wrong
before -- the isolation existed, was described exactly as above, and did not
work:

**The variable is chimol's own.** This set only ``CHISURF_SETTINGS_DIR``,
which :mod:`chimol.core.settings.dirs` has never read -- it reads
``CHIMOL_SETTINGS_DIR``. So the override never applied to chimol's own files
and every test read ``~/.chisurf/chimol_display.json``. It cost two failures
that looked like product defects: a background asserted black against a real
saved white, and a surface quality asserted ``splat`` against a real saved
``fast``. Both pass or fail depending on whose machine runs them, which is the
worst way for a test to be wrong.

``CHISURF_SETTINGS_DIR`` is still set below, for ChiSurf's own half.

The environment is also the *right* layer to isolate at, rather than calling
``settings_dir.set_settings_dir``: importing ``chisurf.plugins.chimol`` injects
ChiSurf's directory as a side effect, and most of these tests import it. The
environment wins over an injected directory precisely so a later import cannot
undo the isolation.

**The directory is set at import, not in a fixture.** ``_DISPLAY_CONFIG`` is
module-level state, loaded the first time :mod:`chimol.core.settings.config` is imported --
which happens while pytest *collects*, before any fixture runs. A
session-scoped ``autouse`` fixture is therefore already too late. ``conftest``
is imported before the test modules beside it, so the assignment below happens
in time.
"""

from __future__ import annotations

import functools
import os
import shutil
import tempfile
from pathlib import Path

import native_window
import pytest
from page_server import page_url  # noqa: F401 -- the fixture of the browser tests

#: Set at import time, for the reason in the module docstring. ``setdefault``
#: so a caller who pinned a directory keeps it -- including the one CI uses.
_SETTINGS_TMP = tempfile.mkdtemp(prefix="chimol-test-settings-")
_OWNED = []
# Demo material is not a preference: downloaded models and the containers built
# from them are checked for staleness and shared across runs. Resolved *before*
# the settings directory moves, or every run rebuilt each container (minutes
# apiece) inside the throwaway directory. Only the path is read; the display
# config is not loaded.
if not os.environ.get("CHIMOL_DEMO_CACHE"):
    from chimol.core.settings.dirs import settings_dir as _settings_dir

    os.environ["CHIMOL_DEMO_CACHE"] = str(_settings_dir() / "chimol_demos")
    _OWNED.append("CHIMOL_DEMO_CACHE")
for _var in ("CHIMOL_SETTINGS_DIR", "CHISURF_SETTINGS_DIR"):
    if not os.environ.get(_var):
        os.environ[_var] = _SETTINGS_TMP
        _OWNED.append(_var)


def _close(windows) -> None:
    for ref in windows:
        window = ref()
        if window is not None:
            window.close()


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef, request):
    """A window that a fixture opened is closed with the fixture, whatever its scope.

    Most tests open one and leave it. Its GPU device is a few megabytes on a graphics card and
    about 200 with the software adapter of a CI machine, where the suite ran out of memory.
    """
    result = yield
    windows = native_window.take_opened()
    if windows:
        fixturedef.addfinalizer(functools.partial(_close, windows))
    return result


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """A window that the test itself opened is closed after it."""
    try:
        return (yield)
    finally:
        _close(native_window.take_opened())


@pytest.fixture(scope="session", autouse=True)
def _isolated_chisurf_settings():
    """Tidy up what the import-time assignment above created."""
    yield
    for var in _OWNED:
        os.environ.pop(var, None)
    shutil.rmtree(_SETTINGS_TMP, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def _settings_isolation_actually_took(_isolated_chisurf_settings):
    """Fail loudly if chimol is still reading the real settings directory.

    A guard rather than a comment, because the failure this prevents is
    invisible: nothing errors, the suite simply starts asserting against
    whatever the developer last clicked. The previous isolation was broken for
    however long ``CHIMOL_SETTINGS_DIR`` has existed and nobody noticed, since
    the tests only fail on a machine whose saved settings happen to disagree.
    """
    from chimol.core.settings.dirs import settings_dir

    resolved = settings_dir()
    assert str(resolved).startswith(tempfile.gettempdir()) or str(resolved) == os.environ.get(
        "CHIMOL_SETTINGS_DIR", ""
    ), (
        f"chimol tests are reading {resolved}, which is a real settings "
        "directory. Every assertion about a default is now a statement about "
        "whoever ran them last."
    )


@pytest.fixture(scope="module")
def bond_family():
    """Register the bond family (sticks, lines, nonbonded) for a bare viewer.

    Those representations are built by chimol's in-tree ``representations``
    plugin, and plugins load with a ``Cmd``. A test that builds a ``Viewer()``
    the way a notebook would -- no host, no command object -- loads the plugin
    itself, exactly as ``Cmd.__init__`` would. Without it such a test passes
    only when an earlier test in the process happened to build a ``Cmd``.
    """
    from chimol.plugins import load_plugins
    from chimol.plugins.representations import plugin as _bond_plugin

    class _CmdStub:
        """No commands to unregister: the plugin adds representations only."""

        def unregister(self, owner):
            pass

        class panels:
            @staticmethod
            def unregister_owner(owner):
                pass

    loaded = load_plugins(_CmdStub(), [_bond_plugin])
    yield
    loaded.unload("representations")


def pytest_collection_modifyitems(items):
    """Allow these tests more time: the processor draws on the test machines, minutes on a slow one."""
    here = Path(__file__).parent
    for item in items:
        if here in item.path.parents and item.get_closest_marker("timeout") is None:
            item.add_marker(pytest.mark.timeout(960))  # `probe` stops its own process before that
