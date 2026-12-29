"""What a fit-window page draws with ``emtk.implot``: plain traces, drawn in immediate mode.

A page keeps its data as :class:`Trace` records (numpy arrays plus a style) and draws them in
``emtk_draw(box)`` inside one :func:`plot` block -- no retained plot objects, no backend between
the page and ``emtk.implot``.

Example::

    def emtk_draw(self, box):
        with native.plot("##lcurve", x_label="rho", y_label="eta", log_x=True) as shown:
            if shown:
                native.draw(self.traces)

A plot the fit window's right-click menu should offer (export as CSV or image, auto-range, the
page's own entries) is drawn through a :class:`Panel`, listed in the page's ``panel_items``.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

import numpy as np

from chisurf.emtk.plot_ink import readable

__all__ = [
    "Panel",
    "Trace",
    "colormap_colours",
    "draw",
    "grid",
    "heatmap",
    "marker",
    "plot",
    "quality_box",
    "rgba",
    "text",
]

#: Dash patterns by name, as ``(on, off)`` pixels.
DASHES = {"dash": (6.0, 4.0), "dot": (1.5, 3.0), "dashdot": (6.0, 3.0)}


#: One-letter colour names, as the plot option dicts in model view specs spell them.
COLOUR_LETTERS = {
    "r": (255, 0, 0),
    "g": (0, 255, 0),
    "b": (0, 0, 255),
    "c": (0, 255, 255),
    "m": (255, 0, 255),
    "y": (255, 255, 0),
    "k": (0, 0, 0),
    "w": (255, 255, 255),
}

#: Marker names of the plot option dicts (``"o"``, ``"t"``...) as :class:`Trace` markers.
SYMBOLS = {
    "o": "circle",
    "s": "square",
    "d": "diamond",
    "t": "down",
    "t1": "up",
    "t2": "right",
    "t3": "left",
    "^": "up",
    "v": "down",
    "<": "left",
    ">": "right",
    "x": "cross",
    "+": "plus",
    "star": "asterisk",
    "p": "circle",
    "h": "circle",
}


def marker(symbol: Any) -> str | None:
    """A plot-option symbol (``"o"``, ``"t"``, ``"None"``) as a :class:`Trace` marker name."""
    if symbol is None or str(symbol) in ("", "None"):
        return None
    return SYMBOLS.get(str(symbol), "circle")


def rgba(colour: Any) -> tuple[int, int, int, int] | None:
    """*colour* as RGBA 0..255: ``#rrggbb[aa]``, a :data:`COLOUR_LETTERS` letter, an RGB(A)
    tuple (0..255, or 0..1 floats), or ``None``."""
    if colour is None:
        return None
    if isinstance(colour, str):
        if colour in COLOUR_LETTERS:
            return (*COLOUR_LETTERS[colour], 255)
        text = colour.lstrip("#")
        if len(text) in (6, 8):
            values = [int(text[i : i + 2], 16) for i in range(0, len(text), 2)]
            return (values[0], values[1], values[2], values[3] if len(values) == 4 else 255)
        return None
    floats = [float(v) for v in colour]
    if floats and all(isinstance(v, float) for v in colour) and max(floats) <= 1.0:
        floats = [v * 255.0 for v in floats]  # 0..1 floats
    values = [int(round(v)) for v in floats]
    return (values[0], values[1], values[2], values[3] if len(values) == 4 else 255)


@dataclass
class Trace:
    """One item of a plot: a line, a scatter, stairs or a band.

    ``kind`` is ``"line"``, ``"scatter"``, ``"stairs"`` (``y[i]`` from ``x[i]`` to ``x[i+1]``),
    ``"stems"`` (a stick from zero to each point), ``"shaded"`` (between ``y`` and ``y2``), or
    ``"hline"`` / ``"vline"``: lines across the whole plot at the values in ``y`` / ``x``.
    ``fill`` shades a line or stairs down to zero in that colour (its alpha, or :attr:`alpha`). ``marker`` is an ``implot.MARKER_*`` name (``"circle"``, ``"cross"``...) or ``None``;
    ``edge`` is a marker's outline colour (default: ``colour``). ``dash`` is a :data:`DASHES`
    name or ``(on, off)`` pixels. A label starting ``##`` is not listed in the legend.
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
    dash: Any = None
    edge: Any = None
    fill: Any = None
    #: Scales the colour's alpha (a dimmed curve of a fit group).
    opacity: float = 1.0
    #: A marker's fill when it differs from ``colour``.
    marker_fill: Any = None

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


def _seen(colour: Any) -> tuple[int, int, int, int] | None:
    """:func:`rgba` of a curve, moved where the theme's plot would hide it (:mod:`chisurf.emtk.plot_ink`)."""
    found = rgba(colour)
    return None if found is None else readable(found)


def _dash(dash: Any) -> tuple[float, float] | None:
    """A :data:`DASHES` name or ``(on, off)`` pixels as ``(on, off)``; ``None`` is solid."""
    return DASHES.get(dash) if isinstance(dash, str) else dash


def draw(traces: Iterable[Trace]) -> None:
    """Draw *traces* into the current plot (between ``begin_plot`` and ``end_plot``)."""
    from emtk import implot

    for trace in traces:
        x, y = trace.get_data()
        colour = _seen(trace.colour)
        if colour is not None and trace.opacity < 1.0:
            colour = (*colour[:3], int(round(colour[3] * max(0.0, float(trace.opacity)))))
        if trace.kind in ("hline", "vline"):
            values = y if trace.kind == "hline" else x
            if trace.visible and values.size:
                implot.set_next_line_style(colour, trace.width, _dash(trace.dash))
                flags = implot.INF_LINES_FLAGS_HORIZONTAL if trace.kind == "hline" else 0
                implot.plot_inf_lines(trace.label, values, flags=flags)
            continue
        if not trace.visible or x.size == 0 or x.size != y.size:
            continue
        if trace.kind == "shaded":
            y2 = np.asarray(trace.y2 if trace.y2 is not None else np.zeros_like(y), dtype=float)
            implot.set_next_fill_style(colour, trace.alpha)
            implot.plot_shaded(trace.label, x, y, y2)
            continue
        marker_fill = _seen(trace.marker_fill) if trace.marker_fill is not None else colour
        if trace.kind == "scatter":
            edge = _seen(trace.edge) if trace.edge is not None else colour
            implot.set_next_marker_style(
                _marker(trace.marker or "circle"), trace.marker_size, marker_fill, trace.width, edge
            )
            implot.plot_scatter(trace.label, x, y)
            continue
        fill = rgba(trace.fill) if trace.kind in ("line", "stairs") else None
        if fill is not None:
            alpha = fill[3] / 255.0 if fill[3] < 255 else trace.alpha
            implot.set_next_fill_style((*fill[:3], 255), alpha)
            if trace.kind == "stairs":
                implot.plot_stairs(f"##{trace.label}-fill", x, y, flags=implot.STAIRS_FLAGS_SHADED)
            else:
                implot.plot_shaded(f"##{trace.label}-fill", x, y, np.zeros_like(y))
        implot.set_next_line_style(colour, trace.width, _dash(trace.dash))
        if trace.marker:
            implot.set_next_marker_style(
                _marker(trace.marker), trace.marker_size, marker_fill, 1.0, colour
            )
        if trace.kind == "stairs":
            implot.plot_stairs(trace.label, x, y)
        elif trace.kind == "stems":
            implot.plot_stems(trace.label, x, y)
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
    axes: bool = True,
    grid: bool = True,
    x_link: list | None = None,
    x_ticks: bool = True,
    grid_alpha: float | None = None,
    panel: Panel | None = None,
) -> Iterator[bool]:
    """One ``implot`` plot filling *size* (default: the space left); yields whether it is shown.

    The part of *plot_id* before ``##`` is the title. ``axes=False`` hides the axes (ticks,
    labels and grid: a diagram, not a graph); ``grid=False`` keeps the axes but drops the grid.
    *x_link* (a ``[lo, hi]`` list shared by several plots) ties their x axes together: zooming
    one zooms all, and writing the list moves them all. ``x_ticks=False`` drops the x tick
    labels (a strip above a plot that carries them). *grid_alpha* (0..1, the plot settings'
    grid opacity) scales the theme's gridlines: ``0.3`` is the theme, ``1`` solid.

    *x_limits* / *y_limits* are applied the first time the plot is drawn, after which the user's
    zoom wins; *reset_limits* applies them again this frame (new data with a new extent).
    *panel* (default: the :class:`Panel` being drawn, if any) learns where the plot is and
    carries out an *Auto-range* asked for from its menu.
    """
    from emtk import im, implot

    panel = panel if panel is not None else _drawing
    if size is None:
        size = im.get_content_region_avail()
    if panel is not None and panel._fit_next:
        panel._fit_next = False
        reset_limits = False
        implot.set_next_axes_to_fit()
    scale = text_scale()
    if scale != 1.0:
        im.push_font_scale(scale)
    pushed = 0
    if grid_alpha is not None and grid:
        from chisurf.core.plotting import appearance

        base = implot.get_style_color_u32(implot.COL_AXIS_GRID)
        strength = appearance.grid_strength(grid_alpha)
        implot.push_style_color(
            implot.COL_AXIS_GRID, (*base[:3], int(min(255.0, base[3] * strength)))
        )
        pushed = 1
    shown = implot.begin_plot(plot_id, (float(size[0]), float(size[1])), int(flags))
    try:
        if shown:
            axis_flags = 0 if grid else implot.AXIS_FLAGS_NO_GRID_LINES
            if not axes:
                axis_flags |= implot.AXIS_FLAGS_NO_DECORATIONS
            x_flags = axis_flags if x_ticks else axis_flags | implot.AXIS_FLAGS_NO_TICK_LABELS
            implot.setup_axes(x_label or None, y_label or None, x_flags, axis_flags)
            if x_link is not None:
                implot.setup_axis_links(implot.AXIS_X1, x_link)
            if log_x:
                implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            if log_y:
                implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            cond = implot.COND_ALWAYS if reset_limits else implot.COND_ONCE
            for axis, limits in ((implot.AXIS_X1, x_limits), (implot.AXIS_Y1, y_limits)):
                if limits is not None and limits[1] > limits[0]:
                    implot.setup_axis_limits(axis, float(limits[0]), float(limits[1]), cond)
            if panel is not None:
                # Last: asking where the plot is ends its setup, and a limit set after that
                # is ignored -- the axes would follow the data instead.
                panel.box = (*implot.get_plot_pos(), *implot.get_plot_size())
        yield shown
    finally:
        if shown:
            implot.end_plot()
        if pushed:
            implot.pop_style_color(pushed)
        if scale != 1.0:
            im.pop_font_scale()


def text(
    label: str,
    x: float,
    y: float,
    colour: Any = None,
    anchor: tuple[float, float] = (0.5, 0.5),
) -> None:
    """Write *label* at the plot point ``(x, y)``; *anchor* is the point of the text placed
    there, ``(0, 0)`` its top left and ``(1, 1)`` its bottom right."""
    from emtk import im, implot

    w, h = im.calc_text_size(label)
    offset = ((0.5 - anchor[0]) * w, (0.5 - anchor[1]) * h)
    colour = rgba(colour)
    if colour is not None:
        implot.push_style_color(implot.COL_INLAY_TEXT, colour)
    try:
        implot.plot_text(label, float(x), float(y), offset)
    finally:
        if colour is not None:
            implot.pop_style_color()


def quality_box(
    text: str,
    state: dict,
    key: int = 0,
    *,
    corner: tuple[float, float] = (-8.0, 8.0),
    themed: bool = False,
) -> None:
    """The fit-quality box (chi2, Durbin-Watson), pinned to a corner of the plot area until
    dragged; *state* (page state) remembers where it was put.

    Yellow on translucent blue, or with ``themed`` in the legend's colours. *corner* is where
    it starts (:func:`emtk.implot.drag_text` offsets: negative counts from the right/bottom).
    Call between ``begin_plot`` and ``end_plot``.
    """
    from emtk import implot

    if not text:
        return
    if themed:
        colours = (
            implot.get_style_color_u32(implot.COL_LEGEND_BG),
            implot.get_style_color_u32(implot.COL_LEGEND_TEXT),
        )
    else:
        colours = ((0, 0, 255, 100), (255, 255, 0, 255))
    moved = implot.drag_text(key, text, state.get("offset", corner), *colours)
    if moved.modified:
        state["offset"] = moved.offset


def text_scale() -> float:
    """Factor on a plot's text: the plot font size (*Settings ▸ Plots*) over the interface's.

    ``1.0`` while the setting is ``0`` (follow the interface font) or cannot be read. Read
    every frame, so a change reaches the open plots.
    """
    try:
        from emtk import fonts

        from chisurf.core.plotting.appearance import font_size

        size = font_size()
        if size <= 0:
            return 1.0
        base = float(fonts.role_size_pt("ui"))
        return size / base if base > 0.0 else 1.0
    except Exception:  # noqa: BLE001 - an unreadable setting draws at the interface size
        return 1.0


#: The :class:`Panel` whose :meth:`Panel.draw` is running (what :func:`plot` reports to).
_drawing: Panel | None = None


class Panel:
    """One plot as the fit window's right-click menu sees it.

    The menu (:mod:`chisurf.emtk.fit_pages.surface`) finds the panel under the pointer through
    the page's ``panel_items`` and offers *Export data as CSV*, *Export image*, *Auto-range* and
    the panel's ``menu`` entries.

    Parameters
    ----------
    render : callable
        ``render(size)`` draws the plot (one :func:`plot` block) into the current window.
    series : callable, optional
        ``series()`` -> iterable of ``(name, x, y)`` (two columns) or ``(name, values)``
        (one) for the CSV; default: no columns.
    menu : sequence of (str, callable), optional
        The page's own menu entries.
    """

    canvas = None

    def __init__(self, render, series=None, menu=()) -> None:
        self.render = render
        self.series = series
        self._extra_menu_actions = list(menu)
        #: Where the plot area was drawn last frame, ``(x, y, w, h)``; ``None``: not shown.
        self.box: tuple[float, float, float, float] | None = None
        #: The size the whole plot (axes and title included) was last drawn at.
        self.frame_size: tuple[float, float] | None = None
        self._fit_next = False

    @property
    def plot(self) -> Panel:
        """What the menu acts on: the panel itself."""
        return self

    def draw(self, size: tuple[float, float] | None = None) -> None:
        """Draw the plot at *size* (default: the space left)."""
        global _drawing
        from emtk import im

        if size is None:
            size = im.get_content_region_avail()
        previous, _drawing = _drawing, self
        self.box = None
        self.frame_size = (float(size[0]), float(size[1]))
        try:
            self.render((float(size[0]), float(size[1])))
        finally:
            _drawing = previous

    def contains(self, px: float, py: float) -> bool:
        """Whether a point is inside the plot as last drawn."""
        if self.box is None:
            return False
        x, y, w, h = self.box
        return x <= px < x + w and y <= py < y + h

    def autoscale(self, **_kwargs) -> Panel:
        """Fit the axes to the data on the next frame."""
        self._fit_next = True
        return self

    def add_menu_action(self, label: str, callback) -> None:
        """Offer *callback* as *label* in the right-click menu."""
        self._extra_menu_actions.append((label, callback))

    def export_csv(self, path: str) -> None:
        """Write every series as ``<name> x`` / ``<name> y`` columns, padded with blanks."""
        import csv

        columns: list[tuple[str, np.ndarray]] = []
        for item in self.series() if self.series is not None else ():
            if len(item) == 2:
                columns.append((str(item[0]), np.asarray(item[1]).ravel()))
                continue
            name, x, y = item
            columns.append((f"{name} x", np.asarray(x).ravel()))
            columns.append((f"{name} y", np.asarray(y).ravel()))
        rows = max((c.size for _, c in columns), default=0)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow([header for header, _ in columns])
            for i in range(rows):
                writer.writerow([c[i] if i < c.size else "" for _, c in columns])

    def export_size(self) -> tuple[int, int]:
        """The size the plot is shown at (a default when it has not been drawn)."""
        if self.frame_size is None:
            return 700, 420
        return max(int(self.frame_size[0]), 200), max(int(self.frame_size[1]), 120)

    def export_image(self, path: str, *, width: int | None = None) -> None:
        """Save the plot as an image drawn on emtk's CPU rasteriser; the suffix picks the format.

        Raises
        ------
        OSError
            When the file could not be written.
        """
        from emtk import im
        from emtk.app import ImApp
        from emtk.flags import StyleVar, WindowFlags
        from emtk.pil_painter import PilPainter
        from emtk.scaled_painter import ScaledPainter

        w, h = self.export_size()
        box, frame_size = self.box, self.frame_size

        def gui() -> None:
            im.push_style_var(StyleVar.WINDOW_PADDING, (0.0, 0.0))
            im.push_style_var(StyleVar.WINDOW_BORDER_SIZE, 0.0)
            im.begin("##export", (0.0, 0.0, float(w), float(h)), WindowFlags.NO_DECORATION)
            self.draw((float(w), float(h)))
            im.end()
            im.pop_style_var(2)

        app = ImApp(gui)
        scale = float(width) / max(w, 1) if width else 1.0
        painter: Any = None
        try:
            for _ in range(3):  # the first frames settle the layout and the axes' fit
                painter = PilPainter(max(int(w * scale), 1), max(int(h * scale), 1))
                target = painter if scale == 1.0 else ScaledPainter(painter, scale)
                app.draw(target, 0.0, 0.0, float(w), float(h))
        finally:
            self.box, self.frame_size = box, frame_size
        frame = painter.frame
        if str(path).lower().endswith((".jpg", ".jpeg", ".bmp")):
            frame = frame.convert("RGB")
        frame.save(str(path))


def grid(key: str, panels: list[Panel], split: dict, gap: float = 8.0) -> None:
    """Draw *panels* two to a row, filling the space left, with draggable dividers.

    *split* is page state the dividers write into (``"rows"``: the rows' weights, ``"col<r>"``: the
    left panel's share of row *r*), so a divider the user moved stays where it was.
    """
    from emtk import im
    from emtk.flags import Axis

    if not panels:
        return
    width, height = im.get_content_region_avail()
    rows = [panels[k : k + 2] for k in range(0, len(panels), 2)]
    weights = split.get("rows")
    if not weights or len(weights) != len(rows):
        weights = split["rows"] = [1.0] * len(rows)
    usable_h = max(height - gap * (len(rows) - 1), 60.0 * len(rows))
    total = sum(weights)
    heights = [usable_h * w / total for w in weights]
    for r, row in enumerate(rows):
        h = heights[r]
        if len(row) == 1:
            row[0].draw((width, h))
        else:
            usable_w = max(width - gap, 160.0)
            w0 = usable_w * float(split.get(f"col{r}", 0.5))
            row[0].draw((w0, h))
            im.same_line(0.0, 0.0)
            moved, w0, w1 = im.splitter(
                f"##{key}-col{r}", Axis.X, gap, h, w0, usable_w - w0, 80.0, 80.0
            )
            if moved:
                split[f"col{r}"] = w0 / usable_w
            im.same_line(0.0, 0.0)
            row[1].draw((w1, h))
        if r < len(rows) - 1:
            moved, a, b = im.splitter(
                f"##{key}-row{r}", Axis.Y, gap, width, heights[r], heights[r + 1], 60.0, 60.0
            )
            if moved:
                weights[r], weights[r + 1] = a / usable_h * total, b / usable_h * total
                heights[r + 1] = b


def _bar(key: str, width: float, above: float, below: float) -> tuple[bool, float, float]:
    """The grip between two stacked panels, as high as the theme's gap between docks. Its line shows
    under the pointer only: the panels share their x axis and read as one."""
    from emtk import im
    from emtk.flags import Axis

    x, y = im.get_cursor_screen_pos()
    height = bar_height()
    moved, above, below = im.splitter_behavior(
        (x, y, width, height), im.get_id(key), Axis.Y, above, below, hover_extend=height
    )
    held = im.is_item_active()
    if held or im.is_item_hovered():
        colour = im.Col.SEPARATOR_ACTIVE if held else im.Col.SEPARATOR_HOVERED
        im.get_window_draw_list().add_rect_filled(
            (x, y), (x + width, y + height), im.get_style().color(colour)
        )
    im.dummy((width, height))
    return moved, above, below


def bar_height() -> float:
    """The height of the grip between two stacked panels: the theme's gap between docks."""
    from emtk import style

    return max(float(style.METRICS["dock_gap"]), 2.0)


def stack(key: str, panels: list, weights: list, state: dict) -> None:
    """Draw *panels* top to bottom, sharing the space left by *weights*, with draggable bars.

    *state* is page state: ``"weights"`` (as dragged) and ``"user_sized"`` (once a bar was
    moved). A panel dragged below :data:`COLLAPSED` pixels is folded away -- its bar stays, so
    it can be dragged back. The plots of all panels begin and end at the same x, however wide
    the numbers beside their y axes are.
    """
    from emtk import im, implot

    weights_now = state.get("weights")
    if not weights_now or len(weights_now) != len(panels):
        weights_now = state["weights"] = [float(w) for w in weights]
    width, height = im.get_content_region_avail()
    usable = max(height - bar_height() * (len(panels) - 1), 1.0)
    total = sum(weights_now) or 1.0
    heights = [usable * w / total for w in weights_now]
    # The panels stand as close as the grip allows: neither rows nor plots add room above and below.
    x, y = im.get_cursor_screen_pos()
    implot.push_style_var(implot.STYLE_VAR_PLOT_PADDING, (implot.get_style().plot_padding[0], 1.0))
    aligned = implot.begin_aligned_plots(f"##{key}-aligned")
    for index, panel in enumerate(panels):
        h = heights[index]
        im.set_cursor_screen_pos((x, y))
        if h >= COLLAPSED:
            panel.draw((width, h))
        else:
            panel.box = None  # folded away: it answers no click
            im.dummy((width, max(h, 0.0)))
        if index < len(panels) - 1:
            im.set_cursor_screen_pos((x, y + h))
            y += h + bar_height()
            moved, a, b = _bar(f"##{key}-bar{index}", width, h, heights[index + 1])
            if moved:
                weights_now[index] = a / usable * total
                weights_now[index + 1] = b / usable * total
                heights[index + 1] = b
                state["user_sized"] = True
    if aligned:
        implot.end_aligned_plots()
    implot.pop_style_var()


#: A stacked panel shorter than this (pixels) is folded away.
COLLAPSED = 24.0


def view() -> dict:
    """The current plot's ``{"x": [lo, hi] | None, "y": ...}``: ``None`` for an axis still
    following its data, the limits for one the user zoomed or panned.

    Call between ``begin_plot`` and ``end_plot``.
    """
    from emtk import implot

    limits = implot.get_plot_limits()
    plot = implot.gp.current_plot
    out: dict = {}
    for name, axis, lo, hi in (
        ("x", implot.AXIS_X1, limits.x_min, limits.x_max),
        ("y", implot.AXIS_Y1, limits.y_min, limits.y_max),
    ):
        follows = bool(getattr(plot.axes[axis], "follow", True)) if plot is not None else True
        out[name] = None if follows else [float(lo), float(hi)]
    return out


def trace_series(traces: Iterable[Trace]):
    """``(name, x, y)`` of every trace with data, for :class:`Panel` ``series``."""
    return [
        (t.label.split("##")[0] or t.label, *t.get_data()) for t in traces if t.get_data()[0].size
    ]


def heatmap_cells(data: Any, extent: tuple[float, float, float, float], names=("x", "y")):
    """One row per cell of *data* (rows along y): its centre and value, for the CSV."""
    values = np.asarray(data, dtype=float)
    if values.ndim != 2 or not values.size:
        return []
    rows, cols = values.shape
    x0, x1, y0, y1 = extent
    xs = x0 + (np.arange(cols) + 0.5) * (x1 - x0) / cols
    ys = y0 + (np.arange(rows) + 0.5) * (y1 - y0) / rows
    gx, gy = np.meshgrid(xs, ys)
    return [(names[0], gx), (names[1], gy), ("value", values)]


def colormap_colours(name: str, n: int = 32) -> list[tuple[int, int, int]]:
    """*n* RGB colours sampled from the emtk colormap *name* (matplotlib names: inferno, RdBu_r...).

    An unknown name gives the grey ramp rather than nothing drawn.
    """
    from emtk import colormaps

    try:
        table = np.asarray(colormaps.lookup_table(str(name), n), dtype=int)
    except (KeyError, ValueError):
        table = np.asarray(colormaps.lookup_table("gray", n), dtype=int)
    return [(int(row[0]), int(row[1]), int(row[2])) for row in table]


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
