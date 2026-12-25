from __future__ import annotations

import numpy as np

import chisurf.core.fitting
from chisurf.core.support.i18n import tr
from chisurf.emtk.fit_pages.pages import native, plotbase

color_scheme = chisurf.core.settings.colors


def _member_fits(fit):
    """Return the member fits of *fit* as a list.

    A :class:`~chisurf.core.fitting.fit.FitGroup` iterates over its members, but
    a plain :class:`~chisurf.core.fitting.fit.Fit` is not iterable -- so
    constructing this plot with a single Fit raised
    ``TypeError: 'Fit' object is not iterable``. A lone fit is simply a group of
    one.
    """
    try:
        return list(fit)
    except TypeError:
        return [fit]


class ResidualPlot(plotbase.Plot):
    name = "Residuals"

    def __init__(self, fit: chisurf.core.fitting.fit.FitGroup, *args, **kwargs):
        super().__init__(fit, *args, **kwargs)
        self.data_x, self.data_y = None, None

        from chisurf.core.plotting import appearance

        lw = appearance.line_width()
        #: One residual trace per member fit, stacked by a constant offset (see update).
        self.curves = [
            native.Trace(
                f.data.name,
                colour=chisurf.core.settings.colors[i % len(chisurf.core.settings.colors)]["hex"],
                width=lw,
            )
            for i, f in enumerate(_member_fits(fit))
        ]
        self.panel = native.Panel(self._render, lambda: native.trace_series(self.curves))
        self.panel_items = [self.panel]

    def restyle(self, name: str = "") -> None:
        """Re-read the plot line width into every residual trace."""
        from chisurf.core.plotting import appearance

        for curve in self.curves:
            curve.width = appearance.line_width()

    def update(self, *args, **kwargs) -> None:
        super().update(*args, **kwargs)
        # Get parameters from plot-control. Each member's residuals are stacked
        # by a constant vertical offset (i*6), applied to the y-data (equivalent
        # to the former per-item setPos, without needing an item-offset API).
        fits = _member_fits(self.fit)
        for i, (ci, fi) in enumerate(zip(self.curves, fits)):
            w_res = fi.model.weighted_residuals
            x = np.arange(len(w_res))
            ci.set_data(x, w_res + i * 6)
        self.request_redraw()

    def emtk_draw(self, box) -> None:
        """Draw the stacked residual traces."""
        self.panel.draw()

    def _render(self, size) -> None:
        with native.plot("##weighted-residuals", size, y_label=tr("w.res.")) as shown:
            if shown:
                native.draw(self.curves)
