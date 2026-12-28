"""Keep this directory runnable on its own (offscreen Qt for the few tests that build the Qt reference)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from chisurf.plugins.emtk_hermetic import assert_untouched, snapshot


@pytest.fixture(autouse=True)
def real_settings_untouched():
    """The user's real ``~/.chisurf`` (apart from logs and bytecode) is exactly as it was after every test."""
    before = snapshot()
    yield
    assert_untouched(before)


@pytest.fixture(autouse=True)
def hermetic_settings(tmp_path, monkeypatch):
    """Every test (and every subprocess it starts) resolves settings, MMFDB and HOME inside a temporary folder.

    ``get_path('settings')`` reads ``CHISURF_SETTINGS_DIR`` at each call, so a test that forgot to redirect it would
    let a hosted panel (LUT Tools writes its preferences) reach the real ``~/.chisurf``.
    """
    folder = tmp_path / "_default_settings"
    folder.mkdir()
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(folder))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(folder))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(folder / "mmfdb.db"))
    monkeypatch.setenv("HOME", str(tmp_path / "_home"))
