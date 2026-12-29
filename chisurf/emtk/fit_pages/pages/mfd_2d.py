"""The 1D marginals of an MFD fit, data and model overlaid.

The 2D maps live in the AutoForm ``image`` dock on the model panel, which brings a
colormap selector, a channel selector, real-world axes and a rectangle gate with no
code here — so this plot is what the maps cannot show: the two **marginals**, with
the measurement and the model drawn on the same axes rather than side by side.

A side-by-side pair of images is a poor comparison. Two curves on one axis is a good
one: a systematic offset, a width mismatch or a missing population is obvious in a
way that two heat maps at 40% width each never make it.

How many bursts survived the cut, and why the fractions are not populations, is
*not* here: it is fixed for the dataset, it does not change as the fit runs, and a
three-line paragraph under the axes costs the curves the room they were given the
tab for. It lives in the Info tab with the rest of the fit's provenance.

Both are drawn in immediate mode with ``emtk.implot`` (:mod:`.native`).
"""

from __future__ import annotations

import numpy as np

from chisurf.emtk.fit_pages.pages import native, plotbase

#: Measurement and model, in the two colours the rest of the application uses for
#: "what was seen" and "what is claimed".
DATA_PEN = "#8ab4f8"
MODEL_PEN = "#f28b82"


def _payload(fit):
    """Return the MFD objects a fit's dataset carries, or ``None``."""
    data = getattr(fit, "data", None)
    if data is None:
        return None
    payload = getattr(data, "mfd", None)
    if payload is not None:
        return payload
    meta = getattr(data, "meta_data", None) or {}
    payload = meta.get("mfd_data")
    if payload is not None:
        return payload
    from chisurf.core.data import DataGroup

    if isinstance(data, DataGroup):
        for member in data:
            payload = getattr(member, "mfd", None)
            if payload is not None:
                return payload
    return None


class MfdMarginalPlot(plotbase.Plot):
    """Proximity-ratio and mean-micro-time marginals, measurement against model."""

    name = "MFD marginals"

    def __init__(self, fit, parent=None, **kwargs):
        """Build the two marginal panels.

        Parameters
        ----------
        fit : chisurf.core.fitting.fit.Fit
            The fit whose data and model are shown.
        parent : object, optional
            Parent widget.
        **kwargs
            Ignored; present for the plot-spec signature.
        """
        super().__init__(fit, parent=parent, **kwargs)

        self.ratio_data = native.Trace("measured", colour=DATA_PEN, width=2.0)
        self.ratio_model = native.Trace("model", colour=MODEL_PEN, width=2.0)
        self.micro_data = native.Trace("measured", colour=DATA_PEN, width=2.0)
        self.micro_model = native.Trace("model", colour=MODEL_PEN, width=2.0)
        #: The x range of each marginal: the histogram's bin edges, not the curves' extent.
        self.ratio_range: tuple[float, float] | None = None
        self.micro_range: tuple[float, float] | None = None
        self._reset_ranges = False
        self._reset = {"ratio": False, "micro": False}
        self.ratio_panel = native.Panel(
            lambda size: self._render_marginal("ratio", size),
            lambda: native.trace_series((self.ratio_data, self.ratio_model)),
        )
        self.micro_panel = native.Panel(
            lambda size: self._render_marginal("micro", size),
            lambda: native.trace_series((self.micro_data, self.micro_model)),
        )
        self.panel_items = [self.ratio_panel, self.micro_panel]

    def update_all(self, *args, **kwargs) -> None:
        """Redraw both marginals from the fit's current data and model."""
        payload = _payload(self.fit)
        if payload is None:
            return

        axes = payload.axes
        observed = np.asarray(payload.observed.counts, dtype=float)
        model = getattr(self.fit, "model", None)
        flat = getattr(model, "y", None) if model is not None else None
        if flat is not None and np.asarray(flat).size == observed.size:
            predicted = np.asarray(flat, dtype=float).reshape(observed.shape, order="C")
        else:
            predicted = np.zeros_like(observed)

        ratio = 0.5 * (axes.ratio_edges[:-1] + axes.ratio_edges[1:])
        micro = 0.5 * (axes.micro_time_edges[:-1] + axes.micro_time_edges[1:])

        self.ratio_data.set_data(ratio, observed.sum(axis=1))
        self.ratio_model.set_data(ratio, predicted.sum(axis=1))
        self.micro_data.set_data(micro, observed.sum(axis=0))
        self.micro_model.set_data(micro, predicted.sum(axis=0))

        ranges = (
            (float(axes.ratio_edges[0]), float(axes.ratio_edges[-1])),
            (float(axes.micro_time_edges[0]), float(axes.micro_time_edges[-1])),
        )
        if ranges != (self.ratio_range, self.micro_range):
            self.ratio_range, self.micro_range = ranges
            self._reset_ranges = True
        self.request_redraw()

    def emtk_draw(self, box) -> None:
        """The proximity-ratio marginal above the mean-micro-time marginal."""
        from emtk import im, implot

        width, height = im.get_content_region_avail()
        half = max((height - 8.0) / 2.0, 60.0)
        if self._reset_ranges:
            self._reset_ranges = False
            self._reset = {"ratio": True, "micro": True}
        self.ratio_panel.draw((width, half))
        self.micro_panel.draw((width, half))

    def _render_marginal(self, which: str, size) -> None:
        """One marginal: measured and model on the histogram's x range."""
        from emtk import implot

        if which == "ratio":
            plot_id, x_label, x_range = (
                "proximity ratio##mfd-ratio",
                "N_R / (N_G + N_R)",
                self.ratio_range,
            )
            traces, flags = (self.ratio_data, self.ratio_model), 0
        else:
            plot_id, x_label, x_range = "mean micro time##mfd-micro", "⟨t⟩ (ns)", self.micro_range
            traces, flags = (self.micro_data, self.micro_model), implot.FLAGS_NO_LEGEND
        reset, self._reset[which] = self._reset[which], False
        if reset:
            implot.set_next_axis_to_fit(implot.AXIS_Y1)  # new data: its own count range
        with native.plot(
            plot_id,
            size,
            x_label=x_label,
            y_label="bursts",
            flags=flags,
            x_limits=x_range,
            reset_limits=reset,
        ) as shown:
            if shown:
                native.draw(traces)

    def update(self, *args, **kwargs) -> None:
        """Redraw, then run the base-class update."""
        self.update_all()
        super().update(*args, **kwargs)


#: Kept so a view spec naming the old key still resolves to something drawable.
Mfd2DPlot = MfdMarginalPlot
