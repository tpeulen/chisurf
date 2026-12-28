"""Native emtk photon-counting-histogram tool (form from ``pch.view.json``).

The form is a view spec drawn by :func:`emtk.view_form.draw_form`; only the two
plots (intensity trace, histogram with its fit range) and the file dialog are
hand-drawn. All state and work is in :class:`~.model.PchModel`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.emtk.idle import RestsWhenIdle
from chisurf.emtk.jobs import SnapshotJob
from chisurf.plugins.emtk_layout import action_button, tool_header, window_size

from .model import PchModel

HERE = Path(__file__).parent

#: Ids of the two fit-range lines on the histogram plot.
_LINE_LOW, _LINE_HIGH = 101, 102


class PchApp(RestsWhenIdle, ImApp):
    """Photon Counting Histogram: load, compute, fit and save."""

    tour: EmTkGuidedTour

    def __init__(self, model: PchModel | None = None) -> None:
        self.model = model or PchModel()
        self.job = SnapshotJob(
            self.model, stoppable=("load_example_now", "load_pending", "compute_now", "fit_now")
        )
        self.model.runner = self.start_job
        self.spec = json.loads((HERE / "pch.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(self.spec, (1100, 720))
        self.form = FormState()
        from chisurf.plugins.tttr.workspace_io import NamedWorkspaceInput

        #: The Input section: the workspace's photon streams (manifest ``accepts`` "file").
        self.workspace_input = NamedWorkspaceInput("pch", "file", self, height=60)
        self.workspace_input.workspace_input_on_used = lambda _key: self.tour.notify_used("load")
        self.form.custom["workspace_input"] = lambda s, m, st, w: self._draw_input()
        self.dialog: FileDialog | None = None
        self.dialog_kind = ""
        self.item_rects: dict[str, tuple] = {}
        self.help_window = EmTkHelpWindow(
            title="PCH Analysis — Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key) or self.form.rects.get(key),
        )
        self.form.on_used = self.tour.notify_used
        self._outcome: tuple[str | None, int | None, int | None] = (None, None, None)
        self._reported_error = ""
        self.docks = DockManager(Split("h", 0.6, Region("plots"), Region("settings")))
        self.docks.add_window(
            "plots", "Photon counting histogram", self.draw_plots, dock="plots", closable=False
        )
        self.docks.add_window(
            "settings", "PCH settings", self.draw_settings, dock="settings", closable=False
        )
        super().__init__(self.render)

    # ── jobs ───────────────────────────────────────────────────────────
    def start_job(self, method: str) -> bool:
        """Run the model method *method* on a snapshot in a worker thread."""
        self._reported_error = ""
        return self.job.start(method)

    # ── one frame ──────────────────────────────────────────────────────
    def render(self) -> None:
        self.job.poll()
        self.model.busy = self.job.busy
        if self.job.error and self.job.error != self._reported_error:
            # A worker that raised: show it once; the model clears it on the next action.
            self._reported_error = self.job.error
            self.model.error_text = f"{self.job.error}"
        vp = im.get_main_viewport()
        box = (*vp.pos, *vp.size)
        self.form.rects.clear()
        self._open_requested_dialog()
        self.docks.draw(box)
        self._draw_dialog(box)
        self._tour_outcomes()
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    def _tour_outcomes(self) -> None:
        """Tell the tour when a file is loaded, a histogram computed or a fit done.

        The tour waits for the outcome, not the press. Each outcome step is highlighted on
        what produces it: the Input section (a picked stream), Compute, Fit.
        """
        if "workspace_input_rows" in self.item_rects:
            self.item_rects["file_loaded"] = self.item_rects["workspace_input_rows"]
        for key, button in (("computed", "compute"), ("fitted", "fit")):
            if button in self.form.rects:
                self.item_rects[key] = self.form.rects[button]
        model = self.model
        now = (
            model.filename or None,
            id(model.result) if model.result else None,
            id(model.fit_result) if model.fit_result else None,
        )
        for key, before, current in zip(("file_loaded", "computed", "fitted"), self._outcome, now):
            if current is not None and current != before:
                self.tour.notify_used(key)
        self._outcome = now

    # ── windows ────────────────────────────────────────────────────────
    def draw_settings(self, box: Any) -> None:
        """The form window: Help, Guide, Load example, then the spec."""
        tool_header(
            self,
            example=self.model.load_example,
            example_tip=tr(
                "Load a simulated photon stream of one diffusing species with a known brightness "
                "(3 photons per molecule per 20 µs bin), and set the channel and bin time to match."
            ),
        )
        draw_form(self.spec, self.model, self.form)

    def draw_plots(self, box: Any) -> None:
        """The intensity trace above the histogram."""
        _, avail_h = im.get_content_region_avail()[:2]
        height = max(80.0, (avail_h - 8.0) / 2.0)
        self._trace_plot(height)
        self._histogram_plot(height)

    def _trace_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("Intensity trace##trace", (-1.0, height), implot.FLAGS_NO_LEGEND):
            implot.setup_axes("Time (s)", "Photon Counts")
            if len(model.trace_x):
                if model.selection_ranges is None:
                    implot.plot_line("counts", model.trace_x, model.trace_y)
                else:
                    implot.plot_scatter("counts", model.trace_x, model.trace_y)
            implot.end_plot()
        self.item_rects["trace_plot"] = im.get_item_rect()

    def _histogram_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("Photon counting histogram##hist", (-1.0, height)):
            implot.setup_axes("Photon Count k", "P(k)")
            implot.setup_legend()
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            k, p = model.histogram_points()
            measured = np.asarray(p, dtype=float)
            measured = measured[measured > 0]
            if measured.size:
                # Scale to the measured P(k), padded a factor 3 each way: autoscaled to
                # the fit, a model tail at 1e-27 squeezed the data into the top quarter
                # and P(0) sat on the frame. A changed histogram is a new request.
                implot.setup_axis_limits(
                    implot.AXIS_Y1, float(measured.min()) / 3.0, float(measured.max()) * 3.0
                )
            if len(k):
                implot.plot_scatter("P(k)", k, p)
            kf, pf = model.fit_curve()
            if len(kf):
                implot.plot_line("fit", kf, pf)
            # inside the plot: after end_plot() the last item is the legend
            place = (*implot.get_plot_pos(), *implot.get_plot_size())
            self.item_rects["region"] = place
            if model.result is not None:
                low = implot.drag_line_x(_LINE_LOW, float(model.fit_low))
                high = implot.drag_line_x(_LINE_HIGH, float(model.fit_high))
                if low.modified or high.modified:
                    model.set_region(float(low.value), float(high.value))
                    self.tour.notify_used("region")
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                "Drag the two vertical lines to choose the k range of the fit; "
                "the χ² of an existing fit is recomputed over it."
            )
        )

    def _draw_input(self) -> None:
        named = self.workspace_input
        draw_form(named.spec, named, named.form)
        if "workspace_input_rows" in named.form.rects:
            self.item_rects["workspace_input_rows"] = named.form.rects["workspace_input_rows"]
            self.item_rects["load"] = named.form.rects["workspace_input_rows"]

    # ── file dialog ────────────────────────────────────────────────────
    def _open_requested_dialog(self) -> None:
        """Turn the model's ``dialog`` request into a :class:`FileDialog`."""
        kind, self.model.dialog = self.model.dialog, ""
        if not kind or self.dialog is not None:
            return
        directory = self.model.folder or None
        if kind != "save":
            return  # the photon stream comes from the workspace (the Input section)
        self.dialog = FileDialog(
            "Save Base Name",
            mode="save",
            filename="results",
            filters="All Files (*)",
            directory=directory,
        )
        self.dialog_kind = kind

    def _draw_dialog(self, box: Any) -> None:
        if self.dialog is None:
            return
        if im.begin(self.dialog.title):
            result = self.dialog.draw()
            if result:
                self.dialog = None
                self.model.save_to(result[0])
            elif result is False:
                self.dialog = None
        im.end()

    # ── persistence ────────────────────────────────────────────────────
    def export_settings(self) -> dict:
        return self.model.export_settings()

    def restore_settings(self, state: dict) -> None:
        self.model.restore_settings(state)

    def close(self) -> None:
        """Nothing to release: workers are daemon threads and no file stays open."""


def receive_file(app: Any, payload: dict) -> bool:
    """The workspace's photon stream (``accepts[].from_workspace``): loaded for the histogram."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("file")
    if not address:
        return False
    return bool(app.model.open_file(read_address(str(address))))


def receive_bursts(app: Any, payload: dict) -> bool:
    """Open an ndX selection as independent, complete counting intervals."""
    from pathlib import Path

    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.burst.workspace_io import recorded_setup_for_runs
    from chisurf.plugins.core.formats.address import container_of

    files = [read_address(str(path)) for path in payload.get("files", [])]
    ranges = payload.get("ranges") or {}
    if len(files) != 1:
        raise ValueError("PCH currently accepts selected bursts from one measurement at a time.")
    container = str(Path(container_of(files[0])).resolve())
    by_container = {
        str(Path(container_of(read_address(str(path)))).resolve()): pairs
        for path, pairs in ranges.items()
    }
    selected = by_container.get(container)
    if not selected:
        raise ValueError("No selected burst intervals were supplied for the measurement.")
    setup = recorded_setup_for_runs(files)
    detectors = setup.get("detectors") or {}
    detector: dict = detectors.get("G|G") or next(iter(detectors.values()), {})
    app.model.pending_selection = {
        "file": container,
        "ranges": selected,
        "label": str(payload.get("selection") or ""),
        "artifact": payload.get("selection_artifact"),
        "channels": detector.get("chs") or [],
    }
    return app.model._run("load_selected")


def make_app() -> PchApp:
    """Factory named by the manifest's ``entrypoints.emtk``."""
    return PchApp()
