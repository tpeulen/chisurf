"""The emtk shell's session menus (W9 S3): project files, undo/redo, the close guard, the fit window's ×.

The shell gets a real in-process server on private ports with a fresh session state (as in
``test_emtk_shell_fits.py``); the recent-projects list and the working folder are redirected to
``tmp_path``. Questions are answered as a user answers them -- by pressing their buttons through
:class:`emtk.testing.Driver` -- or, where a test is about what happens *after* the answer, by
:func:`emtk.message_dialog.auto_answer`.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import pytest
from emtk.events import CONTROL_MODIFIER, SHIFT_MODIFIER
from emtk.message_dialog import auto_answer
from emtk.testing import Driver

from chisurf.emtk.fit_docks import DATASETS_KEY, READ_KEY
from chisurf.emtk.main_app import EmtkShellApp, parse_shortcut

SHOTS = Path(os.environ.get("CHISURF_NATIVE_SCREENSHOTS", "/private/tmp/chisurf-native-gpu"))


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", str(text).replace("&", "")).lower()


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """Recent projects and the working folder in ``tmp_path``: the tests never touch real settings."""
    import chisurf
    from chisurf.core.project import recent

    monkeypatch.setattr(recent, "recent_projects_file", lambda: tmp_path / "recent_projects.json")
    monkeypatch.setattr(chisurf, "working_path", tmp_path, raising=False)
    return tmp_path


@pytest.fixture
def shell(isolated):
    """A shell with no plugins and its own session (server on free ports, fresh state)."""
    from chisurf.emtk.session import start_session
    from chisurf.server.session import SessionState

    session = start_session(state=SessionState())
    app = EmtkShellApp({}, loader=lambda plugin_id: None)
    app.data.adopt(session)
    yield app
    app.close()
    session.close()


def _idle(shell) -> bool:
    project = shell.project
    return (
        not shell.data.busy
        and not shell.data._dirty
        and not project.busy
        and not project._record_topic
        and not project._removing_fit
    )


def _settle(driver: Driver, predicate, what: str, timeout: float = 120.0) -> None:
    end = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < end, (
            f"timed out waiting for {what}: {driver.app.data.status} / {driver.app.project.status}"
        )
        driver.frame(1)
        time.sleep(0.02)
    driver.frame(2)


def _demo_fit(driver: Driver, shell) -> str:
    """Read the FCS demo curve and add the demo's model as a fit; the fit's uid."""
    data = shell.data
    shell.docks.focus(READ_KEY)
    driver.frame(2)
    driver.click("read.use_demo")  # one press: the example is read
    _settle(
        driver,
        lambda: _idle(shell) and any(r["name"] == "fcs_demo" for r in data.datasets.datasets),
        "the demo dataset",
    )
    shell.docks.focus(DATASETS_KEY)
    driver.frame(2)
    driver.click("datasets.add_fit")
    _settle(
        driver,
        lambda: (
            _idle(shell) and data.windows and data.analysis.info and shell.project.history_ready
        ),
        "the fit window",
    )
    return data.current_uid


def _value(shell, name: str) -> float:
    return float(
        shell.data.session.api.get_parameter(name, fit_uid=shell.data.current_uid)["value"]
    )


def _row(shell, name: str) -> dict:
    return next(row for row in shell.data.analysis.parameters if row["name"] == name)


def _click_answer(driver: Driver, shell, key: str) -> None:
    """Press the open question's button *key*."""
    question = shell.project.dialogs.current
    assert question is not None, "no question is open"
    driver.frame(1)
    driver.click(question.rects[f"button.{key}"])
    driver.frame(1)


# ── menus and shortcuts ───────────────────────────────────────────────────────


def test_the_session_menus_bind_their_shortcuts_once(shell):
    """Every shortcut a session menu item names is in the shortcut table, bound to that item alone."""
    by_label = {}
    for _menu, actions in shell.session_menus():
        for action in actions:
            if action.shortcut:
                by_label[action.key] = action.shortcut
    table = shell.shortcuts()
    for key, shortcut in by_label.items():
        assert table[parse_shortcut(shortcut)].key == key, (key, shortcut)
    assert parse_shortcut("Ctrl+Shift+S") in table and parse_shortcut("Ctrl+S") in table
    assert table[parse_shortcut("Ctrl+Shift+S")].key == "export_project"
    assert len(table) == len(by_label), "two items share a shortcut"


def test_every_session_menu_item_is_drawn(shell):
    """Every item of the File / View / Macro / Settings menus, and its group caption, is drawn when the menu opens."""
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    for title, actions in shell.session_menus():
        driver.click(f"menu.{title}")
        driver.frame(2)
        strings = set(driver.painter.strings)
        for action in actions:
            assert action.label in strings, f"{title} ▸ {action.label} is not drawn"
            if action.group:
                assert action.group in strings, f"{title} ▸ {action.group} caption is not drawn"
        output = SHOTS
        output.mkdir(parents=True, exist_ok=True)
        driver.screenshot(output / f"emtk_shell_menu_{_norm(title)}.png")
        driver.escape()
        driver.frame(2)


def test_themes_are_in_a_submenu_and_keep_their_selection(shell, monkeypatch):
    from emtk import theme

    from chisurf.core.settings import theme as stored_theme

    chosen = []
    monkeypatch.setattr(stored_theme, "choose", lambda name, **_kwargs: chosen.append(name))
    menu = dict(shell.session_menus())["Settings"]
    themes = next(action for action in menu if action.key == "styles")
    assert themes.children and all(action.key.startswith("style_") for action in themes.children)
    monkeypatch.setattr(theme, "current_theme", lambda: "dark")
    assert [action.key for action in themes.children if action.checked()] == ["style_dark"]
    assert not any(
        action.key.startswith("style_") and action.key not in ("style_compact", "style_modal_blur")
        for action in menu
    )
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    driver.click("menu.Settings")
    driver.frame(2)
    assert themes.label in driver.painter.strings
    assert themes.children[0].label not in driver.painter.strings
    driver.click("menu.styles")
    driver.frame(2)
    assert themes.children[0].label in driver.painter.strings
    SHOTS.mkdir(parents=True, exist_ok=True)
    driver.screenshot(SHOTS / "emtk_shell_themes_submenu.png")
    driver.click(f"menu.{themes.children[0].key}")
    assert chosen


def test_the_project_dialogs_draw_their_controls(shell, monkeypatch):
    """The database save form, the collision question and the three guard questions draw their fields and answers."""
    from emtk.view_form import FormState  # noqa: F401 - the form is drawn by the shell

    from chisurf.core.project import storage

    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    output = SHOTS
    output.mkdir(parents=True, exist_ok=True)

    def controls(strings) -> set[str]:
        return {_norm(s) for s in strings}

    # The database Save Project form (a configured MMFDB deployment).
    monkeypatch.setattr(storage, "select_backend", lambda *a, **k: "mmfdb")
    shell.project.save()
    driver.frame(3)
    form = controls(driver.painter.strings)
    driver.screenshot(output / "emtk_shell_save_project_form.png")
    labels = {_norm(s["label"]) for s in shell.project.form.spec["sections"] if s.get("label")}
    assert labels and labels - form == set(), f"Save Project form lacks {sorted(labels - form)}"
    assert {"ok", "cancel"} <= form
    driver.click(shell.project.form.rects["cancel"])
    driver.frame(2)
    assert shell.project.form is None

    # The collision question of an import.
    monkeypatch.setattr(storage, "database_client", lambda *a, **k: object())
    monkeypatch.setattr(
        storage,
        "import_preview",
        lambda path, client=None: {
            "collisions": {"datasets": ["ds-1", "ds-2"], "fits": ["fit-1"]},
            "origin": {"project_id": "proj_x", "version_number": 3},
        },
    )
    shell.project.import_project()
    shell.project.choose_file("/tmp/x.cs.pto")
    _settle(driver, lambda: shell.project.dialogs.modal, "the collision question")
    strings = controls(driver.painter.strings)
    driver.screenshot(output / "emtk_shell_import_collisions.png")
    assert "cancel" in strings and any(s.startswith("remap") for s in strings), strings
    assert "ds-1" in " ".join(driver.painter.strings), "the colliding ids are listed"
    _click_answer(driver, shell, "cancel")
    assert not shell.project.dialogs.modal

    # The unsaved-changes guard: Save / Don't Save / Cancel.
    shell.project.dialogs.choice(
        "Unsaved Project",
        "Save changes to the current project before continuing?",
        [("save", "Save"), ("discard", "Don't Save"), ("cancel", "Cancel")],
        None,
        default="cancel",
    )
    driver.frame(2)
    assert {"save", "don'tsave", "cancel"} <= controls(driver.painter.strings)
    shell.project.dialogs.answer(None)
    for name in ("fit_close", "quit"):
        shell.project.dialogs.confirm("q", "?", None)
        driver.frame(2)
        assert {"yes", "no"} <= controls(driver.painter.strings), name
        shell.project.dialogs.answer(False)


# ── save, reopen, undo ──────────────────────────────────────────────────────────


def test_save_then_reopen_restores_datasets_fits_and_parameters(shell, isolated):
    driver = Driver(shell, size=(1500, 950))
    driver.frame(2)
    data, project = shell.data, shell.project
    uid = _demo_fit(driver, shell)
    data.analysis.edit_parameter(_row(shell, "N"), "value", 3.25)
    _settle(driver, lambda: _idle(shell) and _value(shell, "N") == 3.25, "N = 3.25")
    model = next(r["model"] for r in data.datasets.fits if r["uid"] == uid)

    # Ctrl+S on an unsaved project asks for a file; the choice is written and becomes the document.
    driver.press(ord("s"), CONTROL_MODIFIER)
    driver.frame(2)
    assert project.file_dialog is not None and project.file_dialog.mode == "save"
    target = isolated / "demo_project.cs.pto"
    project.choose_file(target)
    _settle(driver, lambda: _idle(shell) and project.document.path is not None, "the save")
    assert target.is_file()
    assert Path(project.document.path) == target
    assert project.recent[0] == str(target)

    # Close Project: saved work closes without a question and leaves an empty session.
    project.close_project()
    _settle(driver, lambda: _idle(shell) and not data.datasets.fits, "the empty session")
    assert not project.dialogs.modal, "saved work closes without asking"
    assert [r["name"] for r in data.datasets.datasets] in ([], ["Global Dataset"])

    # The recent entry reopens it: the dataset, the fit, its model and N come back.
    project.open_recent(str(target))
    _settle(
        driver, lambda: _idle(shell) and data.datasets.fits and data.windows, "the reopened project"
    )
    assert "fcs_demo" in [r["name"] for r in data.datasets.datasets]
    assert [r["model"] for r in data.datasets.fits] == [model]
    assert _value(shell, "N") == pytest.approx(3.25)
    assert project.document.path == target
    driver.screenshot(SHOTS / "emtk_shell_reopened.png")


def test_undo_and_redo_of_a_parameter_edit(shell):
    driver = Driver(shell, size=(1500, 950))
    driver.frame(2)
    data, project = shell.data, shell.project
    _demo_fit(driver, shell)
    before = _value(shell, "N")
    data.analysis.edit_parameter(_row(shell, "N"), "value", before + 1.5)
    _settle(driver, lambda: _idle(shell) and _value(shell, "N") == before + 1.5, "the edit")
    assert project.can_undo()
    driver.press(ord("z"), CONTROL_MODIFIER)
    _settle(
        driver, lambda: _idle(shell) and _value(shell, "N") == pytest.approx(before), "the undo"
    )
    assert _row(shell, "N")["value"] == pytest.approx(before), (
        "the Analysis dock shows the undone value"
    )
    assert project.can_redo()
    driver.press(ord("y"), CONTROL_MODIFIER)
    _settle(
        driver,
        lambda: _idle(shell) and _value(shell, "N") == pytest.approx(before + 1.5),
        "the redo",
    )
    assert not project.can_redo()
    assert data.windows, "the fit window is open over the restored fit"


# ── the close guard and the fit window's × ────────────────────────────────────


def test_the_close_guard_asks_once(shell, isolated):
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    project = shell.project
    _settle(driver, lambda: _idle(shell) and project.history_ready, "the session")

    # An empty session: one "Quit ChiSurf?" (gui.confirm_close_program), No keeps the window.
    assert shell.close_request() is False
    _settle(driver, lambda: project.dialogs.modal, "the quit question")
    assert len(project.dialogs.pending) == 1
    assert project.dialogs.pending[0].message == "Quit ChiSurf?"
    assert shell.close_request() is False, "a second close while asking does not ask again"
    driver.frame(2)
    assert len(project.dialogs.pending) == 1
    driver.screenshot(SHOTS / "emtk_shell_quit_question.png")
    _click_answer(driver, shell, "no")
    assert not shell.close_requested

    # An app run alone (--app acq) asks in its own name.
    shell.app_name = "PhAcq"
    assert shell.close_request() is False
    _settle(driver, lambda: project.dialogs.modal, "the app's quit question")
    assert project.dialogs.pending[0].message == "Quit PhAcq?"
    _click_answer(driver, shell, "no")
    assert not shell.close_requested
    del shell.app_name

    # Unsaved work: exactly one Save / Don't Save / Cancel; Cancel keeps everything.
    _demo_fit(driver, shell)
    assert shell.close_request() is False
    _settle(driver, lambda: project.dialogs.modal, "the unsaved-changes question")
    assert [q.kind for q in project.dialogs.pending] == ["choice"]
    driver.screenshot(SHOTS / "emtk_shell_close_guard.png")
    _click_answer(driver, shell, "cancel")
    driver.frame(3)
    assert not project.dialogs.modal and not shell.close_requested

    # Don't Save closes, with no second question.
    shell.close_request()
    _settle(driver, lambda: project.dialogs.modal, "the question again")
    _click_answer(driver, shell, "discard")
    driver.frame(2)
    assert shell.close_requested and not project.dialogs.modal
    assert shell.close_request() is True, "after the answer the window closes"


def test_close_project_keeps_the_results_until_the_answer(shell, isolated, monkeypatch):
    """Cancel leaves the datasets and the analysis containers; Don't Save removes both."""
    from chisurf.core.project import analysis

    monkeypatch.setattr(analysis, "_SESSION", None)  # a session folder of this test
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    project = shell.project
    _demo_fit(driver, shell)
    container = analysis.session_dir() / "dataset" / "bursts.pto"
    container.parent.mkdir(parents=True)
    container.write_bytes(b"results")

    project.close_project()
    _settle(driver, lambda: project.dialogs.modal, "the unsaved-changes question")
    assert container.is_file(), "nothing goes while the question is open"
    _click_answer(driver, shell, "cancel")
    _settle(driver, lambda: _idle(shell), "the cancelled close")
    assert container.is_file()
    assert shell.data.session.api.list_datasets() and shell.data.session.api.list_fits()

    project.close_project()
    _settle(driver, lambda: project.dialogs.modal, "the question again")
    _click_answer(driver, shell, "discard")
    _settle(driver, lambda: _idle(shell) and not shell.data.datasets.datasets, "the empty session")
    assert not container.exists()
    assert not shell.data.session.api.list_datasets() and not shell.data.session.api.list_fits()


def test_a_saved_session_quits_without_a_question(shell, isolated):
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    project = shell.project
    _demo_fit(driver, shell)
    with auto_answer(defaults=True):
        project.save()
    project.choose_file(isolated / "saved.cs.pto")
    _settle(driver, lambda: _idle(shell) and not project.temporary, "the save")
    assert not project.dirty, "just saved, and the title still marks it as changed"
    assert project.title_text() == "saved.cs.pto — ChiSurf"
    project.open_path(isolated / "saved.cs.pto")
    _settle(driver, lambda: _idle(shell) and project.status.startswith("Opened"), "the opening")
    assert not project.dirty, "just opened, and the title marks it as changed"
    driver.press(ord("q"), CONTROL_MODIFIER)
    _settle(driver, lambda: shell.close_requested or project.dialogs.modal, "the quit")
    assert shell.close_requested and not project.dialogs.modal


def test_the_fit_window_close_asks_then_removes_the_fit(shell):
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    data, project = shell.data, shell.project
    uid = _demo_fit(driver, shell)
    key = data.windows[uid].key

    shell.docks.hide(key)  # the window's ×
    driver.frame(2)
    assert project.dialogs.modal and shell.docks.is_visible(key), "it asks before anything closes"
    driver.screenshot(SHOTS / "emtk_shell_fit_close.png")
    _click_answer(driver, shell, "no")
    _settle(driver, lambda: _idle(shell), "the declined close")
    assert uid in data.windows and shell.docks.is_visible(key), "No keeps the fit and its window"

    shell.docks.hide(key)
    driver.frame(2)
    _click_answer(driver, shell, "yes")
    _settle(driver, lambda: _idle(shell) and not data.datasets.fits, "the fit removed")
    assert uid not in data.windows
    assert data.session.api.list_fits() == []


def test_in_the_browser_every_save_goes_to_the_downloads(shell, isolated, monkeypatch):
    """Only the file dialog told the page about a file: a second Save stayed inside the page."""
    from emtk.web import outbox, page

    box = outbox.Outbox(send=lambda name, data: None)
    monkeypatch.setattr(outbox, "outbox", box)
    driver = Driver(shell, size=(1500, 950))
    driver.frame(2)
    _settle(driver, lambda: _idle(shell) and shell.project.channel is not None, "the session")
    destination = isolated / "session.cs.pto"
    assert shell.project._save_file(destination)
    _settle(driver, lambda: _idle(shell) and destination.is_file(), "the save")
    assert not box.expected  # the installed program: the file is where the user put it
    monkeypatch.setattr(page, "ON_PAGE", True)
    assert shell.project.save()
    assert list(box.expected) == [str(destination)]
    _settle(driver, lambda: _idle(shell), "the second save")


def test_autosave_writes_the_temporary_project_silently(shell, isolated):
    """The session's temporary project is the working copy: autosave writes it in place."""
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    project = shell.project
    _settle(driver, lambda: project.temporary and _idle(shell), "the temporary project")
    target = Path(project.document.path)
    _demo_fit(driver, shell)
    before = target.stat().st_mtime_ns
    project.autosave_now()
    _settle(driver, lambda: _idle(shell) and target.stat().st_mtime_ns != before, "the autosave")
    assert not project.dialogs.modal, "autosave never asks"
    assert project.temporary and project.dirty, "autosave is not a save: the work stays unsaved"
    mtime = target.stat().st_mtime_ns
    project.autosave_now()
    _settle(driver, lambda: _idle(shell), "the second tick")
    assert target.stat().st_mtime_ns == mtime, "an unchanged session is not written again"


def test_shortcut_parsing():
    assert parse_shortcut("Ctrl+Shift+S") == (ord("s"), CONTROL_MODIFIER | SHIFT_MODIFIER)
    assert parse_shortcut("") is None


def test_import_remaps_through_one_client(shell, monkeypatch):
    """Import on a database: preview, the collision question, then import -- one client, Import Complete."""
    from chisurf.core.project import storage

    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    client = object()
    seen = []
    monkeypatch.setattr(storage, "select_backend", lambda *a, **k: "mmfdb")
    monkeypatch.setattr(storage, "database_client", lambda *a, **k: client)
    monkeypatch.setattr(
        storage,
        "import_preview",
        lambda path, client=None: (
            seen.append(client)
            or {
                "collisions": {"fits": ["fit-1"]},
                "origin": {"project_id": "proj_x", "version_number": 2},
            }
        ),
    )

    def imported(path, resolve_collisions, client=None):
        seen.append((client, resolve_collisions))
        return {"project_id": "proj_y", "version_id": "v", "version_number": 1}

    monkeypatch.setattr(storage, "import_database", imported)
    shell.project.import_project()
    assert shell.project.file_dialog is not None
    shell.project.choose_file("/tmp/archive.cs.pto")
    _settle(driver, lambda: shell.project.dialogs.modal, "the collision question")
    _click_answer(driver, shell, "import")
    _settle(driver, lambda: shell.project.dialogs.modal, "the completion message")
    assert seen == [client, (client, True)]
    assert "proj_y" in shell.project.dialogs.current.message
    _click_answer(driver, shell, "ok")


def test_recent_list_and_history_steps(isolated):
    from chisurf.core.project import recent
    from chisurf.history.core import OperationHistory

    names = [str(isolated / f"p{i}.cs.pto") for i in range(12)]
    listed: list[str] = []
    for name in names:
        listed = recent.added(listed, name)
    assert listed[0] == names[-1] and len(listed) == recent.LIMIT
    assert recent.added(listed, names[-3])[0] == names[-3], "reopening moves it to the top"
    assert names[-1] not in recent.removed(listed, names[-1])
    recent.store(listed)
    assert recent.load() == listed

    history = OperationHistory()
    assert history.step_target(-1) is None and history.step_target(+1) is None


def test_the_settings_forms_draw_their_controls(shell):
    """Settings ▸ FRET RDA axis… and Data loading… open their forms; Close closes them."""
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    project = shell.project
    for run, wanted, name in (
        (project.rda_axis, {"R_DA min", "R_DA max", "N points", "Scale", "Save axis"}, "rda_axis"),
        (
            project.data_loading,
            {"Enable staging", "Slow below", "Max points per plot"},
            "data_loading",
        ),
    ):
        run()
        driver.frame(3)
        assert wanted <= set(driver.painter.strings), (
            f"{name}: {wanted - set(driver.painter.strings)}"
        )
        driver.screenshot(SHOTS / f"emtk_shell_settings_{name}.png")
        driver.click(project.form.rects["close"])
        driver.frame(2)
        assert project.form is None


def test_reinitialize_clears_all_scientific_data(shell):
    """Reinitialize (Ctrl+R) unconditionally clears all datasets, fits, and views."""
    driver = Driver(shell, size=(1400, 900))
    driver.frame(2)
    _demo_fit(driver, shell)
    assert any(r["name"] == "fcs_demo" for r in shell.data.datasets.datasets)
    assert shell.data.datasets.fits

    shell.project.close_project(reinitialize=True)
    _settle(driver, lambda: _idle(shell) and not shell.data.datasets.datasets, "reinitialization")
    assert not shell.data.datasets.datasets
    assert not shell.data.datasets.fits
    assert not shell.data.windows
    assert shell.data.session.api.list_datasets() == []
    assert shell.data.session.api.list_fits() == []


def test_the_tools_reach_the_fits_of_the_session(isolated, monkeypatch):
    """Global View lists the session's fits, sets a link the server knows, and hears of a change."""
    import numpy as np

    import chisurf
    from chisurf.core.api.fitting_client import get_fitting_client
    from chisurf.core.data import DataCurve, DataCurveGroup
    from chisurf.core.fitting.fit import FitGroup
    from chisurf.core.models.description import tcspc_lifetime
    from chisurf.emtk.session import start_session
    from chisurf.plugins.core.globalview.gui.app import make_app
    from chisurf.server.session import SessionState

    x = np.linspace(0.1, 25, 64)
    fits = []
    for name, tau in (("donor", 4.0), ("pair", 2.0)):
        y = 1000.0 * np.exp(-x / tau) + 1.0
        curve = DataCurve(x=x, y=y, ey=np.sqrt(y), name=name)
        fits.append(FitGroup(data=DataCurveGroup([curve], name=name), model_class=tcspc_lifetime))
    monkeypatch.setattr(chisurf, "fits", fits)
    session = start_session(state=SessionState(fits=fits))
    try:
        view = make_app(remember_layout=False)
        rows = {(row.fit_index, row.param.name): row for row in view.model.rows}
        master, follower = rows[0, "t0"], rows[1, "t0"]

        assert view.model.mutator.link(follower, master).get("ok")
        assert follower.param.link is master.param
        end = time.monotonic() + 10.0
        while not view._fits_dirty and time.monotonic() < end:
            # again and again: the server knows of a new listener only after a moment
            view.model.mutator.set_value(master, 3.0)
            session.drain()
            time.sleep(0.02)
        assert view._fits_dirty, "the change did not reach the tool"
        view.close()
    finally:
        session.close()
    assert get_fitting_client() is None


def test_the_project_browser_asks_and_opens_a_version_as_the_open_project(
    shell, isolated, monkeypatch
):
    """Restored from the project database: the former project's file is not touched by *Save Project*."""
    from types import SimpleNamespace

    from chisurf.core.project import Project, storage
    from chisurf.plugins.core.project_browser.gui.app import ProjectBrowserApp
    from chisurf.plugins.core.project_browser.gui.model import ProjectBrowserModel

    driver = Driver(shell, size=(1500, 950))
    driver.frame(2)
    project = shell.project
    _demo_fit(driver, shell)
    former = isolated / "former.cs.pto"
    project._save_file(former)
    _settle(driver, lambda: _idle(shell) and former.is_file(), "the saved project")
    on_disk = former.read_bytes()
    shell.data.session.api.set_parameter_value("N", 3.5, fit_uid=shell.data.current_uid)
    _settle(driver, lambda: _idle(shell) and project.dirty, "the changed parameter")

    version = {"project_id": "p1", "version_id": "v1", "project_name": "from the database"}
    fetched = {**version, "ok": True, "project_payload": Project(name="stored").to_dict()}
    client = SimpleNamespace(restore_project=lambda version_id: fetched)
    browser = ProjectBrowserApp(ProjectBrowserModel(client=client), autoload=False)
    try:
        assert browser.model.session is project
        browser.model.projects = [{"project_id": "p1", "versions": [version]}]
        browser.model.selected_id = "v1"

        def restored() -> bool:
            browser.jobs.poll()
            return _idle(shell) and browser.jobs.future is None

        browser.open_selected()
        _settle(driver, lambda: project.dialogs.modal, "the question about unsaved work")
        _click_answer(driver, shell, "cancel")
        _settle(driver, restored, "nothing to happen")
        assert Path(project.document.path) == former and shell.data.windows

        browser.open_selected()
        _settle(driver, lambda: project.dialogs.modal, "the question about unsaved work")
        _click_answer(driver, shell, "discard")
        _settle(
            driver,
            lambda: restored() and project.document.version_id == "v1",
            "the restored version",
        )
        assert project.document.path is None and project.document.project_id == "p1"
        assert not project.dirty and not project.temporary
        assert not shell.data.windows, "the former project's fits are gone"
        assert browser.model.status == "Restored from the database."

        # Save Project, also from the browser: a new version, never the former file.
        monkeypatch.setattr(storage, "select_backend", lambda *a, **k: "mmfdb")
        browser.begin_save()
        assert browser.modal == "" and project.form is not None
        assert project.form.title == "Save New Version"
        assert former.read_bytes() == on_disk
    finally:
        browser.close()
