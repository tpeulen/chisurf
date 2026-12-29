"""The emtk Code Editor's controls, each driven through the window (emtk ``Driver``: clicks on drawn
text, never a call into the model): toolbar, menus, docks, tables, find bar, assistant, status line.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from emtk.testing import Driver

from chisurf.plugins.core.code_editor.gui.editor_app import make_editor_app

SIZE = (1400, 860)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    (tmp_path / "project").mkdir()
    (tmp_path / "project" / "script.py").write_text(
        "class Thing:\n    def run(self):\n        return 1\n\n\ndef helper():\n    pass\n",
        encoding="utf-8",
    )
    application = make_editor_app(str(tmp_path / "project"))
    yield application
    application.close()


@pytest.fixture
def driver(app):
    drv = Driver(app, SIZE)
    drv.frame(3)
    return drv


def _drawn(driver) -> list[str]:
    return [entry[5] for entry in driver.frame(2).texts]


def _menu(driver, title: str) -> list[str]:
    """Open the main-menu *title* and return what it draws (then close it again)."""
    from collections import Counter

    before = Counter(_drawn(driver))
    driver.click(title)
    shown = list((Counter(_drawn(driver)) - before).elements()) + [title]
    driver.escape()
    driver.frame(2)
    return shown


def test_the_open_notebook_picker_lists_the_shipped_notebooks_and_opens_one(app, driver):
    from chisurf.plugins.core.code_editor.shipped_notebooks import notebook_groups

    groups = {group: [p.stem for p in paths] for group, paths in notebook_groups().items()}
    assert groups and all(groups.values())
    driver.click("File")
    driver.click("Open Notebook…")
    drawn = _drawn(driver)
    first = sorted(groups)[0]
    assert any(text.endswith(first) for text in drawn) and groups[first][0] in drawn
    driver.click(groups[first][0])
    assert app.model.active_doc.name == groups[first][0] + ".ipynb"
    assert not app.editor_gui.notebook_window.open


def test_the_toolbar_draws_its_buttons(driver):
    drawn = " ".join(_drawn(driver))
    for label in (
        "New",
        "Open",
        "Folder",
        "Save",
        "Back",
        "Fwd",
        "Def",
        "Hint",
        "Run",
        "Lint",
        "¶",
        "Settings",
        "Agent",
    ):
        assert label in drawn, label
    # the run-target combo
    assert "Separate process" in drawn or "In ChiSurf console" in drawn


def test_stop_replaces_run_while_a_script_runs(app, driver):
    app.model.is_running_script = True
    try:
        assert "■ Stop" in _drawn(driver)
    finally:
        app.model.is_running_script = False


def test_every_dock_is_listed_under_view(app, driver):
    drawn = _menu(driver, "View")
    gui = app.editor_gui
    for key, label in gui.VIEW_DOCKS:
        assert label in drawn, label
        assert key in gui.docks.windows, key


@pytest.mark.parametrize("dock", ["Symbols", "Kernel", "Diagnostics", "Agent", "Project", "Output"])
def test_view_toggles_hide_and_show_each_dock(app, driver, dock):
    gui = app.editor_gui
    key = dict((label, key) for key, label in gui.VIEW_DOCKS)[dock]
    shown = gui.docks.is_shown(key)
    driver.click("View")
    driver.click(dock)
    driver.frame(2)
    assert gui.docks.is_shown(key) is not shown


def test_the_project_table_has_its_columns_and_opens_a_clicked_file(app, driver):
    columns = [c["title"] for c in app.editor_gui.view_spec["project"][0]["options"]["columns"]]
    assert columns == ["Name", "Size", "Kind", "Date Modified"]
    assert "Name" in _drawn(driver) and "script.py" in _drawn(driver)
    driver.click("script.py")
    assert app.model.active_doc.name == "script.py"


def test_the_symbols_table_lists_the_symbols_and_jumps(app, driver):
    columns = [c["title"] for c in app.editor_gui.view_spec["symbols"][0]["options"]["columns"]]
    assert {"Symbol", "Line"} <= set(columns)
    app.model.open_file(pathlib.Path(app.model.project_root) / "script.py")
    driver.click("Symbols")
    drawn = _drawn(driver)
    assert "Thing.run" in drawn and "helper" in drawn
    driver.click("helper")
    assert app.model.active_doc.editor.cursors.main.end.line == 5


def test_the_kernel_dock_says_what_it_needs_and_offers_restart(app, driver):
    driver.click("Kernel")
    drawn = _drawn(driver)
    assert "Open a notebook to get a kernel terminal." in drawn
    assert any("Restart" in text for text in drawn)
    app.model.new_document("Untitled.ipynb")
    drawn = _drawn(driver)
    assert "Notebook terminal" in drawn


def test_the_find_bar_has_its_toggles(app, driver):
    app.model.open_file(pathlib.Path(app.model.project_root) / "script.py")
    driver.click("Edit")
    driver.click("Find…")
    drawn = _drawn(driver)
    for label in ("Match case", "Whole word", "Regex", "Prev", "Next", "Close find"):
        assert label in drawn, label


def test_regex_find_selects_a_pattern_match(app, driver):
    import inspect

    from emtk.widgets.text_editor import TextEditor

    if "regex" not in inspect.signature(TextEditor.set_find_text).parameters:
        pytest.skip("regex search needs emtk 0.1.10")
    app.model.open_file(pathlib.Path(app.model.project_root) / "script.py")
    gui = app.editor_gui
    gui.open_find()
    gui.find_text, gui.find_regex = r"def \w+", True
    driver.frame(2)
    assert gui.find_next()
    assert app.model.active_doc.editor.selected_text() == "def run"


def test_the_assistant_offers_the_agent_controls(app, driver):
    driver.click("🤖 Agent")
    driver.frame(2)
    if not app.editor_gui.docks.is_shown("agent"):
        driver.click("🤖 Agent")
    app.editor_gui.docks.focus("agent")
    drawn = " ".join(_drawn(driver))
    for label in ("ChiSurf tools", "Send"):
        assert label in drawn, label
    assert "Things to ask" not in drawn
    assert "Wiki" not in drawn


def test_the_status_line_has_the_position_and_the_lsp_state(app, driver):
    drawn = " ".join(_drawn(driver))
    assert "Ln 1, Col 1" in drawn  # emtk counts columns from 1, as the line
    assert (
        app.model.lsp_status.split(":", 1)[0] in drawn
    )  # the short state; the Python dock says why


def test_the_settings_menu_toggles_line_numbers_and_whitespace(app, driver):
    numbers = app.model.show_line_numbers
    driver.click("Settings")
    driver.click("Show Line Numbers")
    assert app.model.show_line_numbers is not numbers
    whitespace = app.model.show_whitespace
    driver.click("Settings")
    driver.click("Show Whitespace")
    assert app.model.show_whitespace is not whitespace


def test_the_window_opens_in_a_fresh_process():
    from test.gui.emtk_port_parity import opens_in_fresh_process

    assert opens_in_fresh_process("code_editor")["ok"] is True


def test_the_open_file_hand_off_opens_the_file_at_its_line(app, driver):
    """A source link in the shell hands the file over (manifest ``accepts`` open_file)."""
    from chisurf.core.plugin import handoff

    manifest = json.loads(
        (pathlib.Path(__file__).resolve().parents[1] / "manifest.json").read_text(encoding="utf-8")
    )
    spec = handoff.accepted("code_editor", "open_file", manifest)
    assert spec is not None and spec.required == ["path"]
    target = pathlib.Path(app.model.project_root) / "script.py"
    handoff.deliver(app, spec, {"path": str(target), "line": 6})
    assert app.model.active_doc.name == "script.py"
    assert app.model.active_doc.editor.cursors.main.end.line == 5
    with pytest.raises(FileNotFoundError):
        handoff.deliver(app, spec, {"path": str(target.with_name("absent.py"))})
