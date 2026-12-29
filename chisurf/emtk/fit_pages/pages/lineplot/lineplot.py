from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

import numpy as np

import chisurf as cs
import chisurf.core.data
import chisurf.core.experiments
import chisurf.core.fitting
import chisurf.core.math
import chisurf.core.math.statistics
import chisurf.core.plotting.appearance as appearance
import chisurf.core.plotting.transforms as plot_transforms
import chisurf.core.settings
import chisurf.core.support.decorators
from chisurf import typing
from chisurf.core.support.i18n import tr
from chisurf.emtk.fit_pages.pages import native, plotbase
from chisurf.emtk.fit_quality import is_fitted, start_is_far
from chisurf.emtk.residual_plot import ZERO_LINE_WIDTH, symmetric_limit, zero_line_colour

_BUILTIN_PRESETS_PATH = Path(__file__).parent / "reference_presets.json"


def _load_reference_presets() -> dict:
    """Load and merge built-in + user reference axis presets.

    Returns a dict keyed by reference-mode key, each value being a dict
    with optional keys ``y_range``, ``y_padding``, ``x_range``, ``x_padding``.
    User settings in ``~/.chisurf/reference_presets.json`` override the
    built-in defaults shipped with the package.
    """
    builtin: dict[str, dict] = {}
    try:
        with open(str(_BUILTIN_PRESETS_PATH), encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, dict):
                builtin = data
    except Exception:
        pass

    user: dict[str, dict] = {}
    try:
        user_path = cs.core.settings.get_path("settings") / "reference_presets.json"
        if user_path.exists():
            with open(str(user_path), encoding="utf-8") as fh:
                data = json.load(fh)
                if isinstance(data, dict):
                    user = data
    except Exception:
        pass

    # Merge: start with built-in, overlay user values per key
    merged: dict[str, dict] = {}
    all_keys = set(builtin) | set(user)
    for key in all_keys:
        entry: dict = {}
        entry.update(builtin.get(key, {}))
        entry.update(user.get(key, {}))
        # Convert JSON lists back to tuples for range fields
        for rkey in ("y_range", "x_range"):
            val = entry.get(rkey)
            if isinstance(val, list):
                entry[rkey] = tuple(val)
        merged[key] = entry
    return merged


#: A log y axis framed on the data shows at most this far below the peak (six decades).
LOG_FRAME_DECADES_FLOOR = 1e-6


def _fmt_metric(value, nd: int = 3) -> str:
    """A fit metric for the overlay: fixed-point when ordinary, scientific when not.

    An unfitted start can have a χ² of 1e180; printed fixed-point it is a line of
    digits that runs off the panel and hides the curves under it.
    """
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "?"
    if not np.isfinite(v):
        return str(v)
    if v == 0.0 or 1e-3 <= abs(v) < 1e5:
        return f"{v:.{int(nd)}f}"
    return f"{v:.{int(nd)}e}"


def _quality_line(fit) -> str:
    """χ²ᵣ and the Durbin-Watson statistic of *fit*, or that nothing has been fitted yet."""
    chi2r = getattr(fit, "chi2r", None)
    if start_is_far(chi2r, is_fitted(fit)):
        return tr("not fitted yet")
    durbin_watson = _fmt_metric(getattr(fit, "durbin_watson", None))
    return f"\u03c7\u00b2\u1d63 {_fmt_metric(chi2r)}   DW {durbin_watson}"


class LinePlotSettings:
    """The *Plot settings* of a :class:`LinePlot`: plain state, drawn by emtk.

    Drawn from ``lineplot_settings.view.json``; what the spec cannot say -- the
    parameters of the selected reference transform, which change with the mode
    -- is the ``reference_parameters`` custom section (:meth:`draw_reference_parameters`).
    The attribute names the drawing code reads (``data_logy``, ``xmin`` as
    ``None`` while unticked, ``getCheckState``) are kept.
    """

    @property
    def director(self) -> dict:
        """Per curve name: its colour, width, target panel and drawing options.

        Read from the live plot settings every time a curve is made, never kept:
        a copy taken at import kept the palette and width of the start-up
        settings, so *Settings ▸ Plots* looked as if it changed nothing.
        """
        color, width = appearance.curve_color, appearance.line_width
        return {
            "data": {
                "lw": width("data"),
                "color": color("data"),
                "target": "main_plot",
                "allow_reference_transform": True,
                "allow_shift": True,
                "allow_density": True,
                "plot_only_region": False,
                "auto_downsample": True,
            },
            "IRF": {
                "lw": width("irf"),
                "color": color("irf"),
                "target": "main_plot",
                "allow_reference_transform": False,
                "allow_shift": True,
                "allow_density": True,
                "plot_only_region": False,
            },
            "model": {
                "lw": width(),
                "target": "main_plot",
                "color": color("model"),
                "allow_reference_transform": True,
                "allow_shift": True,
                "allow_density": True,
                "plot_only_region": True,
            },
            "weighted residuals": {
                "lw": width("residuals"),
                "target": "top_left_plot",
                "label": "w.res.",
                "color": color("residuals"),
                "allow_reference_transform": False,
                "allow_shift": True,
                "allow_density": False,
                "plot_only_region": False,
                "auto_downsample": True,
            },
            "autocorrelation": {
                "lw": width("auto_corr"),
                "target": "top_right_plot",
                "color": color("auto_corr"),
                "label": "a.cor.",
                "allow_reference_transform": False,
                "allow_shift": True,
                "allow_density": False,
                "plot_only_region": False,
                "auto_downsample": True,
            },
            "default": {
                "lw": width(),
                "color": color("data"),
                "target": "main_plot",
                "allow_reference_transform": False,
                "allow_shift": True,
                "allow_density": False,
                "allow_clipping": False,
                "plot_only_region": False,
            },
        }

    def __init__(
        self,
        parent=None,
        scale_x: str = "lin",
        d_scaley: str = "log",
        r_scaley: str = "lin",
        xmin: float = 0.0,
        ymin: float = 1.0,
    ):
        self.parent = parent
        self.log_x = scale_x not in ("lin", "linear")
        self.log_y = d_scaley not in ("lin", "linear")
        self.res_logy = r_scaley
        self.is_density = False
        self.display_group = False
        self.plot_ftt = False
        self.xmin_enabled = self.xmax_enabled = False
        self.ymin_enabled = self.ymax_enabled = False
        self.xmin_value, self.xmax_value = float(xmin), 0.0
        self.ymin_value, self.ymax_value = float(ymin), 0.0
        self.x_shift = 0.0
        self.y_shift = 0.0
        #: Curve name -> drawn, in plot order.
        self.curve_visibility: typing.OrderedDict[str, bool] = OrderedDict()
        self._reference_modes: typing.OrderedDict[str, plot_transforms.PlotReferenceMode] = (
            OrderedDict()
        )
        self._reference_mode = "raw"
        #: Reference-parameter values by parameter key (all modes share keys by name).
        self._reference_values: typing.Dict[str, typing.Any] = {}

    # -- what the drawing code reads -------------------------------------------

    @property
    def data_logy(self) -> str:
        """``"log"`` while the data are plotted logarithmically, else ``"linear"``."""
        return "log" if self.log_y else "linear"

    @data_logy.setter
    def data_logy(self, v: str) -> None:
        self.log_y = v not in ("lin", "linear")

    @property
    def scale_x(self) -> str:
        """``"log"`` while x is plotted logarithmically, else ``"linear"``."""
        return "log" if self.log_x else "linear"

    @scale_x.setter
    def scale_x(self, v: str) -> None:
        self.log_x = v not in ("lin", "linear")

    @property
    def data_is_log_x(self) -> bool:
        """Whether x is logarithmic."""
        return bool(self.log_x)

    @property
    def data_is_log_y(self) -> bool:
        """Whether the data are logarithmic."""
        return bool(self.log_y)

    @property
    def xmin(self) -> float | None:
        """The fixed lower x limit, ``None`` while it follows the data."""
        return self.xmin_value if self.xmin_enabled else None

    @xmin.setter
    def xmin(self, v: float) -> None:
        self.xmin_value = float(v)

    @property
    def xmax(self) -> float | None:
        """The fixed upper x limit, ``None`` while it follows the data."""
        return self.xmax_value if self.xmax_enabled else None

    @xmax.setter
    def xmax(self, v: float) -> None:
        self.xmax_value = float(v)

    @property
    def ymin(self) -> float | None:
        """The fixed lower y limit, ``None`` while it follows the data."""
        return self.ymin_value if self.ymin_enabled else None

    @ymin.setter
    def ymin(self, v: float) -> None:
        self.ymin_value = float(v)

    @property
    def ymax(self) -> float | None:
        """The fixed upper y limit, ``None`` while it follows the data."""
        return self.ymax_value if self.ymax_enabled else None

    @ymax.setter
    def ymax(self, v: float) -> None:
        self.ymax_value = float(v)

    def getCheckState(self, name: str) -> bool:  # noqa: N802 - the drawing code's spelling
        """Whether the curve *name* is drawn."""
        return bool(self.curve_visibility.get(name, True))

    def fill_line_widget(self) -> None:
        """List the parent plot's curves, all drawn."""
        for key in getattr(self.parent, "lines", {}) or {}:
            self.curve_visibility.setdefault(key, True)

    # -- the form ------------------------------------------------------------

    def changed(self, *_args) -> None:
        """A setting changed: redraw the plot."""
        if self.parent is not None:
            self.parent.update()

    def curve_rows(self) -> list[dict]:
        """The curve table's rows."""
        return [
            {"index": index, "shown": bool(shown), "name": name}
            for index, (name, shown) in enumerate(self.curve_visibility.items())
        ]

    def curve_edited(self, record: dict, key: str, value) -> None:
        """A curve's E box was flipped."""
        if key == "shown":
            self.curve_visibility[str(record["name"])] = bool(value)
            self.changed()

    # -- reference transform -------------------------------------------------

    def reference_mode_options(self) -> list[tuple[str, str]]:
        """``(key, label)`` of every reference mode, ``Raw`` first."""
        return [("raw", "Raw")] + [
            (key, str(mode.label)) for key, mode in self._reference_modes.items()
        ]

    @property
    def reference_mode(self) -> str:
        """The selected reference mode key (``"raw"``: none)."""
        return self._reference_mode if self._reference_mode in self._reference_modes else "raw"

    @reference_mode.setter
    def reference_mode(self, key: str) -> None:
        # Kept even while the mode is not offered yet: a project restores the
        # mode before the plot has asked the model which modes it has.
        self._reference_mode = str(key or "raw")

    def reference_changed(self, *_args) -> None:
        """The reference mode changed: redraw."""
        self.changed()

    def selected_reference_mode(self) -> plot_transforms.PlotReferenceMode | None:
        """The selected reference mode, ``None`` for raw plotting."""
        return self._reference_modes.get(self.reference_mode)

    def set_reference_modes(
        self, modes: typing.Iterable[plot_transforms.PlotReferenceMode]
    ) -> None:
        """Offer *modes* (the model's) in the reference selector."""
        self._reference_modes = OrderedDict(
            (str(mode.key), mode)
            for mode in modes or []
            if isinstance(mode, plot_transforms.PlotReferenceMode)
        )

    @property
    def reference_parameters(self) -> typing.Dict[str, typing.Any]:
        """The selected mode's parameter values, defaults where unset."""
        mode = self.selected_reference_mode()
        if mode is None:
            return {}
        return {
            spec.key: self._reference_values.get(spec.key, spec.default) for spec in mode.parameters
        }

    @reference_parameters.setter
    def reference_parameters(self, values: typing.Mapping[str, typing.Any]) -> None:
        if isinstance(values, dict):
            self._reference_values.update(values)

    def reset_reference_parameters(self, *_args) -> None:
        """Reset the selected mode's parameters to their defaults."""
        mode = self.selected_reference_mode()
        if mode is None:
            return
        for spec in mode.parameters:
            self._reference_values[spec.key] = spec.default
        self.changed()

    def draw_reference_parameters(self, section, model, state, width: float) -> None:
        """The ``reference_parameters`` custom section: one row per parameter."""
        from emtk import im

        mode = self.selected_reference_mode()
        if mode is None or not mode.parameters:
            return
        values = self.reference_parameters
        if not im.begin_grid("##reference-parameters", (0, 1)):
            return
        for row, spec in enumerate(mode.parameters):
            if row:
                im.next_row()
            im.text(str(spec.label))
            im.next_cell()
            kind = str(spec.kind).lower()
            # bool, int, float or a choice key, depending on ``spec.kind``.
            value: typing.Any = values.get(spec.key, spec.default)
            label = f"##reference-{spec.key}"
            if kind == "bool":
                changed, value = im.checkbox(label, bool(value))
            elif kind == "int":
                int_step = int(spec.step if spec.step is not None else 1)
                changed, value = im.input_int(label, int(value), int_step)
            elif kind == "choice":
                keys = [
                    c[0] if isinstance(c, (tuple, list)) and len(c) >= 2 else c
                    for c in spec.choices
                ]
                names = [
                    str(c[1]) if isinstance(c, (tuple, list)) and len(c) >= 2 else str(c)
                    for c in spec.choices
                ]
                current = next((i for i, k in enumerate(keys) if str(k) == str(value)), 0)
                changed, picked = im.combo(label, current, names)
                value = keys[picked] if keys else value
            else:
                step = float(spec.step if spec.step is not None else 0.1)
                changed, value = im.input_float(label, float(value), step, step * 10, "%.6g")
            im.set_item_tooltip(tr(str(spec.description or spec.label)))
            if changed:
                if kind in ("int", "float") or kind not in ("bool", "choice"):
                    low, high = spec.minimum, spec.maximum
                    if low is not None:
                        value = max(value, type(value)(low))
                    if high is not None:
                        value = min(value, type(value)(high))
                self._reference_values[spec.key] = value
                self.changed()
        im.end_grid()

    def save_current_presets(self, *_args) -> None:
        """Save the current axis range as the user preset of the active reference mode."""
        mode = self.selected_reference_mode()
        if mode is None:
            return
        entry: dict = {}
        if self.ymin_enabled or self.ymax_enabled:
            entry["y_range"] = [
                self.ymin_value if self.ymin_enabled else 0.0,
                self.ymax_value if self.ymax_enabled else 1.0,
            ]
        if self.xmin_enabled or self.xmax_enabled:
            entry["x_range"] = [
                self.xmin_value if self.xmin_enabled else 0.0,
                self.xmax_value if self.xmax_enabled else 1.0,
            ]
        user_path = cs.core.settings.get_path("settings") / "reference_presets.json"
        presets: dict = {}
        try:
            if user_path.exists():
                raw = json.loads(user_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    presets = raw
        except Exception:
            pass
        presets[str(mode.key)] = entry
        try:
            user_path.write_text(json.dumps(presets, indent=2), encoding="utf-8")
        except Exception as exc:
            cs.logging.warning("Could not save reference presets: %s", exc)
            return
        type(self.parent)._invalidate_presets_cache()
        self.changed()

    # -- project state -------------------------------------------------------

    def get_state(self) -> dict:
        """The settings, for the project file (the old controller's keys)."""
        return {
            "data_logy": self.data_logy,
            "scale_x": self.scale_x,
            "res_logy": self.res_logy,
            "reference_mode": self.reference_mode,
            "reference_parameters": self.reference_parameters,
            "is_density": bool(self.is_density),
            "display_group": bool(self.display_group),
            "plot_ftt": bool(self.plot_ftt),
            "xmin_enabled": bool(self.xmin_enabled),
            "xmax_enabled": bool(self.xmax_enabled),
            "ymin_enabled": bool(self.ymin_enabled),
            "ymax_enabled": bool(self.ymax_enabled),
            "xmin": float(self.xmin_value),
            "xmax": float(self.xmax_value),
            "ymin": float(self.ymin_value),
            "ymax": float(self.ymax_value),
            "x_shift": float(self.x_shift),
            "y_shift": float(self.y_shift),
            "curve_visibility": {k: bool(v) for k, v in self.curve_visibility.items()},
        }

    def set_state(self, state: dict) -> None:
        """Restore :meth:`get_state` and redraw."""
        if not isinstance(state, dict):
            return
        if "data_logy" in state:
            self.data_logy = str(state["data_logy"])
        if "scale_x" in state:
            self.scale_x = str(state["scale_x"])
        if "res_logy" in state:
            self.res_logy = str(state["res_logy"])
        for key in (
            "xmin_enabled",
            "xmax_enabled",
            "ymin_enabled",
            "ymax_enabled",
            "is_density",
            "display_group",
            "plot_ftt",
        ):
            if key in state:
                setattr(self, key, bool(state[key]))
        for key, attr in (
            ("xmin", "xmin_value"),
            ("xmax", "xmax_value"),
            ("ymin", "ymin_value"),
            ("ymax", "ymax_value"),
            ("x_shift", "x_shift"),
            ("y_shift", "y_shift"),
        ):
            if key in state:
                try:
                    setattr(self, attr, float(state[key]))
                except (TypeError, ValueError):
                    pass
        if "reference_mode" in state:
            self.reference_mode = str(state["reference_mode"])
        if "reference_parameters" in state:
            self.reference_parameters = state.get("reference_parameters") or {}
        visibility = state.get("curve_visibility")
        if isinstance(visibility, dict):
            for key, shown in visibility.items():
                if key in self.curve_visibility:
                    self.curve_visibility[key] = bool(shown)
        self.changed()


class _Region:
    """The fit range drawn on the data panel: a band whose edges and body can be dragged.

    ``bounds`` and ``limits`` are in data units (a log axis included). ``brush`` is the band's
    RGBA colour (the *Plot settings*), ``visible`` whether the selector is switched on.
    Callbacks registered with :meth:`on_change` run when a drag ends.
    """

    def __init__(self, brush) -> None:
        self.bounds: tuple[float, float] = (0.0, 1.0)
        self.limits: tuple[float, float] | None = None
        self.brush = tuple(brush)
        self.visible = True
        self._callbacks: list = []

    def on_change(self, callback, final: bool = True) -> None:
        """Call *callback* ``(lo, hi)`` when a drag of the band ends."""
        self._callbacks.append(callback)

    def set_bounds(self, lo: float, hi: float) -> None:
        """Move the band (no callback: this is the program, not the user)."""
        lo, hi = sorted((float(lo), float(hi)))
        if self.limits is not None:
            lo = min(max(lo, self.limits[0]), self.limits[1])
            hi = min(max(hi, self.limits[0]), self.limits[1])
        self.bounds = (lo, hi)

    def set_limits(self, lo: float, hi: float) -> None:
        """The band cannot leave ``lo .. hi``."""
        self.limits = (float(lo), float(hi))

    def finish(self) -> None:
        """A drag ended: tell the listeners."""
        for callback in list(self._callbacks):
            callback(*self.bounds)


class LinePlot(plotbase.Plot):
    """The fit's curves: data, model and IRF over the weighted residuals and their
    autocorrelation, on one x axis, with the fit range as a draggable band.

    Drawn in immediate mode with ``emtk.implot`` (:mod:`..native`): three stacked panels
    (a.corr., w.res., data) whose x axes are linked, the strips symmetric about a thick zero line
    (the rule of :mod:`chisurf.emtk.residual_plot`).
    """

    name = "Fit"
    settings_view = "lineplot_settings.view.json"

    #: Panel keys, top to bottom, and the curve each strip shows (a curve key contains it).
    PANEL_KEYS = ("top_right_plot", "top_left_plot", "main_plot")
    STRIP_CURVES = {"top_left_plot": "weighted residuals", "top_right_plot": "autocorrelation"}
    STRIP_LABELS = {"top_left_plot": "w.res.", "top_right_plot": "a.corr."}

    def get_bounds(self, fit: cs.core.fitting.fit.Fit, region: _Region) -> typing.Tuple[int, int]:
        """The data indices of *region*'s bounds (data units, the x shift taken off)."""
        lb, ub = region.bounds
        lb -= self.settings.x_shift
        ub -= self.settings.x_shift
        data_x = fit.data.x
        x_len = len(data_x) - 1
        lb_i = int(np.searchsorted(data_x, lb, side="right"))
        ub_i = int(np.searchsorted(data_x, ub, side="left"))
        return min(max(lb_i - 1, 0), x_len), min(max(ub_i, 0), x_len)

    def __init__(
        self,
        fit: cs.core.fitting.fit.FitGroup,
        scale_x: str = "lin",
        d_scaley: str = "lin",
        r_scaley: str = "lin",
        x_label: str = "x",
        y_label: str = "y",
        curve_styles: typing.Dict | None = None,
        **kwargs,
    ):
        self.lb_i: int = 0
        self.ub_i: int = 0
        self.curve_styles = curve_styles or {}
        #: How each curve was styled (``id(line) -> (line, look)``), so a settings change can
        #: restyle it: the director entry, whether it is a secondary curve, a fixed colour (the
        #: palette ones), and the fit-group index whose opacity it follows.
        self._looks: dict[int, tuple] = {}
        self._selected_group_index = 0
        self._base_y_label = y_label
        self._reference_y_label_override: str | None = None

        kwargs["fit"] = fit
        super().__init__(**kwargs)
        #: The *Plot settings*: plain state the settings dock draws (emtk).
        self.settings = LinePlotSettings(
            parent=self, scale_x=scale_x, d_scaley=d_scaley, r_scaley=r_scaley
        )
        #: ``(lb_i, ub_i)`` after the fit range was dragged on the plot.
        self.regionChanged = plotbase.Hook()

        self._auto_display_group_applied = False
        try:
            self._auto_enable_display_group_if_grouped()
        except Exception:
            pass

        self._x_label = x_label
        #: The x range all three panels are linked to (data units).
        self._x_link: list = [0.0, 1.0]
        self._x_key: object = None
        #: Per panel: ``{"x": .., "y": ..}`` to apply once (a restored zoom), and the last view.
        self._pending_views: dict = {}
        self._views: dict = {key: {"x": None, "y": None} for key in self.PANEL_KEYS}
        #: Per panel, y limits held every frame (strips, a manual range) ...
        self._y_ranges: dict = {}
        #: ... and y limits applied when they change, the user's zoom standing in between (a log
        #: axis framed on the data).
        self._y_frame: dict = {}
        #: Divider positions (:func:`native.stack`).
        self._split: dict = {}
        #: The fit-quality box: text, and where the user left it.
        self.quality = ""
        self._quality_state: dict = {}

        band = appearance.region_rgba()
        self.region = _Region(band or (*appearance.hex_rgb(appearance.curve_color("data")), 0))
        self.region.visible = band is not None
        self._region_dragging = False

        def on_region(*_):
            current_fit = getattr(fit, "selected_fit", fit)
            self.lb_i, self.ub_i = self.get_bounds(current_fit, self.region)
            lb = current_fit.data.x[self.lb_i] + self.settings.x_shift
            ub = current_fit.data.x[self.ub_i] + self.settings.x_shift
            self.region.set_bounds(lb, ub)
            plotbase.set_fit_range(self.fit, self.lb_i, self.ub_i)
            try:
                self.regionChanged.emit(self.lb_i, self.ub_i)
            except Exception:
                pass
            self.update(only_fit_range=True)

        self.region.on_change(on_region, final=True)

        self.panels = {
            key: native.Panel(
                lambda size, k=key: self._render(k, size),
                lambda k=key: self._series(k),
            )
            for key in self.PANEL_KEYS
        }
        #: Panel by key, as the drawing code names them.
        self.plots = self.panels
        self._panels = tuple(self.panels[key] for key in self.PANEL_KEYS)
        self.panel_items = list(self._panels)
        #: Per panel, the grid's opacity (0..1), ``None`` while it shows no grid.
        self.grid: dict = {key: 0.3 for key in self.PANEL_KEYS}
        self.show_legend = True
        self.label_axes = True
        self._zero_lines = {
            key: native.Trace(
                "##zero", colour=zero_line_colour(), width=ZERO_LINE_WIDTH, kind="hline"
            )
            for key in self.STRIP_CURVES
        }
        for line in self._zero_lines.values():
            line.set_data([0.0], [0.0])
        self._apply_panel_appearance()

        lines = OrderedDict()
        curves = self.fit.get_curves()
        for i, curve_key in enumerate(list(curves.keys())[::-1]):
            lines[curve_key] = self.add_plot(curves=curves, curve_key=curve_key, index=i)
        self.lines = lines
        self.settings.fill_line_widget()

    # -- appearance ------------------------------------------------------------

    def _apply_panel_appearance(self) -> None:
        """Grid, legend, axis names and the fit-range band, from the live plot settings."""
        for panel, key in (
            ("data", "main_plot"),
            ("residuals", "top_left_plot"),
            ("acorr", "top_right_plot"),
        ):
            self.grid[key] = appearance.grid_alpha(panel)
        self.show_legend = bool(appearance.show_legend())
        # "Label axes": axis names cost horizontal space a narrow docked panel may prefer
        # to give the data.
        self.label_axes = bool(appearance.label_axes())
        band = appearance.region_rgba()
        if band is None:
            self.region.visible = False
        else:
            self.region.brush = tuple(band)
            self.region.visible = True

    def restyle(self, name: str = "") -> None:
        """Re-read the plot settings into every curve and panel (no data, no re-plot)."""
        self._apply_panel_appearance()
        director = self.settings.director
        for line, look in list(self._looks.values()):
            options = director.get(look["key"], director["default"])
            width = options.get("lw", 2)
            color = look["color"] if look["color"] is not None else options.get("color", "#FFFFFF")
            if look["secondary"]:
                width *= 0.5
                color = "#4D" + color.split("#")[1]
            line.colour, line.width = _argb(color), width
            self._apply_curve_style(look["curve_key"], line)
            if look["group_index"] is not None:
                line.opacity = appearance.fit_opacity(
                    look["group_index"] == self._selected_group_index
                )
        self.request_redraw()

    def settings_model(self):
        """The settings spec edits :attr:`settings`."""
        return self.settings

    def register_settings_sections(self, form) -> None:
        """The reference transform's parameters are drawn by the settings object."""
        form.custom["reference_parameters"] = self.settings.draw_reference_parameters

    def get_settings_state(self) -> dict:
        """The settings, for the project file."""
        return self.settings.get_state()

    def set_settings_state(self, state: dict) -> None:
        """Restore :meth:`get_settings_state`."""
        self.settings.set_state(state)

    #: The data panel's share of the stack. The residual strips split the rest,
    #: so data : (a.corr + w.res) is the golden ratio.
    GOLDEN_DATA_FRACTION = 0.6180339887498949

    def golden_weights(self) -> tuple[float, float, float]:
        """The panels' shares: data takes the golden fraction, the strips halve the rest."""
        strip = (1.0 - self.GOLDEN_DATA_FRACTION) / 2.0
        return (strip, strip, self.GOLDEN_DATA_FRACTION)

    # -- drawing ---------------------------------------------------------------

    def emtk_draw(self, box) -> None:
        """The three panels, stacked, a strip folded away when dragged shut."""
        native.stack("lineplot", list(self._panels), list(self.golden_weights()), self._split)

    def _series(self, key: str):
        """The curves a panel shows, for the CSV."""
        return native.trace_series(
            line
            for name, line in self.lines.items()
            if line is not None and line.visible and self._target(name) == key
        )

    def _target(self, curve_key: str) -> str:
        """The panel a curve is drawn on."""
        director = self.settings.director
        for name, options in director.items():
            if name != "default" and name in str(curve_key):
                return options.get("target", "main_plot")
        return director["default"].get("target", "main_plot")

    def _render(self, key: str, size) -> None:
        """One panel: its curves, and the band and quality box on the data panel."""
        from emtk import implot

        strip = key in self.STRIP_CURVES
        log_x = self.settings.data_is_log_x
        log_y = self.settings.data_is_log_y and not strip
        pending = self._pending_views.pop(key, None) or {}
        if not strip and pending.get("x") is not None:
            self._x_link[0], self._x_link[1] = (float(v) for v in pending["x"])
        y_limits, reset_y = self._y_ranges.get(key), True
        framed = self._y_frame.get(key)
        if pending.get("y") is not None:
            y_limits = tuple(float(v) for v in pending["y"])
        elif y_limits is None and framed is not None:
            y_limits, reset_y = framed, False
        elif y_limits is None:
            reset_y = False
        label_y: str | None = self._reference_y_label_override or self._base_y_label
        if strip:
            label_y = tr(self.STRIP_LABELS[key]) if key in self.STRIP_LABELS else None
        flags = 0 if (not strip and self.show_legend) else implot.FLAGS_NO_LEGEND
        with native.plot(
            f"##lineplot-{key}",
            size,
            x_label=None if strip or not self.label_axes else self._x_label,
            y_label=label_y if self.label_axes else None,
            log_x=log_x,
            log_y=log_y,
            y_limits=y_limits,
            reset_limits=reset_y,
            grid=self.grid.get(key) is not None,
            grid_alpha=self.grid.get(key),
            x_link=self._x_link,
            x_ticks=not strip,
            flags=flags,
        ) as shown:
            if not shown:
                return
            if not strip and self.show_legend:
                # Not the automatic place: that keeps clear of the data only and would lie on the
                # fit-quality box, which starts at the top left.
                implot.setup_legend(implot.LOCATION_NORTH_EAST)
            if not strip and self.region.visible:
                self._draw_region()
            native.draw(
                line
                for name, line in self.lines.items()
                if line is not None and self._target(name) == key
            )
            if strip:
                native.draw([self._zero_lines[key]])
            else:
                native.quality_box(
                    self.quality, self._quality_state, corner=(8.0, 8.0), themed=True
                )
            self._views[key] = native.view()

    def _draw_region(self) -> None:
        """The fit range: a band over the plot's height whose body and edges drag."""
        from emtk import implot

        lo, hi = self.region.bounds
        limits = implot.get_plot_limits()
        y0, y1 = limits.y_min, limits.y_max
        draw_list = implot.get_plot_draw_list()
        brush = native.rgba(self.region.brush)
        assert brush is not None  # a colour tuple
        top_left = implot.plot_to_pixels(lo, y1)
        bottom_right = implot.plot_to_pixels(hi, y0)
        draw_list.add_rect_filled(top_left, bottom_right, brush)
        edge = (*brush[:3], 255)
        draw_list.add_rect(top_left, bottom_right, edge, 0.0, 0, 1.5)
        # The drag tool is invisible (its own fill tints at 25 % of its colour's alpha); the band
        # above is what shows. Its y edges sit on the plot's border and are put back each frame.
        result = implot.drag_rect(7, lo, y0, hi, y1, (0, 0, 0, 0), implot.DRAG_TOOL_FLAGS_NO_FIT)
        if result[0]:
            self.region.set_bounds(result[1], result[3])
        held = bool(result[-1])
        if self._region_dragging and not held:
            self._region_dragging = False
            self.region.finish()
        elif held:
            self._region_dragging = True

    def autoscale(self) -> None:
        """Fit every panel to its curves on the next frame."""
        self._x_key = None
        for panel in self._panels:
            panel.autoscale()
        self.request_redraw()

    # -- persistence -----------------------------------------------------------

    def get_state(self) -> dict:
        """The panel split and any zoomed view, once the user chose them (project persistence).

        ``views`` holds one ``{"x": [lo, hi] | None, "y": ...}`` per panel, in :attr:`_panels`
        order; ``None`` is an axis still following its data, so a restored plot zooms exactly
        where the user had zoomed and follows the data everywhere else.
        """
        state: dict = {}
        if self._split.get("user_sized"):
            state["split"] = [round(float(w), 6) for w in self._split["weights"]]
        views = [dict(self._views.get(key, {"x": None, "y": None})) for key in self.PANEL_KEYS]
        if any(view.get("x") is not None or view.get("y") is not None for view in views):
            state["views"] = views
        return state

    def set_state(self, state: dict) -> None:
        """Restore a split and zoomed views saved by :meth:`get_state`."""
        if not isinstance(state, dict):
            return
        split = state.get("split")
        if isinstance(split, (list, tuple)) and len(split) == len(self._panels):
            self._split["weights"] = [float(w) for w in split]
            self._split["user_sized"] = True
        views = state.get("views")
        if isinstance(views, (list, tuple)) and len(views) == len(self._panels):
            for key, view in zip(self.PANEL_KEYS, views):
                if isinstance(view, dict) and (view.get("x") or view.get("y")):
                    self._pending_views[key] = dict(view)
                    self._views[key] = dict(view)
        self.request_redraw()

    def _auto_enable_display_group_if_grouped(self) -> None:
        """Enable "display group" by default for multi-fit FitGroups.

        This keeps the plot readable for grouped fits (e.g. VV/VH, grouped FCS)
        without forcing the user to manually toggle the checkbox each time.
        """
        if bool(getattr(self, "_auto_display_group_applied", False)):
            return
        grouped_fits = getattr(self.fit, "grouped_fits", None)
        if not isinstance(grouped_fits, (list, tuple)):
            return
        if len(grouped_fits) <= 1:
            return
        self.settings.display_group = True
        self._auto_display_group_applied = True

    def _remember_look(
        self,
        line,
        key: str,
        curve_key: str,
        *,
        secondary: bool = False,
        fixed_color: str | None = None,
        group_index: int | None = None,
    ) -> None:
        """Record how *line* was styled, so :meth:`restyle` can restyle it from new settings."""
        self._looks[id(line)] = (
            line,
            {
                "key": key,
                "curve_key": curve_key,
                "secondary": secondary,
                "color": fixed_color,
                "group_index": group_index,
            },
        )

    def add_plot(self, curves: typing.Dict, curve_key: str, plot_dict=None, index: int = 1):
        """The curve *curve_key* of *curves*, styled by the director (``None``: not drawn)."""
        color_idx = index % len(cs.core.settings.colors)
        pen_color = cs.core.settings.colors[color_idx]["hex"]
        lw = appearance.line_width()
        director = self.settings.director
        if curve_key in director:
            for ik in director:
                if ik in curve_key:
                    options = director[ik]
                    lw = options.get("lw", lw)
                    pen_color = options.get("color", pen_color)
                    label = options.get("label", curve_key)
                    if curve_key != ik:
                        # a secondary curve: half as wide, and transparent (30%)
                        lw *= 0.5
                        pen_color = "#4D" + pen_color.split("#")[1]
                    line = native.Trace(str(label), colour=_argb(pen_color), width=lw)
                    self._apply_curve_style(curve_key, line)
                    self._remember_look(line, ik, curve_key, secondary=curve_key != ik)
                    return line
        elif isinstance(curves[curve_key], cs.core.data.DataCurve):
            line = native.Trace(str(curve_key), colour=_argb(pen_color), width=lw)
            self._apply_curve_style(curve_key, line)
            self._remember_look(line, "default", curve_key, fixed_color=pen_color)
            return line
        return None

    def _get_curve_style(self, curve_key: str) -> typing.Optional[typing.Dict]:
        styles = getattr(self, "curve_styles", None)
        if not styles:
            return None
        if curve_key in styles:
            return styles[curve_key]
        if "_" in curve_key:
            base = curve_key.split("_", 1)[0]
            if base in styles:
                return styles[base]
        return None

    def _apply_curve_style(self, curve_key: str, line: native.Trace) -> None:
        """A model's ``curve_styles`` entry: pen, markers (symbol, size, fill) or markers only."""
        style = self._get_curve_style(curve_key)
        if not style:
            return
        if style.get("pen") is not None:
            line.colour = _argb(style["pen"]) if isinstance(style["pen"], str) else style["pen"]
        if style.get("symbol") is not None:
            line.marker = native.marker(style["symbol"])
        if style.get("symbol_size") is not None:
            line.marker_size = float(style["symbol_size"]) / 2.0  # a diameter; implot's is a radius
        if style.get("symbol_brush") is not None:
            line.marker_fill = style["symbol_brush"]
        if style.get("no_line"):
            line.kind = "scatter"
            line.marker = line.marker or "circle"

    _MERGED_PRESETS: typing.ClassVar[dict | None] = None

    def _reference_modes_for_model(self, model) -> typing.List[plot_transforms.PlotReferenceMode]:
        """Return model-provided plot reference modes, merged with JSON presets.

        Parameters
        ----------
        model : object
            Model object to query.

        Returns
        -------
        list
            Valid reference modes with axis presets applied.
        """
        getter = getattr(model, "get_plot_reference_modes", None)
        if not callable(getter):
            return []
        try:
            modes = getter()
        except Exception as exc:
            cs.logging.warning("Could not query plot reference modes: %s", exc)
            return []
        modes = [
            mode for mode in modes or [] if isinstance(mode, plot_transforms.PlotReferenceMode)
        ]
        # Merge JSON presets into each mode
        presets = self._get_merged_presets()
        return [self._apply_presets_to_mode(mode, presets.get(str(mode.key), {})) for mode in modes]

    @classmethod
    def _get_merged_presets(cls) -> dict:
        """Return cached merged presets (built-in + user)."""
        if cls._MERGED_PRESETS is None:
            cls._MERGED_PRESETS = _load_reference_presets()
        return cls._MERGED_PRESETS

    @classmethod
    def _apply_presets_to_mode(
        cls, mode: plot_transforms.PlotReferenceMode, preset: dict
    ) -> plot_transforms.PlotReferenceMode:
        """Apply JSON preset fields onto a PlotReferenceMode, skipping None."""
        kwargs: dict = {}
        for field_name in ("y_range", "y_padding", "x_range", "x_padding"):
            val = preset.get(field_name)
            if val is not None:
                kwargs[field_name] = val
        if not kwargs:
            return mode
        from dataclasses import replace

        return replace(mode, **kwargs)

    @classmethod
    def _invalidate_presets_cache(cls) -> None:
        """Clear cached presets so they are reloaded on next access."""
        cls._MERGED_PRESETS = None

    def _update_reference_modes(self, current_fit) -> None:
        """Refresh the reference-mode selector for the active model.

        Parameters
        ----------
        current_fit : cs.core.fitting.fit.Fit
            Fit whose model controls the available modes.
        """
        model = getattr(current_fit, "model", None)
        modes = self._reference_modes_for_model(model)
        self.settings.set_reference_modes(modes)

    def _build_metrics_overlay_text(self, current_fit) -> str:
        """Build a plain-text variant of the metrics overlay.

        Using plain text avoids Qt rich-text parsing paths that have shown
        instability in some Windows save/switch workflows.
        """
        grouped_fits = getattr(self.fit, "grouped_fits", None) or []
        show_group = (
            bool(self.settings.display_group)
            and isinstance(grouped_fits, (list, tuple))
            and len(grouped_fits) > 1
        )
        current_idx = getattr(self.fit, "selected_fit_index", None)
        if not isinstance(current_idx, int):
            try:
                current_idx = grouped_fits.index(current_fit) if show_group else 0
            except Exception:
                current_idx = 0

        header = f"range {int(getattr(current_fit, 'xmin', 0))}\u2013{int(getattr(current_fit, 'xmax', 0))}"
        if show_group:
            # One self-describing line per dataset. A tab-separated table
            # needed its columns to line up, and in a proportional font they
            # did not: the values ran into each other ("505.57590.0173").
            lines = [header]
            for idx, f in enumerate(grouped_fits):
                marker = "\u25b8" if idx == current_idx else "  "
                lines.append(f"{marker} {idx + 1}  {_quality_line(f)}")
            return "\n".join(lines)

        return "\n".join(
            [
                header,
                _quality_line(current_fit),
            ]
        )

    @staticmethod
    def _axis_range(min_value, max_value, values, log_mode: bool = False):
        """Return a finite axis range in data units, or ``None`` if invalid."""
        if min_value is None and max_value is None:
            return None
        try:
            values = np.asarray(values)
            if values.size == 0:
                return None
            a_min = float(values[0] if min_value is None else min_value)
            a_max = float(values[-1] if max_value is None else max_value)
        except (TypeError, ValueError, IndexError):
            return None
        if not np.isfinite(a_min) or not np.isfinite(a_max):
            return None
        # Data units on a log axis too; a log axis only refuses what it cannot show.
        if log_mode and (a_min <= 0.0 or a_max <= 0.0):
            return None
        if a_min > a_max:
            return None
        return [a_min, a_max]

    def update(self, only_fit_range: bool = False, *args, **kwargs) -> None:
        """Redraw the curves from the current fit."""
        super().update(*args, **kwargs)
        try:
            self._auto_enable_display_group_if_grouped()
        except Exception:
            pass

        fit = self.fit
        data_log_y = self.settings.data_is_log_y
        data_log_x = self.settings.data_is_log_x
        director = self.settings.director
        curves = fit.get_curves()
        data = curves["data"]
        y_shift = self.settings.y_shift
        x_shift = self.settings.x_shift

        if hasattr(self.fit, "selected_fit"):
            current_fit = self.fit.selected_fit
            current_data = current_fit.data
        else:
            current_fit = self.fit
            current_data = data

        self._reference_y_label_override = None
        self._update_reference_modes(current_fit)

        x_last = max(0, len(current_data.x) - 1)
        xmin_i = int(np.clip(getattr(current_fit, "xmin", 0), 0, x_last))
        xmax_i = int(np.clip(getattr(current_fit, "xmax", x_last), 0, x_last))
        shifted = np.asarray(current_data.x, dtype=float) + x_shift
        lb_min, ub_max = float(shifted[0]), float(shifted[-1])
        lb, ub = float(shifted[xmin_i]), float(shifted[xmax_i])
        if data_log_x:
            # A correlation curve starts at lag 0, which a log axis cannot show: a bound there
            # sits on the first positive point.
            positive = shifted[shifted > 0]
            floor = float(positive.min()) if positive.size else 1.0
            lb_min, ub_max, lb, ub = (max(v, floor) for v in (lb_min, ub_max, lb, ub))
        self.region.set_limits(lb_min, ub_max)
        self.region.set_bounds(lb, ub)

        if self.settings.display_group and hasattr(self.fit, "grouped_fits"):
            self._plot_group_curves(fit, data_log_x, data_log_y, director, x_shift, y_shift)
        elif hasattr(self.fit, "grouped_fits"):
            self._plot_active_fit_only(fit, data_log_x, data_log_y, director, x_shift, y_shift)
        else:
            self._plot_single_fit_curves(
                fit, curves, data_log_x, data_log_y, director, x_shift, y_shift
            )

        self._symmetric_strips()

        # The manual range of the settings, else the reference mode's preset.
        x_range = self._axis_range(self.settings.xmin, self.settings.xmax, data.x, data_log_x)
        y_range = self._axis_range(self.settings.ymin, self.settings.ymax, data.y, data_log_y)
        try:
            ref_mode = self._selected_reference_mode_for_model(getattr(current_fit, "model", None))
            if ref_mode is not None:
                if (
                    ref_mode.y_range is not None
                    and not self.settings.ymin_enabled
                    and not self.settings.ymax_enabled
                ):
                    y_lo, y_hi = ref_mode.y_range
                    span, pad = y_hi - y_lo, ref_mode.y_padding or 0.0
                    if span > 0:
                        y_range = [y_lo - span * pad, y_hi + span * pad]
                if (
                    ref_mode.x_range is not None
                    and not self.settings.xmin_enabled
                    and not self.settings.xmax_enabled
                ):
                    x_lo, x_hi = ref_mode.x_range
                    span, pad = x_hi - x_lo, ref_mode.x_padding or 0.0
                    if span > 0:
                        x_range = [x_lo - span * pad, x_hi + span * pad]
        except Exception:
            pass
        if y_range is not None:
            self._y_ranges["main_plot"] = tuple(y_range)
        else:
            self._y_ranges.pop("main_plot", None)
            self._y_frame.pop("main_plot", None)
            if data_log_y:
                # A log axis fitted to every positive value spans hundreds of decades once an
                # IRF's tail underflows: frame it on the data and the model instead.
                framed = self._log_frame()
                if framed is not None:
                    self._y_frame["main_plot"] = framed
        # x: a manual range wins; otherwise the data's extent whenever the data change (new
        # length, new scale, a new x shift), and the user's zoom in between.
        x_key = (len(data.x), bool(data_log_x), float(x_shift))
        if x_range is not None:
            self._x_link[0], self._x_link[1] = float(x_range[0]), float(x_range[1])
        elif x_key != self._x_key:
            extent = (lb_min, ub_max) if ub_max > lb_min else (lb_min - 0.5, ub_max + 0.5)
            self._x_link[0], self._x_link[1] = extent
        self._x_key = x_key

        if not bool(getattr(cs, "_suspend_plot_metrics_overlay", False)):
            try:
                self.quality = self._build_metrics_overlay_text(current_fit=current_fit)
            except Exception:
                pass
        self.request_redraw()

    def _log_frame(self) -> tuple[float, float] | None:
        """A log y range around the shown data and model curves (half a decade of margin)."""
        values = []
        for name, line in self.lines.items():
            if line is None or not line.visible or self._target(name) != "main_plot":
                continue
            if not ("data" in str(name) or "model" in str(name)):
                continue
            y = np.asarray(line.get_data()[1], dtype=float)
            y = y[np.isfinite(y) & (y > 0)]
            if y.size:
                values.append(y)
        if not values:
            return None
        lo = float(min(v.min() for v in values))
        hi = float(max(v.max() for v in values))
        # No deeper than six decades below the peak: a measured count is at least one, so this
        # only cuts a model's or a simulation's vanishing tail, which would flatten the rest.
        lo = max(lo, hi * LOG_FRAME_DECADES_FLOOR)
        return lo / 10**0.5, hi * 10**0.5

    def _symmetric_strips(self) -> None:
        """Give each residual strip the range ``-r .. r`` of what it shows, every update.

        A strip auto-fitted to its traces puts zero wherever the data lands, so which way a
        model misses cannot be read off; ``r`` is :func:`symmetric_limit` of the visible traces.
        """
        for panel_key, name in self.STRIP_CURVES.items():
            shown = []
            for line_key, line in self.lines.items():
                if line is None or name not in str(line_key) or not line.visible:
                    continue
                shown.append(np.asarray(line.get_data()[1], dtype=float))
            if shown:
                reach = symmetric_limit(shown)
                self._y_ranges[panel_key] = (-reach, reach)

    def _selected_reference_mode_for_model(self, model) -> plot_transforms.PlotReferenceMode | None:
        """Return the selected reference mode for ``model``.

        Parameters
        ----------
        model : object
            Model that may provide reference modes.

        Returns
        -------
        PlotReferenceMode or None
            Selected mode for this model, or None for raw plotting.
        """
        key = self.settings.reference_mode
        if key == "raw":
            return None
        for mode in self._reference_modes_for_model(model):
            if mode.key == key:
                return mode
        return None

    def _apply_reference_mode_to_curve(
        self,
        fit,
        model,
        curve_key: str,
        x: np.ndarray,
        y: np.ndarray,
        curves: typing.Mapping[str, typing.Any],
        group_fits: typing.Sequence | None = None,
        group_index: int | None = None,
        selected_group_index: int | None = None,
    ) -> plot_transforms.PlotReferenceResult:
        """Apply the selected reference mode to one curve.

        Parameters
        ----------
        fit : object
            Fit owning the curve.
        model : object
            Model attached to ``fit``.
        curve_key : str
            Curve name being plotted.
        x : numpy.ndarray
            Curve x-values.
        y : numpy.ndarray
            Curve y-values.
        curves : mapping
            Curves available for ``fit``.
        group_fits : sequence, optional
            Grouped fits.
        group_index : int, optional
            Index of ``fit`` in ``group_fits``.
        selected_group_index : int, optional
            Active grouped fit index.

        Returns
        -------
        PlotReferenceResult
            Transformed curve result.
        """
        mode = self._selected_reference_mode_for_model(model)
        if mode is None:
            return plot_transforms.PlotReferenceResult(x=x, y=y)

        context = plot_transforms.PlotReferenceContext(
            fit=fit,
            model=model,
            curve_key=curve_key,
            x=x,
            y=y,
            curves=curves,
            group_fits=tuple(group_fits or ()),
            group_index=group_index,
            selected_group_index=selected_group_index,
            parameters=self.settings.reference_parameters,
        )
        if not mode.applies(context):
            return plot_transforms.PlotReferenceResult(x=x, y=y)

        try:
            result = mode.callback(context)
        except Exception as exc:
            cs.logging.warning(
                "Plot reference mode '%s' failed for %s: %s", mode.key, curve_key, exc
            )
            return plot_transforms.PlotReferenceResult(x=x, y=y)

        if result is None:
            return plot_transforms.PlotReferenceResult(x=x, y=y)
        if isinstance(result, plot_transforms.PlotReferenceResult):
            self._reference_y_label_override = (
                result.y_label or mode.y_label or self._reference_y_label_override
            )
            return result
        if isinstance(result, tuple) and len(result) >= 2:
            transformed = plot_transforms.PlotReferenceResult(
                x=np.asarray(result[0], dtype=float),
                y=np.asarray(result[1], dtype=float),
            )
        else:
            try:
                transformed = plot_transforms.PlotReferenceResult(
                    x=x,
                    y=np.asarray(result, dtype=float),
                )
            except Exception:
                transformed = plot_transforms.PlotReferenceResult(x=x, y=y)
        if mode.y_label:
            self._reference_y_label_override = mode.y_label
        return transformed

    def _plot_single_fit_curves(
        self, fit, curves, data_log_x, data_log_y, director, x_shift, y_shift
    ):
        """Plot curves for a single fit (original behavior)"""
        curves_keys = list(curves.keys())[::-1]
        for i, curve_key in enumerate(curves_keys):
            curve_settings = director.get(curve_key, director["default"])
            curve = curves[curve_key]
            y = np.copy(curve.y)
            x = np.copy(curve.x)

            line = self.lines.get(curve_key)
            if line is None:
                # A curve the fit did not have when the page was built (an IRF or a
                # background attached afterwards) gets its line now.
                line = self.add_plot(curves=curves, curve_key=curve_key, index=i)
                self.lines[curve_key] = line
                if line is None:
                    continue

            if curve_settings.get("allow_reference_transform", False):
                result = self._apply_reference_mode_to_curve(
                    fit=fit,
                    model=getattr(fit, "model", None),
                    curve_key=curve_key,
                    x=x,
                    y=y,
                    curves=curves,
                )
                if not result.visible:
                    line.set_data([], [])
                    line.visible = False
                    continue
                x = np.asarray(result.x, dtype=float)
                y = np.asarray(result.y, dtype=float)

            if curve_settings["allow_shift"]:
                y += y_shift
                x += x_shift
            if self.settings.is_density and curve_settings["allow_density"]:
                y[1:] = y[1:] / np.diff(x)

            # Base data for plotting: either full curve or fit-range only
            if curve_settings["plot_only_region"] and len(x) == len(curve.x):
                x_plot, y_plot = x[fit.xmin : fit.xmax], y[fit.xmin : fit.xmax]
            else:
                x_plot, y_plot = x, y
            line.set_data(x_plot, y_plot)
            line.visible = bool(self.settings.getCheckState(curve_key))

    def _plot_group_curves(self, fit, data_log_x, data_log_y, director, x_shift, y_shift):
        """Plot curves for all fits in the group with highlighting"""
        grouped_fits = getattr(fit, "grouped_fits", [])
        if not grouped_fits:
            self._plot_single_fit_curves(
                fit, fit.get_curves(), data_log_x, data_log_y, director, x_shift, y_shift
            )
            return

        current_fit_index = getattr(fit, "selected_fit_index", 0)
        self._selected_group_index = current_fit_index
        wres_offsets = self._compute_group_curve_offsets(
            grouped_fits, current_fit_index, curve_name="weighted residuals"
        )
        acor_offsets = self._compute_group_curve_offsets(
            grouped_fits, current_fit_index, curve_name="autocorrelation"
        )

        group_line_names = {}
        for i, group_fit in enumerate(grouped_fits):
            for curve_key in group_fit.get_curves():
                group_line_names[f"{curve_key}_{i}"] = (group_fit, curve_key)

        for line_name, (group_fit, curve_key) in group_line_names.items():
            group_curves = group_fit.get_curves()
            curve = group_curves[curve_key]
            curve_settings = director.get(curve_key, director["default"])
            y = np.copy(curve.y)
            x = np.copy(curve.x)
            fit_index = grouped_fits.index(group_fit)

            if curve_settings.get("allow_reference_transform", False):
                result = self._apply_reference_mode_to_curve(
                    fit=group_fit,
                    model=getattr(group_fit, "model", None),
                    curve_key=curve_key,
                    x=x,
                    y=y,
                    curves=group_curves,
                    group_fits=grouped_fits,
                    group_index=fit_index,
                    selected_group_index=current_fit_index,
                )
                if not result.visible:
                    if line_name in self.lines:
                        self.lines[line_name].set_data([], [])
                        self.lines[line_name].visible = False
                    continue
                x = np.asarray(result.x, dtype=float)
                y = np.asarray(result.y, dtype=float)

            if curve_settings["allow_shift"]:
                y += y_shift
                x += x_shift
            if self.settings.is_density and curve_settings["allow_density"]:
                y[1:] = y[1:] / np.diff(x)

            # In grouped display mode, vertically separate weighted residuals so
            # each local-fit residual trace remains readable.
            if "weighted residuals" in curve_key:
                y = y + wres_offsets.get(fit_index, 0.0)
            elif "autocorrelation" in curve_key:
                y = y + acor_offsets.get(fit_index, 0.0)

            if line_name not in self.lines:
                options = director.get(curve_key, director["default"])
                lw = options.get("lw", 2)
                pen_color = options.get("color", "#FFFFFF")
                label = options.get("label", curve_key)
                if len(grouped_fits) > 1:
                    # Numbered like the rows of the fit-quality box, so a legend
                    # entry and a chi2 row name the same dataset.
                    label = f"{label} {fit_index + 1}"
                line = native.Trace(str(label), colour=_argb(pen_color), width=lw)
                self._apply_curve_style(curve_key, line)
                self._remember_look(
                    line,
                    curve_key if curve_key in director else "default",
                    curve_key,
                    group_index=fit_index,
                )
                self.lines[line_name] = line
            else:
                line = self.lines[line_name]

            if curve_settings["plot_only_region"] and len(x) == len(curve.x):
                x_plot, y_plot = (
                    x[group_fit.xmin : group_fit.xmax],
                    y[group_fit.xmin : group_fit.xmax],
                )
            else:
                x_plot, y_plot = x, y

            # The active fit is solid, the other grouped fits are dimmed (the plot settings'
            # opacities).
            alpha = appearance.fit_opacity(fit_index == current_fit_index)
            line.opacity = alpha
            line.set_data(x_plot, y_plot)
            line.visible = bool(self.settings.getCheckState(curve_key))

        # The single-fit lines are not drawn in group mode.
        for curve_key in fit.get_curves():
            if self.lines.get(curve_key) is not None:
                self.lines[curve_key].visible = False

    def _plot_active_fit_only(self, fit, data_log_x, data_log_y, director, x_shift, y_shift):
        """Plot only the currently selected fit from a FitGroup"""
        current_fit = getattr(fit, "selected_fit", fit)
        grouped_fits = getattr(fit, "grouped_fits", [])
        for i, group_fit in enumerate(grouped_fits):
            for curve_key in group_fit.get_curves():
                line = self.lines.get(f"{curve_key}_{i}")
                if line is not None:
                    line.visible = False
        self._plot_single_fit_curves(
            current_fit,
            current_fit.get_curves(),
            data_log_x,
            data_log_y,
            director,
            x_shift,
            y_shift,
        )

    def _compute_group_curve_offsets(
        self, grouped_fits, current_fit_index: int, curve_name: str
    ) -> typing.Dict[int, float]:
        """Return per-fit y-offsets for grouped residual-like curve display.

        The spacing is derived from residual amplitudes across the group and the
        active fit is centered at zero.
        """
        if len(grouped_fits) <= 1:
            return {}

        amplitudes = []
        for group_fit in grouped_fits:
            try:
                curves = group_fit.get_curves()
                y = None
                if curve_name in curves:
                    y = np.asarray(curves[curve_name].y, dtype=float)
                else:
                    for key, c in curves.items():
                        if curve_name in str(key):
                            y = np.asarray(c.y, dtype=float)
                            break
                if y is None:
                    continue
            except Exception:
                continue
            if y.size == 0:
                continue
            finite = np.isfinite(y)
            if not np.any(finite):
                continue
            yv = y[finite]
            amp = float(np.nanpercentile(np.abs(yv), 95.0))
            if np.isfinite(amp) and amp > 0.0:
                amplitudes.append(amp)

        if amplitudes:
            typical_amp = float(np.nanmedian(amplitudes))
        else:
            typical_amp = 1.0

        # Keep residual traces separated: each fit's trace is shifted by a fixed y-step.
        spacing = max(1.0, 2.5 * typical_amp)

        return {idx: (idx - int(current_fit_index)) * spacing for idx in range(len(grouped_fits))}


def _argb(colour: str):
    """A ``#AARRGGBB`` colour (the dimmed secondary curves) as RGBA; other colours unchanged."""
    if isinstance(colour, str) and colour.startswith("#") and len(colour) == 9:
        a, r, g, b = (int(colour[i : i + 2], 16) for i in (1, 3, 5, 7))
        return (r, g, b, a)
    return colour
