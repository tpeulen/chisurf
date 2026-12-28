"""EMTK immediate-mode UI for Gopich-Szabo photon-by-photon kinetics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

import emtk.im as im
import emtk.implot as implot
import numpy as np

if TYPE_CHECKING:
    from .controller import BurstGsController
    from .view_model import BurstGsViewModel

from emtk.app import ImApp
from emtk.i18n import tr
from emtk.im_core import get_current_context
from emtk.view_form import FormState, draw_form, draw_sections, find_section
from emtk.widgets.view_spec import load_view_spec

from chisurf.core.plugin.workspace_input import (
    WorkspaceInputMixin,
    input_section,
    read_address,
    spec_for,
)
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.plugins.emtk_layout import (
    LabelColumn,
    action_caption,
    action_tooltip,
    button_row,
    cap_widths,
    group_by_width,
    icon_label,
    labelled,
    window_size,
)

WINDOW_BG = (30, 32, 38, 255)
PLUGIN = Path(__file__).resolve().parents[1]


class _Input(WorkspaceInputMixin):
    """The Input section's model: the workspace's burst runs, a pick handed to :func:`receive_bursts`."""

    workspace_input_plugin = "burst_gs"


def _input_spec() -> dict:
    """The generated Input section of the manifest's ``accepts[].from_workspace``."""
    found = spec_for(json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8")))
    return {"sections": [input_section(found[1])]} if found else {"sections": []}


def _hex_to_rgba(colour: str) -> tuple[int, int, int, int]:
    """``#rrggbb`` -> an RGBA tuple (the model's series carry hex colours)."""
    colour = colour.lstrip("#")
    return int(colour[0:2], 16), int(colour[2:4], 16), int(colour[4:6], 16), 255


class BurstGsGui:
    """EMTK GUI for photon-by-photon kinetics with dockable, draggable windows."""

    controller: BurstGsController | None

    def __init__(
        self,
        model: BurstGsViewModel,
        on_fit: Callable[[], None] | None = None,
        on_export: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        self.model = model
        self.on_fit = on_fit
        self.on_export = on_export
        self.on_guide = on_guide
        self.on_help = on_help
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.on_used: Callable[[str], None] | None = None
        from pathlib import Path

        from emtk.docking import DockManager, Region, Split

        help_resource = Path(__file__).parent / "help.md"
        guide_resource = Path(__file__).parent / "guide.json"
        self.help_window = EmTkHelpWindow(
            title="Photon-by-Photon Kinetics — Help & Reference",
            resource=help_resource,
            owner=self.model,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        # The settings are the AutoForm spec's own fields (typed, clamped to the ranges it declares); the results tables are its
        # two table sections. Hand-drawn drag / step widgets had no typed entry and no limits (a step below zero was possible).
        self.form_state = FormState()
        self.spec = load_view_spec(str(Path(__file__).parent / "burst_gs.view.json"))
        dock = self.spec["sections"][0]
        self._fields = self._leaf_sections(dock)
        self.tables = [find_section(dock, "Rates"), find_section(dock, "States")]
        for section, height in zip(
            self.tables, (150, 110)
        ):  # compact: the report text stays under them
            section["height"] = height
        cap_widths(
            list(self._fields.values())
        )  # a seed or a state count is a few digits, not the panel wide
        self.labels = LabelColumn()  # one caption column for every group of fields
        self.tour = EmTkGuidedTour(
            steps=guide_resource,
            get_target_rect=lambda k: self.item_rects.get(k) or self.form_state.rects.get(k),
            owner=self.model,
            wait_for_controls=True,
        )
        self.on_used = self.tour.notify_used  # the Simulate and Fit steps wait for their control
        self.form_state.on_used = self.tour.notify_used
        #: The Input section: which burst run of the workspace is fitted.
        self.input = _Input()
        self.input.workspace_input_on_used = self.tour.notify_used
        self.input_spec = _input_spec()
        self.input_form = FormState(on_used=self.tour.notify_used)
        self.docks = DockManager(
            Split("h", 0.4, Region("controls"), Split("v", 0.5, Region("results"), Region("plot"))),
            name="burst_gs",
        )
        self.docks.add_window(
            "controls", "Kinetics controls", self._render_controls_window, dock="controls"
        )
        self.docks.add_window(
            "results", "Rate matrix & report", self._render_results_window, dock="results"
        )
        self.docks.add_window("plot", "Kinetics dynamics", self._render_plot_window, dock="plot")
        self.docks.add_window(
            "efficiency", "FRET states", self._render_efficiency_window, dock="plot"
        )

    @staticmethod
    def _leaf_sections(section: dict) -> dict[str, dict]:
        """Every field of the spec by its attribute name."""
        found: dict[str, dict] = {}
        for child in section.get("sections", []) or []:
            if child.get("attr"):
                found[child["attr"]] = child
            found.update(BurstGsGui._leaf_sections(child))
        return found

    def _group(self, *attrs: str) -> list[dict]:
        """The fields *attrs* for ``draw_sections``: runs of one kind of field are a grid of their own."""
        if not self.labels.ready:
            self.labels.measure([f["label"] for f in labelled(list(self._fields.values()))])
            self.labels.pad(list(self._fields.values()))
        return group_by_width([self._fields[a] for a in attrs], toggles_join=False)

    def remember(self, name: str, rect: tuple[float, float, float, float] | None = None) -> None:
        r = rect if rect is not None else im.get_item_rect()
        if r is not None:
            self.item_rects[name] = tuple(r)

    @staticmethod
    def _section(label, flags=0):
        expanded = im.collapsing_header(label, flags)
        im.set_item_tooltip(f"Expand or collapse {label.lower()} controls.")
        return expanded

    def start_guide(self) -> None:
        """Start the in-EMTK guided tour."""
        self.tour.start()

    def show_help(self) -> None:
        """Show the in-EMTK help window."""
        self.help_window.show()

    def track(self, name: str) -> None:
        """Record usage of a named control."""
        if callable(self.on_used):
            self.on_used(name)

    def draw(self, w: float, h: float) -> None:
        self.docks.draw((0.0, 0.0, float(w), float(h)))

        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, w, h))

        if self.tour.active:
            # The card is a bounded window of its own (see EmTkGuidedTour.draw), so it takes its own presses and
            # leaves the highlighted control outside its rectangle clickable. A full-frame overlay window around it
            # appeared on top of the card the moment a step stopped awaiting, and swallowed Close, Prev and Next.
            self.tour.draw(w, h)

    def _render_controls_window(self, box=None) -> None:

        controller = getattr(self, "controller", None)
        self.input_form.rects.clear()
        draw_form(self.input_spec, self.input, self.input_form)
        for name, rect in self.input_form.rects.items():
            self.item_rects[name] = tuple(rect)
        im.spacing()

        # One wrapped row of actions: Fit, Stop (live only while a fit runs), Export, Guide, Help.
        can_run_msg = self.model.can_run()
        running = bool(controller and controller.running)
        pressed = button_row(
            [
                {
                    "label": "▶ Fit Kinetics",
                    "key": "Fit",
                    "enabled": not can_run_msg and not running,
                    "tip": (
                        "Fit the photon-by-photon kinetic model (Gopich–Szabo) to the loaded bursts and report rates and "
                        "states."
                        if not can_run_msg
                        else "Fit the photon-by-photon kinetic model (Gopich–Szabo). Pick a burst run in the Input section "
                        "and set the channels below first."
                    ),
                },
                {
                    "label": "Stop fit",
                    "key": "Stop",
                    "enabled": running,
                    "tip": "Cancel the optimizer at its next progress checkpoint."
                    if running
                    else "Nothing is running; a fit in progress can be stopped here.",
                },
                {
                    "label": icon_label("💾", "Export CSV"),
                    "key": "Export",
                    "enabled": self.model.analysis is not None,
                    "tip": "Export fitted transition rates, states and provenance as CSV."
                    if self.model.analysis is not None
                    else "Run a fit first; the results are then exported as CSV.",
                },
                {
                    "label": action_caption("guide"),
                    "key": "guide",
                    "tip": action_tooltip("guide"),
                },
                {
                    "label": action_caption("help"),
                    "key": "help",
                    "tip": action_tooltip("help"),
                },
            ],
            remember=self.remember,
        )
        if pressed == "Fit":
            self.track("Fit")
            if self.on_fit:
                self.on_fit()
            else:
                self.model.compute()
        elif pressed == "Stop" and controller is not None:
            controller.stop()
        elif pressed == "Export" and self.on_export:
            self.on_export()
        elif pressed == "guide":
            self.track("guide")
            self.start_guide()
        elif pressed == "help":
            self.track("help")
            self.show_help()
        if can_run_msg:
            im.text_wrapped(
                can_run_msg
            )  # on its own wrapped line: a hint long enough to matter did not fit beside
        if controller is not None:
            controller.draw_progress()

        im.separator()

        target = self.model
        if running:
            # ``begin_disabled`` greys the spec's fields but they still take typing; they draw against a throw-away copy
            # while a fit is in flight, so an edit is refused instead of being typed into a run that has its own snapshot.
            import copy

            target = copy.copy(self.model)
            target._observers = []
        im.begin_disabled(running)

        # Simulation Mode Toggle
        toggled, self.model.use_simulation = im.checkbox(
            tr("Use Simulation Mode"), self.model.use_simulation
        )
        im.set_item_tooltip(
            tr(
                "Generate simulated burst trains instead of reading .bur files, to test the fitting."
            )
        )
        self.remember("use_simulation")
        if toggled:
            self.track("use_simulation")
        form = self.form_state
        draw_sections(self._group("macro_time_resolution_ns"), target, form)
        if self.model.use_simulation:
            if self._section("Simulation Parameters", im.TreeNodeFlags.DEFAULT_OPEN):
                draw_sections(
                    self._group(
                        "sim_k_forward",
                        "sim_k_backward",
                        "sim_e1",
                        "sim_e2",
                        "sim_photon_rate_khz",
                        "sim_n_bursts",
                        "sim_photons_per_burst",
                        "sim_seed",
                    ),
                    target,
                    form,
                )
        elif self._section("Data Input & Channels", im.TreeNodeFlags.DEFAULT_OPEN):
            run = self.model.bur_files[0] if self.model.bur_files else ""
            im.text_wrapped(tr("Burst run: {run}").format(run=run or tr("none picked")))
            draw_sections(
                self._group(
                    "file_type",
                    "donor_channels",
                    "donor_gates",
                    "acceptor_channels",
                    "acceptor_gates",
                    "min_photons",
                    "max_bursts",
                ),
                target,
                form,
            )
        im.separator()
        if self._section("Kinetic Model Settings", im.TreeNodeFlags.DEFAULT_OPEN):
            draw_sections(
                self._group(
                    "n_states", "initial_rate", "fix_efficiencies", "method", "max_iterations"
                ),
                target,
                form,
            )
        if self._section("Extras", im.TreeNodeFlags.DEFAULT_OPEN):
            draw_sections(
                self._group(
                    "scan_transition_time", "transit_points", "decode_states", "cross_check_h2mm"
                ),
                target,
                form,
            )
        im.end_disabled()

    def _render_results_window(self, box=None) -> None:
        ana = self.model.analysis
        if ana is not None:
            # The spec's own table sections (``rate_rows``, ``state_rows``): sortable, selectable, tooltips per column.
            for section, rows, limit in zip(
                self.tables, (self.model.rate_rows(), self.model.state_rows()), (150, 110)
            ):
                section["height"] = min(
                    limit, (len(rows) + 1) * im.get_text_line_height_with_spacing() + 12
                )
            draw_sections(self.tables, self.model, self.form_state)
            self.item_rects["Rates"] = self.form_state.rects.get(
                "rate_rows", self.item_rects.get("Rates", (0, 0, 0, 0))
            )
            im.separator()

        im.text_colored("Fit Summary & Console:", (0.8, 0.8, 0.8, 1.0))
        # The results dock scrolls the complete report together with its tables.
        im.text_wrapped(self.model.results_text)
        self.remember("report")

    def rate_bars(self) -> tuple[list[str], np.ndarray, np.ndarray | None]:
        """Fitted rate per transition, its label "k(i→j)", and the simulated rate where known.

        ``rate_matrix`` is ``K[target, source]``: k(i→j) is ``K[j, i]`` (as in the status
        line). The simulated truth exists only for the two-state simulation.
        """
        ana = self.model.analysis
        if ana is None or getattr(ana.fit, "rate_matrix", None) is None:
            return [], np.empty(0), None
        matrix = np.asarray(ana.fit.rate_matrix, dtype=float)
        pairs = [(i, j) for i in range(matrix.shape[0]) for j in range(matrix.shape[0]) if i != j]
        labels = [f"k({i + 1}\u2192{j + 1})" for i, j in pairs]
        rates = np.asarray([matrix[j, i] for i, j in pairs], dtype=float)
        truth = None
        if self.model.use_simulation and matrix.shape[0] == 2:
            truth = np.asarray([self.model.sim_k_forward, self.model.sim_k_backward], dtype=float)
        return labels, rates, truth

    def _render_plot_window(self, box=None) -> None:
        transit = self.model.transit_series()
        if transit:  # the transition-time scan, when it ran
            if implot.begin_plot("Transition-time scan##gs_rates", (-1, -1)):
                implot.setup_axes(
                    "transition time (\u00b5s)", "\u0394 log-likelihood vs instantaneous"
                )
                # The scan is log-spaced (1 \u00b5s .. 1 ms): on a linear axis its whole
                # flat, too-fast-to-see region was squeezed into the first pixel, so
                # the figure showed only the fall the guide tells the reader to look past.
                implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
                # Room above zero, so the instantaneous baseline is not the frame's edge.
                values = np.concatenate([np.asarray(t["y"], float) for t in transit])
                values = values[np.isfinite(values)]
                low = float(min(values.min(), 0.0)) if values.size else -1.0
                high = float(max(values.max(), 0.0)) if values.size else 0.0
                pad = 0.06 * (high - low) or 1.0
                request = (low - pad, high + pad)
                changed = request != getattr(self, "_transit_request", None)
                self._transit_request = request
                implot.setup_axis_limits(
                    implot.AXIS_Y1, *request, implot.COND_ALWAYS if changed else implot.COND_ONCE
                )
                for series in transit:
                    implot.set_next_line_style(
                        _hex_to_rgba(series.get("color", "#4c9be8")), float(series.get("width", 2))
                    )
                    implot.plot_line(
                        series["name"],
                        np.asarray(series["x"], float),
                        np.asarray(series["y"], float),
                    )
                implot.end_plot()
            return
        labels, rates, truth = self.rate_bars()
        if implot.begin_plot("Fitted rates##gs_rates", (-1, -1)):
            implot.setup_axes("transition", "rate (1/s)")
            if labels:
                xs = np.arange(len(labels), dtype=float) + 1.0
                implot.setup_axis_ticks(implot.AXIS_X1, xs, labels=labels)
                implot.setup_legend(implot.LOCATION_NORTH_EAST)
                # Room above the taller of fitted and simulated, so neither sits on the edge;
                # applied when the rates change (a first ONCE request on a drawn plot is ignored).
                top = float(max(np.max(rates), np.max(truth) if truth is not None else 0.0)) * 1.15
                request = (0.0, top if top > 0 else 1.0)
                changed = request != getattr(self, "_rates_request", None)
                self._rates_request = request
                implot.setup_axis_limits(
                    implot.AXIS_Y1, *request, implot.COND_ALWAYS if changed else implot.COND_ONCE
                )
                implot.plot_bars("fitted", xs, rates, bar_size=0.5)
                if truth is not None:
                    implot.set_next_marker_style(
                        implot.MARKER_DIAMOND, 7.0, fill=(240, 140, 30, 255)
                    )
                    implot.plot_scatter("simulated", xs, truth)
            implot.end_plot()

    def _render_efficiency_window(self, box=None):
        if implot.begin_plot("FRET efficiency & fitted states", (-1, -1)):
            implot.setup_axes("FRET efficiency", "Population / photon density")
            implot.setup_axis_limits(implot.AXIS_X1, 0.0, 1.0, implot.COND_ONCE)
            implot.setup_axis_limits(implot.AXIS_Y1, 0.0, 1.0, implot.COND_ONCE)
            for series in self.model.efficiency_series():
                x, y = series.get("x", []), series.get("y", [])
                if len(x) and len(x) == len(y):
                    implot.plot_line(series.get("name", "States"), x, y)
            implot.end_plot()


class BurstGsApp(ImApp):
    """Immediate-mode EMTK application for Gopich-Szabo kinetics."""

    def __init__(
        self,
        model: BurstGsViewModel | None = None,
        on_fit: Callable[[], None] | None = None,
        on_export: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        primary = json.loads(
            Path(__file__).with_name("burst_gs.view.json").read_text(encoding="utf-8")
        )
        self.window_size = window_size(primary, (1100, 720))
        if model is None:
            from .view_model import BurstGsViewModel

            model = BurstGsViewModel()
        self.controller = None
        if on_fit is None:
            from .controller import BurstGsController

            controller = BurstGsController(model)
            self.controller = controller
            on_fit = controller.run
            on_export = on_export or (lambda: controller.browse("export"))
        self.gs_gui = BurstGsGui(
            model=model,
            on_fit=on_fit,
            on_export=on_export,
            on_guide=on_guide,
            on_help=on_help,
        )
        self.model = self.gs_gui.model
        self.item_rects = self.gs_gui.item_rects
        self.gs_gui.controller = self.controller
        self.gs_gui.input.workspace_input_app = self  # a pick goes to receive_bursts(self, ...)
        super().__init__(gui=self._render)

    def start_guide(self) -> None:
        """Start guided tour inside EMTK."""
        self.gs_gui.start_guide()

    def show_help(self) -> None:
        """Show help documentation inside EMTK."""
        self.gs_gui.show_help()

    def _render(self) -> None:
        if self.controller is not None:
            self.controller.poll()
            if self.controller.running:  # look again in 0.1 s while the fit runs
                ctx = get_current_context()
                ctx.request_frame_at(ctx.io.now + 0.1)
        w, h = im.get_main_viewport().size
        self.gs_gui.draw(float(w), float(h))
        if self.controller is not None:
            self.controller.draw_dialogs((0, 0, w, h))

    def close(self):
        if self.controller is not None:
            self.controller.close()


def create_app(**kwargs):
    from chisurf.emtk.i18n import install

    install()
    return BurstGsApp(**kwargs)


def receive_bursts(app: BurstGsApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): fit the burst run ``payload["folder"]``.

    ``folder`` is an address -- a run of a measurement container (``m000.pto/<run>``) -- as the
    Input section, *Open in…* or a drag from the Datasets view hands it. The channels and gates
    become the ones the run was searched with, where it records them.
    """
    from chisurf.plugins.burst.workspace_io import run_setup

    if app.controller is None:
        raise RuntimeError("this window has no controller to run the fit")
    address = read_address(str(payload["folder"]))
    if not app.controller.set_run(address):
        raise ValueError(f"{address} is not a burst run")
    setup = run_setup(address)
    if setup.get("detectors"):
        app.model.apply_channel_settings(setup)
    app.model.use_simulation = False
    app.model.notify("use_simulation")
