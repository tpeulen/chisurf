"""Every plot setting reaches a fit plot built after it changed, and the plots honour grid and text size.

Before: the fit plot took its palette, widths and band from a copy made at import, ignored
"Grid" off and the grid strength, crashed with the band switched off, and the axis text size
reached nothing -- Settings ▸ Plots changed the preview and not one plot.
"""

from __future__ import annotations

import copy

import pytest


@pytest.fixture
def plot(monkeypatch):
    import chisurf.core.settings as css

    gui = copy.deepcopy(css.cs_settings.get("gui", {}))
    monkeypatch.setitem(css.cs_settings, "gui", gui)
    return gui.setdefault("plot", {})


def _lineplot():
    from chisurf.emtk.fit_pages.pages.lineplot.lineplot import LinePlot
    from test.gui.tcspc_fixtures import _simulated_fit

    page = LinePlot(_simulated_fit())
    page.update()
    return page


def test_curves_take_the_colours_and_width_set_after_import(plot):
    plot.setdefault("colors", {})["model"] = "#00ff00"
    plot["line_width"] = 4.0
    page = _lineplot()
    director = page.settings.director
    assert director["model"]["color"] == "#00ff00"
    assert director["model"]["lw"] == 4.0 and director["data"]["lw"] == 2.0


def test_the_band_switched_off_builds_a_plot_with_the_band_hidden(plot):
    plot["enable_region_selector"] = False
    page = _lineplot()  # raised AttributeError: 'LinePlot' object has no attribute 'region'
    assert (
        page.region is not None and not page.region.visible
    )  # kept, hidden: switching it on restyles


def test_grid_off_turns_every_panel_grid_off(plot):
    plot["enable_grid"] = False
    page = _lineplot()
    for key in ("main_plot", "top_left_plot", "top_right_plot"):
        assert page.grid[key] is None, key


def _record_plot_styles(monkeypatch, gui):
    """Draw *gui* once; return the grid colours and font scales the plots asked for."""
    from emtk import im, implot, testing
    from emtk.app import ImApp

    grids, scales = [], []
    push_colour = getattr(implot.push_style_color, "original", implot.push_style_color)
    push_scale = getattr(im.push_font_scale, "original", im.push_font_scale)

    def colour(idx, col):
        if idx == implot.COL_AXIS_GRID:
            grids.append(col)
        return push_colour(idx, col)

    def scale(value):
        scales.append(value)
        return push_scale(value)

    colour.original, scale.original = push_colour, push_scale
    monkeypatch.setattr(implot, "push_style_color", colour)
    monkeypatch.setattr(im, "push_font_scale", scale)

    def frame():
        im.begin("w", (0.0, 0.0, 400.0, 300.0))
        gui()
        im.end()

    ImApp(frame).draw(testing.PixelPainter(400, 300), 0.0, 0.0, 400.0, 300.0)
    return grids, scales


def test_the_grid_strength_reaches_the_drawn_gridlines(monkeypatch):
    from chisurf.emtk.fit_pages.pages import native

    def plot_with(alpha):
        def gui():
            with native.plot("##grid", (380.0, 280.0), grid_alpha=alpha):
                pass

        return gui

    faint, _ = _record_plot_styles(monkeypatch, plot_with(0.15))
    solid, _ = _record_plot_styles(monkeypatch, plot_with(1.0))
    assert faint and solid and faint[-1][3] < solid[-1][3]


def test_the_axis_text_size_scales_the_axis_text(plot, monkeypatch):
    from emtk import fonts

    from chisurf.emtk.fit_pages.pages import native

    def gui():
        with native.plot("##text", (380.0, 280.0)):
            pass

    plot["font_size"] = 0
    _, scales = _record_plot_styles(monkeypatch, gui)
    assert scales == []
    plot["font_size"] = 2 * fonts.role_size_pt("ui")
    _, scales = _record_plot_styles(monkeypatch, gui)
    assert scales == [pytest.approx(2.0)]
