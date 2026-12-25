"""Every item of the session menus is clicked, in an empty session and with a fit in it.

*Close Project* and *Reinitialize* took the Read data, Datasets, Analysis and Plot settings docks
away until the next start, and *View ▸ Start* raised: neither was seen, as no test clicked them.
"""

from __future__ import annotations

import time

import pytest
from emtk.testing import Driver

from test.native_emtk.test_emtk_shell_session import (  # noqa: F401 - the fixtures are used by name
    _click_answer,
    _demo_fit,
    _idle,
    _settle,
    isolated,
    shell,
)

#: The docks that belong to the window.
OWN_DOCKS = {"tools", "log", "console", "data.read", "data.sets", "fit.analysis", "fit.plot"}


@pytest.fixture
def settings_folder(tmp_path, monkeypatch):
    """A settings folder of the test's own: some items of the Settings menu delete files in it."""
    import chisurf.core.settings as settings
    from chisurf.core.settings import cleanup, theme

    folder = tmp_path / "settings"
    folder.mkdir()

    def path(kind: str = "settings"):
        return folder if kind == "settings" else folder / kind

    monkeypatch.setattr(settings, "get_path", path)
    monkeypatch.setattr(cleanup, "get_path", path)
    monkeypatch.setattr(theme, "choose", lambda *args, **kwargs: None)
    return folder


def _items(app) -> list:
    """``(menu, submenu, item)`` of everything the menus hold now."""
    out = []
    for menu, actions in app.session_menus():
        for action in actions:
            if action.children:
                out += [(menu, action.key, child) for child in action.children]
            else:
                out.append((menu, None, action))
    return out


def _dismiss(driver: Driver, app) -> None:
    """Close whatever the item opened, as a user who only looked would."""
    project = app.project
    for _ in range(4):
        if project.dialogs.current is not None:
            rects = project.dialogs.current.rects
            key = next(k for k in ("cancel", "no", "ok") if f"button.{k}" in rects)
            _click_answer(driver, app, key)
        elif project.form is not None:
            rects = project.form.rects
            driver.click(rects["close"] if "close" in rects else rects["cancel"])
        elif project.file_dialog is not None:
            driver.hover((700, 450, 1, 1))
            driver.escape()
        else:
            break
        driver.frame(2)


@pytest.mark.parametrize("with_fit", [False, True], ids=["empty", "fit"])
def test_every_menu_item_runs_and_leaves_the_window_whole(
    shell,  # noqa: F811
    settings_folder,
    caplog,
    with_fit,
):
    driver = Driver(shell, size=(1400, 900))
    driver.frame(3)
    if with_fit:
        _demo_fit(driver, shell)
    clicked = set()
    for menu, submenu, planned in _items(shell):
        if with_fit and not shell.data.windows:  # the item before closed the fit or the project
            _demo_fit(driver, shell)
        item = next((i for _m, _s, i in _items(shell) if i.key == planned.key), None)
        if item is None or item.key == "quit" or not item.enabled():
            continue
        caplog.clear()
        driver.click(f"menu.{menu}")
        driver.frame(2)
        if submenu:
            driver.click(f"menu.{submenu}")
            driver.frame(2)
        driver.click(f"menu.{item.key}")
        driver.frame(3)
        _settle(driver, lambda: _idle(shell), f"{menu} ▸ {item.label}")
        _dismiss(driver, shell)
        _settle(driver, lambda: _idle(shell), f"{menu} ▸ {item.label}, dismissed")
        assert shell.project.dialogs.current is None and shell.project.form is None, item.label
        assert set(shell.docks.windows) >= OWN_DOCKS, f"{item.label} took a dock away"
        errors = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        # Without a chosen file, Add dataset says so.
        assert not [e for e in errors if "needs a filename" not in e], (item.label, errors)
        clicked.add(item.key)
    assert {"close_project", "reinitialize", "dock.start", "reset_layout", "record"} <= clicked
    if with_fit:
        assert {"save_fit", "close_fit", "tile_windows", "cascade_windows"} <= clicked


def test_after_closing_a_project_data_can_be_read_again(shell):  # noqa: F811
    driver = Driver(shell, size=(1400, 900))
    driver.frame(3)
    _demo_fit(driver, shell)
    shell.project.close_project(reinitialize=True)
    _settle(driver, lambda: _idle(shell) and not shell.data.datasets.datasets, "reinitialization")
    _dismiss(driver, shell)
    _demo_fit(driver, shell)
    assert shell.data.windows


def test_view_start_hides_and_shows_the_start_page(shell):  # noqa: F811
    driver = Driver(shell, size=(1400, 900))
    driver.frame(3)
    assert shell.docks.is_visible("start")
    assert shell.docks.toggle("start") is False
    driver.frame(2)
    assert not shell.docks.is_visible("start")
    assert shell.docks.toggle("start") is True
    driver.frame(2)
    assert shell.docks.is_shown("start")


def test_user_plugins_and_styles_are_deleted_only_after_yes(shell, settings_folder):  # noqa: F811
    driver = Driver(shell, size=(1400, 900))
    driver.frame(3)
    plugin = settings_folder / "plugins" / "mine" / "app.py"
    style = settings_folder / "styles" / "mine.css"
    for path in (plugin, style):
        path.parent.mkdir(parents=True)
        path.write_text("x")
    for action, path in (
        (shell.project.clear_user_plugins, plugin),
        (shell.project.clear_user_styles, style),
    ):
        action()
        driver.frame(2)
        _click_answer(driver, shell, "no")
        assert path.is_file()
        action()
        driver.frame(2)
        _click_answer(driver, shell, "yes")
        end = time.monotonic() + 5
        while path.exists() and time.monotonic() < end:
            driver.frame(1)
        assert not path.exists()
        _dismiss(driver, shell)
