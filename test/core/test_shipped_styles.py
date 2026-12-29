"""emtk's style sheets in the user's folder: new versions arrive, edited ones stay."""

from __future__ import annotations

import subprocess

import pytest


@pytest.fixture
def styles(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path))
    return tmp_path / "styles"


def test_the_sheets_of_emtk_arrive_and_follow_its_versions(styles, monkeypatch, tmp_path):
    from chisurf.core.settings import settings_utils

    settings_utils.copy_styles_to_user_folder()
    assert (styles / "dark.css").read_bytes() == [
        p for p in settings_utils._shipped_styles() if p.name == "dark.css"
    ][0].read_bytes()

    (styles / "light.css").write_text("window { color: #123456; }")
    (styles / "mine.css").write_text("/* */")
    newer = tmp_path / "newer"
    newer.mkdir()
    for name in ("dark.css", "light.css"):
        (newer / name).write_text(f"/* the next {name} */")
    monkeypatch.setattr(settings_utils, "_shipped_styles", lambda: sorted(newer.glob("*.css")))
    settings_utils.copy_styles_to_user_folder()
    assert (styles / "dark.css").read_text() == "/* the next dark.css */"
    assert (styles / "light.css").read_text() == "window { color: #123456; }", "edited: it stays"
    assert (styles / "mine.css").read_text() == "/* */"


def test_an_unedited_sheet_of_an_earlier_version_is_replaced(styles):
    """Until December 2026 ChiSurf had sheets of its own and kept no record of what it copied."""
    from chisurf.core.settings import settings_utils

    old = subprocess.run(
        ["git", "show", "a8a02c449:chisurf/gui/styles/dark_blue.css"],
        capture_output=True,
        cwd=settings_utils.pathlib.Path(__file__).resolve().parents[2],
    )
    if old.returncode:
        pytest.skip("the history of the repository is not here")
    styles.mkdir()
    (styles / "dark_blue.css").write_bytes(old.stdout)
    settings_utils.copy_styles_to_user_folder()
    assert (styles / "dark_blue.css").read_bytes() != old.stdout


def test_every_look_of_the_menu_can_be_chosen(styles, monkeypatch):
    from emtk import theme as emtk_theme

    from chisurf.core.settings import theme

    before = emtk_theme.current_theme()
    monkeypatch.setattr(theme, "_STYLES_CACHE", None)
    try:
        for name in theme.available_styles():
            assert theme._apply(name) == name.removesuffix(".css") == emtk_theme.current_theme()
        with pytest.raises(KeyError):
            theme._apply("sepia.css")
    finally:
        emtk_theme.apply_theme(before)


def test_a_style_that_is_gone_starts_in_the_stored_theme(styles, monkeypatch):
    from emtk import theme as emtk_theme

    import chisurf.core.settings as settings
    from chisurf.core.settings import theme

    before = emtk_theme.current_theme()
    monkeypatch.setitem(settings.cs_settings, "gui", {"theme": "light", "style_sheet": "gone.css"})
    try:
        assert theme.apply_stored() == "light"
    finally:
        emtk_theme.apply_theme(before)
