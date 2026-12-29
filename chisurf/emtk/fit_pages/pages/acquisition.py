"""The five live pages of the Acquisition fit window: decay, correlation, count rate, MCS, macro time.

Each page draws one series set of the acquisition dataset's
:class:`~chisurf.plugins.core.acq.gui.live_plots.LivePlots`, built from the latest
pipeline snapshot (the only thing that crosses from the acquisition thread). A
page never touches photons. Its *Plot settings* are the matching panel of
``live_plots.view.json`` -- the per-plot controls the acquisition tool has
always had (decay curve selection, correlation channel pairs, MCS bin width,
macro-time plot type, update rate) -- bound to the dataset's ``LivePlots``, so a
change reaches the next snapshot.

Each page is drawn in immediate mode with ``emtk.implot`` (:mod:`.native`).
"""

from __future__ import annotations

import copy

import numpy as np

import chisurf.core.fitting
from chisurf.emtk.fit_pages.pages import native
from chisurf.emtk.fit_pages.pages.plotbase import Plot
from chisurf.emtk.plot_ink import readable


def _strip(sections: list) -> list:
    """Drop what a fit-window page cannot host: the plot itself and tab gating."""
    kept = []
    for section in sections:
        if section.get("type") == "custom" and str(section.get("key", "")).startswith("live_"):
            continue
        section = {k: v for k, v in section.items() if k != "hidden_when"}
        if "sections" in section:
            section["sections"] = _strip(section["sections"])
        kept.append(section)
    return kept


class _LivePage(Plot):
    """A fit-window page over one series set of the acquisition's live plots."""

    #: key into ``LivePlots.series``
    series_key = ""
    #: title of the matching panel in ``live_plots.view.json``
    panel_title = ""
    x_label = ""
    y_label = ""
    #: the series' values are multiplied by this for display (counts/s -> kHz)
    y_scale = 1.0
    #: draw points instead of a line (a series whose x repeats)
    points = False

    def __init__(self, fit: chisurf.core.fitting.fit.Fit, **kwargs):
        """The page's single panel; data arrives with :meth:`update`."""
        super().__init__(fit, **kwargs)
        #: One trace per series, then the reference lines (:attr:`mean_lines`).
        self.traces: list[native.Trace] = []
        #: ``(value, label)`` of each horizontal reference line, in display units.
        self.mean_lines: list[tuple[float, str]] = []
        #: A fixed y range the settings ask for, or ``None`` to follow the data.
        self.y_range: tuple[float, float] | None = None
        self.log = (False, False)
        self.panel = native.Panel(self._render, lambda: native.trace_series(self.traces))
        self.panel_items = [self.panel]
        self._fit_axes = True
        self._fallback = None
        self.state = "none"

    def emtk_draw(self, box) -> None:
        """The page's plot, filling the page."""
        self.panel.draw()

    def _render(self, size) -> None:
        """The series, then the reference lines; the legend only when there is a choice."""
        from emtk import implot

        log_x, log_y = self.log
        if self._fit_axes:
            # New axes (a log switch, a manual range given back): fit them once, then the
            # user's zoom stands -- live updates must not yank the view away.
            self._fit_axes = False
            implot.set_next_axes_to_fit()
        lines = [
            native.Trace(f"##mean {i}", colour=readable((200, 200, 200)), width=1.0, kind="hline")
            for i in range(len(self.mean_lines))
        ]
        for line, (value, label) in zip(lines, self.mean_lines):
            line.label = label
            line.set_data([value], [value])
        with native.plot(
            f"##{self.series_key}",
            size,
            x_label=self.x_label,
            y_label=self.y_label,
            log_x=log_x,
            log_y=log_y,
            y_limits=self.y_range,
            reset_limits=self.y_range is not None,
            flags=0 if len(self.traces) > 1 else implot.FLAGS_NO_LEGEND,
        ) as shown:
            if shown:
                native.draw(self.traces)
                native.draw(lines)

    # -- the data ------------------------------------------------------------

    def dataset(self):
        """The acquisition dataset behind the fit, or ``None``."""
        from chisurf.core.models.acquisition import acquisition_dataset

        return acquisition_dataset(self.fit)

    def live(self):
        """The dataset's live-plot settings and series (a private empty one without a dataset)."""
        ds = self.dataset()
        if ds is not None:
            return ds.live
        if self._fallback is None:
            from chisurf.plugins.core.acq.gui.live_plots import LivePlots

            self._fallback = LivePlots()
        return self._fallback

    def is_log(self, live) -> tuple[bool, bool]:
        """``(log x, log y)`` of this page (pages override)."""
        return False, False

    def update(self, *args, **kwargs) -> None:
        """Redraw from the dataset's latest snapshot."""
        super().update(*args, **kwargs)
        live = self.live()
        live.refresh()
        series = live.series.get(self.series_key, []) if live.snapshot is not None else []
        logx, logy = self.is_log(live)
        if (logx, logy) != self.log:
            self.log, self._fit_axes = (logx, logy), True
        self.state = "ok" if series else ("waiting" if live.snapshot is None else "empty")
        traces = []
        for i, (label, x, y) in enumerate(series):
            x, y = np.asarray(x, float), np.asarray(y, float)
            if not (len(x) and len(y)):
                continue
            n = min(len(x), len(y))
            x, y = x[:n], y[:n] * self.y_scale
            # A log axis cannot show what is not positive. Drop those points rather than
            # blanking them: implot fits the axes to every x it is given, so a decay's empty
            # tail would still stretch the time axis past the last count.
            keep = np.ones(n, dtype=bool)
            if logy:
                keep &= y > 0
            if logx:
                keep &= x > 0
            x, y = x[keep], y[keep]
            colour = tuple(int(255 * c) for c in _colour(i)[:3])
            if self.points:
                trace = native.Trace(
                    str(label), colour=colour, kind="scatter", marker_size=1.5, width=0.0
                )
            else:
                trace = native.Trace(str(label), colour=colour, width=1.6)
            trace.set_data(x, y)
            traces.append(trace)
        self.traces = traces
        self.mean_lines = []
        self.request_redraw()

    # -- settings ------------------------------------------------------------

    def settings_spec(self) -> dict | None:
        """The matching panel of the live-plot spec, without the plot itself."""
        if self._settings_spec is None:
            live = self.live()
            for tabs in live.sections:
                for panel in tabs.get("sections", []):
                    if panel.get("title") == self.panel_title:
                        spec = copy.deepcopy({"sections": panel.get("sections", [])})
                        spec["sections"] = _strip(spec["sections"])
                        self._settings_spec = spec
        return self._settings_spec

    def settings_model(self):
        """The dataset's live-plot settings, read and written by the form."""
        return self.live()

    def has_settings(self) -> bool:
        """Every live page has settings."""
        return True

    def get_settings_state(self) -> dict:
        """The persisted live-plot settings, for the project file."""
        return self.live().export_settings()

    def set_settings_state(self, state: dict) -> None:
        """Restore :meth:`get_settings_state`."""
        self.live().restore_settings(state)


def _colour(index: int):
    """Plot colour of series *index*."""
    from chisurf.plugins.core.acq.gui.live_plots import _COLOURS

    return _COLOURS[index % len(_COLOURS)]


class DecayPage(_LivePage):
    """Fluorescence decay histogram of each enabled routing window."""

    name = "Decay"
    series_key = "decay"
    panel_title = "Decay"
    x_label = "Time (ns)"
    y_label = "Counts"

    def is_log(self, live):
        """Logarithmic counts axis when set."""
        return False, bool(live.decay_log_y)


class CorrelationPage(_LivePage):
    """Live correlation curves of the enabled channel pairs."""

    name = "Correlation"
    series_key = "correlation"
    panel_title = "Correlation"
    x_label = "Lag (ms)"
    y_label = "G"

    def is_log(self, live):
        """Logarithmic lag axis when set."""
        return bool(live.corr_log_x), False


class CountRatePage(_LivePage):
    """Count rate of the enabled channels against macro time, with the mean lines asked for."""

    name = "Count rate"
    series_key = "rate"
    panel_title = "Count rate"
    x_label = "Macro time (s)"
    y_label = "Count rate (kHz)"
    y_scale = 1e-3  # count rates read in kHz

    def is_log(self, live):
        """Logarithmic count-rate axis when set."""
        return False, bool(live.rate_log_y)

    def update(self, *args, **kwargs) -> None:
        """Redraw, then add one horizontal line per requested channel mean."""
        super().update(*args, **kwargs)
        live = self.live()
        self.mean_lines = [
            (float(mean) * self.y_scale, f"mean {live._rate_label(index)}")
            for index, mean in sorted(live.mean_lines.items())
        ]
        self.request_redraw()


class McsPage(_LivePage):
    """Rolling multichannel-scaler trace."""

    name = "MCS"
    series_key = "mcs"
    panel_title = "MCS"
    x_label = "Time (ms)"
    y_label = "Counts"

    def update(self, *args, **kwargs) -> None:
        """Redraw, applying the manual y range when the control asks for it."""
        super().update(*args, **kwargs)
        live = self.live()
        manual = (float(live.mcs_y_min), float(live.mcs_y_max)) if live.mcs_manual_y else None
        if manual is None and self.y_range is not None:
            self._fit_axes = True  # the manual range was given back: follow the data again
        self.y_range = manual


class MacrotimePage(_LivePage):
    """Inter-photon times (or absolute macro times) of the stream."""

    name = "Macro time"
    points = True
    series_key = "macro"
    panel_title = "Macrotime"
    x_label = "Time (s)"
    y_label = "dt (s)"

    def update(self, *args, **kwargs) -> None:
        """Redraw with axis labels that follow the plot type."""
        live = self.live()
        absolute = live.macro_type == "absolute"
        self.x_label = "Photon index" if absolute else "Time (s)"
        self.y_label = "Macro time (s)" if absolute else "dt (s)"
        super().update(*args, **kwargs)
