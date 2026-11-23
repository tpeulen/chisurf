"""P(r) distance-distribution plot with a bootstrap confidence band (DEER).

Draws the fitted distance distribution ``P(r)`` as a line with a shaded
pointwise confidence band, for a model exposing ``compute_uncertainty()`` that
returns ``(r, p_best, p_lo, p_hi)``. Diagnostic only; recomputed on demand.
"""

from __future__ import annotations

import numpy as np

from chisurf.emtk.fit_pages.pages import plotbase


class DeerPrCIPlot(plotbase.Plot):
    """Distance distribution with a shaded 95% confidence band."""

    name = "P(r) 95% CI"

    def __init__(self, fit, n_boot: int = 60, **kwargs):
        """Build the P(r) plot with a fill-between confidence band."""
        super().__init__(fit=fit, **kwargs)
        self._n_boot = int(n_boot)
        empty = np.empty(0)
        #: The distance grid and the best, lower and upper P(r), in the order they are drawn.
        self.r = self.best = self.lo = self.hi = empty

    def _model(self):
        """Return the selected fit's model, or ``None``."""
        fit = getattr(self.fit, "selected_fit", self.fit)
        return getattr(fit, "model", None)

    def update(self, *args, **kwargs) -> None:
        """Mark the band stale; it is recomputed when the page is next drawn.

        The bootstrap is expensive, so it must not re-run on every fit iteration
        while this tab is out of view and stall the fit. A page that is drawn is
        in view, so drawing is where the band is brought up to date.
        """
        self._stale = True
        self.request_redraw()

    def emtk_draw(self, box) -> None:
        """Bring the band up to date if the fit changed, then draw the plot."""
        from emtk import im, implot

        if getattr(self, "_stale", True):
            self.recompute()
        width, height = im.get_content_region_avail()
        if not implot.begin_plot("##deer-pr-ci", (width, height)):
            return
        implot.setup_axes("r (Å)", "P(r)")
        if self.r.size:
            implot.set_next_fill_style((47, 128, 237, 255), 0.27)
            implot.plot_shaded("95% CI", self.r, self.lo, self.hi)
            implot.set_next_line_style((47, 128, 237, 255), 2.0)
            implot.plot_line("P(r)", self.r, self.best)
        implot.end_plot()

    def recompute(self) -> None:
        """Run the bootstrap and set the band."""
        self._stale = False
        model = self._model()
        fn = getattr(model, "compute_uncertainty", None)
        if not callable(fn):
            return
        try:
            out = fn(n_boot=self._n_boot)
        except Exception:
            out = None
        if not out:
            self.r = self.best = self.lo = self.hi = np.empty(0)
            return
        self.r, self.best, self.lo, self.hi = (np.asarray(a, dtype=float) for a in out)
