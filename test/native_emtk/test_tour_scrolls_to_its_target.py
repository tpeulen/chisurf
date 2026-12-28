"""A step about a control below the visible part of a page scrolls to it, once."""

from emtk import im
from emtk.app import ImApp
from emtk.testing import Driver

from chisurf.emtk.help_guide import EmTkGuidedTour, TourTarget


class LongPage(TourTarget, ImApp):
    """Forty rows in a window that shows about ten."""

    def __init__(self):
        super().__init__(self.page)
        self.item_rects = {}
        self.scroll = 0.0
        steps = [
            {"title": "Top", "text": "The first row.", "target": {"name": "row_0"}},
            {"title": "Below", "text": "A row further down.", "target": {"name": "row_30"}},
        ]
        self.tour = EmTkGuidedTour(steps, get_target_rect=self.item_rects.get, owner=self)

    def page(self):
        im.set_next_window_pos((50, 100))
        im.set_next_window_size((400, 300))
        im.begin("page")
        im.text("The rows of the page:")
        im.begin_child("rows", (0, 0))
        for row in range(40):
            im.button(f"Row {row}")
            self.remember(f"row_{row}")
        self.scroll = im.get_scroll_y()
        im.end_child()
        im.end()
        self.tour.draw(900, 600)


def test_a_step_scrolls_to_a_control_out_of_sight_and_leaves_the_page_alone_afterwards():
    app = LongPage()
    driver = Driver(app, (900, 600))
    driver.frame(3)
    app.tour.start()
    driver.frame(3)
    assert app.scroll == 0.0  # the first row is in sight: nothing moves

    app.tour.next()
    driver.frame(3)
    x, y, w, h = app.tour.target_rect()
    assert 100 <= y and y + h <= 400, "the control of the step is still out of sight"

    driver.wheel(
        40, (150, 250, 2, 2)
    )  # the user scrolls back up: the tour does not pull the page down
    driver.frame(3)
    assert app.scroll == 0.0
