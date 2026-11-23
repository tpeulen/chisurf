"""Draw the posterior's structure: what constrains what, and what is one measurement.

The render data comes from :mod:`chisurf.core.fitting.graphview`, which is
Qt-free and laid out already; this module is only paint. Three tabs, following
the vocabulary probabilistic-graphical-model tools settled on:

- **Structure** — parameters against the datasets that constrain them.
- **Dependence** — parameters alone, edges weighted by how much the pair
  constrains itself. A pair at ±1 is one measurement and a direction the data
  does not constrain. Weighted by ``|r|`` where only a covariance is available,
  and by mutual information measured from the draws where there are draws --
  the difference matters, because a pair lying on a curve has ``|r| ≈ 0`` and
  is drawn warm rather than not at all.
- **Junction tree** — the cliques an elimination order produces, and what they
  share.

Each view is drawn in immediate mode with ``emtk.implot`` (:mod:`.native`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import chisurf.core.fitting
from chisurf.core.fitting import graphview as gv
from chisurf.emtk.fit_pages.pages import emtk_notes as N
from chisurf.emtk.fit_pages.pages import native
from chisurf.emtk.fit_pages.pages.plotbase import Plot

#: Node marker by kind. Parameters are shaded by uncertainty on top of this, so
#: the entry for ``parameter`` is only the well-determined end of the ramp.
KIND_SYMBOL = {
    "parameter": "circle",
    "dataset": "square",
    "clique": "diamond",
    "separator": "down",
}


@dataclass
class Drawing:
    """One view as drawn: edges and nodes as traces, labels, and the frame around them."""

    title: str = ""
    traces: list = field(default_factory=list)
    #: ``(text, x, y, colour, anchor)``.
    labels: list = field(default_factory=list)
    x_limits: tuple | None = None
    y_limits: tuple | None = None


def _uncertainty_colour(value) -> str:
    """Return a hex colour for a normalised uncertainty in ``[0, 1]``.

    Pale blue-green where the data has pinned the parameter down, hot orange
    where it has not, so an unconstrained parameter is the thing the eye lands
    on first. ``None`` -- no error estimate at all -- is grey, which must not
    read as either end of the ramp.
    """
    if value is None:
        return "#808080"
    v = float(min(1.0, max(0.0, value)))
    # Teal (well determined) -> amber -> red (poorly determined).
    stops = ((0.0, (0x3C, 0xB4, 0xA0)), (0.5, (0xE0, 0xB8, 0x4C)), (1.0, (0xD9, 0x53, 0x4F)))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if v <= p1:
            t = 0.0 if p1 == p0 else (v - p0) / (p1 - p0)
            rgb = tuple(int(round(a + (b - a) * t)) for a, b in zip(c0, c1))
            return "#{:02x}{:02x}{:02x}".format(*rgb)
    return "#d9534f"


class PosteriorGraphPlot(Plot):
    """Tabbed structure / correlation / junction-tree views of the posterior."""

    name = "Posterior graph"

    def __init__(self, fit: chisurf.core.fitting.fit.Fit, **kwargs):
        """One panel and its notes per tab; they are filled on :meth:`update`."""
        super().__init__(fit)
        self.fit = fit
        self.tabs = N.Tabs(("Structure", "Dependence", "Junction tree"))
        #: What each tab draws, rebuilt on :meth:`update`.
        self.drawings: list[Drawing] = [Drawing() for _ in self.tabs.titles]
        self.notes: list[list[N.Line]] = [[] for _ in self.tabs.titles]
        self._reset = [False] * len(self.tabs.titles)
        self.panels = [
            native.Panel(
                lambda size, i=index: self._render(i, size),
                lambda i=index: native.trace_series(
                    t for t in self.drawings[i].traces if t.kind == "scatter"
                ),
            )
            for index in range(len(self.tabs.titles))
        ]
        self.panel_items = list(self.panels)

    def update(self, *args, **kwargs) -> None:
        """Rebuild all three views from the current fit."""
        super().update(*args, **kwargs)
        builders = (gv.structure_view, gv.correlation_view, gv.junction_tree_view)
        for index, build in enumerate(builders):
            try:
                view = build(self.fit)
            except Exception as e:
                self.drawings[index] = Drawing()
                self.notes[index] = [N.Line(f"could not build this view: {e}", N.MUTED)]
                continue
            self.drawings[index] = self._draw(view)
            self._reset[index] = True
            self.notes[index] = self._notes(view)
        self.request_redraw()

    def emtk_draw(self, box) -> None:
        """The tab bar, then the current view over its legend and findings."""
        for item in self.panel_items:
            item.box = None  # a hidden tab's panel must not answer a right click

        def body(index: int) -> None:
            N.panel_and_notes(f"posterior-{index}", self.panel_items[index], self.notes[index])

        self.tabs.draw("posterior-tabs", body)

    def _render(self, index: int, size) -> None:
        """Draw tab *index*: edges under nodes, labels on top, no axes."""
        drawing = self.drawings[index]
        reset, self._reset[index] = self._reset[index], False
        with native.plot(
            f"{drawing.title}##posterior-{index}",
            size,
            x_limits=drawing.x_limits,
            y_limits=drawing.y_limits,
            reset_limits=reset,
            axes=False,
        ) as shown:
            if not shown:
                return
            native.draw(drawing.traces)
            for text, x, y, colour, anchor in drawing.labels:
                native.text(text, x, y, colour, anchor)

    @staticmethod
    def _notes(view: gv.GraphView) -> list:
        """The legend and any findings, to go under the plot."""
        return [N.Line(view.legend, N.MUTED)] + [N.Line(f"\u26a0 {note}") for note in view.notes]

    @staticmethod
    def _draw(view: gv.GraphView) -> Drawing:
        """Lay one :class:`~chisurf.core.fitting.graphview.GraphView` out as a :class:`Drawing`."""
        drawing = Drawing(title=view.title)
        positions = {n.key: (n.x, n.y) for n in view.nodes}

        # Fit the frame to the content rather than assuming the full [-1, 1]
        # square: a junction tree is often a chain, which lays out as a line and
        # would otherwise be drawn hairline-thin across an empty square canvas.
        xs = [n.x for n in view.nodes] or [0.0]
        ys = [n.y for n in view.nodes] or [0.0]
        y_lo, y_hi = min(ys), max(ys)
        # A degenerate (one-dimensional) layout still needs a frame with height,
        # or every offset below gets multiplied by nothing.
        y_span = max(y_hi - y_lo, 0.5)
        y_lo, y_hi = y_lo - 0.22 * y_span, y_hi + 0.14 * y_span
        # Offsets must be a fraction of the *displayed* range, not a fixed
        # number of layout units. The aspect is deliberately not locked, so when
        # the y-range collapses a constant offset throws every label clean off
        # the node it names.
        label_drop = 0.055 * (y_hi - y_lo)
        x_centre = 0.5 * (min(xs) + max(xs))

        # Edges first, so nodes sit on top of them rather than under.
        for edge in view.edges:
            if edge.source not in positions or edge.target not in positions:
                continue
            x0, y0 = positions[edge.source]
            x1, y1 = positions[edge.target]
            weight = float(max(0.0, min(1.0, edge.weight)))
            if edge.kind == "correlation":
                width = 1.0 + 5.0 * weight
                shade = int(round(90 + 140 * weight))
                colour = f"#{shade:02x}{shade // 2:02x}{shade:02x}"
            elif edge.kind == "dependence":
                # Coupled, but not along a straight line. Drawn warm rather than
                # violet so it cannot be mistaken for an ordinary correlation:
                # the two call for different responses, and the whole point of
                # measuring it was that a correlation coefficient misses it.
                width = 1.0 + 5.0 * weight
                shade = int(round(110 + 120 * weight))
                colour = f"#{shade:02x}{shade // 2:02x}3a"
            elif edge.kind == "separator":
                width, colour = 2.0, "#7f9fbf"
            else:
                width, colour = 1.4, "#9a9a9a"
            edge_trace = native.Trace("##edge", colour=colour, width=width)
            edge_trace.set_data([x0, x1], [y0, y1])
            drawing.traces.append(edge_trace)
            if edge.label:
                # Offset perpendicular to the edge, or the text sits on the line
                # it describes and neither can be read.
                dx, dy = x1 - x0, y1 - y0
                length = math.hypot(dx, dy) or 1.0
                nx_, ny_ = -dy / length, dx / length
                # The normal flips with the edge's direction, which would put
                # two labels for the same separator on opposite sides of the
                # same chain. Always offset upwards.
                if ny_ < 0.0:
                    nx_, ny_ = -nx_, -ny_
                # Off-centre, not at the midpoint: two edges that cross do so
                # near their midpoints, so midpoint labels land on top of each
                # other exactly where the picture is already busiest.
                t = 0.36
                # A centred label beside a *vertical* edge overlaps it however
                # far it is pushed sideways, because half its own width comes
                # straight back. Anchoring it on the side facing the line makes
                # it grow away from the line instead, whatever it says.
                if abs(nx_) > abs(ny_):
                    # ...and it must grow *inwards*. A label pushed away from a
                    # near-vertical edge at the edge of the frame runs straight
                    # off it, so the side is chosen by where the room is.
                    if 0.5 * (x0 + x1) > x_centre:
                        nx_ = -abs(nx_)
                    else:
                        nx_ = abs(nx_)
                    anchor = (0.0, 0.5) if nx_ > 0.0 else (1.0, 0.5)
                else:
                    anchor = (0.5, 0.5)
                drawing.labels.append(
                    (
                        edge.label,
                        x0 + t * dx + 0.4 * label_drop * nx_,
                        y0 + t * dy + label_drop * ny_,
                        "#b0b0b0",
                        anchor,
                    )
                )

        # Nodes, grouped by (symbol, colour) so each marker style is one call.
        grouped: dict = {}
        for node in view.nodes:
            symbol = KIND_SYMBOL.get(node.kind, "circle")
            colour = _uncertainty_colour(node.value) if node.kind == "parameter" else "#5a7fa8"
            grouped.setdefault((symbol, colour, node.size), []).append(node)
        for (symbol, colour, size), members in grouped.items():
            # A node's size is its diameter; an implot marker's is its radius.
            nodes = native.Trace(
                "##nodes",
                colour=colour,
                kind="scatter",
                marker=symbol,
                marker_size=8.0 * float(size),
                width=1.0,
                edge="#202020",
            )
            nodes.set_data([n.x for n in members], [n.y for n in members])
            drawing.traces.append(nodes)

        for node in view.nodes:
            # Below the marker, so a label never sits on the node it names.
            drawing.labels.append((node.label, node.x, node.y - label_drop, "#e8e8e8", (0.5, 0.0)))

        x_span = max(max(xs) - min(xs), 0.5)
        drawing.x_limits = (min(xs) - 0.14 * x_span, max(xs) + 0.14 * x_span)
        drawing.y_limits = (y_lo, y_hi)
        return drawing
