"""EMTK app for the IRF & BG calibration step: per-detector IRF, fit/IRF windows and backgrounds.

The controls are the Calibration panel of ``calibration.view.json``, drawn by
emtk's view_form over
:class:`~.view_model.CalibrationViewModel`; its ``path_list`` custom section is
the IRF file list drawn here. The spec's ``decay_conv`` section is the plot dock:
data and IRF decays with draggable fit (blue), IRF (green) and background (grey)
windows. The photon histograms are binned on a worker thread.
"""

from __future__ import annotations

import copy
import json
import queue
import threading
from pathlib import Path

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.emtk.status_colours import STATUS
from chisurf.plugins.emtk_layout import (
    action_button,
    action_caption,
    layout_spec,
    path_line,
    same_line_or_wrap,
    tool_header,
    window_size,
)

from .view_model import CalibrationViewModel

HERE = Path(__file__).parent


def _controls_spec(spec: dict) -> dict:
    """The spec's Calibration panel (its plot section is the plot dock)."""
    dock = spec["sections"][0]
    panel = next(s for s in dock["sections"] if s.get("title") == "Calibration")
    return layout_spec({"sections": panel["sections"]})


def label(text):
    return tr(text, context="ImgCalibration")


class CalibrationApp(TourTarget, ImApp):
    """Edit independently cached detector calibrations and publish deep snapshots."""

    def __init__(self, model=None, coordinator=None, **kwargs):
        self.model = model or CalibrationViewModel()
        self.coordinator = coordinator
        if coordinator is not None:
            self.model.publish = coordinator.set_calibration
        #: The calibration the other steps have (``None``: none was entered yet).
        self._published = None
        self.busy = False
        self.error = ""
        self.apply_error = ""
        self._messages = queue.SimpleQueue()
        self._failed_signature = None
        self.file_selection = -1
        self.item_rects = {}
        #: Which tab (``controls`` or ``data``) holds a tour target: the tour brings it forward.
        self._window_of = {"open_source": "data", "add_irf": "data"}
        primary = json.loads((HERE / "calibration.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(primary, (1100, 720))
        self.spec = _controls_spec(primary)
        self.form = FormState()
        self.form.custom["path_list"] = self.draw_irf_files
        from chisurf.plugins.tttr.workspace_io import NamedWorkspaceInput

        #: The source and the IRF files come from the Datasets workspace (Input sections).
        self.inputs = {
            name: NamedWorkspaceInput("img_calibration", name, self, height=72)
            for name in ("source", "irf")
        }
        self.plot_limits = None
        self.help = EmTkHelpWindow(
            title="IRF & BG — Help",
            resource=HERE / "help.md",
            owner=self,
            on_start_guide=self.start_guide,
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            get_target_rect=lambda key: self.item_rects.get(key) or self.form.rects.get(key),
            owner=self,
            wait_for_controls=True,
        )
        self.form.on_used = self.tour.notify_used
        for name, key in (("source", "open_source"), ("irf", "add_irf")):
            self.inputs[name].workspace_input_on_used = lambda _k, key=key: self.tour.notify_used(
                key
            )
        self.docks = DockManager(Split("h", 0.32, Region("controls"), Region("plot")))
        self.docks.add_window(
            "controls", label("Calibration"), self.controls, dock="controls", closable=False
        )
        self.docks.add_window("data", label("Data"), self.data, dock="controls", closable=False)
        self.docks.add_window("plot", label("Decay & IRF"), self.plot, dock="plot", closable=False)
        self.native_layouts = {"main": self.docks}
        super().__init__(self.render, continuous=False)

    def start_guide(self):
        self.tour.start()

    def data(self, box):
        """The Data tab: the source photon data and this detector's IRF files, picked from the
        Datasets workspace."""
        im.text_disabled(label("Open source photon data"))
        self.draw_input("source", "open_source")
        im.text_disabled(label("IRF files"))
        im.set_item_tooltip(label("Add photon files; dropped files are summed"))
        self.draw_input("irf", "add_irf")
        for key in ("open_source", "add_irf"):
            self._window_of[key] = "data"

    def _follow_tour(self):
        """Bring forward the tab (Calibration or Data) that holds the tour step's control."""
        if not (self.tour.active and self.tour.steps):
            return
        key = self.tour._target_key(self.tour.steps[self.tour.step_idx].get("target"))
        window = self._window_of.get(key, "controls" if key else None)
        if window and self.docks.active_tab("controls") != window:
            self.docks.focus(window)

    def draw_input(self, name, key):
        """The Input section *name*; its rows are the tour target *key*."""
        named = self.inputs[name]
        draw_form(named.spec, named, named.form)
        rect = named.form.rects.get("workspace_input_rows")
        if rect is not None:
            self.item_rects[key] = tuple(rect)

    def add_irfs(self, paths):
        if not self.model.display_detector:
            self.error = label("Choose a detector first")
            return False
        current = self.model.sel_irf_files
        for path in paths:
            path = str(path)
            if path not in current:
                current.append(path)
        self.model.sel_irf_files = current
        return True

    def apply_setup_settings(self, payload):
        self.model.apply_setup_settings(copy.deepcopy(payload))
        self.model._hist_cache.clear()

    def apply_pipeline_context(self, payload):
        self.model.apply_pipeline_context(payload)

    def request_histograms(self):
        signature = (self.model._hist_key(), repr(self.model.detectors))
        if self.busy or not self.model.needs_histograms() or signature == self._failed_signature:
            return
        snapshot = copy.copy(self.model)
        snapshot.detectors = copy.deepcopy(self.model.detectors)
        snapshot.calibration = copy.deepcopy(self.model.calibration)
        snapshot._hist_cache = {}
        snapshot._observers = []
        key = snapshot._hist_key()
        self.busy = True
        self.error = ""

        def worker():
            try:
                result = snapshot.ensure_histograms()
                self._messages.put((key, signature, result, ""))
            except Exception as exc:
                self._messages.put((key, signature, None, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        while not self._messages.empty():
            key, signature, hist, error = self._messages.get()
            self.busy = False
            # A setup/channel change can leave the same filename/detector key.
            # Cache only if the worker's complete detector definition still matches.
            if signature == (self.model._hist_key(), repr(self.model.detectors)):
                if hist is not None:
                    self.model._hist_cache[key] = hist
                self.error = error
                self._failed_signature = signature if error else None
        self.request_histograms()

    def retry(self):
        if not self.busy:
            self._failed_signature = None
            self.model._hist_cache.clear()
            self.request_histograms()

    def apply(self):
        """Publish through the model (it refuses an empty window or a negative background)."""
        ok = self.model.apply()
        # Its own field: a new histogram binning clears ``error`` (the worker's), and must not wipe a refusal.
        self.apply_error = "" if ok else self.model.status_text
        return ok

    def button_row(self, buttons):
        """Buttons side by side, wrapping onto a new line rather than running off a narrow dock."""
        pad = 2 * im.get_style().frame_padding[0] + im.get_style().item_spacing[0]
        for i, (text, action, tip, key) in enumerate(buttons):
            caption = action_caption(key) if text is None else label(text)
            if i and im.get_line_avail() >= im.calc_text_size(caption)[0] + pad:
                im.same_line()
            self.button(text, action, tip, key=key)

    def button(self, text, action, tip=None, key=None):
        if text is None:  # a shared action: *key* names it in the vocabulary
            pressed = action_button(key)
        else:
            pressed = im.button(label(text))
            im.set_item_tooltip(label(tip or text))
        if key:
            self.remember(key)
        if pressed:
            if key:
                self.tour.notify_used(key)
            action()

    def controls(self, box):
        self.remember("controls", tuple(box))  # the dock's box: what must hold the toolbar
        tool_header(self, separator=False)
        same_line_or_wrap(label("Refresh"))
        self.button(
            "Refresh",
            self.retry,
            "Bin the histograms again after correcting the source files.",
            key="refresh",
        )
        im.separator()
        path_line(
            self.model.filename,
            tr("Photon file: {name}"),
            tr("Photon file: none picked (choose one in the Data tab)"),
        )
        if not self.model.window_names():
            im.text_wrapped(label("Configure detector windows in Imaging Tools"))
        self.form.rects.clear()
        im.begin_disabled(not self.model.window_names())
        draw_form(self.spec, self.model, self.form)
        im.end_disabled()
        self.item_rects.update(self.form.rects)
        if self.busy:
            im.text_disabled(label("Binning histograms…"))
        for message in (self.error, self.apply_error):  # shown while binning too
            if message:
                im.text_colored(STATUS["error"], message)

    def draw_irf_files(self, section, model, state, width):
        """The spec's IRF file list: this detector's files, summed into its IRF."""
        im.text(str(section.get("title") or "IRF files"))
        self.button_row(
            (
                ("Remove", self.remove_irf, "Remove the selected IRF file.", "remove_irf"),
                (
                    "Clear",
                    lambda: setattr(self.model, "sel_irf_files", []),
                    "Clear this detector's IRF files.",
                    "clear_irf",
                ),
            )
        )
        top = im.get_cursor_screen_pos()
        for index, path in enumerate(self.model.sel_irf_files):
            if im.selectable(Path(path).name + "##irf" + str(index), index == self.file_selection):
                self.file_selection = index
            im.set_item_tooltip(path)
        if not self.model.sel_irf_files:
            im.text_disabled(label("No IRF: using raw data"))
        self.remember(
            "path_list",
            (top[0], top[1] - 24.0, width, im.get_cursor_screen_pos()[1] - top[1] + 24.0),
        )

    def remove_irf(self):
        files = self.model.sel_irf_files
        if 0 <= self.file_selection < len(files):
            files.pop(self.file_selection)
            self.model.sel_irf_files = files
            self.file_selection = -1

    def leave_step(self, forward=False):
        """The workflow goes to another step: publish the calibration when one was entered or changed."""
        entered = any(
            row.get("irf") or row.get("bg_vv") or row.get("bg_vh")
            for row in self.model.calibration.values()
        )
        if (
            self.coordinator is None
            or self.model.calibration == self._published
            or not (entered or self._published)
        ):
            return ""
        if not self.apply():
            return self.model.status_text
        self._published = copy.deepcopy(self.model.calibration)
        return ""

    def plot(self, box):
        data = self.model.decay_data()
        if data is None:
            im.text_wrapped(label("Load photon data and configure a detector to view decay"))
            self.remember("decay_conv")
            return
        place = None
        if implot.begin_plot(label("Decay & IRF"), (-1, -1)):
            implot.setup_axes(label("Microtime channel"), label("Photon counts / normalized IRF"))
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            implot.setup_legend()
            top = max(float(np.max(data["data"])), 1.0) * 2.0
            limits = (0.0, float(data["n"]), 0.5, top)
            # ALWAYS when the data change, ONCE after (a first ONCE on a drawn plot is ignored -- known issue).
            implot.setup_axes_limits(
                *limits, cond=implot.COND_ALWAYS if limits != self.plot_limits else implot.COND_ONCE
            )
            self.plot_limits = limits
            x = np.arange(data["n"], dtype=float)
            implot.plot_line(label("Decay"), x, np.maximum(data["data"], 0.1))
            for name in ("irf_vv", "irf_vh"):
                if data[name] is not None:
                    scaled = (
                        data[name]
                        * max(float(np.max(data["data"])), 1)
                        / max(float(np.max(data[name])), 1e-12)
                    )
                    implot.plot_line(name.upper(), x, np.maximum(scaled, 0.1))
            tags = {}
            for index, (name, setter, color) in enumerate(
                (
                    ("conv", self.model.set_conv_range, (51, 153, 255, 255)),
                    ("irf_range", self.model.set_irf_range, (77, 204, 102, 255)),
                    ("bg_range", self.model.set_bg_range, (153, 153, 153, 255)),
                )
            ):
                start, stop = data[name]
                tag_names, tag_color = tags.setdefault(stop, ([], color))
                tag_names.append(("Fit", "IRF", "Background")[index])
                a = implot.drag_line_x(index * 2, start, color, 2)
                b = implot.drag_line_x(index * 2 + 1, stop, color, 2)
                if a.modified or b.modified:
                    setter(max(0, min(data["n"], a.value)), max(0, min(data["n"], b.value)))
                if a.hovered or b.hovered:
                    im.set_tooltip(label("Drag fit, IRF and background boundaries"))
            for value, (names, color) in tags.items():
                implot.tag_x(value, color, " / ".join(names))
            place = (*implot.get_plot_pos(), *implot.get_plot_size())
            implot.end_plot()
            im.set_item_tooltip(label("Drag fit, IRF and background boundaries"))
        self.remember("decay_conv", place)  # the last item of a plot is its legend

    def export_settings(self):
        return {
            "filename": self.model.filename,
            "detectors": copy.deepcopy(self.model.detectors),
            "calibration": copy.deepcopy(self.model.calibration),
            "display_detector": self.model.display_detector,
        }

    def restore_settings(self, data):
        self.model.filename = str(data.get("filename", ""))
        self.model.detectors = copy.deepcopy(data.get("detectors", {}))
        self.model.calibration = copy.deepcopy(data.get("calibration", {}))
        self.model.display_detector = data.get("display_detector", "")
        if self.model.display_detector not in self.model.detectors:
            self.model.display_detector = next(iter(self.model.detectors), "")
        self.model._hist_cache.clear()

    def close(self):
        """Nothing to release: the binning worker is a daemon thread whose result is dropped."""

    def animating(self):
        return super().animating() or self.busy

    def render(self):
        self.poll()
        vp = im.get_main_viewport()
        self._follow_tour()
        self.docks.draw((0, 0, *vp.size))
        if self.docks.active_tab("controls") != "data":
            # The Data tab is behind Calibration: a step about the inputs points at its tab.
            tab = self.docks.tab_rect("data")
            if tab is not None:
                for key in ("open_source", "add_irf"):
                    self.item_rects[key] = tuple(tab)
        self.help.draw((0, 0, *vp.size))
        self.tour.draw(*vp.size)


def make_app(**kwargs):
    from chisurf.emtk.i18n import install

    from .locales import install_translations

    install()
    install_translations()
    return CalibrationApp(**kwargs)


def receive_source(app, payload):
    """The source photon data picked in the workspace (``accepts[].from_workspace``)."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("source")
    if not address:
        return False
    app.model.apply_pipeline_context({"source": read_address(str(address))})
    return True


def receive_irf(app, payload):
    """IRF photon files picked in the workspace, added to the selected detector's list."""
    from chisurf.core.plugin.workspace_input import read_address

    paths = [read_address(str(a)) for a in payload.get("irf") or ()]
    return bool(paths) and app.add_irfs(paths)
