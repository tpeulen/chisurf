"""Settings ▸ Theme, used the way a person does: look at the cards, click one, reset, go to Styles.

What is checked is what the window then draws in and what was written: emtk's theme in force and the
``gui`` block in the (temporary) settings file. Hermetic: the settings folder is a temporary one
(``conftest.hermetic_settings``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import yaml
from emtk import style, theme
from emtk.testing import Driver

from chisurf.core.settings import settings_utils
from chisurf.core.settings import theme as stored_theme
from chisurf.plugins.core.setup.gui.theme_app import VIEW_JSON, ThemeSettingsApp, card_grid
from chisurf.plugins.core.setup.gui.theme_model import (
    COLOURS,
    THEME_CORNERS,
    ThemeSettingsModel,
)


@pytest.fixture(autouse=True)
def _theme_and_back(monkeypatch):
    from emtk.backdrop import modal_blur, set_modal_blur

    import chisurf.core.settings as settings

    known, before, blur = dict(theme.THEMES), theme.current_theme(), modal_blur()
    theme.set_adjustments(theme.Adjustments())
    monkeypatch.setitem(settings.cs_settings, "gui", dict(settings.cs_settings.get("gui") or {}))
    settings_utils.copy_styles_to_user_folder()
    theme.apply_theme("dark")
    yield
    theme.THEMES.clear()
    theme.THEMES.update(known)
    theme.set_adjustments(theme.Adjustments())
    theme.apply_theme(before)
    set_modal_blur(blur)


def _folder() -> Path:
    return Path(os.environ["CHISURF_SETTINGS_DIR"])


def _stored() -> dict:
    text = (_folder() / "settings_chisurf.yaml").read_text(encoding="utf-8")
    return (yaml.safe_load(text) or {})["gui"]


def _driver(size=(900, 620)) -> tuple[ThemeSettingsApp, Driver]:
    app = ThemeSettingsApp()
    drv = Driver(app, size=size)
    drv.frame(3)
    return app, drv


def _sections(sections):
    for section in sections:
        yield section
        yield from _sections(section.get("sections") or [])


def test_every_control_is_described_and_bound():
    model = ThemeSettingsModel(persist=False)
    for section in _sections(json.loads(VIEW_JSON.read_text(encoding="utf-8"))["sections"]):
        if section["type"] != "button_row":
            assert section.get("description"), section
        if section.get("attr"):
            assert isinstance(getattr(type(model), section["attr"]), property)
        for button in section.get("buttons") or []:
            assert button["description"] and callable(getattr(model, button["action"]))


def test_there_is_a_card_for_every_style_of_the_menu():
    app, _drv = _driver()
    names = [name.removesuffix(".css") for name in stored_theme.available_styles()]
    assert [entry.name for entry in app.model.entries()] == names
    assert {f"theme.{name}" for name in names} <= set(app.item_rects)
    assert {"dark", "light", "classic_dark", "classic_light"} <= set(names)
    assert not any(entry.own for entry in app.model.entries())


@pytest.mark.parametrize("name", ["light", "dark_violet", "classic_dark"])
def test_a_click_uses_the_theme_and_keeps_it(name):
    app, drv = _driver()
    drv.click(f"theme.{name}")
    drv.frame(2)
    assert theme.current_theme() == app.model.current == name
    assert style.WINDOW_BG == tuple(stored_theme.read(name).palette["WINDOW_BG"])
    assert _stored()["style_sheet"] == f"{name}.css"
    assert "saved" in app.model.status
    # the next start
    theme.apply_theme("dark")
    assert stored_theme.apply_stored() == name


def test_what_a_card_shows_is_what_a_click_gives():
    model = ThemeSettingsModel(persist=False)
    for entry in model.entries():
        stored_theme._apply(entry.name)
        assert style.WINDOW_BG == tuple(entry.look.palette["WINDOW_BG"]), entry.name
        assert style.METRICS["frame_rounding"] == entry.look.metrics["frame_rounding"], entry.name


def test_looking_at_the_cards_changes_nothing():
    app, drv = _driver()
    before = (theme.current_theme(), style.WINDOW_BG, dict(style.METRICS))
    drv.hover("theme.light")
    drv.frame(3)
    assert (theme.current_theme(), style.WINDOW_BG, dict(style.METRICS)) == before
    assert not (_folder() / "settings_chisurf.yaml").exists() or "style_sheet" not in _stored()
    assert app.model.current == "dark"


def test_a_style_sheet_of_ones_own_has_a_card_and_a_broken_one_does_no_harm():
    app, drv = _driver()
    sheet = _folder() / "styles" / "petrol_blue.css"
    sheet.write_text(":root { --window-bg: #17303a; --frame-rounding: 0px; }", encoding="utf-8")
    (_folder() / "styles" / "broken.css").write_bytes(b"\xff\xfe\x00:root {")
    stored_theme._STYLES_CACHE = None
    drv.frame(2)
    entry = next(e for e in app.model.entries() if e.name == "petrol_blue")
    assert entry.own and entry.label == "Petrol Blue"
    assert "broken" not in [e.name for e in app.model.entries()]
    drv.click("theme.petrol_blue")
    drv.frame(2)
    assert style.WINDOW_BG[:3] == (0x17, 0x30, 0x3A)
    # edited while the page is open: the card follows
    sheet.write_text(":root { --window-bg: #203a17; }", encoding="utf-8")
    os.utime(sheet, (1, 1))
    entry = next(e for e in app.model.entries() if e.name == "petrol_blue")
    assert tuple(entry.look.palette["WINDOW_BG"])[:3] == (0x20, 0x3A, 0x17)


def test_reset_returns_to_the_shipped_theme():
    app, drv = _driver()
    drv.click("theme.light")
    drv.frame(2)
    drv.click("reset_defaults")
    drv.frame(2)
    assert app.model.current == stored_theme.DEFAULT
    assert _stored()["style_sheet"] == f"{stored_theme.DEFAULT}.css"


def test_the_blur_switch_is_the_one_of_the_menu():
    from emtk.backdrop import modal_blur

    app, drv = _driver()
    before = modal_blur()
    drv.click("modal_blur")
    drv.frame(1)
    assert modal_blur() is (not before) and app.model.modal_blur is (not before)
    assert _stored()["modal_blur"] is (not before)


@pytest.mark.parametrize("width", [230.0, 400.0, 660.0, 960.0, 1800.0])
def test_the_cards_fill_the_width_and_never_leave_it(width):
    from emtk.theme_preview import CARD_SIZE

    columns, card = card_grid(width, 8)
    assert 1 <= columns <= 8
    assert columns * card + (columns - 1) * 8.0 <= width + 0.01
    assert card >= CARD_SIZE[0] or columns == 1


@pytest.mark.parametrize("size", [(900, 620), (520, 400)])
def test_cards_do_not_overlap_and_the_rest_starts_at_the_left_again(size):
    app, drv = _driver(size)
    cards = [rect for key, rect in app.item_rects.items() if key.startswith("theme.")]
    for i, a in enumerate(cards):
        assert a[0] >= 0 and a[0] + a[2] <= size[0]
        for b in cards[i + 1 :]:
            assert (
                a[0] + a[2] <= b[0]
                or b[0] + b[2] <= a[0]
                or a[1] + a[3] <= b[1]
                or b[1] + b[3] <= a[1]
            )
    reset = app.form.rects["reset_defaults"]
    assert reset[0] < min(card[0] for card in cards) + 1.0
    assert reset[1] >= max(card[1] + card[3] for card in cards)


def test_the_button_opens_the_styles_page_of_the_settings_window():
    from chisurf.plugins.core.setup.gui.app import make_app

    hub = make_app(settings_dir=str(_folder()))
    drv = Driver(hub, size=(1200, 800))
    hub.select("theme")
    drv.frame(3)
    page = hub.child
    assert isinstance(page, ThemeSettingsApp)
    page.model.edit_style_sheets()
    drv.frame(2)
    assert hub.selected == "style" and page.open_destination == ""
    hub.close()


# -- changes to every theme --------------------------------------------------------- #


def test_compact_is_on_and_a_click_gives_every_window_more_room():
    app, drv = _driver()
    close = style.METRICS["item_spacing"]
    assert app.model.compact
    drv.click("compact")
    drv.frame(2)
    assert not app.model.compact
    assert style.METRICS["item_spacing"] == theme.ROOMY["item_spacing"] > close
    assert _stored()["theme_options"]["compact"] is False
    # it stays with another theme, and with the next start
    drv.click("theme.light")
    drv.frame(2)
    assert style.METRICS["item_spacing"] == theme.ROOMY["item_spacing"]
    theme.set_adjustments(theme.Adjustments())
    stored_theme.apply_stored()
    assert theme.current_theme() == "light"
    assert style.METRICS["item_spacing"] == theme.ROOMY["item_spacing"]


def test_an_accent_is_picked_by_name_or_freely_and_the_cards_show_it():
    app, drv = _driver((900, 800))
    model, blue = app.model, style.CHECK_BG_ON
    assert model.accent_choice == "theme" and "accent" not in app.form.rects
    model.accent_choice = "green"
    drv.frame(2)
    red, green, other = style.CHECK_BG_ON[:3]
    assert green > max(red, other) and style.CHECK_BG_ON != blue
    assert (
        model.accent_choice == "green" and _stored()["theme_options"]["accent"] == COLOURS["green"]
    )
    drv.click("theme.dark_blue")
    drv.frame(2)
    assert style.CHECK_BG_ON[1] > style.CHECK_BG_ON[2]
    drv.click("theme.dark")
    drv.frame(2)
    # free: the field appears and starts from the colour there is
    model.accent_choice = "own"
    drv.frame(2)
    assert model.accent == COLOURS["green"] and app.form.rects["accent"][2] > 0
    model.accent = "#aa3388"
    assert model.accent_choice == "own" and model.accent == "#aa3388"
    assert _stored()["theme_options"]["accent"] == "#aa3388"
    model.accent_choice = "theme"
    assert style.CHECK_BG_ON == blue


def test_a_tint_of_ones_own_starts_with_a_colour_that_can_be_seen():
    model, grey = ThemeSettingsModel(), style.WINDOW_BG
    model.tint_choice = "own"
    assert model.tint_choice == "own" and model.tint == COLOURS["blue"]
    assert style.WINDOW_BG[2] > style.WINDOW_BG[0] and style.WINDOW_BG != grey


def test_corners_lines_and_shadows_leave_the_theme_and_return_to_it():
    app, drv = _driver((900, 800))
    model, plain = app.model, dict(style.METRICS)
    assert model.corners == THEME_CORNERS and not model.changed
    model.corners = 0.0
    assert style.METRICS["frame_rounding"] == style.METRICS["window_rounding"] == 0.0
    for name in ("outlines", "table_lines", "shadows"):
        for value in ("on", "off"):
            setattr(model, name, value)
            assert getattr(model, name) == value
            assert _stored()["theme_options"][name] is (value == "on")
    assert model.changed
    drv.frame(2)
    drv.click("remove_changes")
    drv.frame(2)
    assert not model.changed and dict(style.METRICS) == plain
    model.corners = 4.0
    model.corners = THEME_CORNERS
    assert dict(style.METRICS) == plain


def test_reset_to_defaults_takes_the_changes_too():
    app, drv = _driver((900, 800))
    app.model.compact = False
    app.model.choose("light")
    drv.frame(2)
    drv.click("reset_defaults")
    drv.frame(2)
    assert not app.model.changed and app.model.current == stored_theme.DEFAULT


@pytest.mark.parametrize("compact", [True, False])
def test_every_control_is_seen_whole_in_the_size_the_page_opens_with(compact):
    app, drv = _driver((520, 1400))
    app.model.compact = compact
    app.model.accent_choice = app.model.tint_choice = "own"
    drv.frame(3)
    for name in (
        "compact",
        "accent_choice",
        "tint_choice",
        "accent",
        "tint",
        "corners",
        "outlines",
        "shadows",
    ):
        x, _y, w, h = app.form.rects[name]
        assert x >= 0 and x + w <= 520 and w > 40 and h > 14, name


def test_a_stored_value_that_makes_no_sense_is_left_to_the_theme(caplog):
    import chisurf.core.settings as settings

    settings.cs_settings["gui"]["theme_options"] = {
        "compact": "perhaps",
        "corners": -3,
        "accent": "no colour",
        "tint": "#2f8f5b",
        "unknown": 1,
    }
    stored_theme.apply_stored()
    assert stored_theme.options() == {**stored_theme.OPTIONS, "tint": "#2f8f5b"}
    assert theme.adjustments().tint == (0x2F, 0x8F, 0x5B)
    assert "gui.theme_options.accent" in caplog.text


def test_only_what_can_be_changed_is_taken():
    with pytest.raises(KeyError):
        stored_theme.change_options(colour="#ffffff")
    with pytest.raises(ValueError):
        stored_theme.change_options(accent="no colour")
    assert theme.adjustments() == theme.Adjustments()


def test_the_shipped_settings_change_nothing():
    shipped = Path(settings_utils.__file__).with_name("settings_chisurf.yaml")
    options = yaml.safe_load(shipped.read_text(encoding="utf-8"))["gui"]["theme_options"]
    assert options == stored_theme.OPTIONS
    assert theme.Adjustments(**options) == theme.Adjustments()
