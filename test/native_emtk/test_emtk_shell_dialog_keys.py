"""An open dialog has the keyboard: the docked program behind it gets nothing typed into it."""

from __future__ import annotations

import copy

import pytest
from emtk import im
from emtk.app import ImApp
from emtk.keys import KEY_BACKSPACE, KEY_END, KEY_RETURN, KEY_TAB
from emtk.testing import Driver

from chisurf.core import settings
from chisurf.emtk.main_app import EmtkShellApp

CATALOG = {"probe": {"display_name": "Tools:Views:Probe", "entrypoints": {"emtk": "x:y"}}}


class Listener(ImApp):
    """A tool that notes every key it is given."""

    def __init__(self):
        super().__init__(lambda: im.text("listening"))
        self.heard: list = []

    def key(self, key, text="", modifiers=0):
        self.heard.append((key, text))
        return super().key(key, text, modifiers)

    def compose(self, text, cursor=None):
        self.heard.append(("compose", text))
        return super().compose(text, cursor)


@pytest.fixture
def shell(monkeypatch):
    from chisurf.core.settings import settings_utils
    from chisurf.emtk import i18n

    # The user's settings stay as they are, in the file and in the session.
    monkeypatch.setattr(settings_utils, "set_optimization_settings", lambda **_kw: True)
    monkeypatch.setitem(
        settings.cs_settings,
        "optimization",
        copy.deepcopy(settings.cs_settings.get("optimization", {})),
    )
    i18n.install("en")
    app = EmtkShellApp(CATALOG, loader=lambda _plugin_id: Listener())
    yield app
    app.close()


def _type(driver, text):
    """As the window delivers it: a key without text, then the character of the system."""
    for char in text:
        driver.surface.on_key_press(0, "", 0)
        driver.surface.on_key_press(0, char, 0)
        driver.frame()
        driver.surface.on_key_release(0, char, 0)


@pytest.mark.parametrize("leave", [KEY_RETURN, KEY_TAB, None], ids=["return", "tab", "ok"])
def test_the_steps_of_a_sampling_run_can_be_typed_with_a_tool_open_behind(shell, leave):
    driver = Driver(shell, (1300, 860))
    driver.frame(2)
    hosted = shell.open_plugin("probe", new=True)
    for _ in range(200):
        if hosted.build is None:
            break
        driver.frame()
    shell.docks.focus(hosted.key)
    driver.frame(3)
    shell.data.open_settings()
    driver.frame(3)
    dialog = shell.data.settings_dialog
    x, y, _w, h = dialog.rects["sampling_steps"]
    driver.click((x + 8, y + h / 2))
    hosted.app.heard.clear()
    driver.press(KEY_END)
    for _ in range(6):
        driver.press(KEY_BACKSPACE)
    _type(driver, "2345")
    driver.compose("´")
    driver.compose("")
    if leave is not None:
        driver.press(leave)
        driver.frame()
        assert dialog.model.sampling_steps == 2345
    driver.click(dialog.rects["ok"])
    driver.frame(2)
    assert shell.data.settings_dialog is None
    assert settings.cs_settings["optimization"]["sampling"]["steps"] == 2345
    assert hosted.app.heard == []

    _type(driver, "a")
    assert (0, "a") in hosted.app.heard, "without the dialog the tool has the keys again"


def test_what_stands_beside_ndx_in_a_pixel_tool_can_be_typed_into():
    from chisurf.plugins.microscopy.imaging_emtk.pixel_app import PixelToolApp

    app = PixelToolApp.__new__(PixelToolApp)
    ImApp.__init__(app, lambda: None)
    app.view_ndx, app.ndx, app._ndx_keys = True, Listener(), True
    app._ndx_box = (90.0, 30.0, 300.0, 300.0)
    app.key(0, "a")
    app.pointer_press(10.0, 100.0, 1)
    app.key(0, "b")
    app.pointer_press(100.0, 100.0, 1)
    app.key(0, "c")
    assert app.ndx.heard == [(0, "a"), (0, "c")]
