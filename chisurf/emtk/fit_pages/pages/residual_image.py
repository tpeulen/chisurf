from __future__ import annotations

import json
import pathlib
from collections.abc import Callable
from typing import Any

import numpy as np

import chisurf as cs
import chisurf.core.fitting
from chisurf.core.models.grid_images import fitted_points, grid_box_of_indices
from chisurf.core.roi import RectangleROI
from chisurf.emtk.fit_pages.pages import native, plotbase

#: The selection's rim (a data colour: the gate on the image), and its drag tool's colour --
#: transparent, because ``DragRect`` fills its rectangle at a quarter of its colour's alpha and
#: would tint the whole colour scale.
SELECTION_RIM = (255, 255, 0, 255)
SELECTION_DRAG = (255, 255, 0, 0)

#: Colormaps offered for the image; a diverging map first, for signed residuals.
COLORMAPS = ("RdBu", "bwr", "viridis", "plasma", "inferno", "magma", "cividis")


def _resolve_accessor(accessor):
    """Return a callable for an accessor that may be given as a string.

    A view spec names its accessor as ``"module:function"`` — it is JSON, so it
    cannot hold a callable. Nothing between the spec and this plot turned that
    string into a function, so the string was called directly, the ``TypeError``
    was swallowed, and every ``residual2d`` panel configured from a view spec
    rendered blank. Resolving it here fixes them all at once.

    Parameters
    ----------
    accessor : callable or str or None
        A callable, ``"package.module:function"``, or ``"package.module.function"``.

    Returns
    -------
    callable or None
    """
    if accessor is None or callable(accessor):
        return accessor
    text = str(accessor)
    module_name, _, attribute = (
        text.partition(":") if ":" in text else text.rpartition(".")[::2] + ("",)
    )
    if ":" not in text:
        module_name, _, attribute = text.rpartition(".")
    try:
        import importlib

        module = importlib.import_module(module_name)
        return getattr(module, attribute)
    except Exception as exc:  # pragma: no cover - reported, not hidden
        cs.logging.warning("cannot resolve the 2D residual accessor %r: %s", text, exc)
        return None


def _range_property(name: str) -> property:
    """A property for one end of the shown range, which re-applies the ranges on write."""

    def getter(self) -> int:
        return getattr(self, "_" + name)

    def setter(self, value: int) -> None:
        setattr(self, "_" + name, int(value))
        self.apply_ranges_from_controller()

    return property(getter, setter, doc=f"The shown range's {name} (axis units).")


def _half_width(centre: float, edges: tuple, before: tuple) -> float:
    """Distance from *centre* to the edge that is no longer where it was *before*.

    With both of them moved it is the larger distance, with none that of the edges as they are.
    """
    distances = [abs(e - centre) for e in edges]
    moved = [d for d, e, b in zip(distances, edges, before) if abs(e - b) > 1e-9]
    return max(moved or distances)


class Residual2DPlot(plotbase.Plot):
    """Generic 2D residual image plot using a model-provided accessor.

    The accessor is responsible for computing the 2D residual matrix and the
    corresponding x/y axes so this plot remains model-agnostic.

    Expected signature:

        accessor(fit_group: cs.core.fitting.fit.FitGroup, **kwargs)
            -> (image_2d, x_axis, y_axis)
    """

    name = "Residuals 2D"
    settings_view = "residual_image.settings.view.json"

    def __init__(
        self,
        fit: cs.core.fitting.fit.FitGroup,
        *args,
        accessor=None,
        accessor_kwargs: dict | None = None,
        sources: dict | None = None,
        frame_kw: str | None = None,
        max_frames_accessor=None,
        frame_label: str | None = None,
        index_accessor=None,
        symmetric_selection: bool = False,
        **kwargs,
    ) -> None:
        super().__init__(fit, *args, **kwargs)
        # Says which box is fitted after a drag: first and last column, first and last row of the
        # data's grid.
        self.regionChanged = plotbase.Hook()

        # The settings (the *Plot settings* dock draws them from the spec).
        self._vmin, self._vmax = -1.0, 1.0
        self._xmin = self._xmax = self._ymin = self._ymax = 0
        self._x_bounds: tuple[int, int] = (-int(1e9), int(1e9))
        self._y_bounds: tuple[int, int] = (-int(1e9), int(1e9))
        self._colormap = COLORMAPS[0]
        self._frame_index = 0
        self._n_frames = 0

        self._accessor = accessor
        self._accessor_kwargs = {} if accessor_kwargs is None else dict(accessor_kwargs)
        #: ``fn(fit, frame_index=...) -> (indices, x, y)``: each pixel's index into the fitted
        #: vector, on the image's grid. Without it the selection is a view, not a fit range
        #: (a PDA S0/S1 map is not the vector the fit runs on).
        self._index_accessor = index_accessor
        #: Snap the selection symmetric about zero on each axis (a lag map's zero lag).
        self._symmetric_selection = bool(symmetric_selection)
        self._roi_dragging = False

        # Optional support for multiple named image sources (e.g. residual,
        # data, model, intensity). When provided, the plot controller exposes
        # a selector and this plot switches between the configured accessors.
        self._sources: dict[str, tuple[Callable[..., Any], dict]] | None = None
        self._current_source_key: str | None = None

        if sources:
            src_map: dict[str, tuple[Callable[..., Any], dict]] = {}
            for key, spec in sources.items():
                if isinstance(spec, tuple) and len(spec) == 2:
                    fn, kw = spec
                elif isinstance(spec, dict):
                    fn = spec.get("accessor")
                    kw = spec.get("accessor_kwargs", {})
                else:
                    continue
                if fn is None:
                    continue
                src_map[str(key)] = (fn, dict(kw or {}))
            if src_map:
                self._sources = src_map
                self._current_source_key = next(iter(src_map.keys()))
                fn, kw = src_map[self._current_source_key]
                self._accessor = fn
                self._accessor_kwargs = dict(kw or {})

        # Optional configuration for frame-aware accessors (image stacks).
        # If *frame_kw* is not None, the current frame index from the
        # controller will be injected into accessor_kwargs[frame_kw] before
        # calling the accessor, but only if that key already exists in the
        # kwargs for the current source.
        self._frame_kw = frame_kw
        self._max_frames_accessor = max_frames_accessor

        self._image: np.ndarray | None = None
        self._x: np.ndarray | None = None
        self._y: np.ndarray | None = None

        #: Where the image is drawn, ``(x0, x1, y0, y1)`` in axis units (bin edges).
        self._extent: tuple[float, float, float, float] | None = None
        #: The fit-quality label (chi2r, Durbin-Watson) drawn in the top-right of the image.
        self._quality = ""
        self._quality_state: dict = {}
        #: The rectangle of the image that is fitted, ``[x0, y0, x1, y1]`` in axis units, as the
        #: fit-range region in LinePlot; read from the fit with every image.
        self._roi: list[float] | None = None
        #: The selection as the last drag left it.
        self._roi_settled: list[float] | None = None
        self._reset_view = False
        self.panel = native.Panel(
            self._render,
            lambda: (
                native.heatmap_cells(self._image, self._extent)
                if self._image is not None and self._extent is not None
                else []
            ),
        )
        self.panel_items = [self.panel]

        # The frame axis may be named by the caller: an image stack indexes
        # frames, a correlation carpet frame lags ("Frame lag Δ").
        spec = json.loads(
            pathlib.Path(__file__).with_name(self.settings_view).read_text(encoding="utf-8")
        )
        if frame_label:
            for section in spec["sections"]:
                for child in section.get("sections", ()):
                    if child.get("attr") == "frame_index":
                        child["label"] = str(frame_label)
        self._settings_spec = spec

        if self._max_frames_accessor is not None:
            try:
                n_frames = int(self._max_frames_accessor(self.fit))
            except Exception:
                n_frames = 0
            self.set_frame_range(n_frames)

    # ------------------------------------------------------------------
    # Settings (drawn in the *Plot settings* dock from the view spec)
    # ------------------------------------------------------------------

    @property
    def vmin(self) -> float:
        """Value at the low end of the colormap."""
        return self._vmin

    @vmin.setter
    def vmin(self, value: float) -> None:
        self._vmin = float(value)
        self.apply_levels_from_controller()

    @property
    def vmax(self) -> float:
        """Value at the high end of the colormap."""
        return self._vmax

    @vmax.setter
    def vmax(self, value: float) -> None:
        self._vmax = float(value)
        self.apply_levels_from_controller()

    xmin = _range_property("xmin")
    xmax = _range_property("xmax")
    ymin = _range_property("ymin")
    ymax = _range_property("ymax")

    def bounds(self, name: str):
        """Run-time limits of a settings field (emtk's form asks its model)."""
        if name in ("xmin", "xmax"):
            return self._x_bounds
        if name in ("ymin", "ymax"):
            return self._y_bounds
        if name == "frame_index":
            return (0, max(self._n_frames - 1, 0))
        return None

    def colormaps(self) -> list[str]:
        """The colormaps offered."""
        return list(COLORMAPS)

    @property
    def colormap(self) -> str:
        """The image's colormap."""
        return self._colormap

    @colormap.setter
    def colormap(self, value: str) -> None:
        self._colormap = str(value)
        self.apply_cmap_from_controller()

    @property
    def has_sources(self) -> bool:
        """Whether the model offers more than one image (a source selector)."""
        return bool(self._sources)

    def source_names(self) -> list[str]:
        """The image sources the model offers."""
        return list(self._sources or ())

    @property
    def image_source(self) -> str:
        """The shown image source."""
        return self._current_source_key or ""

    @image_source.setter
    def image_source(self, value: str) -> None:
        if self._sources is None or str(value) not in self._sources:
            return
        self._current_source_key = str(value)
        self.update()

    @property
    def has_frames(self) -> bool:
        """Whether the image is a stack (a frame selector)."""
        return self._n_frames > 1

    def set_frame_range(self, n_frames: int | None) -> None:
        """Set how many frames the stack has; the index is clamped into it."""
        self._n_frames = 0 if n_frames is None or n_frames <= 1 else int(n_frames)
        self._frame_index = min(max(self._frame_index, 0), max(self._n_frames - 1, 0))

    @property
    def frame_index(self) -> int:
        """The shown frame of an image stack."""
        return self._frame_index

    @frame_index.setter
    def frame_index(self, value: int) -> None:
        self._frame_index = min(max(int(value), 0), max(self._n_frames - 1, 0))
        if self._frame_kw is not None:
            self.update()

    def get_settings_state(self) -> dict:
        """The settings, for the project file."""
        return {
            "vmin": self._vmin,
            "vmax": self._vmax,
            "xmin": self._xmin,
            "xmax": self._xmax,
            "ymin": self._ymin,
            "ymax": self._ymax,
            "colormap": self._colormap,
            "image_source": self.image_source,
            "frame_index": self._frame_index,
        }

    def set_settings_state(self, state: dict) -> None:
        """Restore :meth:`get_settings_state`."""
        if not isinstance(state, dict):
            return
        for key in ("vmin", "vmax", "colormap", "xmin", "xmax", "ymin", "ymax"):
            if key in state:
                setattr(self, "_" + key, state[key])
        if state.get("frame_index") is not None:
            self._frame_index = int(state["frame_index"])
        if state.get("image_source"):
            self.image_source = state["image_source"]

    def _compute_image(self) -> None:
        if self._accessor is None:
            return
        # Refresh accessor / kwargs from currently selected source, if any.
        if self._sources is not None and self._current_source_key in self._sources:
            fn, kw = self._sources[self._current_source_key]
            self._accessor = fn
            self._accessor_kwargs = dict(kw or {})

        # Inject current frame index for frame-aware sources when requested.
        if (
            self._frame_kw
            and isinstance(self._accessor_kwargs, dict)
            and self._frame_kw in self._accessor_kwargs
        ):
            self._accessor_kwargs[self._frame_kw] = int(self._frame_index)

        # Update frame range dynamically from the accessor if configured.
        if self._max_frames_accessor is not None:
            try:
                n_frames = int(self._max_frames_accessor(self.fit))
            except Exception:
                n_frames = 0
            self.set_frame_range(n_frames)

        accessor = _resolve_accessor(self._accessor)
        if accessor is None:
            return
        try:
            img, x, y = accessor(self.fit, **self._accessor_kwargs)
        except Exception as exc:
            # Reported once rather than swallowed. A failing accessor used to leave
            # the panel simply *empty*, which reads as "this model has no 2D
            # residual" rather than as an error — and a view spec naming an
            # accessor that cannot be called is a mistake worth seeing.
            if not getattr(self, "_accessor_failed", False):
                self._accessor_failed = True
                cs.logging.warning("the 2D residual accessor %r failed: %s", self._accessor, exc)
            return

        if img is None:
            return
        arr = np.asarray(img, dtype=float)
        if arr.ndim != 2:
            return

        self._image = arr
        self._x = np.asarray(x) if x is not None else np.arange(arr.shape[1], dtype=float)
        self._y = np.asarray(y) if y is not None else np.arange(arr.shape[0], dtype=float)

        # The accessor's array is an image: rows along y, columns along x (``[y, x]``), and
        # the vectors are bin *centres*: the image spans half a bin more on each side, or the
        # outer bins are drawn half outside the view.
        if arr.shape != (self._y.size, self._x.size):
            cs.logging.warning(
                "the 2D residual accessor %r returned a %s image for %d x and %d y values",
                self._accessor,
                arr.shape,
                self._x.size,
                self._y.size,
            )
            self._x = np.arange(arr.shape[1], dtype=float)
            self._y = np.arange(arr.shape[0], dtype=float)
        if self._x.size > 1 and self._y.size > 1:
            x0, x1 = float(self._x.min()), float(self._x.max())
            y0, y1 = float(self._y.min()), float(self._y.max())
            dx = (x1 - x0) / max(self._x.size - 1, 1)
            dy = (y1 - y0) / max(self._y.size - 1, 1)
            extent = (x0 - 0.5 * dx, x1 + 0.5 * dx, y0 - 0.5 * dy, y1 + 0.5 * dy)
        else:
            extent = (-0.5, arr.shape[1] - 0.5, -0.5, arr.shape[0] - 0.5)
        if extent != self._extent:
            self._extent = extent
            self._reset_view = True

        # The levels the image is drawn with are settled below, once the
        # controller has been given this frame's data-driven defaults.

        # The selection is what the fit uses (a project opened again, the range fields of the fit
        # window); a map that is not the fitted vector starts with all of it.
        if not self._roi_dragging:
            box = self._selection_of_fit()
            if box is not None:
                self._roi, self._roi_settled = box, list(box)
            elif self._roi is None:
                x0, x1, y0, y1 = self._extent
                self._roi = [x0, y0, x1, y1]

        finite = np.isfinite(self._image)
        if np.any(finite):
            # Choose a symmetric range around zero based on |residuals| to
            # visualize positive and negative deviations in a balanced way.
            abs_vals = np.abs(self._image[finite])
            try:
                level = float(np.percentile(abs_vals, 99.0))
            except Exception:
                level = float(abs_vals.max()) if abs_vals.size > 0 else 1.0
            if not np.isfinite(level) or level <= 0.0:
                level = 1.0
            vmin = -level
            vmax = level
        else:
            vmin, vmax = -1.0, 1.0

        self._set_initial_ranges(vmin, vmax)
        self.apply_levels_from_controller()
        self.apply_ranges_from_controller()
        self.apply_cmap_from_controller()

        fit_obj = getattr(self.fit, "selected_fit", self.fit)
        chi2r = float(getattr(fit_obj, "chi2r", float("nan")) or float("nan"))
        dw = float(getattr(fit_obj, "durbin_watson", float("nan")) or float("nan"))
        self._quality = (
            f"Χ²={chi2r:.4f}\nDW={dw:.4f}" if np.isfinite(chi2r) and np.isfinite(dw) else ""
        )
        self.request_redraw()

    def _set_initial_ranges(self, vmin: float, vmax: float) -> None:
        """This frame's data-driven levels and the full axis ranges (and their limits)."""
        if self._x is not None and self._x.size > 0:
            x_min, x_max = sorted((int(np.nanmin(self._x)), int(np.nanmax(self._x))))
            self._x_bounds = (x_min, x_max)
            self._xmin, self._xmax = x_min, x_max
        if self._y is not None and self._y.size > 0:
            y_min, y_max = sorted((int(np.nanmin(self._y)), int(np.nanmax(self._y))))
            self._y_bounds = (y_min, y_max)
            self._ymin, self._ymax = y_min, y_max
        self._vmin, self._vmax = float(vmin), float(vmax)

    def auto_contrast(self) -> None:
        """Reset vmin/vmax to data-driven levels and apply them.

        For residual-like images (with both positive and negative values) a
        symmetric range around zero is chosen based on a high percentile of
        ``|image|``. For non-negative images the full [min, max] range is
        used. Spin boxes in the controller are updated accordingly.
        """
        if self._image is None:
            return

        import numpy as np

        finite = np.isfinite(self._image)
        if not np.any(finite):
            return

        img = self._image[finite]

        has_neg = bool(np.any(img < 0))
        has_pos = bool(np.any(img > 0))

        if has_neg and has_pos:
            # Likely a residual image: choose a symmetric window around zero
            # based on the 99th percentile of absolute values.
            try:
                level = float(np.percentile(np.abs(img), 99.0))
            except Exception:
                level = float(np.max(np.abs(img))) if img.size > 0 else 1.0
            if not np.isfinite(level) or level <= 0.0:
                level = 1.0
            vmin, vmax = -level, level
        else:
            # Purely non-negative or non-positive image: use full data range.
            try:
                vmin = float(img.min())
                vmax = float(img.max())
            except Exception:
                return
            if not (np.isfinite(vmin) and np.isfinite(vmax)) or vmax <= vmin:
                return

        self._vmin, self._vmax = vmin, vmax
        self.apply_levels_from_controller()

    def levels(self) -> tuple[float, float] | None:
        """The colour levels the image is drawn with: the settings', else the data's range."""
        if self._image is None:
            return None
        vmin, vmax = self._vmin, self._vmax
        if not np.isfinite(vmin) or not np.isfinite(vmax) or vmax <= vmin:
            finite = np.isfinite(self._image)
            if not np.any(finite):
                return None
            vmin = float(self._image[finite].min())
            vmax = float(self._image[finite].max())
        return float(vmin), float(vmax)

    def apply_levels_from_controller(self) -> None:
        """The levels changed: draw again."""
        self.request_redraw()

    def apply_ranges_from_controller(self) -> None:
        """Show the ranges of the settings; a full one with the whole of its outer bins, or the
        edges of the selection lie outside the plot and cannot be dragged."""
        if self._x is None or self._y is None:
            return
        view: list[float] = []
        for low, high, bounds, axis, edges in (
            (self._xmin, self._xmax, self._x_bounds, self._x, (self._extent or ())[:2]),
            (self._ymin, self._ymax, self._y_bounds, self._y, (self._extent or ())[2:]),
        ):
            if high <= low or (low, high) == tuple(bounds):
                view += edges or (float(axis.min()), float(axis.max()))
            else:
                view += (float(low), float(high))
        self._view = tuple(view)
        self._reset_view = True
        self.request_redraw()

    def apply_cmap_from_controller(self) -> None:
        """The colormap changed (an unknown name draws the grey ramp): draw again."""
        self.request_redraw()

    def emtk_draw(self, box) -> None:
        """The image, the draggable selection and the fit-quality label."""
        self.panel.draw()

    def _render(self, size) -> None:
        from emtk import im, implot

        if self._image is None or self._extent is None:
            return
        view = getattr(self, "_view", None) or self._extent
        reset, self._reset_view = self._reset_view, False
        with native.plot(
            "##residual-2d",
            size,
            flags=implot.FLAGS_NO_LEGEND,
            x_limits=(view[0], view[1]),
            y_limits=(view[2], view[3]),
            reset_limits=reset,
        ) as shown:
            if not shown:
                return
            native.heatmap(
                "##image",
                self._image,
                self._extent,
                levels=self.levels(),
                colormap=self._colormap,
            )
            draw_list = implot.get_plot_draw_list()
            if self._roi is not None:
                x0, y0, x1, y1 = self._roi
                # The drag tool handles the dragging; the selection is drawn as an outline.
                result = implot.drag_rect(0, x0, y0, x1, y1, SELECTION_DRAG)
                if result[0]:
                    self._roi = [float(v) for v in result[1:5]]
                held = bool(result[-1])
                if self._roi_dragging and not held:
                    self._on_roi_changed()  # the fit range follows once, on release
                self._roi_dragging = held
                x0, y0, x1, y1 = self._roi
                corner_a = implot.plot_to_pixels(min(x0, x1), max(y0, y1))
                corner_b = implot.plot_to_pixels(max(x0, x1), min(y0, y1))
                draw_list.add_rect(corner_a, corner_b, SELECTION_RIM, 0.0, 0, 1.5)
            # Pinned to the top-right corner, draggable off the image.
            native.quality_box(self._quality, self._quality_state)

    # ------------------------------------------------------------------
    # ROI → 1D fit-range mapping
    # ------------------------------------------------------------------

    def _on_roi_changed(self) -> None:
        """Fit exactly the bins under the selection (axis units), and say so.

        The selection is snapped to whole bins (and, with ``symmetric_selection``, to a window
        symmetric about zero on each axis -- a lag map's zero lag). The index accessor gives the
        place of each of its bins in the fitted vector -- the same reshape the data went through,
        so it is right for any flattening order, any frame and any axis units -- and the rows and
        columns of the data's grid that hold them become the fit's mask, in every plane of a
        stack. Without an index accessor the selection changes nothing but itself.
        """
        if self._image is None or self._roi is None or self._extent is None:
            return
        ny, nx = self._image.shape
        ex0, ex1, ey0, ey1 = self._extent
        dx, dy = (ex1 - ex0) / nx, (ey1 - ey0) / ny
        x0, y0, x1, y1 = self._roi
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        if self._symmetric_selection:
            # Symmetric about zero on each axis (a lag map's zero lag), cut at the image: on
            # an axis that starts at zero the window starts there.
            cx = min(max(0.0, ex0), ex1)
            cy = min(max(0.0, ey0), ey1)
            # The edge that was dragged sets the width; the other one follows it.
            bx0, by0, bx1, by1 = self._roi_settled or [ex0, ey0, ex1, ey1]
            hx = max(_half_width(cx, (x0, x1), (bx0, bx1)), 0.5 * dx)
            hy = max(_half_width(cy, (y0, y1), (by0, by1)), 0.5 * dy)
            x0, x1 = max(cx - hx, ex0), min(cx + hx, ex1)
            y0, y1 = max(cy - hy, ey0), min(cy + hy, ey1)
        # Whole bins: every bin the selection touches.
        ix0 = int(np.clip(np.floor((x0 - ex0) / dx + 1e-9), 0, nx - 1))
        ix1 = int(np.clip(np.ceil((x1 - ex0) / dx - 1e-9), ix0 + 1, nx))
        iy0 = int(np.clip(np.floor((y0 - ey0) / dy + 1e-9), 0, ny - 1))
        iy1 = int(np.clip(np.ceil((y1 - ey0) / dy - 1e-9), iy0 + 1, ny))
        self._roi = [ex0 + ix0 * dx, ey0 + iy0 * dy, ex0 + ix1 * dx, ey0 + iy1 * dy]
        self._roi_settled = list(self._roi)
        self.request_redraw()

        indices = self._index_image()
        if indices is None:
            return
        chosen = np.asarray(indices[iy0:iy1, ix0:ix1], dtype=float)
        chosen = chosen[np.isfinite(chosen)]
        if chosen.size == 0:
            return
        box = grid_box_of_indices(self.fit, chosen)
        if box is None or not plotbase.set_fit_grid_range(self.fit, *box):
            return
        try:
            self.regionChanged.emit(*box)
        except Exception:
            pass

    def _selection_of_fit(self) -> list[float] | None:
        """The box around the bins of the shown image that the fit uses, in axis units."""
        indices = self._index_image()
        if indices is None or self._extent is None:
            return None
        fit = getattr(self.fit, "selected_fit", self.fit)
        used: np.ndarray = np.zeros(np.shape(indices), dtype=bool)
        held = np.isfinite(indices)
        points = fitted_points(fit, int(np.size(fit.data.y)))
        used[held] = points[indices[held].astype(int)]
        rows, columns = np.nonzero(used)
        if rows.size == 0:
            return None
        ny, nx = used.shape
        ex0, ex1, ey0, ey1 = self._extent
        dx, dy = (ex1 - ex0) / nx, (ey1 - ey0) / ny
        return [
            float(ex0 + columns.min() * dx),
            float(ey0 + rows.min() * dy),
            float(ex0 + (columns.max() + 1) * dx),
            float(ey0 + (rows.max() + 1) * dy),
        ]

    def _index_image(self) -> np.ndarray | None:
        """Each pixel's index into the fitted vector, on the shown image's grid (or ``None``)."""
        accessor = _resolve_accessor(self._index_accessor)
        if accessor is None:
            return None
        kwargs = {}
        if self._frame_kw and self._frame_kw in (self._accessor_kwargs or {}):
            kwargs[self._frame_kw] = int(self._frame_index)
        try:
            indices = accessor(self.fit, **kwargs)[0]
        except Exception as exc:
            cs.logging.warning("the 2D index accessor %r failed: %s", self._index_accessor, exc)
            return None
        if indices is None or self._image is None or np.shape(indices) != np.shape(self._image):
            return None
        return np.asarray(indices)

    def update(self, *args, **kwargs) -> None:
        super().update(*args, **kwargs)
        self._compute_image()

    def update_all(self, *args, **kwargs) -> None:
        self.update(*args, **kwargs)
