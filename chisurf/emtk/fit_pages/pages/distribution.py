"""The Distribution page of a fit: what a model publishes as a distribution, drawn as curves."""

from __future__ import annotations

import copy

import numpy as np
from emtk import implot

import chisurf.core.fitting
import chisurf.core.fluorescence
import chisurf.core.math.datatools
import chisurf.core.plotting.appearance as appearance
from chisurf.core.support.i18n import tr
from chisurf.emtk.fit_pages.pages import native, plotbase

color_scheme = chisurf.core.settings.colors

#: The legend's corner. Not the automatic place: that keeps clear of the data only and would lie on
#: the fit-quality box, which starts at the top right.
LEGEND_PLACE = implot.LOCATION_NORTH_WEST

# Define some distribution options: If an attribute in a model is there it will be plotted.
# accessor: a function that accesses the attribute and returns a pair (y, x)
# that is plotted
# accessor_kwargs: are kwargs that are passed to the accessor function
# plot_options: default options used for plotting
distribution_options = {
    "Distance": {
        "attribute": "distance_distribution",
        "accessor": lambda x, **kwargs: (x[0][0], x[0][1]),
        "accessor_kwargs": {"sort": False},
        "curve_options": {
            "stepMode": False,  # 'right'
            "connect": False,  # 'all'
            "symbol": "t",
            "multi_curve": False,
        },
    },
    "FRET-rate": {
        "attribute": "fret_rate_spectrum",
        "accessor": chisurf.core.math.datatools.interleaved_to_two_columns,
        "accessor_kwargs": {"sort": True},
        "curve_options": {
            "stepMode": False,  #'right',
            "connect": False,  # 'all',
            "symbol": "x",
            "multi_curve": False,
        },
    },
    "Lifetime": {
        "attribute": "lifetime_spectrum",
        "accessor": chisurf.core.math.datatools.interleaved_to_two_columns,
        "accessor_kwargs": {"sort": True},
        "curve_options": {"stepMode": False, "connect": False, "symbol": "o", "multi_curve": False},
    },
}


def _normalize_none(obj):
    """Recursively map the string ``"None"`` to Python ``None``.

    The option dicts spell "nothing" as the string ``"None"`` in places;
    consumers expect a real ``None``. Dicts and lists are
    copied; every other value (numbers, bools, callables, ...) is returned by
    reference.
    """
    if isinstance(obj, str):
        return None if obj == "None" else obj
    if isinstance(obj, dict):
        return {k: _normalize_none(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_none(v) for v in obj]
    return obj


class OptionsForm:
    """One distribution's option dict, as a model emtk's view form can edit.

    The dict is nested (``curve_options`` holds ``stepMode``, ``connect``, ...)
    and its keys depend on the distribution, so its form is generated, not
    authored: :meth:`spec` returns view-spec sections whose ``attr`` is the
    dotted path of a leaf (``"curve_options.stepMode"``), and attribute access
    on this object resolves such paths into the dict. Each editable leaf has a
    ↩ button (action ``"reset:<path>"``) back to the value it started with. A
    list is a choice whose pick moves the item to the front, as the old
    parameter tree did; callables and other values are shown read-only.

    Parameters
    ----------
    data : dict
        The option dict, edited in place.
    on_change : callable
        Called after every edit.
    """

    def __init__(self, data: dict, on_change) -> None:
        object.__setattr__(self, "_data", data)
        object.__setattr__(self, "_defaults", copy.deepcopy(_plain(data)))
        object.__setattr__(self, "_on_change", on_change)

    # -- dotted-path access ------------------------------------------------
    def _lookup(self, path: str):
        node = self._data
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                raise AttributeError(path)
            node = node[key]
        return node

    def _store(self, path: str, value) -> None:
        *parents, leaf = path.split(".")
        node = self._data
        for key in parents:
            node = node[key]
        node[leaf] = value
        self._on_change()

    def __getattr__(self, name: str):
        if name.startswith("reset:"):
            return lambda: self._reset(name[len("reset:") :])
        if name.startswith("options:"):
            return lambda: [str(v) for v in self._lookup(name[len("options:") :])]
        if name.startswith("first:"):
            values = self._lookup(name[len("first:") :])
            return str(values[0]) if values else ""
        return self._lookup(name)

    def __setattr__(self, name: str, value) -> None:
        if name.startswith("first:"):
            path = name[len("first:") :]
            values = list(self._lookup(path))
            chosen = next((v for v in values if str(v) == str(value)), None)
            if chosen is not None:
                values.remove(chosen)
                self._store(path, [chosen] + values)
            return
        self._store(name, value)

    def _reset(self, path: str) -> None:
        node = self._defaults
        for key in path.split("."):
            node = node[key]
        self._store(path, copy.deepcopy(node))

    # -- the form ----------------------------------------------------------
    def spec(self, needle: str = "") -> list:
        """Sections for every leaf whose path contains *needle* (lower case)."""
        return self._sections(self._data, "", needle.strip().lower())

    def _sections(self, data: dict, prefix: str, needle: str) -> list:
        """One aligned grid per run of leaves (field, ↩), a fold per nested dict."""
        sections: list = []
        leaves: list = []

        def flush() -> None:
            if leaves:
                sections.append(
                    {"type": "panel", "collapsible": False, "n_col": 2, "sections": list(leaves)}
                )
                leaves.clear()

        for key, value in data.items():
            path = f"{prefix}{key}"
            if isinstance(value, dict):
                children = self._sections(value, path + ".", needle)
                if children:
                    flush()
                    sections.append(
                        {
                            "type": "panel",
                            "title": str(key),
                            "collapsible": True,
                            "sections": children,
                        }
                    )
                continue
            if needle and needle not in path.lower():
                continue
            leaves.extend(self._leaf(path, str(key), value))
        flush()
        return sections

    @staticmethod
    def _leaf(path: str, label: str, value) -> list:
        """The field of one leaf and its ↩ (a blank cell for a read-only one)."""
        reset = {
            "type": "button_row",
            "width": 30,
            "buttons": [
                {
                    "action": f"reset:{path}",
                    "label": "↩",
                    "description": "Reset to the starting value.",
                }
            ],
        }
        description = f"{path} of the distribution options."
        field: dict[str, object]
        if isinstance(value, bool):
            field = {"type": "toggle", "attr": path, "label": label, "description": description}
        elif isinstance(value, int):
            field = {
                "type": "value",
                "attr": path,
                "label": label,
                "kind": "int",
                "description": description,
            }
        elif isinstance(value, float):
            field = {
                "type": "value",
                "attr": path,
                "label": label,
                "kind": "float",
                "decimals": 6,
                "description": description,
            }
        elif isinstance(value, str):
            field = {
                "type": "value",
                "attr": path,
                "label": label,
                "kind": "str",
                "description": description,
            }
        elif isinstance(value, (list, tuple)) and value:
            field = {
                "type": "choice",
                "attr": f"first:{path}",
                "label": label,
                "options_source": f"options:{path}",
                "description": description + " The chosen entry is moved to the front.",
            }
        else:
            field = {
                "type": "value",
                "attr": path,
                "label": label,
                "kind": "str",
                "read_only": True,
                "description": description + " (not editable here)",
            }
            reset = {"type": "info", "text": "", "width": 30}
        return [field, reset]


def _plain(data):
    """A deep copy of the plain values of *data* (callables are kept by reference)."""
    if isinstance(data, dict):
        return {k: _plain(v) for k, v in data.items()}
    if isinstance(data, list):
        return [_plain(v) for v in data]
    return data


class DistributionPlot(plotbase.Plot):
    """A distribution the model serves (distance, rate, lifetime, PDA histogram).

    The settings (``distribution.settings.view.json``) choose the distribution,
    edit how it is read and drawn (its option dict, as a generated form with a
    filter -- :class:`OptionsForm`), and toggle the component curves.
    """

    name = "Distribution"
    settings_view = "distribution.settings.view.json"

    def __init__(
        self,
        fit: chisurf.core.fitting.fit.FitGroup,
        parent=None,
        distribution_options: dict | None = None,
        **kwargs,
    ):
        super().__init__(fit=fit, parent=parent)
        self.data_x, self.data_y = None, None
        if distribution_options is None:
            distribution_options = globals()["distribution_options"]
        self.distribution_options = distribution_options
        #: The edited copy of each distribution's options, made on first choice.
        self._edited: dict = {}
        self._forms: dict = {}
        self._filter = ""
        self._show_gaussians = True
        types = self.distribution_types()
        self._distribution_type = types[0] if types else ""

        # Optional axis scaling and an optional residual strip (for PDA 1D histograms): the
        # weighted residuals above the histogram on the same x, as the fit's line plot has them.
        self._scale_x = kwargs.pop("scale_x", "lin")
        self._scale_y = kwargs.pop("scale_y", "lin")
        self._with_residual_panel = kwargs.pop("with_residual_panel", False)
        self._log = (
            str(self._scale_x).lower() == "log",
            str(self._scale_y).lower() == "log",
        )
        #: What is drawn: the x axis's name, the histogram/curves, the strip's residuals.
        self.axis_label = ""
        self.traces: list[native.Trace] = []
        self.residuals: list = []
        #: The single-curve distributions' curve (styled by :meth:`restyle`).
        self.distribution_curve = native.Trace(
            "##distribution",
            colour=appearance.curve_color("data"),
            width=appearance.line_width(),
        )
        #: Whether the plot shows its grid (the appearance settings of the data panel).
        self.grid = appearance.grid_alpha("data") is not None
        #: The fit-quality box's text and where the user left it.
        self.quality = ""
        self._quality_state: dict = {}
        self._data_key: object = object()
        self._refit = True
        self.residual_plot = None
        if self._with_residual_panel:
            from chisurf.emtk.residual_plot import ResidualPlot

            self.residual_plot = ResidualPlot("distribution")
        self.distribution_plot = native.Panel(self._render, self._series)
        self.panel_items = [self.distribution_plot]

    def emtk_draw(self, box) -> None:
        """The distribution (with its residual strip when asked for), filling the page."""
        self.distribution_plot.draw()

    def _series(self):
        """The drawn curves and residuals, for the CSV."""
        series = native.trace_series(t for t in self.traces if not t.label.startswith("##"))
        series += [(r.label, r.x, r.y) for r in self.residuals]
        return series

    def _draw_items(self) -> None:
        native.draw(self.traces)
        native.quality_box(self.quality, self._quality_state)

    def _render(self, size) -> None:
        """The curves; with a residual strip, the pair on one x axis."""
        from emtk import implot

        panel = self.distribution_plot
        log_x, log_y = self._log
        if panel._fit_next:  # Auto-range from the menu: show everything again
            panel._fit_next, self._refit = False, True
        if self._refit:
            self._refit = False
            self._data_key = object()
            if self.residual_plot is None:
                implot.set_next_axes_to_fit()
        if self.residual_plot is not None:
            pair = self.residual_plot
            extent = _x_extent(self.traces)
            pair.draw(
                self._draw_items,
                self.residuals,
                x_extent=extent,
                key=self._data_key,
                size=size,
                x_label=self.axis_label,
                log_x=log_x,
                log_y=log_y,
                legend=LEGEND_PLACE,
            )
            panel.box = pair.rects.get("data")
            return
        with native.plot(
            "##distribution",
            size,
            x_label=self.axis_label,
            log_x=log_x,
            log_y=log_y,
            grid=self.grid,
            flags=0
            if len([t for t in self.traces if not t.label.startswith("##")]) > 1
            else implot.FLAGS_NO_LEGEND,
        ) as shown:
            if shown:
                implot.setup_legend(LEGEND_PLACE)
                self._draw_items()

    # -- settings -----------------------------------------------------------

    def restyle(self, name: str = "") -> None:
        """Re-read the plot settings: grid, and the distribution curve's colour, width and fill."""
        self.grid = appearance.grid_alpha("data") is not None
        color = appearance.curve_color("data")
        self.distribution_curve.colour = color
        self.distribution_curve.width = appearance.line_width()
        if self.distribution_curve.fill is not None:
            self.distribution_curve.fill = color
        self.request_redraw()

    def distribution_types(self) -> list[str]:
        """The distributions the model (or fit) actually serves."""
        model = self.fit.model
        items = []
        for distribution_type, d in self.distribution_options.items():
            # ``getattr``, not ``__getattribute__``: a described model serves
            # its distributions from ``__getattr__``, which ``__getattribute__``
            # never reaches -- every lifetime fit's Distribution tab found no
            # distribution and failed with ``KeyError: ''``.
            # The attribute "fit" names the fit itself (PDA's fit-level accessor).
            attr = d.get("attribute", "")
            if attr == "fit":
                if self.fit is not None:
                    items.append(distribution_type)
            else:
                try:
                    getattr(model, attr)
                    items.append(distribution_type)
                except AttributeError:
                    pass
        return items

    @property
    def distribution_type(self) -> str:
        """The distribution drawn."""
        return self._distribution_type

    @distribution_type.setter
    def distribution_type(self, value: str) -> None:
        self._distribution_type = str(value)
        self.update()

    @property
    def show_gaussians(self) -> bool:
        """Whether individual component curves (e.g. PDA Gaussians) are drawn."""
        return self._show_gaussians

    @show_gaussians.setter
    def show_gaussians(self, value: bool) -> None:
        self._show_gaussians = bool(value)
        self.update()

    def _options_form(self) -> OptionsForm:
        """The form over the current distribution's (edited) options."""
        key = self._distribution_type
        if key not in self._forms:
            self._edited[key] = copy.deepcopy(self.distribution_options[key])
            self._forms[key] = OptionsForm(self._edited[key], self.update)
        return self._forms[key]

    @property
    def options(self) -> dict:
        """The current distribution's options as drawn (``"None"`` read as ``None``)."""
        return _normalize_none(self._options_form()._data)

    def register_settings_sections(self, form) -> None:
        """Register the generated options form (``custom`` key ``distribution_options``)."""
        form.custom["distribution_options"] = self._draw_options

    def _draw_options(self, section, model, state, width) -> None:
        """A filter field over the generated form of the option dict."""
        from emtk import im
        from emtk.view_form import draw_sections

        if not self._distribution_type:
            return
        im.set_next_item_width(-1.0)
        changed, text = im.input_text_with_hint(
            "##distribution-filter", tr("Filter parameters…"), self._filter
        )
        im.set_item_tooltip(tr("Show only the options whose name contains this text."))
        if changed:
            self._filter = text
        form = self._options_form()
        draw_sections(form.spec(self._filter), form, state)

    def get_settings_state(self) -> dict:
        """The settings, for the project file."""
        return {
            "distribution_type": self._distribution_type,
            "show_components": bool(self.show_gaussians),
        }

    def set_settings_state(self, state: dict) -> None:
        """Restore :meth:`get_settings_state`."""
        if not isinstance(state, dict):
            return
        if state.get("distribution_type") in self.distribution_types():
            self._distribution_type = state["distribution_type"]
        if "show_components" in state:
            self._show_gaussians = bool(state["show_components"])
        self.update()

    # -- drawing ------------------------------------------------------------

    def update(self, *args, **kwargs) -> None:
        """Read the chosen distribution off the fit and lay out what :meth:`_render` draws."""
        super().update(*args, **kwargs)
        if not self._distribution_type:
            return
        ds = self.options

        # The x axis is named after the histogram axis / function when the options say, else
        # after the distribution ('S1/(S0+S1)', 'S0/S1', 'Distance').
        axis_label = ds.get("axis_label")
        if not axis_label:
            try:
                axis_label = ds.get("accessor_kwargs", {}).get("kw_hist", {}).get("_axis_type")
            except AttributeError:
                axis_label = None
        self.axis_label = str(axis_label or self._distribution_type)

        log = (
            str(ds.get("scale_x", self._scale_x)).lower() == "log",
            str(ds.get("scale_y", self._scale_y)).lower() == "log",
        )
        self._log = log
        attr = ds.get("attribute", "")
        target = self.fit if attr == "fit" else getattr(self.fit.model, attr)
        r = ds["accessor"](target, **ds.get("accessor_kwargs", {}))

        # Weighted residuals and the Durbin-Watson statistic of the first two curves (data,
        # model) with counting noise sigma = sqrt(max(data, 1)), over the bins holding at
        # least one burst: the definition the PDA model's distribution uses, so DW describes
        # the histogram shown rather than only the global fit.
        wres_curve = None
        dw = None
        hist_i_min = hist_i_max = None
        if isinstance(r, (list, tuple)) and len(r) >= 2:
            try:
                data_y, data_x = r[0]
                model_y = r[1][0]
                dy = np.asarray(data_y, dtype=float)
                my = np.asarray(model_y, dtype=float)
                if dy.shape == my.shape and dy.size > 0:
                    mask = dy > 0.0
                    nz_idx = np.nonzero(mask)[0]
                    if nz_idx.size > 0:
                        hist_i_min, hist_i_max = int(nz_idx[0]), int(nz_idx[-1])
                        resid_nz = (dy[mask] - my[mask]) / np.sqrt(np.maximum(dy[mask], 1.0))
                        if resid_nz.size > 1:
                            den = float(np.sum(resid_nz**2))
                            if den > 0.0:
                                dw = float(np.sum(np.diff(resid_nz) ** 2)) / den
                        resid_full = np.zeros_like(dy, dtype=float)
                        resid_full[mask] = resid_nz
                        if self.residual_plot is not None and len(r) < 3:
                            wres_curve = (resid_full, data_x)
            except (TypeError, ValueError, IndexError):
                wres_curve, dw, hist_i_min, hist_i_max = None, None, None, None

        p = dict(ds.get("curve_options", {}))
        bar_mode = p.pop("bar_mode", None)
        width = appearance.line_width()
        traces: list[native.Trace] = []
        residuals: list = []
        if p.get("multi_curve", False):
            curves = list(r)
            if self.residual_plot is not None and wres_curve is not None:
                curves.append(wres_curve)
            pens = _as_list(p.pop("pen", ["r", "b", "g", "y", "c", "m", "k"])) or ["w"]
            symbols = _as_list(p.pop("symbol", ["o", "x", "v", "^", "<"])) or ["o"]
            # A fill (curve_options fillBrush) shades the first curve -- the measured
            # histogram -- in its own colour at half opacity.
            fill_first = "fillBrush" in p
            from chisurf.emtk.residual_plot import Residuals

            for i, curve in enumerate(curves):
                cur = _sanitize_curve(*curve)
                if cur is None:
                    continue
                y, x = cur
                # Components (index 3 on: the Gaussians of a PDA distance model) can be hidden;
                # data, model and residuals always show.
                if i >= 3 and not self.show_gaussians:
                    continue
                colour = pens[i % len(pens)]
                symbol = native.marker(symbols[i % len(symbols)])
                sticks = bar_mode == "sticks" and i in (0, 1, 2)
                if self.residual_plot is not None and i == 2:
                    residuals.append(
                        Residuals("w.res.", x, y, native.rgba(appearance.curve_color("residuals")))
                    )
                    continue
                kind = "stems" if sticks else ("stairs" if i in (0, 1) else "line")
                trace = native.Trace(
                    _curve_name(i), colour=colour, width=width, kind=kind, marker=symbol
                )
                if kind == "stairs":
                    x, y = _stairs(x, y)
                trace.set_data(x, y)
                shade = native.rgba(colour)
                if fill_first and i == 0 and shade is not None:
                    trace.fill = (*shade[:3], 128)
                traces.append(trace)
        else:
            cur = _sanitize_curve(*r)
            if cur is not None:
                y, x = cur
                curve = self.distribution_curve
                pen = p.pop("pen", None)
                curve.colour = pen if pen is not None else appearance.curve_color("data")
                curve.width = width
                curve.marker = native.marker(p.pop("symbol", "o"))
                shade = native.rgba(p.pop("fillBrush", None))
                curve.fill = None if shade is None else (*shade[:3], 128)
                step = p.pop("stepMode", False)
                if bar_mode == "sticks":
                    curve.kind = "stems"
                elif step and str(step) != "False":
                    curve.kind = "stairs"
                    x, y = _stairs(x, y)
                else:
                    curve.kind = "line"
                curve.set_data(x, y)
                traces.append(curve)
        self.traces, self.residuals = traces, residuals
        self._refit = True

        # The fit-quality box: the histogram's chi2/DW from above, the fit's otherwise.
        fit = self.fit
        chi2 = getattr(fit, "chi2r", None)
        dw_display = dw if dw is not None else getattr(fit, "durbin_watson", None)
        xmin = hist_i_min if hist_i_min is not None else getattr(fit, "xmin", None)
        xmax = hist_i_max if hist_i_max is not None else getattr(fit, "xmax", None)
        self.quality = ""
        try:
            if chi2 is not None and dw_display is not None and np.isfinite(float(chi2)):
                lines = (
                    [f"Fit-range {xmin}, {xmax}"] if xmin is not None and xmax is not None else []
                )
                lines += [f"χ²r={float(chi2):.4f}", f"DW={float(dw_display):.4f}"]
                self.quality = "\n".join(lines)
        except (TypeError, ValueError):
            self.quality = ""
        self.request_redraw()


def _sanitize_curve(y, x):
    """``(y, x)`` as flat float arrays, or ``None`` when there is nothing finite to draw."""
    try:
        x_arr = np.asarray(x, dtype=float).ravel()
        y_arr = np.asarray(y, dtype=float).ravel()
    except (TypeError, ValueError):
        return None
    if x_arr.size == 0 or y_arr.size == 0:
        return None
    if not np.any(np.isfinite(x_arr)) or not np.any(np.isfinite(y_arr)):
        return None
    n = min(x_arr.size, y_arr.size)
    return y_arr[:n], x_arr[:n]


def _stairs(x, y):
    """A histogram as stairs: *x* holds bin left edges (one value per bin), so the last bin's
    step needs a closing edge; it gets the width of the bin before it."""
    if x.size >= 2:
        x = np.append(x, x[-1] + (x[-1] - x[-2]))
        y = np.append(y, y[-1])
    return x, y


def _x_extent(traces) -> tuple | None:
    """The finite x range of *traces*."""
    values = [np.asarray(t.x, dtype=float) for t in traces if np.asarray(t.x).size]
    values = [v[np.isfinite(v)] for v in values]
    values = [v for v in values if v.size]
    if not values:
        return None
    lo, hi = float(min(v.min() for v in values)), float(max(v.max() for v in values))
    return (lo, hi) if hi > lo else (lo - 0.5, hi + 0.5)


def _as_list(value) -> list:
    """A pen/symbol option as a list (a single value is a list of one)."""
    if value is None:
        return []
    if isinstance(value, (str, tuple)):
        return [value]
    return list(value)


def _curve_name(index: int) -> str:
    """The legend name of curve *index* of a multi-curve distribution."""
    return ("data", "model", "w.res.")[index] if index < 3 else f"component {index - 2}"
