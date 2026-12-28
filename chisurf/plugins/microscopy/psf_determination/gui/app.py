"""Native bead-stack inspection, Gaussian PSF fitting and batch export."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from emtk import im, implot
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region, Split
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.plugins.emtk_layout import (
    LabelColumn,
    action_caption,
    action_tooltip,
    button_row,
    labelled,
    layout_spec,
    window_size,
)

from .canvas import ImageCanvas
from .jobs import SnapshotJob
from .view_model import PsfViewModel

HERE = Path(__file__).parent


#: The schema saved settings carry (a setup of the Datasets workspace).
SETTINGS_SCHEMA = "chisurf.tool/psf_determination/1"


class BeadNavigator:
    """The bead-index field: ``attr`` for the form, the range follows the detected beads, a change selects and fits."""

    busy = False

    def __init__(self, app):
        self._app = app

    @property
    def bead_index(self):
        return self._app.bead_index

    @bead_index.setter
    def bead_index(self, value):
        value = int(value)
        if value != self._app.bead_index:
            self._app.bead_index = value
            self._app.start("select_bead_index", value)

    def bounds(self, name):
        return 0, max(0, len(self._app.model.detected_beads) - 1)

    def enabled(self, name):
        return bool(self._app.model.detected_beads) and not self.busy


class PsfDeterminationApp(TourTarget, ImApp):
    def __init__(self, model=None):
        self.model = model or PsfViewModel()
        self.job = SnapshotJob(self.model)
        self.canvas = ImageCanvas("bead_stack")
        self.canvas.colormap = self.model.colormap
        self.profile_axis = "x"
        self.bead_index = 0
        self.dialog = None
        self.file_window = None
        self.dialog_action = ""
        self.error = ""
        self.last_dir = ""
        self._stack = None
        self._restore_selection = None
        self.item_rects = {}
        self.beads = BeadNavigator(self)
        spec = json.loads((HERE / "psf.view.json").read_text(encoding="utf-8"))
        self.window_size = window_size(spec, (1100, 720))
        self.panels = self.build_panels()
        self.forms = {n: FormState() for n in self.panels}
        self.columns = {n: LabelColumn() for n in self.panels}
        self.help_window = EmTkHelpWindow(
            title="PSF determination: Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            get_target_rect=lambda key: (
                self.item_rects.get(key)
                or next((f.rects[key] for f in self.forms.values() if key in f.rects), None)
            ),
            owner=self,
            wait_for_controls=True,
        )
        for form in self.forms.values():
            form.on_used = self.tour.notify_used
        from chisurf.plugins.tttr.workspace_io import NamedWorkspaceInput

        #: The stack and saved settings come from the Datasets workspace (the Data tab).
        self.inputs = {
            name: NamedWorkspaceInput("psf_determination", name, self, height=72)
            for name in ("stack", "settings")
        }
        self.docks = DockManager(
            Split(
                "h",
                0.3,
                Region("controls"),
                Split(
                    "v",
                    0.60,
                    Region("stack"),
                    Split("h", 0.55, Region("profiles"), Region("results")),
                ),
            )
        )
        self.docks.add_window(
            "controls", "Controls", self.controls, dock="controls", closable=False
        )
        self.docks.add_window("data", "Data", self.data, dock="controls", closable=False)
        self.docks.add_window("stack", "Bead stack", self.stack_view, dock="stack", closable=False)
        self.docks.add_window(
            "profiles", "x / y / z profiles", self.profiles, dock="profiles", closable=False
        )
        self.docks.add_window(
            "results", "Fit results", self.results, dock="results", closable=False
        )
        super().__init__(self.render, continuous=False)

    def build_panels(self):
        """The value sections of ``psf.view.json`` (one source of truth), as spin forms."""
        spec = json.loads((HERE / "psf.view.json").read_text(encoding="utf-8"))["sections"][0][
            "sections"
        ][0]["sections"]
        out = {}
        for panel in spec:
            if panel.get("type") != "panel":
                continue
            panel = copy.deepcopy(panel)
            panel["n_col"] = 1
            for field in panel["sections"]:
                field["style"] = "spin"
            key = {"PSF parameters": "psf", "Detection": "detection"}[panel["title"]]
            panel["description"] = {
                "psf": "Pixel size, z step and the ROI cut around a bead for the 3-D Gaussian fit.",
                "detection": "Thresholds that decide which bright regions count as beads.",
            }[key]
            out[key] = layout_spec({"sections": [panel]})
        out["beads"] = layout_spec(
            {
                "sections": [
                    {
                        "type": "panel",
                        "title": "Beads",
                        "description": "Walk through the detected beads; selecting one fits it and opens its z slice.",
                        "sections": [
                            {
                                "type": "value",
                                "attr": "bead_index",
                                "label": "Bead index",
                                "kind": "int",
                                "style": "spin",
                                "minimum": 0,
                                "maximum": 100000,
                                "step": 1,
                                "description": "Zero-based index of the detected bead; selecting a bead fits it and opens its z slice.",
                            }
                        ],
                    }
                ]
            }
        )
        return out

    def data(self, box):
        """The Data tab: the bead stack and saved settings, picked from the Datasets workspace."""
        for name, caption, tip in (
            ("stack", "Bead stack", "A 2-D TIFF image or a 3-D TIFF bead stack."),
            (
                "settings",
                "Load settings",
                "Saved settings; the stored source stack is reopened when it is in the workspace.",
            ),
        ):
            im.text_disabled(caption)
            im.set_item_tooltip(tip)
            named = self.inputs[name]
            draw_form(named.spec, named, named.form)
            rect = named.form.rects.get("workspace_input_rows")
            if rect is not None:
                self.item_rects[f"input_{name}"] = tuple(rect)

    def open_paths(self, paths):
        if paths:
            self.start("load_stack", str(paths[0]))

    def start(self, method, *args):
        if self.job.busy:
            return False
        if method == "load_stack":
            self._restore_selection = None
        if method == "detect_beads" and self.model.stack is None:
            self.error = "Load a stack first."
            return False
        if method == "fit_selected" and self.model.selected_bead is None:
            self.error = "Click a bead or detect beads first."
            return False
        if method in ("fit_all", "export_csv") and not self.model.detected_beads:
            self.error = "Detect beads first."
            return False
        self.error = ""
        return self.job.start(method, *args)

    def pick_bead(self, point):
        if self.job.busy:
            return
        self.model.selected_bead = tuple(point)
        self.start("fit_selected")

    def choose(self, action):
        """Where the batch CSV (``export_csv``) or the settings (``save_settings``) are written."""
        self.dialog_action = action
        filters = "CSV (*.csv)" if action == "export_csv" else "JSON (*.json)"
        filename = "psf_batch_results.csv" if action == "export_csv" else "psf_settings.json"
        directory = self.last_dir or (
            str(Path(self.model.filename).parent) if self.model.filename else None
        )
        self.dialog = FileDialog(
            action.replace("_", " ").title(),
            mode="save",
            filters=filters,
            filename=filename,
            directory=directory,
        )
        self.file_window = DialogWindow(self.dialog.title, size=(700, 540), key=f"file_{id(self)}")
        self.file_window.show()

    def form(self, name):
        spec, column = self.panels[name], self.columns[name]
        if not column.ready:
            column.measure([f["label"] for f in labelled(spec["sections"])])
        column.pad(spec["sections"])
        draw_form(spec, self.model if name != "beads" else self.beads, self.forms[name])

    def do(self, key):
        _m = self.model
        {
            "detect_beads": lambda: self.start("detect_beads"),
            "fit_selected": lambda: self.start("fit_selected"),
            "fit_all": lambda: self.start("fit_all"),
            "export_csv": lambda: self.choose("export_csv"),
            "save_settings": lambda: self.choose("save_settings"),
            "help": self.help_window.show,
            "guide": self.tour.start,
        }[key]()
        self.tour.notify_used(key)

    def load_demo(self):
        if self.job.busy:
            return
        self.error = ""
        self.model.load_demo()
        self.bead_index = 0

    def load_example(self):
        """The sweep/demo affordance name for the tool's own *Load demo*."""
        self.load_demo()

    def controls(self, box):
        m = self.model
        idle = not (self.job.busy or self.dialog is not None)
        pressed = button_row(
            [
                {
                    "label": action_caption("example"),
                    "key": "load_example",
                    "enabled": idle,
                    "tip": "Replace the stack by a generated one with five beads of known size (a demo, not data).",
                },
                {
                    "label": "Detect",
                    "key": "detect_beads",
                    "enabled": idle and m.enabled("detect_beads"),
                    "tip": "Find beads using the adaptive quantile threshold and the separation filters.",
                },
                {
                    "label": "Fit selected",
                    "key": "fit_selected",
                    "enabled": idle and m.enabled("fit_selected"),
                    "tip": "Fit a 3-D Gaussian to the clicked or selected bead.",
                },
                {
                    "label": "Fit all",
                    "key": "fit_all",
                    "enabled": idle and m.enabled("fit_all"),
                    "tip": "Fit every detected bead and report the complete batch including failures.",
                },
                {
                    "label": "Export CSV",
                    "key": "export_csv",
                    "enabled": idle and m.enabled("export_csv"),
                    "tip": "Refit and export all detected beads with physical widths and fit quality.",
                },
                {
                    "label": "Save settings",
                    "key": "save_settings",
                    "enabled": idle,
                    "tip": "Save calibration, ROI, detection and display settings to JSON.",
                },
                {"label": action_caption("help"), "key": "help", "tip": action_tooltip("help")},
                {"label": action_caption("guide"), "key": "guide", "tip": action_tooltip("guide")},
            ],
            remember=self.remember,
        )
        if pressed == "load_example":
            self.load_example()
            self.tour.notify_used("load_example")
        elif pressed:
            self.do(pressed)
        if self.job.busy:
            im.text_wrapped(self.job.progress)
        if self.error or self.job.error:
            im.text_wrapped("Error: " + (self.error or self.job.error))
        im.text_wrapped(
            m.filename
            or (
                "Demo stack"
                if m.stack is not None
                else "No stack loaded: pick one in the Data tab."
            )
        )
        im.text_disabled(f"{len(m.detected_beads)} detected beads")
        im.separator()
        self.form("psf")
        self.form("detection")
        self.beads.busy = not idle
        self.form("beads")

    def stack_view(self, box):
        self.canvas.draw(
            self.model.stack,
            markers=self.model.detected_beads,
            on_pick=self.pick_bead,
            fit_circle=self.model.fit_circle(),
            pick_enabled=not self.job.busy and self.dialog is None,
        )
        self.model.colormap = self.canvas.colormap
        self.item_rects["stack"] = self.canvas.rect

    def profiles(self, box):
        if im.begin_tab_bar("psf_profiles"):
            for axis in ("x", "y", "z"):
                if im.begin_tab_item(axis + " profile"):
                    self.profile_axis = axis
                    im.end_tab_item()
                im.set_item_tooltip(
                    f"Inspect the measured {axis} profile and Gaussian fit through the bead center."
                )
            im.end_tab_bar()
        axis = self.profile_axis
        if implot.begin_plot(axis + " profile", (-1, -1)):
            implot.setup_axes(axis + (" [slices]" if axis == "z" else " [pixels]"), "Intensity")
            implot.setup_legend()
            for series in getattr(self.model, axis + "_profile_series")():
                if series.get("no_line"):
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 4.0, (220, 220, 220, 255))
                    implot.plot_scatter(series["name"], series["x"], series["y"])
                else:
                    implot.set_next_line_style((255, 70, 70, 255), 2.0)
                    implot.plot_line(series["name"], series["x"], series["y"])
            implot.end_plot()
            im.set_item_tooltip(
                tr("Measured bead intensity and its fitted 3-D Gaussian evaluated along this axis.")
            )

    def results(self, box):
        im.text_wrapped(self.model.results_text)

    def settings(self):
        names = (
            "pixel_size_nm",
            "z_step_nm",
            "roi_xy",
            "roi_z",
            "pixels_per_frame",
            "min_distance",
            "min_area",
            "colormap",
            "filename",
            "selected_bead",
        )
        return dict(
            {name: getattr(self.model, name) for name in names},
            display=dict(
                z=self.canvas.z,
                gamma=self.canvas.gamma,
                auto_levels=self.canvas.auto_levels,
                low=self.canvas.low,
                high=self.canvas.high,
            ),
        )

    def apply_settings(self, data):
        allowed = {
            name: getattr(self.model, name)
            for name in (
                "pixel_size_nm",
                "z_step_nm",
                "roi_xy",
                "roi_z",
                "pixels_per_frame",
                "min_distance",
                "min_area",
                "colormap",
            )
        }
        for name in allowed:
            if name in data:
                setattr(self.model, name, type(allowed[name])(data[name]))
        display = data.get("display", {})
        for name in ("z", "gamma", "auto_levels", "low", "high"):
            if name in display:
                setattr(self.canvas, name, display[name])
        self.canvas.colormap = self.model.colormap
        filename = data.get("filename", "")
        selection = data.get("selected_bead")
        if filename and Path(filename).is_file():
            if self.start("load_stack", filename):
                self._restore_selection = (
                    display.get("z", 0),
                    tuple(selection) if selection else None,
                )
        elif selection and self.model.stack is not None:
            self.model.selected_bead = tuple(selection)

    export_settings = settings

    def restore_settings(self, data):
        if isinstance(data, dict):
            self.apply_settings(data)

    def animating(self):
        return self.job.busy or super().animating()

    def render(self):
        changed = self.job.poll()
        if not self.job.busy and self.job.error:
            self._restore_selection = None
        if changed:
            if self.model.stack is not self._stack:
                self.canvas.reset()
                self._stack = self.model.stack
            if self.model.selected_bead:
                self.canvas.z = int(self.model.selected_bead[0])
            if self._restore_selection:
                self.canvas.z, self.model.selected_bead = self._restore_selection
                self._restore_selection = None
        vp = im.get_main_viewport()
        for form in self.forms.values():
            form.rects.clear()
        self.docks.draw((0, 0, *vp.size))
        if self.dialog:
            pressed = self.file_window.begin((0, 0, *vp.size))
            result = self.dialog.draw()
            if result:
                try:
                    path = Path(result[0])
                    self.last_dir = str(path.parent)
                    if self.dialog_action == "save_settings":
                        # The schema makes the file a setup the workspace hands back here.
                        state = {"schema": SETTINGS_SCHEMA, **self.settings()}
                        path.with_suffix(".json").write_text(
                            json.dumps(state, indent=2), encoding="utf-8"
                        )
                    else:
                        self.start(self.dialog_action, str(path.with_suffix(".csv")))
                    self.dialog = None
                except Exception as exc:
                    self.error = str(exc)
            elif result is False:
                self.dialog = None
            self.file_window.end()
            if pressed == "close":
                self.dialog = None
        self.help_window.draw((0.0, 0.0, *vp.size))
        self.tour.draw(*vp.size)


def make_app(**kwargs):
    from chisurf.emtk.i18n import install

    install()
    return PsfDeterminationApp(model=kwargs.get("model"))


def receive_stack(app, payload):
    """The stack picked in the workspace (``accepts[].from_workspace``): loaded in the worker."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("stack")
    if not address:
        return False
    return bool(app.start("load_stack", read_address(str(address))))


def receive_settings(app, payload):
    """Saved settings picked in the workspace (a setup row); a damaged file is the error line."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("settings")
    if not address:
        return False
    try:
        app.apply_settings(json.loads(Path(read_address(str(address))).read_text(encoding="utf-8")))
    except Exception as exc:  # noqa: BLE001 - shown to the user
        app.error = str(exc)
        return False
    return True
