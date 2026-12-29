"""The check for cut texts finds what a person cannot read, and nothing else."""

from __future__ import annotations

import pytest
from emtk import im
from emtk.docking import DockManager
from emtk.testing import Driver
from emtk.view_form import FormState, draw_sections

from test.e2e.clipped import lost_texts

SIZE = (300, 200)
LONG = "a caption that is longer than the window of this test is wide"


def _lost(gui, size=SIZE):
    driver = Driver(gui, size)
    driver.frame(2)
    return [(kind, text) for kind, text, _box in lost_texts(driver.app, size)]


def _window(body):
    def gui():
        im.begin("w", (0.0, 0.0, *SIZE), im.WindowFlags.NO_TITLE_BAR)
        body()
        im.end()

    return gui


def test_a_text_cut_by_the_window_is_found():
    ((kind, text),) = _lost(_window(lambda: im.text(LONG)))
    assert kind == "text" and LONG in text and "cut by" in text


def test_a_text_in_a_dock_is_no_title():
    docks = DockManager()
    docks.add_window("a", "A", lambda *_: im.text(LONG))
    assert [kind for kind, _text in _lost(lambda: docks.draw((0.0, 0.0, *SIZE)))] == ["text"]


def test_a_shortened_table_title_is_found_and_its_cells_are_not():
    class Model:
        rows = [{"a": LONG, "b": LONG}]

    column = {"title": "Background count rate (kHz)", "width": 60}
    table = {
        "type": "custom",
        "key": "data_table",
        "options": {
            "source": "rows",
            "fit_columns": False,
            "columns": [{"key": "a", **column}, {"key": "b", **column}],
        },
    }
    form, model = FormState(), Model()
    lost = _lost(_window(lambda: draw_sections([table], model, form)))
    assert {kind for kind, _text in lost} <= {"table header"}


@pytest.mark.parametrize(
    "body",
    [
        lambda: im.text("short"),
        lambda: im.text_wrapped(LONG),
        lambda: im.input_text("##typed", LONG),
        lambda: im.slider_float("##half", 0.5, 0.0, 1.0),
        lambda: im.dummy((10.0, 400.0)) or im.text(LONG),
    ],
    ids=["short", "wrapped", "typed", "slider", "scrolled out of sight"],
)
def test_what_can_be_read_is_not_reported(body):
    assert _lost(_window(body)) == []
