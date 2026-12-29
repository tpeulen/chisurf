"""The main window spends its room on data: lists by their rows, one line where one is enough.

Each case is a stretch of empty window or a repeated line that was there before: see
``okf/subsystems/tool-window-layout.md``.
"""

from __future__ import annotations

import pytest
from emtk import im
from emtk.events import LEFT_BUTTON
from emtk.testing import Driver

from chisurf.emtk.fit_docks import ANALYSIS_KEY, DATASETS_KEY, AnalysisModel, DatasetsModel
from test.native_emtk.test_emtk_shell_fits import shell  # noqa: F401  (the fixture)


@pytest.mark.parametrize(
    "need, height, lower",
    [
        ((90.0, 50.0), 300.0, 50.0),  # both fit: the fits their rows, the datasets the rest
        ((400.0, 50.0), 300.0, 50.0),  # many datasets, few fits
        ((90.0, 400.0), 300.0, 210.0),  # few datasets, many fits
        ((400.0, 400.0), 300.0, 150.0),  # both long: half each
    ],
)
def test_two_lists_share_the_height_by_their_rows(need, height, lower):
    model = DatasetsModel.__new__(DatasetsModel)
    model.split, model._by_rows = None, None
    model.share_by_rows(*need, height)
    assert (1.0 - model.share) * height == pytest.approx(lower)
    model.share = 0.25  # the grip was dragged: the user's share stays
    model.share_by_rows(*need, height)
    assert model.share == 0.25


def test_a_short_list_leaves_its_room_to_the_other(shell):  # noqa: F811
    driver = Driver(shell, size=(1100, 720))
    shell.docks.focus(DATASETS_KEY)
    driver.frame(6)
    fits = shell.data.forms["datasets"].tables["fit_rows"]
    drawn = shell.item_rects["datasets.fit_rows"][3]
    assert drawn <= fits.min_height + 1.0  # no fit: its header and a row
    # with no more than the two tables and their buttons in it the dock does not scroll
    region = shell.docks.region_boxes[shell.docks.region_of(DATASETS_KEY)]
    buttons = shell.item_rects["datasets.remove_selected"]
    assert buttons[1] + buttons[3] <= region[1] + region[3]


def test_a_field_with_one_choice_is_not_shown():
    """*Show* needs two kinds of data, *Result* two results, the name of the fit two fits."""
    data = DatasetsModel.__new__(DatasetsModel)
    data.kind_filter = ""
    for kinds, shown in ((["decay", "decay"], False), (["decay", "correlation"], True)):
        data.datasets = [{"kind": kind} for kind in kinds]
        assert data.several_kinds is shown
        data.datasets = [{"kind": "", "uid": "g"}, *({"kind": k, "parent": "g"} for k in kinds)]
        assert data.several_kinds is shown  # files dropped together: one group, its files under it
    analysis = AnalysisModel.__new__(AnalysisModel)
    for results, shown in ((0, False), (1, False), (2, True)):
        analysis.info = {"n_results": results}
        assert analysis.several_results is shown
    for windows, alone in ((1, True), (2, False)):
        analysis.docks = type("Docks", (), {"windows": dict.fromkeys(range(windows))})
        assert analysis.one_fit is alone


def test_a_failure_stands_in_one_dock_and_a_success_in_the_status_bar_alone(shell):  # noqa: F811
    driver = Driver(shell, size=(1100, 720))
    data = shell.data
    for key in (DATASETS_KEY, ANALYSIS_KEY):
        shell.docks.focus(key)
    driver.frame(3)
    for failure in ("", "The fit has no data."):
        data.failure, data.status = failure, failure or "Adding a Lifetime fit done."
        shell.item_rects.pop("data.status", None)
        driver.frame(2)
        # the bar at the bottom has every message, one of the docks a failure besides
        assert ("data.status" in shell.item_rects) is bool(failure)


def test_the_status_bar_is_one_row_under_the_docks(shell):  # noqa: F811
    driver = Driver(shell, size=(1100, 720))
    driver.frame(3)
    x, y, w, h = shell.item_rects["status.message"]
    assert y + h <= 720.0 and y > shell.item_rects["tools.list"][1]
    # the docks end where the row of the message begins
    assert max(b[1] + b[3] for b in shell.docks.region_boxes.values()) >= 720.0 - 2.0 * h


def test_the_actions_of_the_console_stand_beside_its_tabs_where_there_is_room():
    from chisurf.plugins.core.terminal.test.test_workspace import make

    app, driver = make((1100, 400))
    driver.draw(3)
    names = {"new", "split_right", "split_down", "close", "guide", "help"}
    assert app._toolbar_h == 0.0 and set(app.item_rects) >= names
    assert len({round(app.item_rects[name][1]) for name in names}) == 1
    driver.click(app.item_rects["new"])
    driver.draw(2)
    assert len(app.workspace.panes) == 2
    app.split_pane("right")
    driver.draw(3)
    assert app._toolbar_h > 0.0, "split panes keep the actions in a row above both"
    assert not any(w.title_buttons for w in app.workspace.docks.windows.values())


def _drag(driver, x, y, dy):
    driver.hover((x, y))
    driver.surface.on_pointer_press(x, y, LEFT_BUTTON, 0)
    driver.frame()
    for step in range(1, 7):
        driver.surface.on_pointer_move(x, y + dy * step / 6, LEFT_BUTTON, 0)
        driver.frame()
    driver.surface.on_pointer_release(x, y + dy, LEFT_BUTTON, 0)
    driver.frame(2)


@pytest.mark.parametrize("name", ["dark", "classic_dark"])
def test_stacked_plots_stand_a_grip_apart_and_the_grip_moves_them(name):
    from emtk import theme

    from chisurf.emtk.fit_pages.pages import native

    boxes, state = {}, {}

    class _Pane:
        def __init__(self, key):
            self.key = key

        def draw(self, size):
            boxes[self.key] = (im.get_cursor_screen_pos()[1], size[1])
            im.dummy(size)

    def gui():
        im.begin("w", (0.0, 0.0, 400.0, 500.0), im.WindowFlags.NO_TITLE_BAR)
        native.stack("s", [_Pane(0), _Pane(1)], [1.0, 1.0], state)
        im.end()

    before = theme.current_theme()
    try:
        driver = Driver(gui, (400, 500))
        theme.apply_theme(name)
        driver.frame(3)
        end = boxes[0][0] + boxes[0][1]
        assert boxes[1][0] - end == pytest.approx(native.bar_height(), abs=0.5)
        assert native.bar_height() <= 4.0
        _drag(driver, 200.0, end + 1.0, 60.0)
        assert boxes[0][1] > boxes[1][1] + 60.0 and state["user_sized"]
    finally:
        theme.apply_theme(before)


def test_the_buttons_of_the_start_page_are_equally_wide(shell):  # noqa: F811
    driver = Driver(shell, size=(1300, 800))
    driver.frame(4)
    widths = {
        round(rect[2])
        for key, rect in shell.item_rects.items()
        if key in ("start.add_data", "start.load_example", "start.open_project", "start.fit_curve")
    }
    assert len(widths) == 1, widths
