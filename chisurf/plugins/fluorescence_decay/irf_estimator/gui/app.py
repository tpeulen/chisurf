"""Native IRF extraction: toolbar, parameters, plot and results.

The IRF comes from what the decay is (Source): a fluorescence decay (blind), a reference dye, a
scatter, or the photons outside the bursts -- the extraction Burst MLE and Burst IRF & Background
call too (:mod:`..core.extraction`). Burst MLE opens it here with what its IRF came from
(:func:`receive_irf_source`).

The decay comes from the Datasets workspace: the Input section (the manifest's
``accepts[].from_workspace``) hands it to :func:`receive_decay`; nothing asks for an input file.
The form is ``irf_estimator_emtk.view.json`` drawn by :func:`emtk.view_form.draw_form` over
:class:`_Form` (the view model's fields, this app's actions). The estimate runs on a worker
thread; the plot and the results are their own dock windows (parameters left, plot right,
results under the plot).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region, Split
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.residual_plot import ResidualPlot, Residuals
from chisurf.emtk.status_colours import STATUS
from chisurf.plugins.emtk_layout import LabelColumn, labelled, layout_spec, tool_header, window_size

from ..core.estimation import estimate_irf
from .view_model import IRFViewModel

HERE = Path(__file__).parent
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="irf-estimation")
DATA_FILTERS = "VV/VH Files (*.dat);;All Files (*)"  # the saved IRF
#: The plot's pens, by curve: colour and dash (``None`` is a solid line).
PENS = {
    "Measured Decay": ((0, 110, 255, 255), None),
    "BG Corrected": ((0, 220, 220, 255), (6.0, 4.0)),
    "Estimated IRF (scaled)": ((0, 220, 0, 255), None),
    "Extracted IRF (scaled)": ((0, 220, 0, 255), None),
    "IRF \u2297 Exp (Forward Model)": ((255, 165, 0, 255), (6.0, 4.0)),
    "Reference fit": ((255, 165, 0, 255), None),
}
#: The residual trace's colour: the model's it is taken against (orange), on the dark strip.
WRES_PEN = (255, 165, 0, 255)
#: guide.json names the toolbar actions by caption and the parameter fields by their tour
#: ids; the spec's names are mapped onto those.
TOUR_KEYS = {
    "workspace_input_rows": "Load Decay",
    "request_estimate": "Estimate IRF",
    "manual_background": "irf_background",
    "rl_iterations": "irf_rl_iterations",
}
#: Fields whose change makes an existing IRF stale (auto-update re-estimates on them).
ESTIMATION_INPUTS = {
    "max_lifetimes",
    "rl_iterations",
    "regularization",
    "manual_background",
    "use_range_selection",
    "first_channel",
    "last_channel",
    "source",
    "vv_vh",
    "reference_tau_ns",
    "listed_tau_ns",
    "reference_rho_ns",
    "reference_r0",
    "irf_model",
}


def _spec():
    return json.loads((HERE / "irf_estimator_emtk.view.json").read_text(encoding="utf-8"))


class _Form:
    """What the spec reads and writes: the view model's fields and the app's actions."""

    def __init__(self, app):
        object.__setattr__(self, "_app", app)

    def __getattr__(self, name):
        return getattr(self._app.model, name)

    def __setattr__(self, name, value):
        app, m = self._app, self._app.model
        if name == "dt":
            app.guard(lambda: m.set_bin_width(value))
        elif name in ("first_channel", "last_channel"):
            bounds = list(m.range_bounds)
            bounds[name == "last_channel"] = float(value)
            m.range_bounds = sorted(bounds)
        else:
            setattr(m, name, value)
        if name in ESTIMATION_INPUTS:
            app.parameter_changed()

    @property
    def first_channel(self):
        return int(self._app.model.range_bounds[0])

    @property
    def last_channel(self):
        return int(self._app.model.range_bounds[1])

    def bounds(self, name):
        axis = self._app.model.channel_axis
        if name in ("first_channel", "last_channel") and axis is not None:
            return (0, len(axis) - 1)
        return None

    def enabled(self, name):
        """Which controls act: estimate needs data, save and transfer need an IRF."""
        app, m = self._app, self._app.model
        if app.future is not None:
            return False
        if name in ("request_estimate", "dt"):
            return m.decay_data_original is not None
        if name in ("request_save", "request_transfer"):
            return m.result is not None
        return True

    def load_example(self):
        self._app.load_example()

    def request_save(self):
        self._app.choose_file(save=True)

    def request_transfer(self):
        self._app.transfer()

    def request_estimate(self):
        self._app.start_estimate()

    def toggle_advanced(self):
        """Simple (the source and the estimate) or Advanced (every setting of the extraction)."""
        m = self._app.model
        m.advanced = not m.advanced

    def advanced_label(self):
        return "Simple" if self._app.model.advanced else "Advanced"

    def advanced_role(self):
        return "primary" if self._app.model.advanced else ""


class IRFEstimatorApp(ImApp):
    def __init__(self, model=None, dataset_sink=None):
        self.model = model or IRFViewModel()
        self.dataset_sink = dataset_sink
        #: The workspace dataset the decay came from: the estimated IRF registers as its child.
        self.source_uid = ""
        #: The workspace address of the decay the estimate is made from.
        self.decay_address = ""
        self.dialog = None
        self.file_window = None
        self.file_action = ""
        self.future = None
        self.rerun = False
        self.error = ""
        self.item_rects = {}
        self.pointer_text = ""
        #: The decay and the reference fit, each under its weighted-residual strip.
        self.decay_view = ResidualPlot("irf_decay")
        self.reference_view = ResidualPlot("irf_reference")
        spec = _spec()
        self.window_size = window_size(spec, (1100, 720))
        self.spec = layout_spec(spec)
        self.labels = LabelColumn()  # one caption column for the parameter fields
        self.form_model = _Form(self)
        self.form = FormState(on_used=self._used)
        self.form.custom["input"] = self.draw_input
        from chisurf.plugins.curve_input import CurveInput

        #: The Input section: the decay of the workspace the IRF is estimated from.
        self.input = CurveInput("irf_estimator", self, name="decay", title="", height=72.0)
        self.form.custom["status"] = self.draw_status
        self.help_window = EmTkHelpWindow(
            title="Blind IRF estimation — help",
            resource=HERE / "help.md",
            owner=self,
            on_start_guide=lambda: self.tour.start(),
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            get_target_rect=lambda key: self.item_rects.get(key),
            owner=self,
            wait_for_controls=True,
            on_step_change=self._tour_step,
        )
        self.docks = DockManager(
            Split(
                "h", 0.32, Region("settings"), Split("v", 0.72, Region("plot"), Region("results"))
            )
        )
        self.docks.add_window(
            "settings", "IRF settings", self.controls, dock="settings", closable=False
        )
        self.docks.add_window("plot", "Plots", self.plot, dock="plot", closable=False)
        self.docks.add_window(
            "reference_fit", "Reference fit", self.reference_fit_plot, dock="plot", closable=False
        )
        self.docks.add_window("results", "Results", self.results, dock="results", closable=False)
        self.native_layouts = {"main": self.docks}
        super().__init__(self.render, continuous=False)

    # -- actions -----------------------------------------------------------------------
    def _tour_step(self, _index, step):
        """Show the settings a step points at: the background and the iterations are Advanced."""
        if self.tour._target_key(step.get("target")) in ("irf_background", "irf_rl_iterations"):
            self.model.advanced = True

    def guard(self, action):
        """Run *action*; a failure becomes the red error line instead of an exception."""
        try:
            result = action()
        except Exception as exc:  # noqa: BLE001 - every failure is shown to the user
            self.error = str(exc)
            return None
        self.error = ""
        return result

    def _used(self, name):
        # Loading counts when a decay has loaded (receive_decay), not when a row is clicked.
        if name != "workspace_input_rows":
            self.tour.notify_used(TOUR_KEYS.get(name, name))

    def choose_file(self, save=True):
        """Ask where the estimated IRF is saved (the decay itself comes from the workspace)."""
        title = "Save IRF"
        self.dialog = FileDialog(
            title, mode="save", filename="estimated_irf.dat", filters=DATA_FILTERS
        )
        self.file_window = DialogWindow(title, size=(760, 540))
        self.file_action = "save"

    def file_chosen(self, path):
        self.guard(lambda: self.model.save(path))

    def load_decay(self, address):
        """Load the decay at *address*: a curve of the session (``@<uid>``) or a VV/VH file."""
        from chisurf.plugins.curve_input import curve_of

        m = self.model
        dataset = curve_of(address)

        def load():
            if dataset is not None:
                m.load_dataset(dataset)
                m.manual_background = 0.0
            else:
                m.load_file(str(address))
            return True

        if self.guard(load):
            self.decay_address = str(address)
            self.tour.notify_used("Load Decay")
            return True
        m.source_text = f"Error: {self.error}"
        return False

    def load_example(self):
        """The demo decay enters the workspace, is handed over like the user's data, and estimated."""
        from chisurf.plugins.curve_input import example_into_workspace

        from ..demo import BIN_NS, make_demo, synthetic_decay

        make_demo()
        decay = synthetic_decay()
        example_into_workspace(
            [(np.arange(len(decay)) * BIN_NS, decay, "irf_demo_vvvh")],
            receive_decay,
            self,
            key="decay",
            kind="decay",
            experiment="TCSPC",
        )
        if self.model.decay_data_original is not None:
            self.guard(self.model.estimate)

    def transfer(self):
        self.guard(lambda: self.model.transfer(self.dataset_sink))

    def start_estimate(self, quick=False):
        """Start the estimate on the worker; full RL iterations, or 50 for an auto-update."""
        m = self.model
        if m.decay_data_original is None:
            self.error = "Please load a decay file first."
            return False
        if self.future is not None:
            self.rerun = self.rerun or bool(quick)
            return False
        if m.source == "blind" and not m.vv_vh:  # the tool's original estimate, with its parameters
            self.future = _EXECUTOR.submit(
                estimate_irf,
                m.decay_data_original.copy(),
                m.dt,
                m.settings(quick),
                m.channel_axis.copy(),
            )
        else:  # the extraction Burst MLE and Burst IRF & Background call
            self.future = _EXECUTOR.submit(m.compute, quick)
        self.error = ""
        m.status = "Estimating IRF..."
        return True

    def parameter_changed(self):
        if self.model.auto_update_enabled and (
            self.model.result is not None or self.future is not None
        ):
            self.start_estimate(quick=True)

    def poll(self):
        if self.future is not None and self.future.done():
            future, self.future = self.future, None
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                self.error = str(exc)
                self.model.status = "IRF estimation failed"
            else:
                dt = self.model.dt
                result_dt = result.dt
                self.model.take(result)
                if result_dt != dt:  # the bin width changed while it ran
                    self.model.set_bin_width(dt)
                self.model.status = "IRF estimation completed"
            if self.rerun:
                self.rerun = False
                self.start_estimate(quick=True)

    @property
    def busy(self) -> bool:
        """An estimate runs on the worker; the controls wait for it."""
        return self.future is not None

    def animating(self):
        return self.busy or super().animating()

    def close(self):
        """Drop a pending estimate (a running one finishes on the worker, unread) and the windows."""
        if self.future is not None:
            self.future.cancel()
            self.future = None
        self.rerun = False
        self.dialog = None
        self.help_window.open = False
        self.tour.active = False

    # -- windows -----------------------------------------------------------------------
    def controls(self, box):
        self.item_rects["controls"] = tuple(box)
        if not self.labels.ready:
            self.labels.measure([f["label"] for f in labelled(self.spec["sections"])])
            self.labels.pad(self.spec["sections"])
        tool_header(
            self,
            example=self.load_example,
            example_tip=tr(
                "Load a seeded VV/VH decay whose IRF is known (centre 0.4 ns, FWHM 0.18 ns) and estimate it, so the estimate can be checked against the truth."
            ),
            enabled=self.form_model.enabled("load_example"),
        )
        self.form.rects.clear()
        draw_form(self.spec, self.form_model, self.form)
        self.item_rects.update(self.form.rects)
        for name, key in TOUR_KEYS.items():
            if name in self.form.rects:
                self.item_rects[key] = self.form.rects[name]

    def draw_input(self, section, model, state, width):
        """The Input section: the workspace's decays; a pick loads one (:func:`receive_decay`)."""
        im.begin_disabled(self.future is not None)
        self.input.draw(state.rects)
        im.end_disabled()

    def draw_status(self, section, model, state, width):
        im.separator()
        im.text_wrapped(self.model.status)
        if self.error:
            im.text_colored(STATUS["error"], self.error)
        pulses = self.model.pulses_ns() if self.future is None else []
        if len(pulses) > 1:
            im.text_wrapped(
                tr(
                    "The data hold {n} pulses, at {times} ns. The estimate describes the highest. "
                    "For another one, limit the channels to it (Use Range Selection, or the "
                    "microtime window of the detector)."
                ).format(n=len(pulses), times=", ".join(f"{t:.1f}" for t in pulses))
            )
        im.push_style_color(im.Col.TEXT, im.get_style().color(im.Col.TEXT_DISABLED))
        im.text_wrapped(self.model.time_axis_text())
        im.pop_style_color()

    def reference_fit_plot(self, box):
        """The reference dye fitted with the extracted IRF (its lifetime fixed, the detector's G,
        l1, l2): the data and the model over the weighted residuals, chi2_r in the title."""
        fit = self.model.reference_fit
        if fit is None:
            im.text_wrapped(
                tr(
                    "A reference dye's decay is fitted here with the IRF extracted from it, its "
                    "lifetime fixed: estimate an IRF with the Reference dye source."
                )
            )
            return
        n = fit.data.size
        axis = self.model.channel_axis
        on_time = axis is not None and len(axis) == n  # the data's own x: the plot beside it
        x = np.asarray(axis, dtype=float) if on_time else np.arange(n, dtype=float)
        unit = "Time (ns), VV then VH" if on_time else "Channel (VV, then VH)"
        inside = np.isfinite(np.asarray(fit.residuals, dtype=float))
        fitted = np.flatnonzero(inside)
        extent = (float(x[fitted[0]]), float(x[fitted[-1]])) if fitted.size else None

        def draw_data():
            positive = inside & (fit.data > 0)
            implot.plot_scatter("Data", x[positive], fit.data[positive], marker_size=1.6)
            implot.set_next_line_style(PENS["Reference fit"][0], 2.0)
            implot.plot_line("Model", x, np.where(inside, fit.model, np.nan))

        self.reference_view.draw(
            draw_data,
            [Residuals("w.res.", x, fit.residuals, WRES_PEN)],
            x_extent=extent,
            key=id(fit),
            title=f"Reference dye and fit, \u03c7\u00b2\u1d63 = {fit.chi2r:.3f}",
            x_label=unit,
            y_label="Counts",
            log_y=True,
            wres_tooltip=(
                "Weighted residuals (data - model) / sqrt(model) of VV and VH, each under its own "
                "data. The reference dye has one known lifetime: with the right IRF, G, l1, l2, "
                "rotation and time shifts they scatter about the zero line and \u03c7\u00b2\u1d63 "
                "is about 1 (a little more for a bright bulk measurement)."
            ),
        )

    def results(self, box):
        for label, text in self.model.result_rows() + self.model.reference_fit_rows():
            im.text(f"{label}:")
            im.same_line(150.0)
            im.text(text)
        for remark in self.model.reference_remarks():
            im.text_wrapped(remark)
        if self.pointer_text:
            im.text_disabled(self.pointer_text)

    def plot(self, box):
        """The decay, the extracted IRF and the model, under the weighted residuals of that
        model (:meth:`IRFViewModel.residual_series`: the reference fit where there is one)."""
        m = self.model
        wres = m.residual_series()
        axis = m.channel_axis
        extent = (
            (float(axis[0]), float(axis[-1])) if axis is not None and len(axis) else (0.0, 1000.0)
        )

        def draw_data():
            implot.setup_legend(implot.LOCATION_NORTH_EAST)  # the rise, top left, stays in sight
            if m.decay_data_original is None:  # nothing loaded: sensible empty axes, not 1e-4 .. 1
                implot.setup_axis_limits(implot.AXIS_Y1, 1.0, 1000.0, implot.COND_ONCE)
            for curve in m.plot_series():
                values = np.asarray(curve["y"], dtype=float)
                colour, dash = PENS.get(curve["name"].split(" (BG=")[0], (None, None))
                implot.set_next_line_style(colour, 2.0, dash)
                implot.plot_line(curve["name"], curve["x"], np.where(values > 0.0, values, np.nan))
            if m.use_range_selection and m.channel_axis is not None:
                lower, upper = [
                    int(np.clip(bound, 0, len(m.channel_axis) - 1)) for bound in m.range_bounds
                ]
                limits = implot.get_plot_limits()
                region = implot.drag_rect(
                    1,
                    float(m.channel_axis[lower]),
                    max(limits.y_min, 1e-12),
                    float(m.channel_axis[upper]),
                    max(limits.y_max, 1e-12),
                    col=(70, 200, 90, 180),
                    flags=implot.DRAG_TOOL_FLAGS_NO_FIT,
                )
                if region.modified:
                    m.range_bounds = sorted(
                        float(np.argmin(np.abs(m.channel_axis - value)))
                        for value in (region.x_min, region.x_max)
                    )
                    self.parameter_changed()
            if implot.is_plot_hovered() and m.channel_axis is not None:
                mouse = implot.get_plot_mouse_pos()
                index = int(np.argmin(np.abs(m.channel_axis - mouse.x)))
                self.pointer_text = (
                    f"Time: {m.channel_axis[index]:.2f} ns, Intensity: {m.decay_data[index]:.1f}"
                )
                pos, size = implot.get_plot_pos(), implot.get_plot_size()
                pixel = implot.plot_to_pixels(mouse.x, mouse.y)
                draw = implot.get_plot_draw_list()
                from emtk import style

                cross = style.PLOT_AXIS_LINE  # the crosshair in the plot's own line colour
                draw.add_line((pixel[0], pos[1]), (pixel[0], pos[1] + size[1]), cross)
                draw.add_line((pos[0], pixel[1]), (pos[0] + size[0], pixel[1]), cross)
                im.set_tooltip(self.pointer_text)

        title = "IRF Estimation Results"
        if wres is not None and np.isfinite(wres["chi2r"]):
            title += f", w.res. of {wres['model']}: \u03c7\u00b2\u1d63 = {wres['chi2r']:.3f}"
        self.decay_view.draw(
            draw_data,
            [] if wres is None else [Residuals("w.res.", wres["x"], wres["y"], WRES_PEN)],
            x_extent=extent,
            key=(id(m.decay_data_original), id(m.result), id(m.reference_fit)),
            title=title,
            x_label="Time (ns)",
            y_label="Intensity (counts/channel)",
            log_y=True,
            wres_tooltip=(
                "Weighted residuals (data - model) / sqrt(model) of "
                + (wres["model"] if wres is not None else "the model")
                + ", at the data's own time: a deviation sits right above the part of the "
                "decay that causes it. Symmetric about the thick zero line."
            ),
        )
        self.item_rects["plot"] = tuple(box)

    def render(self):
        self.poll()
        viewport = im.get_main_viewport()
        box = (*viewport.pos, *viewport.size)
        im.begin_disabled(self.dialog is not None)
        self.docks.draw(box)
        im.end_disabled()
        if self.dialog is not None:
            pressed = self.file_window.begin(box)
            result = self.dialog.draw()
            if result:
                self.dialog = None
                self.file_chosen(str(result[0]))
            elif result is False or pressed == "close":
                self.dialog = None
            self.file_window.end()
        self.help_window.draw(box)
        self.tour.draw(*viewport.size)


def make_app():
    return IRFEstimatorApp()


def receive_irf_source(app: IRFEstimatorApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``irf_source``): what another tool took its IRF
    from (Burst MLE's reference dye, scatter or non-burst photons), extracted here the same way.

    ``irf_source`` is the dict :meth:`.view_model.IRFViewModel.receive_source` reads; the
    estimate starts at once, so the window shows the IRF the other tool fits with.
    """
    source = payload.get("irf_source")
    if not isinstance(source, dict):
        return
    if app.guard(lambda: app.model.receive_source(source)) is None and app.error:
        return
    app.decay_address = ""
    app.source_uid = ""
    app.start_estimate()


def receive_decay(app: IRFEstimatorApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``decay``): the decay to estimate the IRF from.

    ``decay`` is the address of a workspace curve (``@<uid>`` for one read into the session) or a
    VV/VH file; ``datasets`` names the workspace dataset, so the estimated IRF is its child.
    """
    address = payload.get("decay")
    if isinstance(address, (list, tuple)):
        address = address[0] if address else ""
    if not address:
        return
    uids = [str(u) for u in payload.get("datasets") or [] if str(u)]
    if app.load_decay(str(address)):
        app.source_uid = uids[0] if uids else ""
