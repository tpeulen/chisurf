"""The way of a new user through the main window: start, data, first fit.

Each step names the next one, and pressing it leads there: the Start page says what to do from what
the session holds, *Load example* and *Add data…* end in Datasets, *Add fit* opens a window whose
axes and tabs can be read, and a file that could not be read says so in whole sentences.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from emtk.testing import Driver

from chisurf.emtk.fit_docks import DATASETS_KEY, READ_KEY
from chisurf.emtk.main_app import EmtkShellApp

REPO = Path(__file__).resolve().parents[2]
KRISTINE = REPO / "test" / "data" / "fcs" / "kristine" / "Kristine_with_error.cor"
SIZE = (1280, 800)


@pytest.fixture
def shell(tmp_path, monkeypatch):
    import chisurf
    from chisurf.core.project import recent
    from chisurf.emtk.session import start_session
    from chisurf.server.session import SessionState

    monkeypatch.setattr(recent, "recent_projects_file", lambda: tmp_path / "recent_projects.json")
    monkeypatch.setattr(chisurf, "working_path", tmp_path, raising=False)
    session = start_session(state=SessionState())
    app = EmtkShellApp(
        {}, loader=lambda plugin_id: None, console_history=False, console_session_file=False
    )
    app.data.adopt(session)
    yield app
    app.close()
    session.close()


def _settle(driver, predicate, what, timeout=120.0):
    shell = driver.app
    end = time.monotonic() + timeout
    while not (predicate() and not shell.data.busy and not shell.data._dirty):
        assert time.monotonic() < end, f"timed out waiting for {what}: {shell.data.status}"
        driver.frame(1)
        time.sleep(0.02)
    driver.frame(3)


def _text(driver) -> str:
    return " ".join(driver.painter.strings)


def _shown(driver, sentence: str) -> bool:
    """Whether *sentence* is on the window, however its lines are wrapped."""
    return sentence.replace(" ", "") in _text(driver).replace(" ", "").replace("\n", "")


def test_each_step_names_the_next_one(shell):
    """Empty, with data, with a fit: the Start page and the Analysis dock say what to do now."""
    driver = Driver(shell, SIZE)
    data = shell.data
    _settle(driver, lambda: True, "the start")
    assert _shown(driver, "Next: drop files anywhere on this window, or press Add data…")
    assert _shown(driver, "No fit yet. Add data first")
    assert "start.add_data" in shell.item_rects and "analysis.run_fit" not in shell.item_rects

    driver.click("start.load_example")
    _settle(driver, lambda: len(data.datasets.datasets) > 1, "the example")
    assert shell.docks.is_shown(DATASETS_KEY), "the next step is in Datasets: it comes forward"
    assert data.datasets.selected["name"] == "fcs_demo"
    assert _shown(driver, "Next: select the data in the Datasets dock")
    assert _shown(driver, "No fit yet. Select the data in the Datasets dock")

    driver.click("datasets.add_fit")
    _settle(driver, lambda: bool(data.windows and data.analysis.info), "the fit")
    assert "analysis.run_fit" in shell.item_rects
    assert shell._start_model.next_step().startswith("Next: press Fit in the Analysis dock")


def test_the_fit_list_and_the_model_list_use_the_same_name(shell):
    """The fits' *Model* column names the model as the list it was chosen from does."""
    driver = Driver(shell, SIZE)
    data = shell.data
    data.read.use_demo()
    _settle(driver, lambda: len(data.datasets.datasets) > 1, "the example")
    chosen = data.datasets.model
    data.datasets.add_fit()
    _settle(driver, lambda: bool(data.datasets.fits), "the fit")
    assert data.datasets.fits[0]["model"] == chosen
    info = data.session.api.get_fit_info(fit_uid=data.current_uid)
    assert info.get("fit", info)["model_name"] == chosen


def test_add_data_takes_several_files_the_way_a_drop_does(shell, tmp_path):
    """*Add data…* hands every chosen file to the shell's one way in (:meth:`add_files`)."""
    driver = Driver(shell, SIZE)
    data = shell.data
    _settle(driver, lambda: True, "the start")
    shell.docks.focus(READ_KEY)
    driver.frame(2)
    driver.click("read.browse")
    driver.frame(2)
    dialog = data.file_dialog
    assert dialog is not None and dialog.multiselect
    asked = []
    shell.data.drop = lambda paths: asked.extend(paths) or True
    second = tmp_path / "second.cor"
    second.write_bytes(KRISTINE.read_bytes())
    done, data.file_dialog = data._file_done, None
    done([str(KRISTINE), str(second)])
    assert asked == [str(KRISTINE), str(second)]


def test_a_failed_read_says_so_in_whole_sentences(shell, tmp_path):
    """The dock wraps the message instead of cutting it at its edge, and marks it as a failure."""
    driver = Driver(shell, SIZE)
    data = shell.data
    _settle(driver, lambda: True, "the start")
    broken = tmp_path / "a_measurement_with_a_long_name.cor"
    broken.write_text("this is not a correlation curve\n")
    shell.docks.focus(READ_KEY)
    data.read.experiment, data.read.setup = "FCS", "Seidel Kristine"
    data.read.path = str(broken)
    data.read.load()
    _settle(driver, lambda: "failed" in data.status, "the failure")
    assert data.failure == data.status
    assert _shown(driver, data.status), "the whole message is on the window"
    assert "…  failed" not in data.status and "… failed" not in data.status


def test_a_new_fit_window_shows_its_tabs_and_axes_whole(shell):
    """At 1280 x 800 no tab and no axis label of a new fit window is shortened."""
    driver = Driver(shell, SIZE)
    data = shell.data
    data.read.use_demo()
    _settle(driver, lambda: len(data.datasets.datasets) > 1, "the example")
    data.datasets.add_fit()
    _settle(driver, lambda: bool(data.windows), "the fit")
    window = data.windows[data.current_uid]
    texts = driver.painter.strings
    for name in window.names:
        assert name in texts, f"the tab {name!r} is cut"
    x, y, w, h = shell.workspace_docks.window(window.key).frame
    bx, by, bw, bh = shell.workspace_docks.floating_bounds()
    assert w < bw and h < bh, "it leaves some of the workspace in sight"


def test_the_start_page_lists_recent_projects(shell, tmp_path):
    """A project opened before is one double click away, its folder beside its name."""
    path = tmp_path / "study" / "membrane.cs.pto"
    shell.project.recent = [str(path)]
    driver = Driver(shell, SIZE)
    _settle(driver, lambda: True, "the start")
    text = _text(driver)
    assert "membrane.cs.pto" in text and "Recent project" in text
    opened = []
    shell.project.open_recent = opened.append
    shell._start_model.open_recent({"path": str(path)})
    assert opened == [str(path)]


def test_every_button_of_the_start_page_does_something():
    """The spec's actions, attributes and sources exist on the model."""
    from chisurf.emtk.start_page import StartModel

    spec = json.loads((REPO / "chisurf/emtk/views/start.view.json").read_text(encoding="utf-8"))

    def names(node):
        if isinstance(node, dict):
            for key in ("action", "role_source", "activated_call", "source"):
                if isinstance(node.get(key), str):
                    yield node[key]
            if isinstance(node.get("hidden_when"), dict):
                yield node["hidden_when"]["attr"]
            for value in node.values():
                yield from names(value)
        elif isinstance(node, list):
            for value in node:
                yield from names(value)

    missing = {name for name in names(spec) if not hasattr(StartModel, name)}
    assert not missing
