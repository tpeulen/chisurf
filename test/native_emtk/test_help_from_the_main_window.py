"""The main window and the documentation lead to each other.

From the window: the ``?`` in the title of a dock or a fit window opens a menu of the pages about the
file type, the model or the plot in view; the menu of a parameter and a message that needs action do
the same. From the documentation: a program link (``chisurf:...``) opens the tool, the settings page or
the panel it names, marks the control, and does nothing at all when it names something unknown.
"""

from __future__ import annotations

import time

import pytest
from emtk.testing import Driver

from chisurf.emtk import doc_links, main_app, program_links
from chisurf.emtk.fit_docks import ANALYSIS_KEY, DATASETS_KEY, READ_KEY
from chisurf.emtk.main_app import EmtkShellApp

FCS = "FCS (general: diffusion + bunching/anticorr)"


@pytest.fixture
def shell(monkeypatch):
    """A shell with its own session and two real tools; it is the open one for program links."""
    from chisurf.emtk.plugins import load_plugin, manifests
    from chisurf.emtk.session import start_session
    from chisurf.server.session import SessionState

    wanted = ("fret_line", "setup")
    catalog = {key: data for key, data in manifests().items() if key in wanted}
    app = EmtkShellApp(catalog, loader=load_plugin)
    app.data.adopt(start_session(state=SessionState()))
    monkeypatch.setattr(main_app, "_ACTIVE_SHELL", lambda: app)
    yield app
    app.close()


@pytest.fixture
def opened(monkeypatch):
    """The pages the documentation browser was asked for."""
    found: list[str] = []

    def record(path, anchor=""):
        found.append(f"{path.parent.name}/{path.stem}" + (f"#{anchor}" if anchor else ""))
        return True

    monkeypatch.setattr(doc_links, "_open_document", record)
    return found


def _until(driver, predicate, what, timeout=90.0):
    end = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < end, f"timed out waiting for {what}"
        driver.frame(1)
        time.sleep(0.01)
    driver.frame(3)


def _titles(menu):
    return [item.label for item in menu.items]


def _pick(driver, shell, number):
    """Press row *number* of the open ``?`` menu."""
    menu = shell.data.help_menu
    menu._picked(menu.items[number])
    driver.frame(2)


def test_the_question_mark_of_read_data_explains_the_chosen_file_type(shell, opened):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    shell.docks.focus(READ_KEY)
    shell.data.read.experiment = "FCS"
    shell.data.read.setup = "Zeiss Confocor3"
    driver.frame(2)
    x, y, w, h = shell.docks.window(READ_KEY).title_button_rects[0]
    driver.click((x + w / 2, y + h / 2))
    menu = shell.data.help_menu
    assert menu is not None and menu.panel.title == "Zeiss Confocor3"
    _pick(driver, shell, 0)
    assert opened == ["file_formats/fcs_files#fcs-confocor3"]
    assert shell.data.help_menu is None


def test_the_question_mark_of_datasets_explains_the_chosen_model(shell, opened):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    datasets = shell.data.datasets
    datasets.selected_experiment = lambda: shell.data.experiments()["FCS"]
    datasets.model = FCS
    title, pages, tip = shell.data.help_topic("datasets")
    assert title == FCS and FCS in tip
    assert pages[0].path == "concepts/fcs_correlation"
    assert {page.role for page in pages} == {"theory", "guide", "manual", "introduction"}


def test_two_models_of_one_name_have_their_own_pages(shell):
    """*Parse-Model* exists for decays, correlations and pair correlations."""
    first = {}
    for name in ("TCSPC", "FCS", "PCF"):
        shell.data.datasets.selected_experiment = lambda n=name: shell.data.experiments()[n]
        shell.data.datasets.model = "Parse-Model"
        first[name] = {page.path for page in shell.data.help_topic("datasets")[1]}
    assert "concepts/tcspc_lifetime" in first["TCSPC"]
    assert "concepts/fcs_correlation" in first["FCS"]
    assert "concepts/pair_correlation" in first["PCF"]


def test_a_dock_without_a_choice_explains_itself(shell):
    title, pages, tip = shell.data.help_topic("analysis")
    assert title == "Help" and pages[0].path == "manual/analysis_dock"
    assert "panel" in tip


def test_a_link_opens_a_tool_and_marks_the_control(shell):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    from chisurf.core.support.program_links import control_names

    control = sorted(control_names("fret_line"))[0]
    assert program_links.follow(f"chisurf:tool/fret_line#{control}") == ""
    _until(driver, lambda: shell.hosted["fret_line"].app is not None, "the tool")
    from chisurf.emtk.help_guide import tour_for

    app = shell.hosted["fret_line"].app
    tour = tour_for(getattr(app, "_control", app))
    assert tour.active and tour.pointing
    assert tour._target_key(tour.steps[tour.step_idx]["target"]) == control
    assert not tour.awaiting


def test_a_link_to_the_settings_shows_the_page(shell):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    assert program_links.follow("chisurf:settings/plots") == ""
    _until(driver, lambda: shell.hosted["setup"].app is not None, "the settings")
    app = shell.hosted["setup"].app
    assert getattr(app, "_control", app).selected == "plots"


def test_a_link_to_a_panel_marks_the_button_it_names(shell):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    assert program_links.follow("chisurf:panel/read_data#browse") == ""
    driver.frame(3)
    assert shell.docks.is_shown(READ_KEY)
    assert shell.pointer.active and shell.pointer.target_rect() is not None
    # The card belongs to the window: a press on it does not go to a tool below.
    x, y, w, h = shell.pointer.card_rect
    assert shell._plugin_at(x + 5, y + 5) is None
    driver.click((x + 40, y + h - 22))
    assert not shell.pointer.active


def test_a_link_to_a_model_chooses_it_or_says_what_is_missing(shell):
    driver = Driver(shell, (1400, 900))
    driver.frame(3)
    assert program_links.follow("chisurf:model/GeneralFCSModel") == ""
    assert shell.data.read.experiment == "FCS"
    assert "FCS" in shell.data.status and FCS in shell.data.status
    datasets = shell.data.datasets
    datasets.model_names = lambda: [FCS]
    datasets.model = ""
    assert program_links.follow("chisurf:model/GeneralFCSModel") == ""
    assert datasets.model == FCS and shell.docks.is_shown(DATASETS_KEY)


@pytest.mark.parametrize(
    "url",
    [
        "chisurf:tool/no_such_tool",
        "chisurf:run/fret_line",
        "chisurf:tool/fret_line#no such control",
        "chisurf:tool/../../etc",
        "chisurf:example/setup",
        "chisurf:panel/analysis#__class__",
        "chisurf:settings/plots;import os",
        "chisurf:model/os.system",
    ],
)
def test_a_link_that_names_nothing_known_opens_nothing(shell, url):
    before = (dict(shell.hosted), shell.data.read.experiment, shell.pointer)
    assert program_links.follow(url) != ""
    assert (dict(shell.hosted), shell.data.read.experiment, shell.pointer) == before


def test_analysis_is_a_dock_of_this_window(shell):
    assert shell.docks.window(ANALYSIS_KEY).title_buttons


def test_the_tools_list_finds_a_tool_by_the_words_a_user_types():
    """Also a step of a workflow, which has no menu entry of its own: a press opens that step."""
    from chisurf.emtk.plugins import manifests

    opened: list[str] = []
    app = EmtkShellApp(manifests(), loader=lambda tool: opened.append(tool) or _Page())
    try:
        driver = Driver(app, (1400, 900))
        driver.frame(3)
        driver.click("tools.filter")
        driver.type("anisotropy")
        driver.frame(3)
        rows = {key for key in app.item_rects if key.startswith("tools.")}
        assert "tools.fret_line" not in rows  # neither in its name nor in its words
        assert "tools.vv_vh_anisotropy" in rows

        app.filter = "background rate"
        driver.frame(3)
        assert app._filtered_tools()[0] == "burst_background"
        assert "Steps and pages of other tools" in driver.frame().strings
        driver.click("tools.burst_background")
        _until(driver, lambda: opened == ["burst_background"], "the step")

        app.filter = "xyzzy"
        assert "No tool matches the filter." in driver.frame(2).strings
    finally:
        app.close()


class _Page:
    """A tool's window that draws nothing."""

    def draw(self, *_args) -> None:
        """Nothing to draw."""
