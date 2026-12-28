"""A workflow hub for its user: the guide's card, Load example, and what Run remaining reports."""

from __future__ import annotations

import pytest
from emtk import im
from emtk.app import ImApp
from emtk.testing import Driver

from chisurf.emtk.tool_hub import ToolHubApp


class Step(ImApp):
    """A step that is one large button and, for the walk, a run with a chosen answer."""

    def __init__(self, reason="", frames=0):
        self.pressed = 0
        self.runs = 0
        self.reason = reason
        self.left = 0
        self.frames = frames
        super().__init__(self.render)

    def render(self):
        im.begin("step", (0, 0, *im.get_main_viewport().size))
        if im.button("Everything", im.get_content_region_avail()):
            self.pressed += 1
        im.end()

    def cannot_run(self):
        return self.reason

    def run_step(self):
        if self.reason:
            return False
        self.runs += 1
        self.left = self.frames
        return True

    @property
    def running(self):
        self.left = max(0, self.left - 1)
        return self.left > 0


class Hub(ToolHubApp):
    off = ()

    def panel_enabled(self, role):
        return role not in self.off

    def left_out(self, role):
        return role in self.off


def _hub(steps, **kwargs):
    panels = [
        {"name": f"{n}. {role.title()}", "role": role, "factory": lambda s=step: s}
        for n, (role, step) in enumerate(steps.items(), 1)
    ]
    return Hub("Example", panels, steps=True, **kwargs)


@pytest.fixture
def opened():
    hubs = []

    def make(steps, **kwargs):
        hub = _hub(steps, **kwargs)
        hubs.append(hub)
        drv = Driver(hub, (1100, 720))
        drv.draw(4)
        return hub, drv

    yield make
    for hub in hubs:
        hub.close()


def test_a_press_on_the_guides_card_does_not_reach_the_tool_below(opened):
    """The card floats over the tool: Next on it used to press whatever control lay underneath."""
    step = Step()
    hub, drv = opened(
        {"one": step}, guide=[{"title": "First", "text": "A"}, {"title": "Second", "text": "B"}]
    )
    hub.tour.start()
    drv.draw(2)
    x, y, w, h = hub.tour.card_rect
    bx, by, bw, bh = hub.child_box
    assert bx < x and by < y  # the card lies over the button
    drv.click(next(t[:4] for t in drv.painter.texts if str(t[5]).startswith("Next ►")))
    assert hub.tour.step_idx == 1 and step.pressed == 0
    drv.click((bx + 40, by + bh - 40, 4, 4))  # beside the card the tool stays live
    assert step.pressed == 1


def test_run_remaining_says_which_step_could_not_run_and_why(opened):
    steps = {
        "load": Step(),
        "compute": Step("Add photon files first."),
        "merge": Step("No curves."),
    }
    hub, drv = opened(steps)
    drv.click(hub.item_rects["fast_forward"])
    drv.draw(12)
    assert steps["load"].runs == 1 and not hub.fast_forwarding
    # The first reason only: the later step lacks what the earlier one did not make.
    assert hub.status == "Done: 1. Load. Not run: 2. Compute. Add photon files first."


def test_run_remaining_passes_a_step_the_user_switched_off_without_a_word(opened):
    steps = {"load": Step(), "filter": Step(), "merge": Step(frames=4)}
    hub, drv = opened(steps)
    hub.off = ("filter",)
    drv.click(hub.item_rects["fast_forward"])
    drv.draw(20)
    assert steps["filter"].runs == 0 and steps["merge"].runs == 1
    assert hub.status == "Done: 1. Load, 3. Merge."


def test_a_walk_keeps_the_window_drawing_until_it_ended(opened):
    """The walk goes on by the frames that ask whether the step is done: a window that sleeps while a
    step works (one that does not animate by itself) stood still until the mouse moved."""
    hub, drv = opened({"load": Step(frames=6), "merge": Step()})
    drv.draw(3)
    assert not hub.animating()
    drv.click(hub.item_rects["fast_forward"])
    assert hub.fast_forwarding and hub.animating()
    drv.draw(20)
    assert not hub.fast_forwarding and not hub.animating()


def test_the_example_is_offered_by_the_hub_and_grey_while_it_is_made(opened):
    hub, drv = opened({"load": Step()})
    assert "example" not in hub.item_rects  # a hub without an example shows no button

    class WithExample(Hub):
        example_busy = False
        loads = 0

        def load_example(self):
            self.loads += 1

    hub = WithExample("Example", [{"name": "1. Load", "role": "load", "factory": Step}])
    drv = Driver(hub, (1100, 720))
    drv.draw(3)
    drv.click(hub.item_rects["example"])
    assert hub.loads == 1
    hub.example_busy = True
    assert hub.animating()  # and the window looks for it by itself
    drv.draw(1)
    drv.click(hub.item_rects["example"])
    assert hub.loads == 1
    hub.close()
