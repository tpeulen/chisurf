"""Native burst-wise FCS correlator: inputs, settings and the detector setup left, the curves and their plots right."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region, Split
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.core.support.messages import error_line
from chisurf.emtk.channel_definition import ChannelDefinitionWidget
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.emtk.idle import RestsWhenIdle
from chisurf.emtk.plot_ink import ink, readable
from chisurf.plugins.emtk_layout import plot_hint, tool_header, window_size

from .controller import BurstFcsController
from .panel import BurstFcsPanel

HERE = Path(__file__).parent
SPEC = json.loads((HERE / "burst_fcs_emtk.view.json").read_text(encoding="utf-8"))
#: The guide's and the tests' names for the tables (a form records a table under its source).
ALIASES = {"file_rows": "files", "pair_rows": "pairs", "curve_rows": "curves"}
RED, YELLOW = (230, 40, 40, 255), (250, 204, 21, 255)
#: Width the controls get at least in a narrow window.
MIN_CONTROLS = 430.0
DIALOGS = {
    "save_settings": (
        "Save settings",
        "save",
        False,
        "Settings (*.json)",
        "burst_fcs_settings.json",
    ),
    "save_pairs": ("Save channel pairs", "save", False, "JSON (*.json)", "burst_fcs_pairs.json"),
    "export_curves": ("Export curves", "save", False, "JSON (*.json)", "burst_fcs_curves.json"),
}


class BurstFcsApp(RestsWhenIdle, TourTarget, ImApp):
    """The window: controls (Inputs, Settings, Detector setup) left; correlation, distribution and curve list right."""

    def __init__(self, controller: BurstFcsController | None = None):
        self.window_size = window_size(SPEC, (1100, 720))
        self.controller = controller or BurstFcsController()
        self.panel = BurstFcsPanel(self)
        self.selected_file = None
        self.selected_pair = None
        self.dialog = None
        self.dialog_action = ""
        self.pairs_json = ""
        self.item_rects: dict = {}
        self.forms: dict = {}
        self._limits: dict = {}
        self._layout_width = None
        self.file_window = DialogWindow(
            "Burst FCS file chooser", size=(560.0, 420.0), key="burst_fcs_files"
        )
        self.pairs_window = DialogWindow(
            "Channel pairs (JSON)", size=(480.0, 360.0), key="burst_fcs_pairs"
        )
        self.setup = ChannelDefinitionWidget(host_app=self, on_changed=self._definition_changed)
        self._setup_name = self.setup.model.current_name
        self.help_window = EmTkHelpWindow(
            title="Burst-wise FCS - Help",
            resource=HERE / "help.md",
            owner=self,
            on_start_guide=lambda: self.tour.start(),
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            get_target_rect=lambda k: self.item_rects.get(k),
            owner=self,
            wait_for_controls=True,
            on_step_change=lambda _i, step: step.get("tab") and self.select_tab(step["tab"]),
        )
        self.tab = "Inputs"
        self.docks = DockManager(
            Split(
                "h",
                0.38,
                Split("v", 0.13, Region("toolbar"), Region("controls")),
                Split(
                    "v",
                    0.5,
                    Region("correlation"),
                    Split(
                        "h",
                        0.6,
                        Region("curves"),
                        Split("v", 0.5, Region("diffusion_times"), Region("distribution")),
                    ),
                ),
            ),
            name="burst_fcs",
        )
        self.docks.add_window(
            "toolbar", "Burst-wise FCS", self.draw_toolbar, dock="toolbar", closable=False
        )
        self.docks.add_window("inputs", "Inputs", self.draw_inputs, dock="controls", closable=False)
        self.docks.add_window(
            "settings", "Settings", self.draw_settings, dock="controls", closable=False
        )
        self.docks.add_window(
            "setup", "Detector setup", self.draw_setup, dock="controls", closable=False
        )
        self.docks.add_window(
            "correlation",
            "Correlation G(t)",
            self.draw_correlation,
            dock="correlation",
            closable=False,
        )
        self.docks.add_window(
            "diffusion_times",
            "Diffusion times",
            self.draw_diffusion_times,
            dock="diffusion_times",
            closable=False,
        )
        self.docks.add_window(
            "distribution",
            "Distribution P(τ_D)",
            self.draw_distribution,
            dock="distribution",
            closable=False,
        )
        self.docks.add_window("curves", "Curves", self.draw_curves, dock="curves", closable=False)
        self.native_layouts = {"main": self.docks}
        super().__init__(self._render)

    # -- helpers ------------------------------------------------------------------------------------------ #
    def select_tab(self, name):
        """Bring a tab of the controls forward (the guide does it per step)."""
        self.tab = name
        self.docks.focus(
            {"Inputs": "inputs", "Settings": "settings", "Detector setup": "setup"}.get(name, name)
        )

    def _used(self, name):
        self.tour.notify_used(name)

    def form(self, name, spec=None, panel=None):
        state = self.forms.setdefault(name, FormState(on_used=self._used))
        state.rects.clear()
        draw_form(spec or SPEC[name], panel or self.panel, state, titles=False)
        self.item_rects.update(state.rects)
        for source, alias in ALIASES.items():
            if source in state.rects:
                self.item_rects[alias] = state.rects[source]

    # -- the dialogs and the demonstration data ------------------------------------------------------------ #
    def choose(self, action):
        title, mode, multiple, filters, filename = DIALOGS[action]
        self.dialog_action = action
        # not-input: saved settings, pairs and exported curves (outputs); they come back as setups
        self.dialog = FileDialog(
            title, mode=mode, multiselect=multiple, filters=filters, filename=filename
        )
        self.file_window.title = title
        self.file_window.show()

    def _answer(self, paths):
        c, action = self.controller, self.dialog_action
        try:
            if action == "save_settings":
                c.save_settings(self._suffix(paths[0]))
            elif action == "save_pairs":
                c.save_pairs(self._suffix(paths[0]))
            elif action == "export_curves":
                c.export_curves(self._suffix(paths[0]))
        except Exception as exc:  # noqa: BLE001 - shown on the status line
            c.status = error_line(exc)

    @staticmethod
    def _suffix(path):
        return str(Path(path).with_suffix(".json")) if not Path(path).suffix else str(path)

    def show_pairs_json(self):
        self.pairs_json = json.dumps(self.controller._pair_presets, indent=2)
        self.pairs_window.show()

    def load_example(self):
        """Create or reuse the cached demonstration stream and list its burst table."""
        from ..demo import demo_folder, make_demo

        folder = demo_folder()
        try:
            table = make_demo(folder)
        except Exception as exc:  # noqa: BLE001
            self.controller.status = f"Error: could not write the demonstration data: {exc}"
            return
        self.controller.add_files([str(table)])
        if (
            not self.controller._pair_presets
            or self.controller.pairs_text.count("donor_ACF")
            and len(self.controller._pair_presets) == 1
        ):
            self.controller.apply_pairs(
                json.dumps(
                    [
                        {"pair_name": "ACF_0", "chs_a": [0], "chs_b": [0]},
                        {"pair_name": "ACF_1", "chs_a": [1], "chs_b": [1]},
                        {"pair_name": "cross_01", "chs_a": [0], "chs_b": [1]},
                    ]
                )
            )
        self.controller.status = "Demonstration data added (8 bursts, two detectors)."
        self._used("load_example")

    def _definition_changed(self, settings):
        """Adopt detector edits, including same-name shared hub revisions, once."""
        name = str(settings.get("setup_name") or "")
        self._setup_name = name
        if settings.get("detectors"):
            self.controller.adopt_setup(name, settings["detectors"])

    def adopt_current_setup(self):
        model = self.setup.model
        detectors = model.get_settings().get("detectors", {})
        if self.controller.adopt_setup(model.current_name or "", detectors):
            self._used("use_setup")

    # -- the windows ---------------------------------------------------------------------------------------- #
    def draw_toolbar(self, box):
        tool_header(
            self,
            example=self.load_example,
            example_tip=tr(
                "Generate a small deterministic demonstration data set (photon stream and burst table) and add it."
            ),
            enabled=not self.controller.running,
            separator=False,
        )
        self.form("toolbar")
        self.form("progress") if self.controller.running else self.form("status")

    def draw_inputs(self, box):
        from emtk.view_form import FormState

        from chisurf.plugins.burst.workspace_io import NamedWorkspaceInput, input_spec

        if not hasattr(self, "_input"):
            self._input = NamedWorkspaceInput("burst_fcs_correlator", "bursts", app=self)
            self._input_spec = input_spec(HERE.parent / "manifest.json", "bursts")
            self._input_form = FormState()
        self._input.workspace_input_on_used = self._used
        self._input_form.on_used = self._used
        self._input_form.rects.clear()
        draw_form(self._input_spec, self._input, self._input_form)
        self.item_rects.update(self._input_form.rects)
        im.text_unformatted(tr("Burst runs in this analysis"))
        self.form("files")
        im.text_unformatted(tr("FCS channel pairs"))
        im.set_item_tooltip(tr(SPEC["pairs"]["sections"][0]["description"]))
        self.remember("pair_heading")
        self.form("pairs")
        self.remember("inputs", tuple(box))

    def draw_settings(self, box):
        self.form("correlator")
        self.form("fitting")
        self.form("settings_files")
        self.remember("settings", tuple(box))

    def draw_setup(self, box):
        self.form("setup_button")
        self.setup.draw()

    def draw_curves(self, box):
        self.form("curves")
        self.remember("curves_window", tuple(box))

    def visible_diffusion_times(self):
        """Finite fitted times from every row passing the curve table's filter."""
        state = self.forms.get("curves")
        binding = state.tables.get("curve_rows") if state is not None else None
        if binding is None:
            rows = self.panel.curve_rows()
        else:
            rows = [binding.record(index) for index in binding.control.order()]
        values = np.asarray(
            [row.get("td", np.nan) for row in rows if isinstance(row, dict)], dtype=float
        )
        return values[np.isfinite(values) & (values > 0)]

    def draw_diffusion_times(self, box):
        values = self.visible_diffusion_times()
        self.item_rects["diffusion_histogram"] = self._plot_box()
        if implot.begin_plot(
            "##diffusion_histogram", im.get_content_region_avail(), implot.FLAGS_NO_LEGEND
        ):
            implot.setup_axes("Diffusion time τ_D (ms)", "Curves")
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            if values.size:
                lo, hi = float(values.min()), float(values.max())
                if lo == hi:
                    lo, hi = lo / 1.2, hi * 1.2
                edges = np.geomspace(lo, hi, min(40, max(5, int(np.sqrt(values.size)))) + 1)
                counts, edges = np.histogram(values, bins=edges)
                x, y = np.repeat(edges, 2), np.concatenate([[0], np.repeat(counts, 2), [0]])
                self._frame("diffusion_histogram", x, y, from_zero=True)
                implot.plot_line("##times", x, y)
            else:
                implot.setup_axes_limits(1e-6, 30.0, 0.0, 1.0, implot.COND_ALWAYS)
                plot_hint(tr("No fitted diffusion times"))
            implot.end_plot()
            im.set_item_tooltip(
                tr("Histogram of fitted diffusion times in the filtered curve list.")
            )

    # -- the plots ---------------------------------------------------------------------------------------------- #
    def _frame(self, key, x, y, from_zero=False):
        """Frame the data when it changes, leave the view alone while only the user moved it.

        *from_zero*: the axis of a count or a probability starts at 0, whatever the smallest is.
        """
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        keep = np.isfinite(x) & np.isfinite(y) & (x > 0)
        if not keep.any():
            return
        x, y = x[keep], y[keep]
        sig = tuple(round(float(v), 9) for v in (x.min(), x.max(), y.min(), y.max()))
        if self._limits.get(key) == sig:
            return
        self._limits[key] = sig
        pad = 0.06 * ((y.max() - y.min()) or abs(y.max()) or 1.0)
        implot.setup_axes_limits(
            x.min() / 1.3,
            x.max() * 1.3,
            0.0 if from_zero else float(y.min()) - pad,
            float(y.max()) + pad,
            implot.COND_ALWAYS,
        )

    def draw_correlation(self, box):
        m = self.controller._model
        series = m.corr_plot_series()
        self.item_rects["correlation_plot"] = self._plot_box()
        if implot.begin_plot("##correlation", (-1, -1), 0 if series else implot.FLAGS_NO_LEGEND):
            implot.setup_axes("Correlation time t_c (ms)", "G")
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            if series:
                implot.setup_legend()
                x = np.concatenate([np.asarray(s["x"], dtype=float) for s in series])
                y = np.concatenate([np.asarray(s["y"], dtype=float) for s in series])
                self._frame("corr", x, y)
                for s in series:
                    sx, sy = np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)
                    ok = np.isfinite(sx) & np.isfinite(sy) & (sx > 0)
                    implot.set_next_line_style(
                        ink() if s["name"] == "data" else RED, float(s.get("width", 1.5))
                    )
                    implot.plot_line(s["name"], sx[ok], sy[ok])
                lo = m.tmin_fit if m.tmin_fit > 0 else float(np.nanmin(x[x > 0]))
                hi = m.tmax_fit if m.tmax_fit > 0 else float(np.nanmax(x))
                left = implot.drag_line_x(201, float(lo), (90, 160, 240, 255))
                right = implot.drag_line_x(202, float(hi), (90, 160, 240, 255))
                plot_y = implot.get_plot_pos()[1]
                plot_h = implot.get_plot_size()[1]
                for key, value in (("fit_min_line", lo), ("fit_max_line", hi)):
                    self.item_rects[key] = (
                        implot.plot_to_pixels(value, 0.0)[0] - 5.0,
                        plot_y,
                        10.0,
                        plot_h,
                    )
                if not self.controller.running and (left.modified or right.modified):
                    a, b = sorted((max(float(left.value), 0.0), max(float(right.value), 0.0)))
                    m.tmin_fit, m.tmax_fit = a, b
                    self._used("fit_min_line" if left.modified else "fit_max_line")
            else:
                implot.setup_axes_limits(1e-4, 1e2, 0.0, 1.0, implot.COND_ALWAYS)
                plot_hint(tr("Run FCS, then select a curve"))
            implot.end_plot()
            im.set_item_tooltip(
                tr(
                    "The selected burst's correlation curve and its fit (red). Drag the two vertical lines to set the fit window t_min and t_max; the wheel zooms."
                )
            )

    def draw_distribution(self, box):
        series = self.controller._model.dist_plot_series()
        self.item_rects["distribution_plot"] = self._plot_box()
        if implot.begin_plot(
            "##distribution", im.get_content_region_avail(), 0 if series else implot.FLAGS_NO_LEGEND
        ):
            implot.setup_axes("Diffusion time τ_D (ms)", "P")
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            if series:
                implot.setup_legend()
                for s in series:
                    sx, sy = np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)
                    self._frame("dist", sx, sy, from_zero=True)
                    colour = readable(YELLOW)
                    implot.set_next_line_style(colour, 2.0)
                    if s.get("marker"):
                        implot.set_next_marker_style(implot.MARKER_CIRCLE, 4.0, colour, 0.0, colour)
                        implot.plot_scatter(tr(s["name"]), sx[sx > 0], sy[sx > 0])
                        # one time holds the whole distribution
                        implot.set_next_line_style(colour, 2.0)
                        implot.plot_line("##one_time", np.repeat(sx, 2), np.array([0.0, sy[0]]))
                    else:
                        implot.plot_line(s["name"], sx[sx > 0], sy[sx > 0])
            else:
                implot.setup_axes_limits(1e-6, 30.0, 0.0, 1.0, implot.COND_ALWAYS)
                plot_hint(tr("MaxEnt mode only"))
            implot.end_plot()
            im.set_item_tooltip(
                tr(
                    "Simple fitted diffusion time: one estimate point. MaxEnt mode shows the diffusion-time distribution P(τ_D)."
                )
            )

    @staticmethod
    def _plot_box():
        x, y = im.get_cursor_screen_pos()
        w, h = im.get_content_region_avail()[:2]
        return (float(x), float(y), float(w), float(h))

    # -- one frame ----------------------------------------------------------------------------------------- #
    def _render(self):
        c = self.controller
        c.poll()
        vp = im.get_main_viewport()
        frame = (0.0, 0.0, float(vp.size[0]), float(vp.size[1]))
        if self._layout_width != frame[2]:
            self._layout_width = frame[2]
            self.docks.layout.ratio = max(0.38, min(0.55, MIN_CONTROLS / max(frame[2], 1.0)))
            bottom = self.docks.layout.second.second
            narrow = frame[2] * (1.0 - self.docks.layout.ratio) < 480.0
            bottom.axis, bottom.ratio = ("v", 0.45) if narrow else ("h", 0.6)
        name = self.setup.model.current_name
        if name != self._setup_name:
            self._setup_name = name
            if name:
                self.adopt_current_setup()
        self.docks.draw(frame)
        if self.help_window.open:
            self.help_window.draw(frame)
        if self.tour.active:
            self.tour.draw(*vp.size)
        if self.dialog:
            closed = self.file_window.begin(frame) == "close"
            result = self.dialog.draw()
            self.file_window.end()
            if closed or result is False:
                self.dialog = None
            elif result:
                self.dialog = None
                self._answer(result)
        elif self.file_window.open:
            self.file_window.hide()
        if self.pairs_window.open:
            closed = self.pairs_window.begin(frame) == "close"
            im.text_wrapped(self.pairs_json)
            self.pairs_window.end()
            if closed:
                self.pairs_window.hide()
        self.setup.draw_dialogs(frame)
        self.setup.poll()

    def close(self):
        self.setup.close()
        self.controller.close()


def create_app(**kwargs):
    from chisurf.emtk.i18n import install

    install()
    return BurstFcsApp(**kwargs)


def receive_bursts(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): list the burst runs ``payload["files"]``
    (runs of measurement containers, ``m000.pto/<run>``) from the Datasets workspace."""
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.burst.workspace_io import recorded_setup_for_runs
    from chisurf.plugins.core.formats.address import container_of

    files = payload.get("files") or []
    files = [read_address(str(f)) for f in (files if isinstance(files, list) else [files])]
    setup = recorded_setup_for_runs(files)
    if setup:
        app.setup.load_definition(setup)
    selected = payload.get("ranges")
    if selected is not None:
        ranges = {
            str(Path(container_of(read_address(str(k)))).resolve()): [
                (int(a), int(b)) for a, b in value
            ]
            for k, value in selected.items()
        }
        by_file = {}
        for path in files:
            container = str(Path(container_of(path)).resolve())
            if container not in ranges:
                raise ValueError(f"No selected burst ranges supplied for {path}")
            by_file[str(path)] = ranges[container]
        app.controller.selection_ranges.update(by_file)
        app.controller.selection_label = str(payload.get("selection") or "")
        app.controller.selection_artifact = payload.get("selection_artifact")
        if not setup:
            # Do not use the standalone demonstration's hard-coded channels.
            app.controller._pair_presets = []
            app.controller.enabled_pairs = set()
            app.controller.pairs_text = "[]"
    app.controller.add_files(files)
    app.controller.status = (
        f"{len(app.controller.files)} input(s) listed."
        if setup or selected is None
        else "No recorded detector setup; choose channel pairs before running FCS."
    )


def receive_settings(app, payload: dict) -> None:
    """Hand-off receiver (``settings``): apply saved correlator settings, a setup row of the
    Datasets workspace (``payload["settings"]``)."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("settings")
    if not address:
        raise ValueError("no settings picked")
    app.controller.load_settings(read_address(str(address)))


def receive_pairs(app, payload: dict) -> None:
    """Hand-off receiver (``pairs``): take the channel pairs of a detector setup or pairs file from
    the workspace (a ``setup`` row)."""
    from chisurf.core.plugin.workspace_input import read_address

    app.controller.apply_pairs(Path(read_address(str(payload["file"]))).read_text(encoding="utf-8"))


def receive_burst_ids(app, payload: dict) -> None:
    """Hand-off receiver (``burst_ids``): list the runs of the exported Burst IDs with their
    intervals; the correlation is set up by the user."""
    from chisurf.plugins.burst.burst_ids_input import selection_payload

    given = selection_payload(payload["ids"])
    receive_bursts(
        app,
        {
            "files": given["runs"],
            "ranges": given["ranges"],
            "selection": given["selection"],
            "selection_artifact": given["selection_artifact"],
        },
    )
