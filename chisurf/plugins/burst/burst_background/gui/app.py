"""The Burst Background Estimation tool, drawn with emtk.

An immediate-mode emtk application (:class:`BurstBackgroundApp`) over
:class:`~.view_model.BackgroundViewModel`:
- Docking & Draggable Windows: All panels (Parameters, Inter-photon Time,
  Background Rate, Results Table) are dockable, draggable, resizable and floatable.
- Interactive Region Dropping & Dragging:
  - On the Inter-photon Time distribution plot, an interactive shaded fit-window region
    (:func:`implot.drag_rect`) and axis tags (:func:`implot.tag_x`) allow dragging
    `fit_from_ms` and `fit_to_ms` directly on the plot.
  - Drop targets allow dropping region presets directly onto the plot.
- Rate Bars & Results: Per-detector background rate bar chart with custom colors and
  results summary table.

Runs toolkit-free in a desktop window (:mod:`emtk.native`), or in a WebGPU browser page (:mod:`emtk.web`).
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.i18n import tr
from emtk.im_core import get_current_context
from emtk.view_form import FormState, draw_sections

from chisurf.core.support.messages import error_line
from chisurf.plugins.emtk_layout import button_row, shorten_middle, tool_header, window_size

from ..view_model import BackgroundViewModel

if TYPE_CHECKING:
    from .controller import BackgroundController

__all__ = ["BurstBackgroundApp", "BurstBackgroundGui", "WINDOW_BG"]

logger = logging.getLogger(__name__)

WINDOW_BG = (30, 32, 38, 255)
ACCENT_BLUE = (31, 119, 180, 255)
ACCENT_GRAY = (158, 158, 158, 255)
ACCENT_RED = (214, 39, 40, 255)
#: The fit region: a blue wash and rim, visible on the dark and the light plot (emtk.theme).
REGION_FILL = (46, 117, 182, 50)
REGION_BORDER = (90, 160, 240, 255)


def _hex_to_rgba(col: Any, alpha: int = 255) -> tuple[int, int, int, int]:
    if isinstance(col, (tuple, list)):
        return int(col[0]), int(col[1]), int(col[2]), int(col[3] if len(col) > 3 else alpha)
    c = str(col).lstrip("#")
    if len(c) == 6:
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha
    return (100, 150, 240, alpha)


#: The fit window and histogram controls as spin fields (typed + arrows + Enter);
#: the ``call`` hooks keep the from/to pair increasing and refit.
BACKGROUND_SECTIONS = [
    {
        "type": "value",
        "attr": "fit_from_ms",
        "label": "Fit from (ms):",
        "kind": "float",
        "style": "spin",
        "minimum": 0.0,
        "decimals": 3,
        "call": "on_fit_from_edited",
        "suffix": " ms",
        "description": "Lower edge of the inter-photon-time tail window (in ms) fitted as background.",
    },
    {
        "type": "value",
        "attr": "fit_to_ms",
        "label": "Fit to (ms):",
        "kind": "float",
        "style": "spin",
        "minimum": 0.0,
        "decimals": 3,
        "call": "on_fit_to_edited",
        "suffix": " ms",
        "description": "Upper edge of the inter-photon-time tail window (in ms) fitted as background.",
    },
    {
        "type": "value",
        "attr": "binsize_ms",
        "label": "Bin width (ms):",
        "kind": "float",
        "style": "spin",
        "minimum": 0.001,
        "decimals": 3,
        "call": "on_binsize_edited",
        "suffix": " ms",
        "description": "Histogram bin width of the inter-photon-time distribution in milliseconds.",
    },
    {
        "type": "value",
        "attr": "min_counts",
        "label": "Min counts / bin:",
        "kind": "int",
        "style": "spin",
        "minimum": 0,
        "maximum": 1000,
        "call": "on_min_counts_edited",
        "description": "Bins with fewer counts than this are ignored when fitting the tail.",
    },
]


class BurstBackgroundGui:
    """Immediate-mode GUI logic and rendering for Burst Background Estimation."""

    def __init__(
        self,
        model: BackgroundViewModel | None = None,
        on_estimate: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        self.model = model if model is not None else BackgroundViewModel()
        self.controller: BackgroundController | None = None
        self.on_remember: Callable[[str, tuple[float, float, float, float] | None], None] | None = (
            None
        )
        self.on_estimate = on_estimate
        self.on_guide = on_guide
        self.on_help = on_help
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.on_used: Callable[[str], None] | None = None
        self._dragging_window = False

        from pathlib import Path

        from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget

        help_resource = Path(__file__).parent / "help.md"
        guide_resource = Path(__file__).parent / "guide.json"
        self.help_window = EmTkHelpWindow(
            title="Burst Background Estimation — Help & Reference",
            resource=help_resource,
            owner=self.model,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=guide_resource,
            get_target_rect=lambda k: self.item_rects.get(k),
            owner=self.model,
            wait_for_controls=True,
        )
        self.on_used = self.tour.notify_used  # the Run step waits for Estimate

        self.model.add_observer(self._on_model_event)
        #: The spin fields of the fit window (view-form: typed + arrows + Enter).
        self.param_form = FormState(on_used=self.track)

        from emtk.docking import DockManager, Region, Split

        self.docks = DockManager(
            Split("h", 0.4, Region("controls"), Split("v", 0.6, Region("plot"), Region("results"))),
            name="burst_background",
        )
        self.docks.add_window(
            "controls", "Fit parameters", lambda box: self._draw_parameters(), dock="controls"
        )
        self.docks.add_window(
            "plot", "Inter-photon time", lambda box: self._draw_iht_plot(), dock="plot"
        )
        self.docks.add_window(
            "results", "Rates & results", lambda box: self._draw_rates_and_results(), dock="results"
        )
        self.docks.add_window("channels", "Detector setup", self._draw_channels, dock="controls")

    def remember(self, name: str, rect: tuple[float, float, float, float] | None = None) -> None:
        """Record a control locally or through the native host's existing callback."""
        if self.on_remember is not None:
            self.on_remember(name, rect)
            return
        bounds = rect if rect is not None else im.get_item_rect()
        if bounds is not None:
            self.item_rects[name] = tuple(bounds)

    def _draw_channels(self, box):
        controller = self.controller
        if controller is not None:
            im.begin_disabled(controller.running)
            controller.channel_definition.draw()
            im.end_disabled()
        else:
            im.text_wrapped(tr("Detector settings are supplied by the embedding host."))

    def start_guide(self) -> None:
        """Start the in-EMTK guided tour."""
        self.tour.start()

    def show_help(self) -> None:
        """Show the in-EMTK help window."""
        self.help_window.show()

    def _on_model_event(self, event: str) -> None:
        pass

    def track(self, name: str) -> None:
        """Record usage of a named control."""
        if callable(self.on_used):
            self.on_used(name)

    def draw(self, w: float, h: float) -> None:
        self.docks.draw((0.0, 0.0, float(w), float(h)))

        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, float(w), float(h)))

        if self.tour.active:
            self.tour.draw(float(w), float(h))

    def _draw_parameters(self) -> None:
        tool_header(self)
        if self.controller is not None:
            self.controller.draw_inputs(remember=self.remember, track=self.track)
        im.begin_disabled(self.controller is not None and self.controller.running)
        im.text_colored(ACCENT_BLUE, tr("Fit Settings"))

        # Fit from / to (ms): spin fields -- typed or stepped, commits on Enter
        draw_sections(BACKGROUND_SECTIONS, self.model, self.param_form)
        self.item_rects.update(self.param_form.rects)

        im.spacing()
        im.separator()
        im.spacing()

        im.end_disabled()

        # Actions: one row, the run first, Stop beside it
        running = self.controller is not None and self.controller.running
        missing = (
            ""
            if self.model.files
            else tr("Needs photon files: select them in the Input section and press Use selected.")
        )
        pressed = button_row(
            [
                {
                    "label": "Estimate Background",
                    "key": "toolAction_run",
                    "keys": ("bg_run",),
                    "enabled": not missing and not running,
                    "role": "primary",
                    "tip": missing
                    or tr(
                        "Fit the tail of the inter-photon-time distribution to get the per-detector background rates."
                    ),
                },
                {
                    "label": "Stop computation",
                    "key": "Stop",
                    "enabled": running,
                    "tip": tr("Cancel at the next file boundary and retain the previous results.")
                    if running
                    else tr("Nothing is running; a computation in progress can be stopped here."),
                },
            ],
            remember=self.remember,
        )
        if pressed == "toolAction_run":
            self.track("toolAction_run")
            self.track("bg_run")
            if callable(self.on_estimate):
                self.on_estimate()
            else:
                try:
                    self.model.estimate()
                except Exception as exc:
                    self.model.status = error_line(exc)
        elif pressed == "Stop" and self.controller is not None:
            self.controller.stop()

        im.spacing()
        im.text_colored(ACCENT_GRAY, f"Files loaded: {len(self.model.files)}")
        im.spacing()
        im.text_wrapped(self.model.status)

    def _draw_iht_plot(self) -> None:
        avail_w, avail_h = im.get_content_region_avail()
        origin = im.get_cursor_screen_pos()
        plot_w = max(avail_w, 150.0)
        plot_h = max(avail_h - 10.0, 150.0)

        series = self.model.iht_series()
        if not series:
            im.text_wrapped(
                tr(
                    "No result yet. Pick photon streams on the left, then press Estimate Background."
                )
            )
            return

        if implot.begin_plot("Inter-photon Time Distribution##iht_plot", (plot_w, plot_h)):
            implot.setup_axes("Inter-photon time (ms)", "Counts")
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)

            all_y = []
            for i, s in enumerate(series):
                x = np.asarray(s.get("x", []), dtype=float)
                y = np.asarray(s.get("y", []), dtype=float)
                if len(x) == 0 or len(y) == 0:
                    continue
                all_y.append(y)
                col = _hex_to_rgba(s.get("color", ACCENT_BLUE))
                # A fitted tail has no name: a hidden label keeps it out of the legend,
                # where "Series" used to sit between the detectors.
                name = s.get("name") or f"##tail-fit-{i}"

                if s.get("symbol"):
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 3.0, fill=col)
                    implot.plot_scatter(name, x, y)
                else:
                    implot.set_next_line_style(col, float(s.get("width", 2.0)))
                    implot.plot_line(name, x, y)

            # ── Interactive Draggable Fit Window Region ──────────────────
            low, high = self.model.fit_from_ms, self.model.fit_to_ms
            if low > 0 and high > low:
                max_cnt = float(np.max(np.concatenate(all_y))) if all_y else 1000.0
                r_res = implot.drag_rect(
                    0,
                    float(low),
                    1.0,
                    float(high),
                    max_cnt,
                    col=REGION_FILL,
                )
                if r_res.modified:
                    self.model.fit_from_ms = float(min(r_res.x_min, r_res.x_max))
                    self.model.fit_to_ms = float(max(r_res.x_min, r_res.x_max))
                    self.model.update()

                # One tag for the window: on a log axis its two edges sit close and
                # two tags covered each other ("Fit from:" lost its value).
                implot.tag_x(
                    self.model.fit_to_ms,
                    REGION_BORDER,
                    f"Fit {self.model.fit_from_ms:.2f}\u2013{self.model.fit_to_ms:.2f} ms",
                )

            implot.end_plot()

        # Region Drop Target
        if im.begin_drag_drop_target():
            payload = im.accept_drag_drop_payload("BURST_REGION")
            if payload:
                try:
                    data = json.loads(
                        payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
                    )
                    if "min" in data and "max" in data:
                        self.model.fit_from_ms = float(data["min"])
                        self.model.fit_to_ms = float(data["max"])
                        self.model.update()
                except Exception:
                    pass
            im.end_drag_drop_target()

        self.remember("bg_iht_plot", (origin[0], origin[1], plot_w, plot_h))

    def _draw_rates_and_results(self) -> None:
        avail_w, avail_h = im.get_content_region_avail()
        half_w = max(avail_w * 0.48, 120.0)

        # Left subpane: Rate bar chart
        rows = self.model.rate_rows()
        res_rows = self.model.results_rows()
        if rows:
            rx, ry = im.get_cursor_screen_pos()
            self.remember("bg_rate_plot", (rx, ry, half_w, avail_h - 10.0))
            if implot.begin_plot("Background rate B (kHz)##rate_bars", (half_w, avail_h - 10.0)):
                implot.setup_axes("Detector", "B (kHz)")
                xs = np.arange(len(rows), dtype=float)
                implot.setup_axis_ticks(
                    implot.AXIS_X1, xs, labels=[r.get("detector", "") for r in rows]
                )
                implot.setup_legend()
                # Room above the tallest bar (auto-fit put it on the edge); applied when the
                # rates change -- a first ONCE request on a drawn plot is ignored by emtk.
                request = (0.0, max(float(r.get("rate", 0.0)) for r in rows) * 1.15 or 1.0)
                changed = request != getattr(self, "_rate_request", None)
                self._rate_request = request
                implot.setup_axis_limits(
                    implot.AXIS_Y1, *request, implot.COND_ALWAYS if changed else implot.COND_ONCE
                )
                for i, r in enumerate(rows):
                    col = _hex_to_rgba(r.get("color", ACCENT_BLUE))
                    implot.set_next_fill_style(col)
                    implot.plot_bars(
                        r.get("detector", f"Det {i}"),
                        np.array([xs[i]]),
                        ys=np.array([r.get("rate", 0.0)]),
                        bar_size=0.6,
                    )
                implot.end_plot()
        else:
            im.text_disabled(tr("No rate data available."))
            if not res_rows:
                return

        im.same_line()

        # Right subpane: Results Table
        tbl_w = max(avail_w - half_w - 8.0, 150.0)
        if im.begin_table(
            "bg_results_tbl",
            3,
            im.TableFlags.ROW_BG | im.TableFlags.BORDERS | im.TableFlags.SCROLL_Y,
            size=(tbl_w, avail_h - 10.0),
        ):
            im.table_setup_scroll_freeze(0, 1)
            im.table_setup_column("File", im.TableColumnFlags.WIDTH_STRETCH, 3.0)
            im.table_setup_column("Detector", im.TableColumnFlags.WIDTH_STRETCH, 1.2)
            im.table_setup_column("B (kHz)", im.TableColumnFlags.WIDTH_STRETCH, 1.0)
            im.table_headers_row()

            for r in res_rows:
                im.table_next_row()
                im.table_next_column()
                name = str(r.get("file", ""))
                im.text(shorten_middle(name, im.get_content_region_avail()[0]))
                im.set_item_tooltip(name)
                im.table_next_column()
                im.text(str(r.get("detector", "")))
                im.table_next_column()
                rate = r.get("rate_khz", "")
                im.text(f"{rate:.3f}" if isinstance(rate, (float, np.floating)) else str(rate))
            im.end_table()


class BurstBackgroundApp(ImApp):
    """Immediate-mode EMTK application for Burst Background Estimation."""

    def __init__(
        self,
        model: BackgroundViewModel | None = None,
        on_estimate: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        spec = json.loads(
            Path(__file__).with_name("background.view.json").read_text(encoding="utf-8")
        )
        self.window_size = window_size(spec, (1100, 720))
        self.controller = None
        if on_estimate is None:
            from .controller import BackgroundController

            model = model if model is not None else BackgroundViewModel()
            self.controller = BackgroundController(model, app=self)
            on_estimate = self.controller.run
        self.bg_gui = BurstBackgroundGui(
            model=model,
            on_estimate=on_estimate,
            on_guide=on_guide,
            on_help=on_help,
        )
        self.model = self.bg_gui.model
        self.item_rects = self.bg_gui.item_rects
        self.bg_gui.on_remember = self.remember
        self.bg_gui.controller = self.controller
        if self.controller is not None:
            self.controller.channel_definition.host_app = self
            self.controller.on_show_channels = lambda: self.bg_gui.docks.focus("channels")
        super().__init__(gui=self._render)

    @property
    def running(self) -> bool:
        """Whether this tool's work is under way: the estimate, or the calibration read the channel editor started.

        The workflow hub's Next / fast-forward wait on this (``ToolHubApp._busy``), so without it a running
        estimate looked idle and the walk left the step before its results were published.
        """
        controller = self.controller
        if controller is None:
            return False
        return bool(
            getattr(controller, "running", False)
            or getattr(controller.channel_definition, "_future", None) is not None
        )

    def start_guide(self) -> None:
        """Start guided tour inside EMTK."""
        self.bg_gui.start_guide()

    def show_help(self) -> None:
        """Show help documentation inside EMTK."""
        self.bg_gui.show_help()

    def _render(self) -> None:
        if self.controller is not None:
            self.controller.poll()
            if self.controller.running or self.controller.channel_definition._future is not None:
                ctx = get_current_context()  # look again in 0.1 s while a worker runs
                ctx.request_frame_at(ctx.io.now + 0.1)
        w, h = im.get_main_viewport().size
        self.bg_gui.draw(w, h)
        if self.controller is not None:
            self.controller.draw_dialogs((0, 0, w, h))

    def close(self):
        if self.controller is not None:
            self.controller.close()


def create_app(**kwargs):
    from chisurf.emtk.i18n import install

    install()
    return BurstBackgroundApp(**kwargs)


def receive_photons(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``photons``): add the photon streams
    ``payload["files"]`` of the Datasets workspace (addresses; ``datasets``: their uids)."""
    from chisurf.core.plugin.workspace_input import read_address

    if app.controller is None:
        raise RuntimeError("this window has no controller to take photon streams")
    files = payload.get("files") or []
    files = files if isinstance(files, list) else [files]
    paths = [read_address(str(f)) for f in files]
    if not app.controller.take_photons(paths, list(payload.get("datasets") or [])):
        if not set(paths) & {str(p) for p in app.model.files}:
            raise ValueError("nothing new to add (already listed, or not a photon stream)")
