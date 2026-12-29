"""The user's settings file overlays the packaged defaults and is only written on request.

Reading it never changes it: a key that nothing reads does nothing, a file that cannot be read
gives the defaults and stays where it is.
"""

from __future__ import annotations

import pathlib

import pytest
import yaml

from chisurf.core.settings import settings_utils

PACKAGED = pathlib.Path(settings_utils.__file__).parent / "settings_chisurf.yaml"


@pytest.fixture
def user_file(tmp_path, monkeypatch) -> pathlib.Path:
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    return tmp_path / "settings_chisurf.yaml"


def _defaults() -> dict:
    return yaml.safe_load(PACKAGED.read_text(encoding="utf-8"))


def test_the_users_values_win_and_the_file_is_not_touched(user_file):
    text = yaml.safe_dump(
        {
            "gui": {"plot": {"line_width": 3.5, "no_such_setting": 1}, "language": "fr"},
            "no_such_section": {"a": 1},
        }
    )
    user_file.write_text(text, encoding="utf-8")

    settings = settings_utils.get_chisurf_settings(user_file)

    assert settings["gui"]["plot"]["line_width"] == 3.5 and settings["gui"]["language"] == "fr"
    assert settings["gui"]["plot"]["grid_alpha"] == _defaults()["gui"]["plot"]["grid_alpha"]
    assert user_file.read_text(encoding="utf-8") == text


def test_no_user_file_is_the_defaults_and_creates_nothing(user_file):
    assert settings_utils.get_chisurf_settings(user_file) == _defaults()
    assert not user_file.exists()


@pytest.mark.parametrize("text", ['gui:\n  language: "open\n', "- a list\n", "", "\x00"])
def test_a_broken_file_gives_the_defaults_and_stays(user_file, text):
    user_file.write_text(text, encoding="utf-8")

    assert settings_utils.get_chisurf_settings(user_file) == _defaults()
    assert user_file.read_text(encoding="utf-8") == text


def test_saving_keeps_a_file_that_cannot_be_read_beside_the_new_one(user_file):
    broken = 'gui:\n  language: "open\nmmfdb:\n  default_user_id: me\n'
    user_file.write_text(broken, encoding="utf-8")

    assert settings_utils.update_settings_section("fret", {"rda_min": 5.0})

    assert yaml.safe_load(user_file.read_text(encoding="utf-8")) == {"fret": {"rda_min": 5.0}}
    kept = user_file.with_name("settings_chisurf.yaml.unreadable")
    assert kept.read_text(encoding="utf-8") == broken


def test_each_writer_changes_its_own_keys_only(user_file):
    user_file.write_text(yaml.safe_dump({"fret": {"tau0": 4.0}}), encoding="utf-8")

    assert settings_utils.set_fret_rda_axis(10, 120, 64, "lin")
    assert settings_utils.set_optimization_settings(sampling={"steps": 7}, mcts={"width": 2})
    assert settings_utils.set_mmfdb_login_settings({"default_user_id": "me"})

    assert yaml.safe_load(user_file.read_text(encoding="utf-8")) == {
        "fret": {"tau0": 4.0, "rda_min": 10.0, "rda_max": 120.0, "rda_resolution": 64}
        | {"rda_scale": "lin"},
        "optimization": {"sampling": {"steps": 7}, "mcts": {"width": 2}},
        "mmfdb": {"default_user_id": "me"},
    }


def test_the_folder_gets_the_files_a_user_edits_and_no_others(user_file):
    settings_utils.copy_settings_to_user_folder()

    names = {path.name for path in user_file.parent.iterdir() if path.is_file()}
    assert names == set(settings_utils.USER_COPIES)
