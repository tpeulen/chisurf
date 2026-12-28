"""The FRET-2CDE / ALEX-2CDE tool, drawn with emtk.

An immediate-mode emtk application (:class:`BurstTwoCdeApp`) over
:class:`~.view_model.TwoCdeViewModel`:
- Left pane: actions (Run, Restart, Stop), the Input section (the workspace's burst runs) and settings
  (Variant, Kernel, tau, donor channels, acceptor channels, file type).
- Right pane: 2CDE scatter plot (FRET efficiency vs 2CDE) or 1D histogram.

Runs toolkit-free in a desktop window (:mod:`emtk.native`), or in a WebGPU browser page (:mod:`emtk.web`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import numpy as np
from emtk import im, implot, style
from emtk.app import ImApp
from emtk.i18n import tr
from emtk.im_core import get_current_context
from emtk.view_form import FormState, draw_form, draw_sections

from chisurf.core.plugin.workspace_input import (
    WorkspaceInputMixin,
    input_section,
    read_address,
    spec_for,
)
from chisurf.emtk.advanced import advanced_mode, draw_toggle
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.plugins.emtk_layout import (
    action_button,
    action_caption,
    path_line,
    plot_hint,
    tool_header,
    window_size,
)

from .view_model import TwoCdeViewModel

__all__ = ["BurstTwoCdeApp", "BurstTwoCdeGui", "WINDOW_BG", "receive_bursts"]

PLUGIN = Path(__file__).resolve().parents[1]

WINDOW_BG = (30, 32, 38, 255)
ACCENT_BLUE = (31, 119, 180, 255)
ACCENT_GRAY = (158, 158, 158, 255)
#: the choices of the form: value -> what the user reads
VARIANTS = {"fret": "FRET-2CDE", "alex": "ALEX-2CDE"}
KERNELS = {"laplace": "Laplace", "gaussian": "Gaussian"}


class _Input(WorkspaceInputMixin):
    """The Input section's model: the workspace's burst runs, a pick handed to :func:`receive_bursts`."""

    workspace_input_plugin = "burst_2cde"


def _input_spec() -> dict:
    """The generated Input section of the manifest's ``accepts[].from_workspace``."""
    found = spec_for(json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8")))
    return {"sections": [input_section(found[1])]} if found else {"sections": []}


class BurstTwoCdeGui:
    """The immediate-mode GUI logic and rendering for 2CDE."""

    def __init__(
        self,
        model: TwoCdeViewModel | None = None,
        on_run: Callable[[], None] | None = None,
        on_restart: Callable[[], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        self.model = model if model is not None else TwoCdeViewModel()
        self.on_remember: Callable[[str, tuple[float, float, float, float] | None], None] | None = (
            None
        )
        self.on_run = on_run
        self.on_restart = on_restart
        self.on_stop = on_stop
        self.on_guide = on_guide
        self.on_help = on_help

        self.threshold_y: float = 10.0
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.on_used: Callable[[str], None] | None = None
        from pathlib import Path

        help_resource = Path(__file__).parent / "help.md"
        guide_resource = Path(__file__).parent / "guide.json"
        self.help_window = EmTkHelpWindow(
            title="2CDE — Help & Reference",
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
        self.model.add_observer(self._on_model_event)
        #: The spin fields of the parameters (view-form: typed + arrows + Enter).
        self.param_form = FormState(on_used=self.track)
        #: The Input section: which burst run of the workspace 2CDE reads.
        self.input = _Input()
        self.input.workspace_input_on_used = lambda name: self.track(name)
        self.input_spec = _input_spec()
        self.input_form = FormState(on_used=self.track)

    def remember(self, name: str, rect: tuple[float, float, float, float] | None = None) -> None:
        if self.on_remember is not None:
            self.on_remember(name, rect)
            return
        r = rect if rect is not None else im.get_item_rect()
        if r is not None:
            self.item_rects[name] = tuple(r)

    def start_guide(self) -> None:
        """Start the in-EMTK guided tour."""
        self.tour.start()

    def show_help(self) -> None:
        """Show the in-EMTK help window."""
        self.help_window.show()

    def _on_model_event(self, event: str) -> None:
        """A parameter changed: recompute and redraw when there is something to recompute.

        The link the settings panel needs: tau, kernel, variant or the detector
        assignment changed with a result on screen -- run again (the result cache
        keys on the fingerprint, so an unchanged analysis is not recomputed).
        """
        if event not in {"variant", "kernel", "tau", "donor", "acceptor", "file_type", "channels"}:
            return
        if self.model.is_running or self.model.is_locked or not self.model.folder:
            return
        if callable(self.on_run):
            self.on_run()

    def track(self, name: str) -> None:
        """Record usage of a named control (a guided tour awaits it by that name)."""
        self.tour.notify_used(name)
        if name.startswith("toolAction_"):
            self.tour.notify_used(name[len("toolAction_") :])
        if callable(self.on_used):
            self.on_used(name)

    def draw(self, w: float, h: float) -> None:
        """Draw the 2CDE GUI into (w, h) display pixels."""
        im.dock_space_over_viewport(1)

        left_w = min(max(320.0, w * 0.32), 420.0)
        right_w = max(w - left_w - 12.0, 200.0)

        # ── Left pane: Controls (Dockable) ───────────────────────────────
        im.set_next_window_pos((4.0, 4.0), im.Cond.ALWAYS)
        im.set_next_window_size((left_w, max(h - 8.0, 100.0)), im.Cond.ALWAYS)
        if im.begin("2CDE Controls"):
            tool_header(self)
            im.begin_disabled(self.model.is_locked or self.model.is_running)
            self._draw_input()
            im.end_disabled()
            im.spacing()
            self._draw_action_buttons()
            im.spacing()
            im.begin_disabled(self.model.is_locked or self.model.is_running)
            self._draw_settings(left_w - 16.0)
            im.end_disabled()
            im.spacing()
            self._draw_status()
            self.remember("controls", (4.0, 4.0, left_w, h - 8.0))

        im.end()

        # ── Right pane: Plot (Dockable) ──────────────────────────────────
        plots_x = left_w + 8.0
        im.set_next_window_pos((plots_x, 4.0), im.Cond.ALWAYS)
        im.set_next_window_size((right_w, max(h - 8.0, 100.0)), im.Cond.ALWAYS)
        if im.begin("2CDE Plot"):
            avail_w, avail_h = im.get_content_region_avail()
            avail_h = max(avail_h, 250.0)
            self._draw_plot(avail_w, avail_h)
            self.remember("twocde_plot", (plots_x, 4.0, right_w, h - 8.0))

        im.end()

        if self.help_window.open:
            self.help_window.draw((0.0, 0.0, w, h))

        if self.tour.active:
            self.tour.draw(w, h)

    def _fit_y_once(self, y) -> None:
        """Fit the 2CDE axis to every burst of a result, markers included.

        ``COND_ONCE`` applies again whenever the requested range changes, so a new
        result refits while the user's zoom holds between results.
        """
        if len(y) == 0:
            return
        lo, hi = float(min(0.0, min(y))), float(max(max(y), self.threshold_y))
        pad = 0.05 * (hi - lo or 1.0)
        implot.setup_axis_limits(implot.AXIS_Y1, lo - pad, hi + pad, implot.COND_ONCE)

    @staticmethod
    def _same_line_if_fits(label: str) -> None:
        """Continue the button row, or start a new one when *label* would not fit."""
        im.same_line()
        if im.get_content_region_avail()[0] < im.calc_text_size(label)[0] + 16.0:
            im.new_line()

    def _draw_action_buttons(self) -> None:
        """Draw Run, Restart, Stop, and Browse actions."""
        locked = self.model.is_locked or self.model.is_running
        reason = self.model.can_run()

        # Run button
        if action_button(
            "run",
            tooltip=tr(
                reason
                or "Compute the 2CDE metric for every burst and plot FRET efficiency vs 2CDE."
            ),
            enabled=reason is None,
        ):
            self.track("toolAction_run")
            if not locked and callable(self.on_run):
                self.on_run()
        self.remember("run")
        self.remember("toolAction_run")

        self._same_line_if_fits(action_caption("restart"))
        attention = bool(getattr(self.model, "restart_attention", False))
        # The Qt tool's flag_attention: a skipped run points at Restart, which is then the
        # action to take (primary).
        if action_button(
            "restart",
            tooltip=tr(
                reason or "Reset the analysis state and recompute the 2CDE values from scratch."
            ),
            role="primary" if attention else None,
            enabled=reason is None,
        ):
            self.track("toolAction_restart")
            if not self.model.is_running and callable(self.on_restart):
                self.on_restart()
        self.remember("restart")
        self.remember("toolAction_restart")

        self._same_line_if_fits("⏹ Stop")
        running = bool(self.model.is_running)
        im.begin_disabled(not running)
        if im.button(tr("⏹ Stop"), role="danger") and running:
            self.track("toolAction_stop")
            if callable(self.on_stop):
                self.on_stop()
        im.end_disabled()
        im.set_item_tooltip(
            tr("Stop the running 2CDE analysis.")
            if running
            else tr("Nothing is running; a running analysis can be stopped here.")
        )
        self.remember("stop")
        self.remember("toolAction_stop")

    def _draw_input(self) -> None:
        """The generated Input section (the workspace's burst runs), then the run 2CDE reads."""
        self.input_form.rects.clear()
        if getattr(self, "pipeline", False):
            # In the pipeline the bursts are Burst Selection's: no Input to pick from.
            run = Path(str(self.model.folder or "")).name or tr("none yet")
            im.text_wrapped(tr("Bursts: {run} from Burst Selection").format(run=run))
            return
        draw_form(self.input_spec, self.input, self.input_form)
        for name, rect in self.input_form.rects.items():
            self.remember(name, tuple(rect))
        path_line(self.model.folder, tr("Burst run: {name}"), tr("Burst run: none picked"))
        self.remember("folder_path")

    def _draw_settings(self, width: float) -> None:
        """2CDE analysis parameters."""
        im.separator()
        im.text_colored(style.HEADING_4, "2CDE Parameters")

        # Variant
        im.text(tr("Variant:"))
        if im.begin_combo("##twocde_variant", VARIANTS.get(self.model.variant, "")):
            for var, label in VARIANTS.items():
                if im.selectable(label, var == self.model.variant):
                    self.model.variant = var
                    self.model.notify("variant")
                im.set_item_tooltip(tr("Choose this 2CDE variant."))
            im.end_combo()
        im.set_item_tooltip(
            tr("FRET-2CDE uses donor excitation only; ALEX-2CDE also uses acceptor excitation.")
        )
        self.remember("twocde_variant")

        # Kernel
        im.text(tr("Kernel:"))
        if im.begin_combo("##twocde_kernel", KERNELS.get(self.model.kernel, "")):
            for k, label in KERNELS.items():
                if im.selectable(label, k == self.model.kernel):
                    self.model.kernel = k
                    self.model.notify("kernel")
                im.set_item_tooltip(tr("Choose this smoothing kernel."))
            im.end_combo()
        im.set_item_tooltip(
            tr("Weight of a photon by its distance in time: Laplace falls off exponentially.")
        )
        self.remember("twocde_kernel")

        # tau: a spin field -- typed or stepped, commits on Enter, recomputes
        draw_sections(
            [
                {
                    "type": "value",
                    "attr": "tau_us",
                    "label": "τ (window):",
                    "kind": "float",
                    "style": "spin",
                    "minimum": 1.0,
                    "decimals": 1,
                    "call": "on_tau_edited",
                    "suffix": " µs",
                    "description": "Averaging window τ in microseconds used when computing "
                    "the 2CDE metric; the plot recomputes when it commits.",
                }
            ],
            self.model,
            self.param_form,
        )
        self.item_rects.update(self.param_form.rects)

        # Detector assignment: taken from the workflow's Setup Selection; the raw
        # fields are advanced controls, hidden unless asked for.
        im.text_colored(style.HEADING_4, tr("Detectors"))
        im.text_wrapped(
            tr("Donor {} · Acceptor {} · {}").format(
                self.model.donor_channels_text or "?",
                self.model.acceptor_channels_text or "?",
                self.model.file_type,
            )
        )
        im.set_item_tooltip(
            tr("The detector assignment the workflow's Setup Selection step hands over.")
        )
        if draw_toggle():
            pass  # the switch redraws; the fields below appear on the next frame
        if advanced_mode():
            self._draw_advanced_detectors()

        # (the raw donor/acceptor/file-type inputs live in _draw_advanced_detectors)

    def _draw_advanced_detectors(self) -> None:
        """The raw detector fields: routing channels and file type (advanced)."""
        # Donor channels
        im.text(tr("Donor routing channels:"))
        changed, donor = im.input_text("##twocde_donor", self.model.donor_channels_text, hint="0,8")
        im.set_item_tooltip(
            tr("Comma-separated TTTR routing channels assigned to the donor (e.g. 0,8).")
        )
        if changed:
            self.model.donor_channels_text = donor
            self.model.notify("donor")
        self.remember("twocde_donor")

        # Acceptor channels
        im.text(tr("Acceptor routing channels:"))
        changed, acc = im.input_text(
            "##twocde_acceptor", self.model.acceptor_channels_text, hint="1,9"
        )
        im.set_item_tooltip(
            tr("Comma-separated TTTR routing channels assigned to the acceptor (e.g. 1,9).")
        )
        if changed:
            self.model.acceptor_channels_text = acc
            self.model.notify("acceptor")
        self.remember("twocde_acceptor")

        # File type
        im.text(tr("File type:"))
        changed, ft = im.input_text("##twocde_file_type", self.model.file_type, hint=tr("SPC-130"))
        im.set_item_tooltip(tr("TTTR file type of the source measurements (e.g. SPC-130, PTO)."))
        if changed:
            self.model.file_type = ft
            self.model.notify("file_type")
        self.remember("twocde_file_type")

    def _draw_status(self) -> None:
        """Status readout, and the progress of a running computation."""
        if self.model.stale_results:
            im.separator()
            im.text_wrapped(
                tr(
                    "Older 2CDE results have unrecorded excitation streams; recompute before using them: "
                )
                + ", ".join(self.model.stale_results)
            )
        if self.model.is_running and self.model.progress_text:
            im.separator()
            fraction = self.model.progress
            # An unknown amount (reading, writing) shows as an empty bar with its caption.
            im.progress_bar(
                0.0 if fraction is None else float(fraction), overlay=self.model.progress_text
            )
            im.set_item_tooltip(tr("Progress of the running 2CDE computation; Stop cancels it."))
        if self.model.status_text:
            im.separator()
            im.text_wrapped(self.model.status_text)

    def _burst_histogram(self, xs, ys):
        """The bursts binned on (E, 2CDE), log counts, cached per result:
        ``(grid, (rows, cols), bounds)``, row zero at the top.

        Every burst is in it. The height of a row follows the bulk of the values (50 rows up to
        the 99.5 % quantile), so a few bursts far away do not coarsen the map."""
        key = (id(xs), id(ys), len(xs) if xs is not None else 0)
        cached = getattr(self, "_hist_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        x = np.asarray(xs, dtype=float)
        y = np.asarray(ys, dtype=float)
        ok = np.isfinite(x) & np.isfinite(y)
        bulk = max(float(np.percentile(y[ok], 99.5)) * 1.1, 10.0) if ok.any() else 50.0
        nx, step = 60, bulk / 50.0
        low = min(0.0, np.floor(float(np.min(y[ok])) / step) * step) if ok.any() else 0.0
        top = max(bulk, np.ceil(float(np.max(y[ok])) / step) * step) if ok.any() else bulk
        ny = int(min(round((top - low) / step), 400))
        bounds = ((0.0, low), (1.0, top))
        if not ok.any():
            result = (None, (ny, nx), bounds)
        else:
            counts, _, _ = np.histogram2d(
                y[ok], x[ok], bins=(ny, nx), range=((low, top), (0.0, 1.0))
            )
            result = (np.log1p(np.flipud(counts)).ravel(), (ny, nx), bounds)
        self._hist_cache = (key, result)
        return result

    def _draw_plot(self, w: float, h: float) -> None:
        """Plot the computed 2CDE results."""
        origin = im.get_cursor_screen_pos()
        plot_data = self.model.get_plot_data()

        if plot_data is not None:
            if plot_data["kind"] == "scatter":
                if implot.begin_plot("FRET-2CDE / ALEX-2CDE##twocde_plot", (w, h)):
                    implot.setup_axes(plot_data["xlabel"], plot_data["ylabel"])
                    implot.setup_axis_limits(implot.AXIS_X1, -0.05, 1.05)
                    self._fit_y_once(plot_data["y"])

                    # Interactive draggable threshold line (default 10.0)
                    r_thresh = implot.drag_line_y(
                        0, float(self.threshold_y), col=(240, 140, 30, 220), thickness=2.0
                    )
                    if r_thresh.modified:
                        self.threshold_y = float(r_thresh.value)
                    implot.tag_y(
                        self.threshold_y,
                        (240, 140, 30, 255),
                        f"Threshold: {self.threshold_y:.1f}",
                    )

                    # The bursts as a 2D histogram (log counts): thousands of circles were
                    # unreadable and cost the window a polygon per burst every frame.
                    grid, (rows, cols), bounds = self._burst_histogram(
                        plot_data["x"], plot_data["y"]
                    )
                    if grid is not None:
                        implot.plot_heatmap(
                            "Bursts", grid, rows, cols, 0.0, 0.0, None, bounds[0], bounds[1]
                        )
                    implot.end_plot()
            elif plot_data["kind"] == "hist":
                if implot.begin_plot(f"{plot_data['ylabel']}##twocde_plot", (w, h)):
                    implot.setup_axes(plot_data["xlabel"], plot_data["ylabel"])
                    implot.set_next_line_style((31, 119, 180, 255), 2.0)
                    implot.plot_line("Distribution", plot_data["x"], plot_data["y"])
                    implot.end_plot()
        else:
            if implot.begin_plot("FRET-2CDE / ALEX-2CDE##twocde_plot", (w, h)):
                implot.setup_axes("FRET efficiency (proximity ratio)", "2CDE")
                implot.setup_axis_limits(implot.AXIS_X1, -0.05, 1.05)
                implot.setup_axis_limits(implot.AXIS_Y1, 0.0, 50.0)
                if not self.model.is_running:
                    plot_hint(tr(self.model.can_run() or "Press Run to compute 2CDE."))
                implot.end_plot()

        # Region Drop Target
        if im.begin_drag_drop_target():
            payload = im.accept_drag_drop_payload("BURST_REGION")
            if payload:
                try:
                    data = json.loads(
                        payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
                    )
                    if "max" in data:
                        self.threshold_y = float(data["max"]) * 20.0
                except Exception:
                    pass
            im.end_drag_drop_target()

        self.remember("twocde_plot", (origin[0], origin[1], w, h))


class BurstTwoCdeApp(ImApp):
    """The EMTK App for 2CDE."""

    def __init__(
        self,
        model: TwoCdeViewModel | None = None,
        on_run: Callable[[], None] | None = None,
        on_restart: Callable[[], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
    ) -> None:
        spec = json.loads(Path(__file__).with_name("window.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(spec, (1100, 720))
        self.controller = None
        if all(callback is None for callback in (on_run, on_restart, on_stop)):
            from .controller import TwoCdeController

            model = model if model is not None else TwoCdeViewModel()
            self.controller = TwoCdeController(model)
            on_run, on_restart = self.controller.run, self.controller.restart
            on_stop = self.controller.stop
        self.two_cde_gui = BurstTwoCdeGui(
            model=model,
            on_run=on_run,
            on_restart=on_restart,
            on_stop=on_stop,
            on_guide=on_guide,
            on_help=on_help,
        )
        self.model = self.two_cde_gui.model
        self.item_rects = self.two_cde_gui.item_rects
        self.two_cde_gui.on_remember = self.remember
        self.two_cde_gui.input.workspace_input_app = (
            self  # a pick goes to receive_bursts(self, ...)
        )
        #: The workspace dataset it reads (what *Open in…* or the Input section handed over).
        self.source_uid = ""
        self._shown = False
        super().__init__(gui=self._render)

    def start_guide(self) -> None:
        """Start guided tour inside EMTK."""
        self.two_cde_gui.start_guide()

    def show_help(self) -> None:
        """Show help documentation inside EMTK."""
        self.two_cde_gui.show_help()

    def close(self) -> None:
        """Cancel pending work and release the analysis executor."""
        if self.controller is not None:
            self.controller.close()

    def _render(self) -> None:
        if self.controller is not None:
            if not self._shown:  # the Qt tool runs when shown
                self._shown = True
                self.controller.auto_run()
            self.controller.poll()
            if self.controller.running:
                # Look again in 0.1 s while the worker runs (progress, the result); idle otherwise.
                ctx = get_current_context()
                ctx.request_frame_at(ctx.io.now + 0.1)
        w, h = im.get_main_viewport().size
        self.two_cde_gui.draw(float(w), float(h))


def create_app(**kwargs):
    """Create the toolkit-free plugin control."""
    return BurstTwoCdeApp(**kwargs)


def receive_bursts(app: BurstTwoCdeApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): compute 2CDE for ``payload["folder"]``.

    ``folder`` is an address -- a run of a measurement container (``m000.pto/<run>``) or a legacy
    burst folder -- as the Input section, *Open in…* or a drag from the Datasets view hands it
    (``datasets``: its uid).
    """
    if app.controller is None:
        raise RuntimeError("this 2CDE window has no controller to run the analysis")
    address = read_address(str(payload["folder"]))
    app.source_uid = str((payload.get("datasets") or [""])[0])
    if not app.controller.adopt_folder(address):
        raise ValueError(f"{address} is not a burst run")
