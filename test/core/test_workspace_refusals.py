"""A tool that does not take the workspace's data says why in its window.

The sentence is read from the text the window shows: the status line of the main window, or the
Input section of the tool when the row was clicked there. It is an answer to the user, not an error
of the program, so the log gets one line, without a traceback.
"""

from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("tttrlib")

from emtk.testing import Driver as EmtkDriver  # noqa: E402
from emtk.testing import RecordingPainter  # noqa: E402

from chisurf.plugins.emtk_test_input import Driver  # noqa: E402

REPO = next(p for p in Path(__file__).parents if (p / "pyproject.toml").exists())
SAMPLE = REPO / "test/data/tttr/BH/132/BH_SPC132.spc"
BUSY = "the tool is busy; try again when it has finished"
WINDOW = (1600, 1000)
SETUP_ALONE = "Could not use it: a setup alone is no data; select it and a measurement in Datasets"


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))


@pytest.fixture
def workspace(tmp_path):
    """Two measurements and a setup file in the Datasets workspace: their rows there."""
    from chisurf.core.api import dataset_container
    from chisurf.core.plugin.workspace_input import WorkspaceInput, register_result, workspace_rows

    held = dataset_container()
    before = list(held)
    held[:] = []
    for name in ("first", "second"):
        path = tmp_path / f"{name}.spc"
        shutil.copy(SAMPLE, path)
        register_result(str(path), kind="photons")
    setup = tmp_path / "detectors.json"
    setup.write_text(json.dumps({"detectors": {}, "tttr_reading": {"file_type": "SPC-130"}}))
    register_result(str(setup), kind="setup")
    listed = workspace_rows(WorkspaceInput(kinds=["photons"], with_setup=True))
    yield dict(zip(("first", "second", "setup"), listed, strict=True))
    held[:] = before


@pytest.fixture
def reading():
    """Set when the slow file may finish: until then the tool that reads it is busy."""
    done = threading.Event()
    yield done
    done.set()


def held_up(reading, monkeypatch) -> None:
    """Every read of the three tools lasts until *reading* is set."""
    from chisurf.plugins.tttr.audifier.gui import app as audifier
    from chisurf.plugins.tttr.photon_table.gui.model import PhotonTableViewModel
    from chisurf.plugins.tttr.tttr_header_edit.gui.view_model import HeaderEditorViewModel

    def read(*_args, **_kwargs):
        reading.wait(60)
        raise ValueError("the test is over")

    monkeypatch.setattr(PhotonTableViewModel, "load_path", read)
    monkeypatch.setattr(HeaderEditorViewModel, "load_file", read)
    monkeypatch.setattr(audifier, "load_tttr_with_tttrlib", read)


def shown(app, size) -> str:
    """What can be read in the window: its texts in drawing order, without those cut off."""
    for _ in range(3):  # the status line follows a frame later
        painter = RecordingPainter()
        app.draw(painter, 0, 0, *size)
    width, height = size
    return " ".join(
        t[5]
        for t in painter.visible_texts
        if t[2] > 0 and 0 <= t[0] <= width - t[2] and t[3] > 0 and 0 <= t[1] <= height - t[3]
    )


def tracebacks(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.exc_info]


@pytest.fixture(scope="module")
def main_window(tmp_path_factory):
    patch = pytest.MonkeyPatch()
    patch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path_factory.mktemp("main_window")))
    from chisurf.emtk.main_app import EmtkShellApp

    shell = EmtkShellApp()
    yield shell
    shell.close()
    patch.undo()


@pytest.mark.parametrize("plugin_id", ["photon_table", "tttr_header_edit", "tttr_audifier"])
def test_a_busy_tool_is_said_in_the_status_line(
    plugin_id, main_window, workspace, reading, monkeypatch, caplog
):
    """*Open in…* on a tool that still reads: two of these tools take no click in their own window
    then, so the main window has to say it."""
    held_up(reading, monkeypatch)
    window = EmtkDriver(main_window, WINDOW)

    def until(condition):
        end = time.monotonic() + 60
        while not condition():
            assert time.monotonic() < end, main_window.status
            time.sleep(0.02)
            window.frame(1)

    try:
        tool = main_window.feed_from_workspace(plugin_id, [workspace["first"]])
        until(lambda: tool.app is not None and "handoffs" in tool.extra)
        caplog.clear()
        caplog.set_level(logging.INFO)
        main_window.feed_from_workspace(plugin_id, [workspace["second"]])
        until(lambda: "handoff_error" in tool.extra)
        assert f"could not take it: {BUSY}" in shown(main_window, WINDOW)
        said = [r for r in caplog.records if BUSY in r.getMessage()]
        assert [r.levelno for r in said] == [logging.INFO]
        assert not tracebacks(caplog)
    finally:
        reading.set()
        main_window.close_plugin(plugin_id)


def test_a_busy_photon_table_says_so_in_its_input(workspace, reading, monkeypatch, caplog):
    """Its rows can be clicked while it reads."""
    from chisurf.plugins.tttr.photon_table.gui.app import make_app

    held_up(reading, monkeypatch)
    caplog.set_level(logging.INFO)
    app = make_app()
    window = Driver(app)
    try:
        window.click_text(workspace["first"]["name"])
        assert app.job.busy and BUSY not in shown(app, window.size)
        window.click_text(workspace["second"]["name"])
        assert f"Could not use it: {BUSY}" in shown(app, window.size)
        assert not tracebacks(caplog)
    finally:
        reading.set()
        app.close()


def test_a_setup_without_a_measurement_is_said_in_the_audifiers_input(workspace, caplog):
    from chisurf.plugins.tttr.audifier.gui.app import create_app

    caplog.set_level(logging.INFO)
    app = create_app()
    window = Driver(app)
    try:
        window.click_text(workspace["setup"]["name"])
        assert SETUP_ALONE in shown(app, window.size)
        said = [r for r in caplog.records if "a setup alone" in r.getMessage()]
        assert [r.levelno for r in said] == [logging.INFO]
        assert not tracebacks(caplog)
    finally:
        app.close()


def test_an_error_of_the_program_keeps_its_traceback(workspace, monkeypatch, caplog):
    from chisurf.plugins.tttr.photon_table.gui import app as module

    def broken(app, payload):
        raise RuntimeError("a fault in the tool")

    monkeypatch.setattr(module, "receive_photons", broken)
    app = module.make_app()
    window = Driver(app)
    try:
        window.click_text(workspace["first"]["name"])
        assert "Could not use it: a fault in the tool" in shown(app, window.size)
        assert len(tracebacks(caplog)) == 1
    finally:
        app.close()


def test_a_measurement_and_its_setup_open_in_the_tools_that_take_both():
    from chisurf.core.plugin.workspace_input import plugins_accepting
    from chisurf.emtk.plugins import manifest

    catalog = {name: manifest(name) for name in ("tttr_audifier", "photon_table")}
    photons = {"uid": "p", "kind": "photons"}
    setup = {"uid": "s", "kind": "setup"}

    def tools(*rows):
        return [plugin_id for plugin_id, _ in plugins_accepting(catalog, list(rows))]

    assert tools(photons) == ["photon_table", "tttr_audifier"]
    assert tools(photons, setup) == ["tttr_audifier"]
    assert tools(setup) == tools(photons, setup, setup) == tools(photons, photons, setup) == []
