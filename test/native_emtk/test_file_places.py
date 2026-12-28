"""The side list of the file dialogs: kept in the user's ChiSurf folder, with the working folder in it."""

from __future__ import annotations

import json

import pytest
from emtk import places

import chisurf
from chisurf.emtk import file_places


@pytest.fixture
def user_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setattr(places, "drives", list)
    places.clear()
    yield tmp_path / "settings"
    places.clear()


def test_favourites_are_kept_in_the_users_folder(user_folder, tmp_path):
    file_places.install()
    places.toggle_favourite(tmp_path)
    stored = json.loads((user_folder / "file_places.json").read_text(encoding="utf-8"))
    assert stored["favourites"] == [str(tmp_path)]
    places.configure(None)  # the next start
    assert places.favourites() == []
    file_places.install()
    assert places.favourites() == [str(tmp_path)]


def test_the_working_folder_is_offered_as_it_is_now(user_folder, tmp_path, monkeypatch):
    file_places.install()

    def offered():
        return {p.label: p.path for _heading, group in places.groups() for p in group}

    monkeypatch.setattr(chisurf, "working_path", None, raising=False)
    assert "Working folder" not in offered()
    monkeypatch.setattr(chisurf, "working_path", tmp_path)
    assert offered()["Working folder"] == str(tmp_path)
