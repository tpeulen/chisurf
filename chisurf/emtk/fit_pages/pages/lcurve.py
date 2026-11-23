"""Read-only L-curve plot for regularised model-free fits (e.g. DEER).

Plots the discrete L-curve — residual norm ``||K P - F||`` versus solution
roughness ``||L P||`` in log-log space — for a model that exposes a
``compute_lcurve()`` method returning ``{'rho', 'eta', 'corner', 'used'}``.
The automatically selected corner is highlighted. Purely diagnostic: it does
not modify the fit.
"""

from __future__ import annotations

import numpy as np

from chisurf.emtk.fit_pages.pages import native, plotbase


class LCurvePlot(plotbase.Plot):
    """L-curve diagnostic for regularisation-parameter selection."""

    name = "L-Curve"

    def __init__(self, fit, **kwargs):
        """Build the log-log L-curve plot with a highlighted corner marker."""
        super().__init__(fit=fit, **kwargs)
        self._curve = native.Trace("L-curve", colour="#2f80ed", width=2.0, marker="circle")
        self._corner = native.Trace(
            "corner", colour="#ffd166", kind="scatter", marker="cross", marker_size=8.0, width=2.0
        )
        self.panel = native.Panel(
            self._render, lambda: native.trace_series((self._curve, self._corner))
        )
        self.panel_items = [self.panel]

    def emtk_draw(self, box) -> None:
        """Draw the L-curve in log-log space with its corner."""
        self.panel.draw()

    def _render(self, size) -> None:
        with native.plot(
            "##lcurve",
            size,
            x_label="residual ||K P - F||",
            y_label="roughness ||L P||",
            log_x=True,
            log_y=True,
        ) as shown:
            if shown:
                native.draw((self._curve, self._corner))

    def _model(self):
        """Return the selected fit's model, or ``None``."""
        fit = getattr(self.fit, "selected_fit", self.fit)
        return getattr(fit, "model", None)

    def update(self, *args, **kwargs) -> None:
        """Recompute and redraw the L-curve from the current model state."""
        model = self._model()
        fn = getattr(model, "compute_lcurve", None)
        if not callable(fn):
            return
        try:
            data = fn()
        except Exception:
            data = None
        if not data:
            self._curve.set_data([], [])
            self._corner.set_data([], [])
            self.request_redraw()
            return
        rho = np.asarray(data.get("rho"), dtype=float)
        eta = np.asarray(data.get("eta"), dtype=float)
        ok = np.isfinite(rho) & np.isfinite(eta) & (rho > 0) & (eta > 0)
        self._curve.set_data(rho[ok], eta[ok])
        c = data.get("corner")
        if c is not None and 0 <= int(c) < rho.size and ok[int(c)]:
            self._corner.set_data([rho[int(c)]], [eta[int(c)]])
        else:
            self._corner.set_data([], [])
        self.request_redraw()
