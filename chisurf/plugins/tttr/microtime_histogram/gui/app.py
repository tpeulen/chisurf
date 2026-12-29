"""Native EMTK TTTR histogram workflow with the full shared setup editor.

Two dock tabs on the left as in the Qt wizard (Inputs and options, Detector definition) and the decay on the right.
The options are the view spec ``histogram.view.json`` drawn by emtk's view_form over :class:`HistogramFields` (a proxy of
the model whose text fields, choices and actions the spec names); the detector definition is the shared
channel-definition editor, not a copy. Computing runs on a worker, so the window draws only while something moves.

The inputs are the Datasets workspace (the manifest's ``accepts[].from_workspace``): photon streams with a detector
setup row (:func:`receive_photons`), and burst runs restricting them to bursts (:func:`receive_bursts`), picked in the
generated Input sections, by *Open in…* or a drag -- never an input file dialog.
"""

from __future__ import annotations

import json
from copy import deepcopy
from itertools import zip_longest
from pathlib import Path

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region, Split
from emtk.file_dialog import FileDialog
from emtk.view_form import FormState, draw_form

from chisurf.core.plugin.handoff import HandoffRefused
from chisurf.core.plugin.workspace_input import WorkspaceInputMixin, input_section, spec_for
from chisurf.core.support.i18n import tr
from chisurf.emtk.channel_definition import ChannelDefinitionWidget
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.plugins.emtk_layout import (
    LabelColumn,
    action_button,
    button_row,
    labelled,
    layout_spec,
    tool_header,
    window_size,
)
from chisurf.plugins.tttr.tttr_splitter.gui.jobs import BackgroundJob

from .model import HistogramModel, vv_vh_channels

HERE = Path(__file__).parent
FORMATS = ["Auto", "PTU", "HT3", "SPC-130", "SPC-600_256", "SPC-600_4096", "PTO"]
DECAY_FILTERS = [("Decay", ["*.dat", "*.txt"]), ("All files", ["*"])]


class WorkspaceInput(WorkspaceInputMixin):
    """One Input section's model: the workspace rows of *kind* the manifest declares, handed to
    the app's receive hook when picked."""

    workspace_input_plugin = "microtime_histogram"

    def __init__(self, app, kind):
        self.workspace_input_kind = kind
        self.workspace_input_app = app
        manifest = json.loads((HERE.parent / "manifest.json").read_text(encoding="utf-8"))
        found = spec_for(manifest, kind=kind)
        section = input_section(found[1], title="") if found else None
        if section is not None:
            # Two rows (the table scrolls): the options below the queue must stay on a normal screen.
            for part in section.get("sections", []):
                if (part.get("options") or {}).get("source") == "workspace_input_rows":
                    part["options"]["height"] = 56
        self.spec = {"sections": [section] if section else []}
        self.form = FormState()


class HistogramFields:
    """What the option spec edits: attributes of the app's current model, plus the actions the buttons name.

    The channel lists are shown as comma-separated text (``parallel_text``); changing a detector, a channel list or the
    time step keeps the model's derived values (output name, shifted histograms) in step, as the Qt wizard's signals did.
    """

    TEXT = {"parallel_text": "parallel", "perpendicular_text": "perpendicular"}

    def __init__(self, app):
        object.__setattr__(self, "_app", app)

    def __getattr__(self, name):
        app = self._app
        if name in self.TEXT:
            return ", ".join(map(str, getattr(app.model, self.TEXT[name])))
        if name == "detector_options":
            return lambda: list(app.model.setup.get("detectors", {}))
        if name == "window_options":
            return lambda: ["All windows"] + list(app.model.setup.get("windows", {}))
        if name == "format_options":
            return lambda: (
                FORMATS + ([app.model.filetype] if app.model.filetype not in FORMATS else [])
            )
        if name.startswith("_"):
            raise AttributeError(name)
        if name in (
            "compute",
            "save",
            "save_as",
        ):  # the app's actions, not the model's same-named methods
            return getattr(app, name)
        if hasattr(app.model, name):
            return getattr(app.model, name)
        return getattr(app, name)

    def __setattr__(self, name, value):
        app, model = self._app, self._app.model
        if name in self.TEXT:
            try:
                parsed = [
                    int(v.strip()) for v in str(value).replace(";", ",").split(",") if v.strip()
                ]
            except ValueError:
                model.message = "Channels are comma-separated integers."
                return
            setattr(model, self.TEXT[name], parsed)
            model.update_output_filename()
        elif name == "detector":
            model.select_detector(value)
        elif name == "polarized":
            resolved = bool(value)
            if resolved != model.polarized:
                routing = (
                    [
                        channel
                        for pair in zip_longest(model.parallel, model.perpendicular)
                        for channel in pair
                        if channel is not None
                    ]
                    if model.polarized
                    else list(model.parallel)
                )
                settings = deepcopy(model.setup)
                settings["polarization_resolved"] = resolved
                detector = settings.get("detectors", {}).get(model.detector)
                if detector is not None:
                    detector["chs"] = routing
                # The shared callback reselects the detector; retain the Inputs overrides.
                overrides = model.filetype, model.binning, model.g_factor
                app.editor.load_definition(settings)
                if detector is None:
                    model.parallel, model.perpendicular = vv_vh_channels({"chs": routing}, resolved)
                model.filetype, model.binning, model.g_factor = overrides
                model.update_output_filename()
        elif name == "dt_ns":
            if float(value) > 0:
                model.dt_ns, model.dt_manual = float(value), True
                model.update_timeshifts()
        elif name == "binning":
            model.binning = max(1, int(value))
        elif name in ("g_factor", "vv_shift", "vh_shift"):
            setattr(model, name, float(value) if name == "g_factor" else int(value))
            model.update_timeshifts()
        else:
            setattr(model, name, value)
        app.tour.notify_used(name)

    def enabled(self, name):
        app = self._app
        model = app.model
        if name == "load_example":
            return not app.job.running and app.editor._future is None
        if name in ("compute",):
            return bool(model.selected_files()) and not app.job.running
        if name in ("save", "save_as", "export_to_workspace"):
            return model.cumulative_ps is not None and not app.job.running
        if name == "detector":
            return bool(model.setup.get("detectors"))
        return True

    def bounds(self, name):
        return None


class HistogramApp(TourTarget, ImApp):
    def __init__(self, reader=None, add_dataset=None):
        self.model = HistogramModel()
        self.reader = reader
        self.add_dataset = add_dataset
        self.item_rects = {}
        self.fields = HistogramFields(self)
        spec = layout_spec(json.loads((HERE / "histogram.view.json").read_text(encoding="utf-8")))
        self.window_size = window_size(spec, (1100, 720))
        self.run_spec = {
            "sections": [p for p in spec["sections"] if p.get("title") == "Run"]
        }  # always on top
        self.spec = {"sections": [p for p in spec["sections"] if p.get("title") != "Run"]}
        for section in self.walk(self.spec["sections"]):
            if section.get("kind") in ("text", "str"):
                section.pop("width", None)  # a text field takes the dock's width, never more
        self.labels = LabelColumn()
        self.form = FormState()
        self.help = EmTkHelpWindow(
            title="Micro-time histogram — Help",
            resource=HERE / "help.md",
            owner=self,
            on_start_guide=self.start_guide,
            size=(700.0, 520.0),
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            get_target_rect=lambda key: self.item_rects.get(key) or self.form.rects.get(key),
            owner=self,
            wait_for_controls=True,
            on_step_change=self.reveal_step,
        )
        self.form.on_used = self.tour.notify_used
        self.job = BackgroundJob()
        self.progress = (0, 0)
        self.dialog = None
        self.dialog_callback = None
        self.dialog_window = DialogWindow(
            "Choose a file", size=(640.0, 420.0), key="microtime-histogram-file"
        )
        self.editor = ChannelDefinitionWidget(on_changed=self.definition_changed, host_app=self)
        #: The Input sections: photon streams (with a setup row) and burst runs of the workspace.
        self.inputs = {
            "photon": WorkspaceInput(self, "photons"),
            "burst": WorkspaceInput(self, "bursts"),
        }
        for name, source in self.inputs.items():
            source.form.on_used = self.tour.notify_used
            source.workspace_input_on_used = lambda _key, name=name: self.tour.notify_used(
                f"{name}_input"
            )
        #: The workspace dataset each queued stream came from.
        self.sources = {}
        self.selected = {"photon": None, "burst": None}
        self.log_y = True
        self.show_vv = self.show_vh = self.show_combined = True
        self.plot_signature = None
        self.input_signature = self.fingerprint()
        self.docks = DockManager(Split("h", 0.44, Region("left"), Region("plot")))
        self.docks.add_window(
            "inputs", "Inputs and options", self.draw_inputs, dock="left", closable=False
        )
        self.docks.add_window(
            "setup", "Detector definition", self.draw_setup, dock="left", closable=False
        )
        self.docks.add_window(
            "plot", "Microtime decay", self.draw_plot, dock="plot", closable=False
        )
        self.native_layouts = {"main": self.docks}
        super().__init__(gui=self.render, continuous=False)

    @staticmethod
    def walk(sections):
        for section in sections:
            yield section
            yield from HistogramApp.walk(section.get("sections", ()))

    def animating(self):
        return self.job.running or self.editor._future is not None or super().animating()

    def start_guide(self):
        self.tour.start()

    def reveal_step(self, index, step):
        self.docks.focus("inputs")

    def enabled(self, name):
        return self.fields.enabled(name)

    def fingerprint(self):
        return json.dumps(
            {
                key: getattr(self.model, key)
                for key in (
                    "files",
                    "enabled",
                    "burst_files",
                    "burst_enabled",
                    "setup",
                    "detector",
                    "parallel",
                    "perpendicular",
                    "polarized",
                    "window",
                    "filetype",
                    "binning",
                )
            },
            sort_keys=True,
        )

    def definition_changed(self, settings):
        self.model.set_setup(settings)
        self.plot_signature = None

    def button(self, label, tip, callback, key=None, role=None):
        """A button in emtk button *role* that tells the guide it was pressed, remembered under *key* (or its label)."""
        key = key or label
        pressed = im.button(label, role=role)
        im.set_item_tooltip(tip)
        self.remember(key)
        if pressed:
            self.tour.notify_used(key)
            callback()

    def choose_save(self, title, callback, filters, filename=""):
        """Where an output goes (the inputs come from the workspace, never a dialog)."""
        if self.job.running or self.editor._future is not None:
            return
        self.dialog = FileDialog(title, mode="save", filters=filters, filename=filename)
        self.dialog_callback = callback
        self.dialog_window.title = title
        self.dialog_window.show()

    def add_files(self, paths, sources=None):
        """Queue photon streams (files or container members); *sources* maps an address to the
        workspace dataset it came from."""
        if not self.job.running:
            self.model.add_paths(paths)
            self.sources.update({str(k): str(v) for k, v in (sources or {}).items() if v})

    def add_bursts(self, paths, note=""):
        """Queue burst runs; *note* follows the message (what is known of their setup)."""
        if not self.job.running:
            self.model.add_paths(paths, bursts=True)
            queued = f"{len(self.model.burst_files)} burst selection(s) queued."
            self.model.message = f"{queued} {note}".strip()
            if not self.model.files:  # the photons the bursts were made on, when none are queued
                self.find_sources()

    def set_setup(self, setup):
        """Use the detector *setup* (a workspace setup row's definition) for the histogram.

        A setup that does not say whether it resolves the polarization (the one an ALEX Suite run
        records) resolves it when a detector has VH channels."""
        if "polarization_resolved" not in setup:
            detectors = setup.get("detectors") or {}
            resolved = not detectors or any(
                vv_vh_channels(detector, True)[1] for detector in detectors.values()
            )
            setup = {**setup, "polarization_resolved": resolved}
        self.editor.load_definition(setup)

    def load_example(self):
        """Put a known synthetic PTU and its detector setup into the workspace and use them, as
        picked rows would be; no saved setup changes and nothing is computed."""
        if not self.fields.enabled("load_example"):
            return False
        from chisurf.plugins.tttr.workspace_io import add_setup, example_into_workspace

        from ..demo import SETUP, demo_folder, make_demo

        try:
            source = make_demo(demo_folder())
            setup_address = add_setup(Path(demo_folder()) / "detector_setup.json", SETUP)
        except (OSError, RuntimeError) as error:
            self.model.message = tr("Could not generate demonstration: {error}").format(error=error)
            return False
        self.model = HistogramModel()
        self.model.auto_save = False
        self.sources = {}
        example_into_workspace(
            source, receive_photons, self, key="files", many=True, extra={"setup": setup_address}
        )
        self.model.message = tr("Synthetic demo queued: 3000 VV + 1500 VH photons. Press Compute.")
        self.docks.focus("inputs")
        return True

    def run(self, operation, on_complete=None):
        if self.job.running or self.editor._future is not None:
            return False
        model = self.model.snapshot()

        def work():
            operation(model)
            return model

        def publish(model):
            self.model = model
            self.plot_signature = None
            self.input_signature = self.fingerprint()
            if on_complete:
                on_complete()

        return self.job.start(work, publish, lambda exc: setattr(self.model, "message", str(exc)))

    def compute(self, transfer=False):
        def work(model):
            model.compute(
                reader=self.reader,
                cancel_cb=self.job.cancelled.is_set,
                progress_cb=lambda index, count: setattr(self, "progress", (index, count)),
            )
            if transfer:
                model.save(model.output)
            return model

        if self.job.running or self.editor._future is not None:
            return False
        model = self.model.snapshot()

        def publish(model):
            self.model = model
            self.plot_signature = None
            self.input_signature = self.fingerprint()
            if transfer:
                self.transfer_loaded()

        return self.job.start(
            lambda: work(model), publish, lambda exc: setattr(self.model, "message", str(exc))
        )

    def load_burst_folder(self, folder, setup_name=None, auto_transfer=False):
        if self.job.running or self.editor._future is not None:
            return False
        snapshot = self.model.snapshot()

        def work():
            if setup_name:
                from chisurf.core.setup_channel_definition import ChannelDefinition

                store = ChannelDefinition()
                store.refresh_setups()
                if setup_name not in store.setups:
                    raise ValueError(f"Unknown detector setup: {setup_name}")
                snapshot.set_setup(store.setups[setup_name])
            snapshot.burst_files = []
            snapshot.burst_enabled = {}
            snapshot.add_paths([folder], bursts=True)
            snapshot.find_corresponding_files()
            snapshot.compute(reader=self.reader, cancel_cb=self.job.cancelled.is_set)
            if auto_transfer:
                snapshot.save(snapshot.output)
            return snapshot

        def publish(model):
            self.editor.load_definition(model.setup)
            self.model = model
            self.input_signature = self.fingerprint()
            if auto_transfer:
                self.transfer_loaded()

        return self.job.start(work, publish, lambda exc: setattr(self.model, "message", str(exc)))

    def find_sources(self):
        self.run(lambda model: model.find_corresponding_files())

    def save(self, path=None):
        if self.model.cumulative_ps is None:
            self.model.message = "Compute a histogram before saving."
            return False
        target = str(path or self.model.output)

        def operation(model):
            model.save(target)
            model.message = f"Saved {target}"

        def saved():
            # in a workspace the decay is also a Datasets row, ready to fit or to hand on
            name = "" if self.add_dataset else self.to_workspace()
            if name:
                self.model.message = f"Saved {target}; added to Datasets: {name}."

        return self.run(operation, on_complete=saved)

    def save_as(self):
        self.choose_save(
            "Save decay",
            lambda paths: self.save(paths[0]),
            DECAY_FILTERS,
            filename=Path(self.model.output).name,
        )

    def transfer(self):
        if self.model.cumulative_ps is None:
            self.compute(transfer=True)
        else:
            self.run(lambda model: model.save(model.output), on_complete=self.transfer_loaded)

    def to_workspace(self) -> str:
        """The computed decay into Datasets: a TCSPC decay row, a child of the photons it came
        from. Returns its name, or ``""`` outside a workspace."""
        model = self.model
        if model.cumulative_ps is None:
            return ""
        from chisurf.plugins.curve_input import add_curve

        counts = np.asarray(model.cumulative_ps, dtype=float)
        x = np.arange(counts.size, dtype=float) * float(model.dt_ns)
        uids = [u for u in self.sources.values() if u]
        name = f"Decay · {Path(str(model.files[0] if model.files else model.output)).stem}"
        added = add_curve(
            x, counts, name=name, kind="decay", result_of=uids[0] if uids else "",
            experiment="TCSPC", ey=np.sqrt(np.maximum(counts, 1.0)),
        )  # fmt: skip
        if added is not None and model.selection_artifact:
            added.meta_data["burst_selection"] = {
                "artifact": deepcopy(model.selection_artifact),
                "label": model.selection_label,
                "ranges": deepcopy(model.burst_ranges),
            }
        return name if added is not None else ""

    def export_to_workspace(self):
        """Action for the view's 'Export dataset to Workspace' button."""
        if self.model.cumulative_ps is None:
            self.model.message = "Compute a histogram before exporting to Workspace."
            return
        name = self.to_workspace()
        if name:
            self.model.message = f"Added decay to Workspace Datasets: {name}."
        else:
            self.model.message = "Could not export decay to Workspace Datasets."

    def transfer_loaded(self):
        """Hand the saved decay on: to the injected *add_dataset*, else into Datasets, else
        through the legacy action path (the saved file)."""
        if not self.add_dataset:
            name = self.to_workspace()
            if name:
                self.model.message = f"Added to Datasets: {name}."
                return
        params = {
            "is_vv_vh": self.model.polarized,
            "use_header": False,
            "matrix_columns": [],
            "g_factor": self.model.g_factor,
            "polarization": self.model.polarization,
            "rep_rate": 10.0,
            "rebin": (1, 1),
            "dt": self.model.dt_ns,
        }
        try:
            if self.add_dataset:
                self.add_dataset(Path(self.model.output), params)
            else:
                from chisurf.core.actions import dispatch

                dispatch(name="experiment.set", payload={"name": "TCSPC"})
                dispatch(name="setup.params.set", payload={"params": params})
                dispatch(
                    name="dataset.add",
                    payload={"filename": self.model.output, "experiment_reader": None},
                )
            self.model.message = "Added histogram to ChiSurf."
        except Exception as exc:
            self.model.message = f"Transfer failed: {exc}"

    def clear(self):
        self.job.stop()
        self.model.files = []
        self.model.burst_files = []
        self.model.burst_ranges, self.model.selection_label = {}, ""
        self.model.invalidate()
        self.model.message = "Inputs cleared."

    def draw_setup(self, box):
        im.begin_disabled(self.job.running)
        self.editor.draw()
        im.end_disabled()

    def draw_queue(self, caption, key, paths, enabled, pickers):
        """One input list: the workspace rows it takes (its Input section), its pickers, a checkable row
        per queued input (right-click removes), and All / None / Remove / Clear."""
        pad = (
            " " if key == "burst" else ""
        )  # the two lists' buttons need different ids (the caption is the id)
        if caption:
            im.text(caption)
        source = self.inputs[key]
        im.begin_disabled(self.job.running or self.dialog is not None)
        draw_form(source.spec, source, source.form)
        if "workspace_input_rows" in source.form.rects:
            self.remember(f"{key}_input", source.form.rects["workspace_input_rows"])
        got = button_row(
            [
                dict(label=label + pad, key=f"{key}_{name}", tip=tip)
                for name, label, tip, _ in pickers
            ],
            remember=self.remember,
        )
        for name, label, tip, action in pickers:
            if got == f"{key}_{name}":
                self.tour.notify_used(got)
                action()
        im.end_disabled()
        top = im.get_cursor_screen_pos()
        for index, path in enumerate(list(paths)):
            changed, use = im.checkbox(f"##{key}check{index}", enabled.get(path, True))
            im.set_item_tooltip(tr("Include this file in the histogram calculation."))
            self.remember(f"{key}_check_{index}")
            if changed:
                enabled[path] = use
                self.model.update_output_filename()
            im.same_line()
            if im.selectable(f"{Path(path).name}##{key}file{index}", self.selected[key] == path):
                self.selected[key] = path
            im.set_item_tooltip(path + " — right-click to remove the input.")
            self.remember(f"{key}_row_{index}")
            if im.begin_popup_context_item(f"{key}menu{index}"):
                if im.menu_item("Remove input"):
                    self.remove_input(key, path)
                im.set_item_tooltip(tr("Remove this input without deleting its source file."))
                im.end_popup()
        if not paths:
            im.text_disabled(tr("Nothing queued."))
        self.remember(
            f"{key}_list",
            (
                top[0],
                top[1],
                max(1.0, im.get_content_region_avail()[0]),
                max(im.get_text_line_height(), im.get_cursor_screen_pos()[1] - top[1]),
            ),
        )
        im.begin_disabled(self.job.running)
        row = button_row(
            [
                dict(label="All" + pad, key=f"{key}_all", tip="Include every file of this list."),
                dict(label="None" + pad, key=f"{key}_none", tip="Exclude every file of this list."),
                dict(
                    label="Remove" + pad,
                    key=f"{key}_remove",
                    tip="Remove the selected file from the list (it stays on disk).",
                    enabled=self.selected[key] in paths,
                ),
                dict(
                    label="Clear" + pad,
                    key=f"{key}_clear",
                    tip="Remove every file of this list and the computed histogram.",
                    enabled=bool(paths),
                ),
            ],
            remember=self.remember,
        )
        im.end_disabled()
        if row == f"{key}_all":
            enabled.update({path: True for path in paths})
        elif row == f"{key}_none":
            enabled.update({path: False for path in paths})
        elif row == f"{key}_remove":
            self.remove_input(key, self.selected[key])
        elif row == f"{key}_clear":
            paths.clear()
            enabled.clear()
            self.model.invalidate()
            self.model.message = "Inputs cleared."
        if row:
            self.model.update_output_filename()
            self.tour.notify_used(row)

    def remove_input(self, key, path):
        paths = self.model.files if key == "photon" else self.model.burst_files
        if path in paths:
            paths.remove(path)
        self.selected[key] = None
        self.model.update_output_filename()

    def draw_inputs(self, box):
        self.item_rects.clear()
        tool_header(
            self,
            example=self.load_example,
            example_tip=tr(
                "Replace queued inputs with a deterministic synthetic PTU in the settings cache: 3000 VV + 1500 VH photons at 32 ps per channel. Press Compute separately; saved setups and measurement files are unchanged."
            ),
            enabled=self.fields.enabled("load_example"),
        )
        im.text_wrapped(self.model.message or "Queue photon files, then Compute.")
        if self.job.running:
            im.text(f"{self.progress[0]}/{self.progress[1]} files")
            self.button(
                "⏹  Stop",
                "Stop between file reads and discard pending results; an autosave already "
                "writing may finish.",
                self.job.stop,
                key="stop",
                role="danger",
            )
        im.begin_disabled(self.job.running or self.dialog is not None)
        self.form.rects.clear()
        draw_form(self.run_spec, self.fields, self.form)
        self.item_rects.update(self.form.rects)
        im.end_disabled()
        im.text(self.fwhm_text())
        self.remember("fwhm")
        self.draw_photon_list()
        open_bursts = im.collapsing_header(
            "Burst selections (.pto)", 32 if self.model.burst_files else 0
        )
        im.set_item_tooltip(
            tr(
                "Restrict the photons to bursts: queue .pto containers carrying a burst run "
                "(inclusive photon bounds, read from the provenance)."
            )
        )
        self.remember("burst_header")
        if open_bursts:
            self.draw_burst_list()
        if not self.labels.ready:
            self.labels.measure(
                [f["label"] for f in labelled(self.spec["sections"] + self.run_spec["sections"])]
            )
            self.labels.pad(self.spec["sections"])
        im.begin_disabled(self.job.running or self.dialog is not None)
        self.form.rects.clear()
        draw_form(self.spec, self.fields, self.form)
        self.item_rects.update(self.form.rects)
        im.end_disabled()

    def fwhm_text(self):
        """The width of the drawn decay's peak; a dash while there is no histogram."""
        name = "FWHM (VV + 2G VH)" if self.model.polarized else "FWHM"
        if self.model.combined is None:
            return f"{name}: –"
        return f"{name}: {self.model.fwhm_ns:.3g} ns ({self.model.fwhm_bins:g} channels)"

    def curves(self):
        """The curves of the plot: ``[(option, label, counts), ...]``.

        VV, VH and their sum when the detector resolves the polarization and counted photons in
        both, else the one decay there is. The option (``show_vv``, ...) is the check box that
        shows or hides the curve; ``None``: always shown.
        """
        model = self.model
        vv, vh = model.cumulative_parallel, model.cumulative_perpendicular
        if vv is None:
            return []
        if not model.polarized:
            return [(None, "Decay", vv)]
        named = [("show_vv", "VV", vv), ("show_vh", "VH", vh)]
        counted = [curve for curve in named if np.any(curve[2])]
        if len(counted) == 2:
            counted.append(("show_combined", "VV + 2G VH", model.combined))
        return counted

    def draw_photon_list(self):
        self.draw_queue("Photon streams", "photon", self.model.files, self.model.enabled, [])

    def draw_burst_list(self):
        pickers = [
            (
                "find",
                "🔍  Find TTTR",
                "Queue the photon streams the bursts were made on: the ones their container embeds, "
                "else the photon files beside it.",
                self.find_sources,
            ),
        ]
        self.draw_queue("", "burst", self.model.burst_files, self.model.burst_enabled, pickers)

    def draw_plot(self, box):
        flags = [
            ("log_y", "Log counts", "Use a positive logarithmic intensity axis."),
            ("show_vv", "VV", "Show or hide the cumulative VV decay."),
            ("show_vh", "VH", "Show or hide the cumulative VH decay."),
            ("show_combined", "VV + 2G VH", "Show or hide the combined decay."),
        ]
        curves = self.curves()
        if curves:  # a check box only for a curve there is
            there = {"log_y", *(option for option, _, _ in curves)}
            flags = [flag for flag in flags if flag[0] in there]
        for i, (attr, label, tip) in enumerate(flags):
            if i:
                im.same_line()
            _, value = im.checkbox(label, getattr(self, attr))
            setattr(self, attr, value)
            im.set_item_tooltip(tip)
            self.remember(attr)
        if implot.begin_plot("##microtime_decay", (-1, -1)):
            implot.setup_axes("Time (ns)", "Counts")
            if self.log_y:
                implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            shown = [
                (label, counts)
                for option, label, counts in curves
                if option is None or getattr(self, option)
            ]
            existing = [np.asarray(counts) for _, counts in shown]
            if existing:
                peak = max(float(np.max(v)) for v in existing)
                n = max(map(len, existing))
                signature = (id(self.model.original_histograms), self.log_y, peak, self.model.dt_ns)
                implot.setup_axes_limits(
                    0,
                    max(self.model.dt_ns * n, self.model.dt_ns),
                    1 if self.log_y else 0,
                    max(2, peak * 1.1),
                    cond=implot.COND_ALWAYS
                    if signature != self.plot_signature
                    else implot.COND_ONCE,
                )
                self.plot_signature = signature
                for label, vector in shown:
                    values = np.where(vector > 0, vector, np.nan) if self.log_y else vector
                    implot.plot_line(label, np.arange(len(vector)) * self.model.dt_ns, values)
            elif not self.model.original_histograms:
                implot.setup_axes_limits(0, 12.5, 0, 100, cond=implot.COND_ONCE)
            pos, size = implot.get_plot_pos(), implot.get_plot_size()
            implot.end_plot()
            self.remember("plot", (pos[0], pos[1], size[0], size[1]))

    def render(self):
        self.job.poll()
        self.editor.poll()
        vp = im.get_main_viewport()
        frame = (0.0, 0.0, *vp.size)
        self.docks.draw(frame)
        self.editor.draw_dialogs(frame)
        if self.dialog is not None:
            pressed = self.dialog_window.begin(frame)
            result = self.dialog.draw()
            self.dialog_window.end()
            if result:
                callback, self.dialog = self.dialog_callback, None
                callback(result)
            elif result is False or pressed == "close":
                self.dialog = None
        self.help.draw(frame)
        self.tour.draw(*vp.size)
        signature = self.fingerprint()
        if signature != self.input_signature and not self.job.running:
            self.model.invalidate()
            self.input_signature = signature

    def export_settings(self):
        return self.model.export_settings()

    def restore_settings(self, state):
        self.job.stop()
        self.model.restore_settings(state)
        from chisurf.core.setup_channel_definition import ChannelDefinition

        self.editor.model = ChannelDefinition(self.model.setup)
        self.editor.model.on_changed = self.definition_changed

    def close(self):
        self.job.close()
        self.editor.close()


def create_app(reader=None, add_dataset=None):
    """Create the declared native histogram workflow and its optional I/O callbacks."""
    return HistogramApp(reader=reader, add_dataset=add_dataset)


def receive_photons(app: HistogramApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``photons``): queue ``payload["files"]``.

    The values are addresses as the workspace hands them (a TTTR file or a container's photon
    stream); a ``setup`` row's address, when chosen with them, loads that detector definition.
    Without one, and while the tool has no detectors, the setup stored in the photons' container
    (an ALEX Suite run, a burst search) is used.
    """
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.burst.workspace_io import container_run_setup
    from chisurf.plugins.core.formats.address import container_of
    from chisurf.plugins.tttr.workspace_io import read_setup

    if app.job.running:
        raise HandoffRefused(tr("the tool is busy; try again when it has finished"))
    given = payload["files"]
    addresses = [read_address(str(a)) for a in ([given] if isinstance(given, str) else given)]
    if payload.get("setup"):
        app.set_setup(read_setup(str(payload["setup"])))
    stored = ""
    if not app.model.setup.get("detectors"):
        for container in dict.fromkeys(container_of(address) for address in addresses):
            setup = container_run_setup(container)
            if setup:
                app.set_setup(setup)
                stored = container.name
                break
    uids = [str(u) for u in payload.get("datasets") or []]
    app.add_files(addresses, sources=dict(zip(addresses, uids)))
    queued = tr("{n} photon stream(s) queued. Press Compute.")
    if stored:
        queued = tr(
            "{n} photon stream(s) queued, with the detector setup stored in {file}. Press Compute."
        )
    app.model.message = queued.format(n=len(app.model.files), file=stored)
    app.docks.focus("inputs")


def receive_bursts(app: HistogramApp, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``bursts``): restrict the photons to the burst runs
    ``payload["bursts"]`` (addresses ``m000.pto/<run>``); their photon streams are queued when
    none are.

    A selection of those bursts (an ndX gate, *Send selection to*) comes as ``payload["ranges"]``:
    ``{container: [[first, last], ...]}`` in the container's photon indices, named by
    ``payload["selection"]``. Only those bursts count, and the tool waits for the user to set up
    the histogram and compute it; *Save*/*Transfer* stay the user's.
    """
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.core.formats.address import container_of

    if app.job.running:
        raise HandoffRefused(tr("the tool is busy; try again when it has finished"))
    given = payload["bursts"]
    addresses = [read_address(str(a)) for a in ([given] if isinstance(given, str) else given)]
    from chisurf.plugins.burst.workspace_io import recorded_setup_for_runs

    setup = recorded_setup_for_runs(addresses)
    if setup:
        app.set_setup(setup)
    else:
        # A previously opened dataset's channels must not leak into this selection.
        app.set_setup({"detectors": {}, "windows": {}, "tttr_reading": {}})
    ranges = payload.get("ranges") or {}
    if not ranges:
        if setup:
            note = tr("Their detector setup is loaded.")
        else:
            note = tr("They record no detector setup: choose one on Detector definition.")
        app.add_bursts(addresses, note)
        app.docks.focus("inputs")
        return
    model = app.model
    model.add_paths(addresses, bursts=True)
    model.burst_ranges = {
        str(container_of(read_address(str(path)))): [(int(a), int(b)) for a, b in pairs]
        for path, pairs in ranges.items()
    }
    model.selection_label = str(payload.get("selection") or "")
    model.selection_artifact = deepcopy(payload.get("selection_artifact"))
    n = sum(len(r) for r in model.burst_ranges.values())
    if not model.setup.get("detectors"):
        model.message = tr(
            "No detector setup was recorded for these bursts. Choose a detector setup before computing."
        )
        if not model.files:
            app.find_sources()
        app.docks.focus("inputs")
        return
    model.message = tr("{n} selected bursts queued: set up the histogram, then compute.").format(
        n=n
    )
    app.docks.focus("inputs")


def receive_burst_ids(app: HistogramApp, payload: dict) -> None:
    """Hand-off receiver (``burst_ids``): restrict the histogram to the exported Burst IDs; the
    histogram is set up by the user."""
    from chisurf.plugins.burst.burst_ids_input import selection_payload

    given = selection_payload(payload["ids"])
    receive_bursts(
        app,
        {
            "bursts": given["runs"],
            "ranges": given["ranges"],
            "selection": given["selection"],
            "selection_artifact": given["selection_artifact"],
        },
    )
