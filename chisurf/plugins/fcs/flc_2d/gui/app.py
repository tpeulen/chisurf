"""Native emtk 2D-FLCS tool (form from ``flc_2d_emtk.view.json``).

The spec is drawn by :func:`emtk.view_form.draw_form`; the two lifetime maps, the
three line plots and the L-curve are the spec's ``custom`` sections, drawn by
callbacks registered in :attr:`emtk.view_form.FormState.custom`. All state and work
is in :class:`~.model.FlcModel`; opening a stream,
simulating one and the analysis run on a :class:`chisurf.emtk.jobs.SnapshotJob`.

The top-level sections of the spec become docked windows: *Settings* (status line,
Open / IRF / Sim / Run and the parameters) on the left, and the result windows as
tabs on the right.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form, draw_sections

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.image_canvas import ImageCanvas
from chisurf.emtk.jobs import SnapshotJob
from chisurf.emtk.plot_ink import readable
from chisurf.plugins.emtk_layout import tool_header, window_size

from .model import FlcModel

HERE = Path(__file__).parent

#: Series colours of the model's plot sources (single-letter colour codes -> RGBA).
COLOURS = {
    "y": (255, 215, 0, 255),
    "c": (0, 200, 220, 255),
    "m": (220, 60, 220, 255),
    "g": (40, 190, 60, 255),
    "r": (235, 50, 50, 255),
}

#: Window keys, in the order of the spec's top-level sections.
WINDOW_KEYS = (
    "toolbar",
    "settings",
    "spectrum_image",
    "residual_image",
    "lifetime_series",
    "correlation_series",
    "lcurve_data",
    "irf_series",
)


def _spec_keys(section: dict) -> set[str]:
    """Every ``attr`` and ``action`` named below *section* (what a guide step can point at)."""
    keys: set[str] = set()
    if section.get("attr"):
        keys.add(section["attr"])
    for button in section.get("buttons") or []:
        keys.add(button["action"])
    for child in section.get("sections") or []:
        keys |= _spec_keys(child)
    return keys


class FlcApp(ImApp):
    """2D-FLCS: build the 2D-FDC, invert it to a lifetime map and read the exchange."""

    def __init__(self, model: FlcModel | None = None) -> None:
        self.model = model or FlcModel()
        self.job = SnapshotJob(self.model, stoppable=("run", "simulate"))
        self.model.add_observer(self._on_event)
        self.spec = json.loads((HERE / "flc_2d_emtk.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(self.spec, (1100, 720))
        self.windows = self.spec["sections"][0]["sections"]
        self.form = FormState()
        self.form.custom.update(
            image=self._draw_image,
            series_plot=self._draw_series_plot,
            lcurve=self._draw_lcurve,
        )
        from chisurf.plugins.tttr.workspace_io import NamedWorkspaceInput

        #: The stream and the IRF come from the Datasets workspace (their Input sections).
        self.inputs = {
            name: NamedWorkspaceInput("flc-2d", name, self, height=72) for name in ("stream", "irf")
        }
        self._settings_keys = _spec_keys(self.windows[1])
        self.canvases: dict[str, ImageCanvas] = {}
        self._image_ids: dict[str, int] = {}
        self.item_rects: dict[str, tuple] = {}
        self.error = ""
        self._reported_error = ""
        self._job_method = ""
        self.help_window = EmTkHelpWindow(
            title="2D-FLCS — Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key) or self.form.rects.get(key),
        )
        self.docks = DockManager(
            Split("v", 0.12, Region("bar"), Split("h", 0.36, Region("settings"), Region("results")))
        )
        # The stream and the IRF are picked in the Data tab, the first thing to do; Settings beside it.
        self.docks.add_window("data", tr("Data"), self._draw_data, dock="settings", closable=False)
        for key, section in zip(WINDOW_KEYS, self.windows):
            # The toolbar (status line and buttons) on top, the settings left, the results right:
            # a run shows its map beside the settings that made it.
            self.docks.add_window(
                key,
                section["title"],
                self._result_drawer(section),
                dock={"toolbar": "bar", "settings": "settings"}.get(key, "results"),
                closable=False,
            )
        super().__init__(self.render, continuous=False)

    # ── jobs ───────────────────────────────────────────────────────────
    def start_job(self, method: str, *args: Any) -> bool:
        """Run the model method *method* on a snapshot in a worker thread."""
        self.model.error_text = ""
        self._reported_error = ""
        started = self.job.start(method, *args)
        if started:
            self._job_method = method
            self.model.busy = True
        return started

    def run_simulated(self) -> None:
        """Analyse the stream just simulated (the example's second job)."""
        self._job_finished("simulate")  # the guide's step "the stream is there" is done
        self.start_job("run")

    def _on_event(self, event: str) -> None:
        """Turn the buttons' ``start_*`` announcements into work (draw thread only)."""
        if event == "start_run":
            self.start_job("run")
        elif event == "start_simulate":
            self.start_job("simulate")

    def animating(self) -> bool:
        """Keep drawing while a worker runs, so its result appears."""
        return self.job.busy or super().animating()

    # ── one frame ──────────────────────────────────────────────────────
    def render(self) -> None:
        self.job.poll()
        self.model.busy = self.job.busy
        if self.job.busy:
            self.model.status_text = self.job.progress or self.model.status_text
        if self.job.error and self.job.error != self._reported_error:
            self._reported_error = self.job.error
            self.model.error_text = self.job.error
        if self._job_method and not self.job.busy:
            self._job_finished(self._job_method)
            self._job_method = ""
        vp = im.get_main_viewport()
        box = (*vp.pos, *vp.size)
        self.form.rects.clear()
        self._follow_tour()
        self.docks.draw(box)
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    def _job_finished(self, method: str) -> None:
        """Release the tour's outcome steps: the stream is there, the analysis has run."""
        if self.model.error_text:
            return
        if method == "simulate":
            self.tour.notify_used("load_example")
        elif method == "run":
            self.tour.notify_used("Run")

    def _follow_tour(self) -> None:
        """Bring the window or panel the tour points at into view."""
        if not (self.tour.active and self.tour.steps):
            return
        key = self.tour._target_key(self.tour.steps[self.tour.step_idx].get("target"))
        for window_key, section in zip(WINDOW_KEYS, self.windows):
            if key == section.get("title") and window_key != "toolbar":
                self.docks.focus(window_key)
        if key in self._settings_keys:
            self.docks.focus("settings")
        if key.startswith("sim_"):
            self.form.folds["Simulator"] = True

    # ── windows ────────────────────────────────────────────────────────
    def _collect_rects(self) -> None:
        """Name the controls by the labels the guide points at."""
        rects = self.form.rects
        for key, name in (
            ("Open", "workspace_input_stream"),
            ("IRF", "workspace_input_irf"),
            ("Run", "request_run"),
        ):
            if name in rects:
                self.item_rects[key] = rects[name]

    def _draw_window(self, section: dict) -> None:
        """Draw one window's section; the toolbar also names the buttons the guide points at."""
        if section.get("title") == "Toolbar":
            tool_header(
                self,
                example=self.load_example,
                example_tip=tr("Generate a synthetic two-state exchange photon stream."),
                enabled=not self.job.busy,
                separator=False,
            )
        # A panel's title is its tab's; a custom section draws its own caption.
        if section.get("type") == "panel":
            draw_sections(section.get("sections") or [], self.model, self.form, 1, True)
        else:
            draw_sections([section], self.model, self.form)
        self._collect_rects()
        if self.error and section.get("title") == "Toolbar":
            im.text_wrapped(self.error)

    def _result_drawer(self, section: dict):
        """Return the draw function of one result window."""

        def draw(box: Any) -> None:
            self._draw_window(section)

        return draw

    def _caption(self, section: dict, state: FormState) -> None:
        """The window's title line; its tooltip is the section's description."""
        title = section.get("title", "")
        im.text_unformatted(title)
        im.set_item_tooltip(section.get("description", ""))
        self.item_rects[title] = state.rects[title] = im.get_item_rect()

    # ── custom section: a lifetime map ─────────────────────────────────
    def _draw_image(self, section: dict, model: FlcModel, state: FormState, width: float) -> None:
        """The 2D-FLCS map or its residual, with the shared colormap."""
        self._caption(section, state)
        target = section["target"]
        canvas = self.canvases.get(target)
        if canvas is None:
            canvas = self.canvases[target] = ImageCanvas(target)
            canvas.colormap = "viridis"
        image = getattr(model, target)()
        if canvas.colormap != model.colormap and model.colormap in (
            "magma",
            "inferno",
            "viridis",
            "gray",
        ):
            canvas.colormap = model.colormap
        if image is not None and self._image_ids.get(target) != id(image):
            self._image_ids[target] = id(image)
            canvas.reset()
        if image is None:
            im.text_disabled(tr("Run the analysis to see this map."))
            return
        x_label, y_label, ticks = model.image_axes(target)
        canvas.axis_labels, canvas.axis_ticks = (x_label, y_label), (ticks, ticks)
        canvas.draw(image, pick_enabled=False)
        if canvas.colormap != model.colormap:
            model.colormap = canvas.colormap

    # ── custom section: line series ────────────────────────────────────
    def _draw_series_plot(
        self, section: dict, model: FlcModel, state: FormState, width: float
    ) -> None:
        """A plot of the model's ``source`` series (``x``, ``y``, ``color``, ``name``)."""
        self._caption(section, state)
        series = getattr(model, section["source"])()
        log_x = bool(section.get("log_x"))
        height = max(120.0, im.get_content_region_avail()[1] - 6.0)
        if implot.begin_plot("##" + section["source"], (-1.0, height)):
            implot.setup_axes(section.get("x_label", ""), section.get("y_label", ""))
            implot.setup_legend()
            if log_x:
                implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
                if not series:
                    implot.setup_axis_limits(implot.AXIS_X1, 0.1, 10.0, implot.COND_ONCE)
            for item in series:
                x = np.asarray(item["x"], dtype=float)
                y = np.asarray(item["y"], dtype=float)
                keep = np.isfinite(x) & np.isfinite(y) & ((x > 0) if log_x else True)
                if not keep.any():
                    continue
                implot.set_next_line_style(
                    readable(COLOURS.get(item.get("color", "y"), COLOURS["y"])),
                    float(item.get("width", 1)) + 0.5,
                )
                implot.plot_line(str(item.get("name", "")), x[keep], y[keep])
            implot.end_plot()

    # ── custom section: the L-curve ────────────────────────────────────
    def _draw_lcurve(self, section: dict, model: FlcModel, state: FormState, width: float) -> None:
        """Residual against solution norm (log-log); the corner is marked."""
        self._caption(section, state)
        data = getattr(model, section["target"])()
        height = max(120.0, im.get_content_region_avail()[1] - 6.0)
        if implot.begin_plot("##lcurve", (-1.0, height)):
            implot.setup_axes("residual norm", "solution norm")
            implot.setup_legend()
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            if data is None:
                implot.setup_axes_limits(0.1, 10.0, 0.1, 10.0, implot.COND_ONCE)
            else:
                x = np.asarray(data.residual_norm, dtype=float)
                y = np.asarray(data.solution_norm, dtype=float)
                keep = np.isfinite(x) & np.isfinite(y) & (x > 0) & (y > 0)
                implot.set_next_line_style(COLOURS["c"], 2.0)
                implot.plot_line("L-curve", x[keep], y[keep])
                corner = int(data.corner_index)
                if 0 <= corner < len(x) and x[corner] > 0 and y[corner] > 0:
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 8.0, COLOURS["r"])
                    implot.plot_scatter("chosen", np.array([x[corner]]), np.array([y[corner]]))
            implot.end_plot()

    def load_example(self) -> None:
        """The demo affordance: simulate the example stream, then run the analysis."""
        from chisurf.plugins.fcs.flc_2d.demo import load_into

        load_into(self)

    # ── the workspace inputs ───────────────────────────────────────────
    def _draw_data(self, box: Any) -> None:
        """The Data tab: the photon stream and the IRF, picked from the Datasets workspace."""
        for name, caption, tip in (
            (
                "stream",
                "Photon stream",
                "Pick the photon stream from the Datasets workspace (drop photon files on the ChiSurf "
                "window to add them there).",
            ),
            (
                "irf",
                "IRF",
                "Pick a photon stream of the instrument response; its micro-time histogram becomes "
                "the IRF (IRF source: File).",
            ),
        ):
            im.text_disabled(tr(caption))
            im.set_item_tooltip(tr(tip))
            named = self.inputs[name]
            draw_form(named.spec, named, named.form)
            rect = named.form.rects.get("workspace_input_rows")
            if rect is not None:
                self.form.rects[f"workspace_input_{name}"] = rect

    def open_input(self, kind: str, path: str) -> bool:
        """Open the picked stream (``open_tttr``) or IRF (``open_irf``) in the worker; a failure
        is shown, never raised. Ignored while a worker runs."""
        if self.job.busy:
            return False
        self.error = ""
        self.model.folder = str(Path(path).parent)
        return self.start_job(kind, path)

    # ── persistence ────────────────────────────────────────────────────
    def export_settings(self) -> dict:
        """Settings to keep between sessions."""
        return self.model.export_settings()

    def restore_settings(self, state: dict) -> None:
        """Adopt settings from :meth:`export_settings`."""
        self.model.restore_settings(state)

    def close(self) -> None:
        """Nothing to release: workers are daemon threads and no file stays open."""


def receive_stream(app: FlcApp, payload: dict) -> bool:
    """The workspace's photon stream (``accepts[].from_workspace``): opened for the analysis."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("file")
    return bool(address) and app.open_input("open_tttr", read_address(str(address)))


def receive_irf(app: FlcApp, payload: dict) -> bool:
    """The workspace's IRF stream: its micro-time histogram becomes the instrument response."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("irf")
    return bool(address) and app.open_input("open_irf", read_address(str(address)))


def make_app() -> FlcApp:
    """Factory named by the manifest's ``entrypoints.emtk``."""
    return FlcApp()
