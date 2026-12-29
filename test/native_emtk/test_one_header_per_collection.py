"""A collection of tools (the docking window, ndX in a workflow) offers Help, Guide and the example once."""

from __future__ import annotations

from emtk.testing import Driver


def test_the_docking_window_has_one_help_and_the_tools_own_beside_its_name():
    from chisurf.plugins.modelling.fret.gui.app import FretApp

    app = FretApp()
    drv = Driver(app, (1280, 800))
    try:
        for name in [e["name"] for e in app.entries]:
            app.select(name)
            strings = [str(s).strip() for s in drv.draw(3).strings]
            assert sum(s.endswith("  Help") for s in strings) == 1, name
            assert sum(s.endswith("  Guide") for s in strings) == 1, name
            assert {"tool_help", "tool_guide"} <= set(app.item_rects), name
            x, y, w, h = app.item_rects["tool_help"]
            assert app.child_box[1] <= y + 3 * h, f"{name}: no empty strip above the tool"
        assert app.item_rects["tool_help"][0] > app.child_box[0]
    finally:
        app.close()


def test_the_docking_example_is_loaded_from_the_strip():
    from chisurf.plugins.modelling.fret.gui.app import FretApp

    app = FretApp()
    drv = Driver(app, (1280, 800))
    try:
        app.select(app.entries[0]["name"])
        drv.draw(3)
        drv.click(app.item_rects["load_example"])
        drv.draw(3)
        assert app.child.session.fps_json.endswith("hiv_rt.fps.json"), app.child.status
    finally:
        app.close()


def test_a_heading_keeps_a_margin_from_the_frame():
    from emtk import im
    from emtk.app import ImApp

    from chisurf.plugins.emtk_layout import WINDOW_MARGIN, begin_with_margin

    class Window(ImApp):
        def __init__(self):
            super().__init__(self.render)

        def render(self):
            begin_with_margin("strip", (0.0, 0.0, 300.0, 60.0), im.WindowFlags.NO_TITLE_BAR)
            im.text_unformatted("Name")
            self.first = im.get_item_rect()
            im.end()
            im.begin("canvas", (0.0, 60.0, 300.0, 60.0), im.WindowFlags.NO_TITLE_BAR)
            im.text_unformatted("Name")
            self.second = im.get_item_rect()
            im.end()

    app = Window()
    Driver(app, (300, 120)).draw(2)
    assert app.first[:2] == WINDOW_MARGIN
    assert app.second[0] == 0.0  # the next window is not touched


def test_ndx_in_a_workflow_does_not_lay_an_example_over_its_map(monkeypatch):
    from chisurf.plugins.ndxplorer.gui.app import make_app

    app = make_app()
    drv = Driver(app, (1000, 700))
    try:
        assert any("Load example" in s for s in drv.draw(3).strings)
        app.workflow_step = True
        assert not any("Load example" in s for s in drv.draw(3).strings)
    finally:
        app.close()
