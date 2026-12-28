"""The guided-tour card must not hide the control a step points at, and the user can move it."""

from __future__ import annotations

import itertools

import pytest

from chisurf.emtk.help_guide import EmTkGuidedTour, place_tour_card

VIEW = (1200.0, 800.0)
CARD = (480.0, 195.0)


def _overlaps(card, target):
    cx, cy = card
    tx, ty, tw, th = target
    return not (cx + CARD[0] <= tx or cx >= tx + tw or cy + CARD[1] <= ty or cy >= ty + th)


@pytest.mark.parametrize(
    "tx,ty", list(itertools.product((10, 300, 600, 1000), (10, 300, 600, 740)))
)
def test_the_card_never_covers_its_target(tx, ty):
    target = (tx, ty, 120.0, 26.0)
    assert not _overlaps(place_tour_card(target, *VIEW, *CARD), target)


def test_a_wide_target_still_gets_an_uncovered_card():
    target = (0.0, 380.0, 1200.0, 40.0)  # a toolbar across the whole width
    assert not _overlaps(place_tour_card(target, *VIEW, *CARD), target)


def test_without_a_target_the_card_leaves_the_middle_free():
    x, y = place_tour_card(None, *VIEW, *CARD)
    assert not _overlaps((x, y), (480.0, 300.0, 240.0, 200.0))


def _drawn_tour(rects):
    from emtk import im
    from emtk.app import ImApp
    from emtk.testing import RecordingPainter

    tour = EmTkGuidedTour(
        [{"title": "t", "text": "x", "target": "add"}], get_target_rect=lambda k: rects.get(k)
    )
    tour.start()
    app = ImApp(lambda: (im.begin("W", (0, 0, 1200, 800)), tour.draw(1200, 800), im.end()))
    return tour, app, RecordingPainter


def test_the_user_can_drag_the_card_and_it_stays_there():
    tour, app, Painter = _drawn_tour({"add": (20.0, 20.0, 100.0, 26.0)})
    for _ in range(3):
        app.draw(Painter(), 0, 0, 1200, 800)
    x0, y0 = place_tour_card((20.0, 20.0, 100.0, 26.0), 1200.0, 800.0, 480.0, 195.0)
    app.hover(x0 + 100, y0 + 10)
    app.draw(Painter(), 0, 0, 1200, 800)
    app.press(x0 + 100, y0 + 10)
    app.draw(Painter(), 0, 0, 1200, 800)
    app.hover(x0 + 100 - 60, y0 + 10 + 90)  # drag by (-60, +90)
    app.draw(Painter(), 0, 0, 1200, 800)
    app.release()
    for _ in range(2):
        app.draw(Painter(), 0, 0, 1200, 800)
    dx, dy = tour.card_offset
    assert (round(dx), round(dy)) == (-60, 90)


def test_next_waits_for_a_control_that_is_shown_and_passes_one_that_is_not():
    """A guide must not end where the tool hides the control a step awaits (an example hidden
    while a device is connected, a field on another page)."""
    from emtk.app import ImApp
    from emtk.testing import Driver

    from chisurf.emtk.help_guide import EmTkGuidedTour

    rects = {"run": (20.0, 20.0, 60.0, 18.0)}
    tour = EmTkGuidedTour(
        [
            {"title": "Run", "text": "Press it.", "target": "run", "await": {"hint": "Run"}},
            {"title": "End", "text": "Done."},
        ],
        get_target_rect=rects.get,
        wait_for_controls=True,
    )
    driver = Driver(ImApp(lambda: tour.draw(800.0, 600.0)), (800, 600))
    tour.start()
    driver.frame(30)
    assert tour.awaiting  # shown: Next waits for it
    rects.clear()
    driver.frame(EmTkGuidedTour.MISSING_FRAMES // 2)
    assert tour.awaiting  # a page may still be opening
    driver.frame(EmTkGuidedTour.MISSING_FRAMES)
    assert not tour.awaiting
    tour.next()
    assert tour.step_idx == 1


class _Form:
    """What a tool's form offers a tour: the drawn controls and the folded sections."""

    def __init__(self, **rects):
        self.rects, self.folds = rects, {}


class _Tool:
    def __init__(self, **rects):
        self.form = _Form(**rects)


def _tour(tool, *steps):
    tour = EmTkGuidedTour(
        list(steps), owner=tool, wait_for_controls=True, get_target_rect=tool.form.rects.get
    )
    tour.start()
    return tour


def test_a_step_opens_the_folded_section_its_control_lies_in():
    tool = _Tool()
    _tour(tool, {"title": "t", "text": "x", "target": "seed", "open": "Simulation"})
    assert tool.form.folds == {"Simulation": True}


def test_a_step_about_the_input_marks_its_buttons_too():
    """The card keeps off *Use selected* and *Load example*: the step asks to press one of them."""
    tool = _Tool()
    tour = _tour(tool, {"title": "t", "text": "x", "target": "workspace_input_rows"})
    tool.form.rects.update(  # as drawn once the step is shown
        workspace_input_rows=(0.0, 100.0, 400.0, 80.0),
        workspace_input_example=(0.0, 200.0, 170.0, 16.0),
        load_example=(0.0, 700.0, 170.0, 16.0),  # another button, far from the table
    )
    assert tour.target_rect() == (0.0, 100.0, 400.0, 116.0)


def test_a_tool_that_reports_a_state_in_every_frame_does_not_keep_the_window_drawing(monkeypatch):
    from chisurf.emtk import help_guide

    asked = []
    monkeypatch.setattr(help_guide, "_safe_request_frame", lambda: asked.append(1))
    tool = _Tool(rows=(0.0, 0.0, 10.0, 10.0))
    tour = _tour(tool, {"title": "t", "text": "x", "target": "rows", "await": True})
    asked.clear()
    for _ in range(5):
        tour.notify_used("rows")
    assert len(asked) == 1 and not tour.awaiting


def test_the_tour_of_a_hub_hears_the_controls_of_its_steps():
    hub, step = _Tool(run=(0.0, 0.0, 10.0, 10.0)), _Tool()
    outer = _tour(hub, {"title": "t", "text": "x", "target": "run", "await": True})
    inner = EmTkGuidedTour([{"title": "t", "text": "x"}], owner=step)
    inner.parent = outer
    inner.notify_used("run")
    assert not outer.awaiting


def test_data_handed_over_by_open_in_releases_the_step_that_waits_for_data(monkeypatch):
    import sys
    from types import SimpleNamespace

    from chisurf.core.plugin import handoff
    from chisurf.core.plugin.manifest import HandoffSpec

    monkeypatch.setitem(
        sys.modules, "receiving_tool", SimpleNamespace(take=lambda app, payload: None)
    )
    tool = _Tool(workspace_input_rows=(0.0, 0.0, 10.0, 10.0))
    tool.tour = _tour(
        tool, {"title": "t", "text": "x", "target": "workspace_input_rows", "await": 1}
    )
    assert tool.tour.awaiting
    spec = HandoffSpec("open", receive="receiving_tool:take", from_workspace={"key": "files"})
    handoff.deliver(tool, spec, {"files": []})
    assert not tool.tour.awaiting


def test_the_card_grows_when_the_drawn_text_needs_a_line_more_than_measured(monkeypatch):
    """The last line of a step was cut on one computer: the scroll bar took width from the text."""
    from emtk import im
    from emtk.app import ImApp
    from emtk.testing import Driver

    text = "One button for the laser: it blocks all emission at once and is always there. " * 5
    tour = EmTkGuidedTour([{"title": "The laser button", "text": text}])
    driver = Driver(
        ImApp(lambda: (im.begin("W", (0, 0, 900, 700)), tour.draw(900, 700), im.end())), (900, 700)
    )
    measure = im.calc_text_size

    def short(block, **kwargs):
        width, height = measure(block, **kwargs)
        return width, height - (2 * driver.painter.line_height() if block == text.strip() else 0.0)

    monkeypatch.setattr(im, "calc_text_size", short)
    tour.start()
    driver.frame(4)
    assert tour.overflow == 0.0
    height = tour.card_rect[3]
    driver.frame(4)
    assert tour.card_rect[3] == height, "the card settles"
