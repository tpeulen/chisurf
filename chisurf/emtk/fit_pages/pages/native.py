"""What a fit-window page draws with ``emtk.implot``: plain traces, drawn in immediate mode.

A page keeps its data as :class:`Trace` records (numpy arrays plus a style) and draws them in
``emtk_draw(box)`` inside one :func:`plot` block -- no retained plot objects, no backend between
the page and ``emtk.implot``.

Example::

    def emtk_draw(self, box):
        with native.plot("##lcurve", x_label="rho", y_label="eta", log_x=True) as shown:
            if shown:
                native.draw(self.traces)
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

import numpy as np

__all__ = ["Trace", "colormap_colours", "draw", "heatmap", "plot", "rgba"]


def rgba(colour: Any) -> tuple[int, int, int, int] | None:
    """*colour* as RGBA 0..255: a ``#rrggbb[aa]`` string, an RGB(A) tuple, or ``None``."""
    if colour is None:
        return None
    if isinstance(colour, str):
        text = colour.lstrip("#")
        if len(text) in (6, 8):
            values = [int(text[i : i + 2], 16) for i in range(0, len(text), 2)]
            return (*values[:3], values[3] if len(values) == 4 else 255)
        return None
    values = [int(v) for v in colour]
    return (*values[:3], values[3] if len(values) == 4 else 255)


@dataclass
class Trace:
    """One item of a plot: a line, a scatter, stairs or a band.

    ``kind`` is ``"line"``, ``"scatter"``, ``"stairs"`` or ``"shaded"`` (between ``y`` and
    ``y2``). ``marker`` is an ``implot.MARKER_*`` name (``"circle"``, ``"cross"``...) or ``None``.
    A label starting ``##`` is not listed in the legend.
    """

    label: str
    x: Any = field(default_factory=lambda: np.empty(0))
    y: Any = field(default_factory=lambda: np.empty(0))
    colour: Any = None
    width: float = 1.5
    kind: str = "line"
    marker: str | None = None
    marker_size: float = 5.0
    y2: Any = None
    alpha: float = 0.25
    visible: bool = True

    def set_data(self, x: Any, y: Any, y2: Any = None) -> None:
        """Replace the data (arrays of equal length)."""
        self.x = np.asarray(x, dtype=float)
        self.y = np.asarray(y, dtype=float)
        if y2 is not None:
            self.y2 = np.asarray(y2, dtype=float)

    def get_data(self) -> tuple[np.ndarray, np.ndarray]:
        """``(x, y)`` as arrays."""
        return np.asarray(self.x, dtype=float), np.asarray(self.y, dtype=float)


def _marker(name: str | None) -> int:
    from emtk import implot

    if not name:
        return implot.MARKER_NONE
    return getattr(implot, f"MARKER_{name.upper()}", implot.MARKER_CIRCLE)


def draw(traces: Iterable[Trace]) -> None:
    """Draw *traces* into the current plot (between ``begin_plot`` and ``end_plot``)."""
    from emtk import implot

    for trace in traces:
        x, y = trace.get_data()
        if not trace.visible or x.size == 0 or x.size != y.size:
            continue
        colour = rgba(trace.colour)
        if trace.kind == "shaded":
            y2 = np.asarray(trace.y2 if trace.y2 is not None else np.zeros_like(y), dtype=float)
            implot.set_next_fill_style(colour, trace.alpha)
            implot.plot_shaded(trace.label, x, y, y2)
            continue
        if trace.kind == "scatter":
            implot.set_next_marker_style(
                _marker(trace.marker or "circle"), trace.marker_size, colour, trace.width, colour
            )
            implot.plot_scatter(trace.label, x, y)
            continue
        implot.set_next_line_style(colour, trace.width)
        if trace.marker:
            implot.set_next_marker_style(
                _marker(trace.marker), trace.marker_size, colour, 1.0, colour
            )
        if trace.kind == "stairs":
            implot.plot_stairs(trace.label, x, y)
        else:
            implot.plot_line(trace.label, x, y)


@contextlib.contextmanager
def plot(
    plot_id: str,
    size: tuple[float, float] | None = None,
    *,
    x_label: str | None = None,
    y_label: str | None = None,
    log_x: bool = False,
    log_y: bool = False,
    flags: int = 0,
    x_limits: tuple[float, float] | None = None,
    y_limits: tuple[float, float] | None = None,
    reset_limits: bool = False,
) -> Iterator[bool]:
    """One ``implot`` plot filling *size* (default: the space left); yields whether it is shown.

    *x_limits* / *y_limits* are applied the first time the plot is drawn, after which the user's
    zoom wins; *reset_limits* applies them again this frame (new data with a new extent).
    """
    from emtk import im, implot

    if size is None:
        size = im.get_content_region_avail()
    shown = implot.begin_plot(plot_id, (float(size[0]), float(size[1])), int(flags))
    try:
        if shown:
            implot.setup_axes(x_label or None, y_label or None)
            if log_x:
                implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            if log_y:
                implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            cond = implot.COND_ALWAYS if reset_limits else implot.COND_ONCE
            for axis, limits in ((implot.AXIS_X1, x_limits), (implot.AXIS_Y1, y_limits)):
                if limits is not None and limits[1] > limits[0]:
                    implot.setup_axis_limits(axis, float(limits[0]), float(limits[1]), cond)
        yield shown
    finally:
        if shown:
            implot.end_plot()


def colormap_colours(name: str, n: int = 32) -> list[tuple[int, int, int]]:
    """*n* RGB colours sampled from the emtk colormap *name* (matplotlib names: inferno, RdBu_r...).

    An unknown name gives the grey ramp rather than nothing drawn.
    """
    from emtk import colormaps

    try:
        table = np.asarray(colormaps.lookup_table(str(name), n), dtype=int)
    except (KeyError, ValueError):
        table = np.asarray(colormaps.lookup_table("gray", n), dtype=int)
    return [tuple(int(v) for v in row[:3]) for row in table]


def heatmap(
    label: str,
    data: Any,
    extent: tuple[float, float, float, float],
    *,
    levels: tuple[float, float] | None = None,
    colormap: str = "viridis",
) -> None:
    """Draw *data* (rows along y, row 0 at ``y0``) over ``extent = (x0, x1, y0, y1)``.

    Call between ``begin_plot`` and ``end_plot``. Cells are coloured through *colormap* between
    *levels* (default: the finite min and max); NaN cells are left empty.
    """
    from emtk import implot

    values = np.asarray(data, dtype=float)
    if values.ndim != 2 or not values.size:
        return
    if levels is None:
        finite = values[np.isfinite(values)]
        levels = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    lo, hi = float(levels[0]), float(levels[1])
    if hi <= lo:
        hi = lo + 1.0
    x0, x1, y0, y1 = (float(v) for v in extent)
    rows, cols = values.shape
    implot.push_colormap(colormap_colours(colormap))
    try:
        # implot puts row zero at the top; the data's row zero belongs at y0, the bottom.
        implot.plot_heatmap(
            label,
            np.ascontiguousarray(values[::-1]),
            rows,
            cols,
            lo,
            hi,
            None,
            (x0, y0),
            (x1, y1),
        )
    finally:
        implot.pop_colormap()
