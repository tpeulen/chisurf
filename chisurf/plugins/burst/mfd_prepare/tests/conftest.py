"""Every test here runs on temporary settings and a temporary HOME, and proves the real ~/.chisurf was not touched."""

import time
from pathlib import Path

import pytest

from chisurf.plugins.emtk_hermetic import assert_untouched, snapshot


@pytest.fixture(autouse=True)
def hermetic_user_settings(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("HOME", str(home))
    before = snapshot()
    yield
    assert_untouched(before)


@pytest.fixture
def no_failed_draws(caplog):
    yield
    bad = [r.getMessage() for r in caplog.records if r.levelno >= 40]
    assert not bad, bad[:3]
