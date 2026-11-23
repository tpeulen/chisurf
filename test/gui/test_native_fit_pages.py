"""Fit-window pages drawn with ``emtk.implot`` keep the plot's right-click menu.

A chiplot panel gave the fit window's menu *Export data as CSV*, *Export image* and *Auto-range*.
A page drawn natively offers the same through :class:`chisurf.emtk.fit_pages.pages.native.Panel`
in its ``panel_items``; without it the menu silently finds nothing under the pointer.
"""

from __future__ import annotations

import csv

import numpy as np
import pytest
from emtk import im, testing
from emtk.app import ImApp

from chisurf.emtk.fit_pages.pages.emtk_page import page_body

SIZE = (640, 400)


def _draw(page, frames: int = 3) -> None:
    def gui():
        im.begin("page", (0.0, 0.0, float(SIZE[0]), float(SIZE[1])))
        page.emtk_draw(None)
        im.end()

    app = ImApp(gui)
    for _ in range(frames):
        app.draw(testing.PixelPainter(*SIZE), 0.0, 0.0, float(SIZE[0]), float(SIZE[1]))


def _residual_page():
    from chisurf.emtk.fit_pages.pages.wr_plot import ResidualPlot
    from test.gui.tcspc_fixtures import _simulated_fit

    page = ResidualPlot(_simulated_fit())
    page.update()
    return page


def _image_page():
    from chisurf.emtk.fit_pages.pages.residual_image import Residual2DPlot

    page = Residual2DPlot(fit=None)
    page._image = np.arange(12.0).reshape(3, 4)  # [x, y], as the accessors return it
    page._x, page._y = np.arange(3.0), np.arange(4.0)
    page._extent = (-0.5, 2.5, -0.5, 3.5)
    page._roi = [0.0, 0.0, 2.0, 3.0]
    return page


@pytest.mark.parametrize("make", [_residual_page, _image_page], ids=["lines", "heatmap"])
def test_the_menu_finds_the_plot_and_exports_it(make, tmp_path):
    page = make()
    _draw(page)
    body = page_body(page)
    assert body.panels, "the page lists no panel for the right-click menu"
    x, y, w, h = body.panels[0].box
    panel = body.panel_at(x + w / 2, y + h / 2)
    assert panel is not None and panel.plot is panel

    path = tmp_path / "plot.csv"
    panel.plot.export_csv(str(path))
    rows = list(csv.reader(path.open()))
    assert len(rows) > 1 and all(rows[0]), rows[:2]

    image = tmp_path / "plot.png"
    panel.plot.export_image(str(image))
    assert image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    panel.plot.autoscale()
    _draw(page, frames=1)
    assert panel._fit_next is False, "auto-range was not carried out on the next frame"
