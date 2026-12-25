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
    page._image = np.arange(12.0).reshape(4, 3)  # [y, x]: rows along y, as accessors return it
    page._x, page._y = np.arange(3.0), np.arange(4.0)
    page._extent = (-0.5, 2.5, -0.5, 3.5)
    page._roi = [0.0, 0.0, 2.0, 3.0]
    return page


def _tabbed_page():
    import types

    from chisurf.emtk.fit_pages.pages.sampling_diagnostics import SamplingDiagnosticsPlot

    chains = np.random.default_rng(0).normal(size=(3, 60, 2))
    fit = types.SimpleNamespace(
        name="f",
        model=None,
        sampling_diagnostics=None,
        sampling_chain={"chains": chains, "parameter_names": ["m:a", "m:b"]},
    )
    page = SamplingDiagnosticsPlot(fit)
    page.update()
    return page


def _residual_pair_page():
    """A PDA distribution: histogram with its weighted-residual strip on the same x."""
    from chisurf.emtk.fit_pages.pages.distribution import DistributionPlot
    from chisurf.emtk.fit_pages.plots import model_plot_specs
    from test.gui.test_pda2c_model_editor import _make_pda_fit, _resolve

    fit = _make_pda_fit(_resolve("chisurf.core.models.pda2c.simple.Pda2cSimpleModel"))
    fit.model.update()
    options = next(o for c, o in model_plot_specs(fit.model) if c is DistributionPlot)
    page = DistributionPlot(fit, **options)
    page.update()
    assert page.residuals, "the PDA distribution has a residual strip"
    return page


@pytest.mark.parametrize(
    "make",
    [_residual_page, _image_page, _tabbed_page, _residual_pair_page],
    ids=["lines", "heatmap", "tabs+notes", "residual-pair"],
)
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


def test_limits_a_page_sets_are_kept(tmp_path):
    """A page's axis limits hold frame after frame instead of giving way to the data's extent.

    Asking implot where the plot is ends the plot's setup; limits set after that were ignored
    and the axes followed the data from the fourth frame on, cutting off a rank histogram's
    headroom.
    """
    from emtk import implot

    from chisurf.emtk.fit_pages.pages import native

    panel = native.Panel(lambda size: None)
    seen = []

    def render(size):
        with native.plot("##limits", size, x_limits=(0.0, 1.0), y_limits=(0.0, 56.0)) as shown:
            if shown:
                implot.plot_line("a", np.array([0.2, 0.8]), np.array([3.0, 49.0]))
                seen.append(implot.get_plot_limits())

    panel.render = render
    page = type("Page", (), {"emtk_draw": lambda self, box: panel.draw()})()
    _draw(page, frames=6)
    last = seen[-1]
    assert (last.x_min, last.x_max, last.y_min, last.y_max) == (0.0, 1.0, 0.0, 56.0)
    assert panel.box is not None


def test_a_grid_page_draws_every_shown_panel_and_only_those():
    """The ProteinMC trajectory grid: four panels two by two; a hidden one answers no click."""
    from types import SimpleNamespace

    from chisurf.emtk.fit_pages.pages.proteinMC import ProteinMCPlot

    model = SimpleNamespace(
        rmsd=[1.0, 2.0, 3.0],
        drmsd=[0.5, 0.4, 0.3],
        energy=[3.0, 2.0, 1.0],
        chi2r=[1.0, 0.9, 0.8],
        current_frame_index=1,
    )
    page = ProteinMCPlot(SimpleNamespace(model=model, name="fit"))
    page.update()
    _draw(page)
    boxes = [panel.box for panel in page.panel_items]
    assert all(box is not None for box in boxes)
    # Two by two: the second panel sits right of the first, the third below it.
    assert boxes[1][0] > boxes[0][0] and boxes[2][1] > boxes[0][1]
    page.show_fret = False
    _draw(page)
    assert page.fret_plot.box is None and page.energy_plot.box is not None
    # The row left with one panel spans the page.
    assert page.energy_plot.box[2] > 1.5 * page.rmsd_plot.box[2]


def test_a_selection_without_an_index_accessor_leaves_the_fit_range_alone():
    """A PDA S0/S1 map is not the vector the fit runs on: its selection is a view only."""
    page = _image_page()  # no index accessor, and no fit to change
    seen = []
    page.regionChanged.connect(lambda lo, hi: seen.append((lo, hi)))
    page._roi = [0.2, 0.4, 1.6, 2.6]
    page._on_roi_changed()  # would raise on fit=None if it tried to set a range
    assert seen == []
    assert page._roi == pytest.approx([-0.5, -0.5, 2.5, 3.5]), "snapped to whole bins"


def test_a_fill_colour_that_cannot_be_read_leaves_the_line_unfilled():
    """``rgba`` answers ``None`` for such a colour; the draw took its alpha and raised."""
    from chisurf.emtk.fit_pages.pages import native

    trace = native.Trace("curve", colour="#ffa500", fill="not a colour")
    trace.set_data([0.0, 1.0, 2.0], [1.0, 2.0, 1.0])
    drawn = []

    def render(size):
        with native.plot("##fill", size) as shown:
            if shown:
                native.draw([trace])
                drawn.append(True)

    panel = native.Panel(render)
    _draw(type("Page", (), {"emtk_draw": lambda self, box: panel.draw()})())
    assert drawn
