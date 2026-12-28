"""A tour finds the control a step is about, whatever tab the user left in front."""

from __future__ import annotations

import pytest

pytest.importorskip("emtk")

from emtk import im  # noqa: E402
from emtk.app import ImApp  # noqa: E402
from emtk.docking import DockManager, Region, Split  # noqa: E402
from emtk.testing import Driver  # noqa: E402

from chisurf.emtk.help_guide import EmTkGuidedTour  # noqa: E402

SIZE = (900.0, 600.0)
STEPS = [
    {"title": "Introduction", "text": "No control."},
    {
        "title": "Fit",
        "text": "A button of the first tab.",
        "target": {"name": "fit"},
        "await": True,
    },
    {"title": "Later", "text": "Not drawn yet.", "target": {"name": "result"}},
]


class _Window:
    """Settings and Notes share a region; the places drawn last are kept, as many tools do.

    Not the app itself: the test driver empties the places of an app before every frame.
    """

    def __init__(self):
        self.item_rects = {}
        self.docks = DockManager(Split("h", 0.4, Region("left"), Region("right")), name="t")
        self.docks.add_window("settings", "Settings", self._settings, dock="left")
        self.docks.add_window("notes", "Notes", lambda *_: im.text("Notes"), dock="left")
        self.docks.add_window("plot", "Plot", lambda *_: im.text("Plot"), dock="right")
        self.docks.add_window("log", "Log", lambda *_: im.text("Log"), dock="right")
        self.tour = EmTkGuidedTour(
            steps=STEPS, get_target_rect=self.item_rects.get, owner=self, wait_for_controls=True
        )

    def _settings(self, *_):
        if im.button("Fit"):
            self.tour.notify_used("fit")
        self.item_rects["fit"] = im.get_item_rect()

    def draw(self):
        self.docks.draw((0.0, 0.0, *SIZE))
        if self.tour.active:
            self.tour.draw(*SIZE)


@pytest.fixture()
def tool():
    window = _Window()
    window.driver = Driver(ImApp(window.draw), tuple(map(int, SIZE)))
    window.docks.focus("settings")
    window.docks.focus("plot")
    window.driver.frame(3)
    return window


def test_the_tab_with_the_control_comes_to_the_front(tool):
    tool.docks.focus("notes")
    tool.driver.frame(2)
    tool.tour.start(1)
    tool.driver.frame(8)
    assert tool.docks.is_shown("settings") and tool.docks.is_shown("plot")
    assert tool.tour.target_rect() == tool.item_rects["fit"]
    assert tool.tour.awaiting
    tool.driver.click(tool.item_rects["fit"])
    tool.driver.frame()
    assert not tool.tour.awaiting


def test_an_old_place_of_a_control_is_not_marked(tool):
    """The rectangle kept from before the tab was changed lies over another window."""
    assert "fit" in tool.item_rects
    tool.docks.focus("notes")
    tool.driver.frame(2)
    tool.gui = tool  # a tool may hold the same dictionary twice
    place = tool.item_rects["fit"]
    tool.tour.start(1)
    assert tool.tour.target_rect() is None
    assert tool.item_rects["fit"] == place  # the tool itself still reads it


def test_without_the_control_every_tab_stays_where_it_was(tool):
    tool.docks.focus("notes")
    tool.driver.frame(2)
    tool.tour.start(2)
    tool.driver.frame(20)
    assert tool.docks.is_shown("notes") and tool.docks.is_shown("plot")


def test_a_tab_the_user_picks_later_stays(tool):
    tool.tour.start(1)
    tool.driver.frame(4)
    tool.docks.focus("notes")
    tool.driver.frame(20)
    assert tool.docks.is_shown("notes")
