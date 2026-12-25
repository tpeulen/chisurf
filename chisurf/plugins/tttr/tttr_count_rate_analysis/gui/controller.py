"""Native count-rate controller with snapshot jobs and canonical detector setups.

The inputs are the Datasets workspace: photon streams (and, chosen with them, a detector setup row)
picked in the Input section or handed over by *Open in…* / a drag (:func:`receive_photons`).
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

from emtk import im
from emtk.dialog_window import DialogWindow
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from tttrlib import setup_channel_map

from chisurf.core.data_io.detector_setups import setup_lut_open_kwargs
from chisurf.core.fluorescence.excitation import (
    WindowsPreflightMixin,
    format_ranges,
    windows_message,
)
from chisurf.emtk.channel_definition import ChannelDefinitionWidget
from chisurf.emtk.idle import RestsWhenIdle
from chisurf.plugins.core.formats.staging import TTTR_EXTENSIONS, open_tttr
from chisurf.plugins.tttr.tttr_splitter.gui.jobs import BackgroundJob
from chisurf.plugins.tttr.workspace_io import NamedWorkspaceInput

from ..counting import window_check
from .app import CountRateApp
from .view_model import CountRateViewModel


class CountRateController(WindowsPreflightMixin):
    def __init__(self, reader=None, setups=None):
        self._model = CountRateViewModel()
        self.windows_check = None
        self.reader = reader
        self._setups = deepcopy(setups or {})
        self.setups_ready = setups is not None
        self.selected_setup = next(iter(self._setups), "")
        self.setups_path = ""
        initial = deepcopy(self._setups.get(self.selected_setup, {}))
        if self.selected_setup:
            initial["setup_name"] = self.selected_setup
        self.channel_editor = ChannelDefinitionWidget(
            settings=initial,
            on_changed=self.on_definition_changed,
            host_app=None,
        )
        self.channel_editor.model.setups = deepcopy(self._setups)
        self._model.channels_provider = self.channels
        self.job = BackgroundJob()
        self.dialog = None
        self.dialog_callback = None
        self.setup_editor = None
        self.message = ""
        self.progress = (0, 0)
        self.app = _StandaloneApp(
            self,
            on_calculate=self.calculate,
            on_save=self.save_dialog,
            on_clear=self.clear,
        )
        self.channel_editor.host_app = self.app
        #: The Input section: the workspace's photon streams (with a detector setup row).
        self.input = NamedWorkspaceInput("tttr_count_rate_analysis", "photons", self.app, height=72)
        self.input.workspace_input_on_used = lambda _key: self.app.count_rate_gui._used("add_files")

    def available_setups(self):
        return self._setups

    def on_definition_changed(self, settings):
        self.selected_setup = str(
            settings.get("setup_name") or self.selected_setup or "Custom setup"
        )
        self._setups[self.selected_setup] = deepcopy(settings)
        self.setups_ready = True

    def channels(self):
        return setup_channel_map(
            self.channel_editor.model.get_settings(),
            ungated_means_all=True,
            per_detector_without_windows=True,
        )

    def adopt_editor_definition(self, setup, name=""):
        from chisurf.core.setup_channel_definition import ChannelDefinition

        self.channel_editor.model = ChannelDefinition(
            {**deepcopy(setup), "setup_name": name}, file_path=self.setups_path or None
        )
        self.channel_editor.model.on_changed = self.on_definition_changed
        self.channel_editor.model.setups = deepcopy(self._setups)
        self.channel_editor.setup_name = name
        self.channel_editor.detector_names = {}
        self.channel_editor.window_names = {}
        self.channel_editor.optical = None

    def refresh_setups(self):
        if self.job.running:
            return

        def work():
            from chisurf.core.setup_channel_definition import ChannelDefinition

            store = ChannelDefinition(file_path=self.setups_path or None)
            store.refresh_setups()
            return store.setups

        def publish(setups):
            self._setups = setups
            self.setups_ready = True
            if self.selected_setup not in setups:
                self.selected_setup = next(iter(setups), "")
            self.channel_editor.model.setups = deepcopy(setups)
            self.channel_editor.model.file_path = self.setups_path or None
            if self.selected_setup:
                self.channel_editor.select_setup(self.selected_setup)
            self.message = f"Loaded {len(setups)} detector setups."

        self.job.start(work, publish, lambda exc: setattr(self, "message", str(exc)))

    def use_setup(self, setup, name=""):
        """Adopt *setup* (a workspace setup row's definition) as the detector definition."""
        name = str(name or setup.get("setup_name") or "Workspace setup")
        self._setups[name] = deepcopy(setup)
        self.selected_setup = name
        self.adopt_editor_definition(setup, name)

    def edit_setup(self):
        setup = self._setups.get(
            self.selected_setup,
            {
                "detectors": {"G|G": {"chs": [0], "micro_time_ranges": [[0, 4095]]}},
                "windows": {"all": None},
            },
        )
        self.setup_editor = json.dumps(setup, indent=2)

    def apply_setup(self):
        try:
            setup = json.loads(self.setup_editor)
            if not setup_channel_map(
                setup, ungated_means_all=True, per_detector_without_windows=True
            ):
                raise ValueError("Define at least one detector channel.")
            name = self.selected_setup or "Custom setup"
            self._setups[name] = setup
            self.selected_setup = name
            self.adopt_editor_definition(setup, name)
            self.setup_editor = None
        except Exception as exc:
            self.message = str(exc)

    def add_paths(self, paths):
        if self.job.running:
            self.message = "Wait for the running analysis to finish before adding files."
            return
        from chisurf.plugins.core.formats.address import container_of

        expanded = []
        extensions = tuple(ext.lower() for ext in TTTR_EXTENSIONS)
        for path in paths:
            p = Path(path)
            if container_of(str(p)) != p:  # a container's photon stream: kept as its address
                if container_of(str(p)).is_file() and p.suffix.lower() in extensions:
                    expanded.append(str(p))
                continue
            candidates = sorted(p.rglob("*")) if p.is_dir() else [p]
            expanded.extend(
                str(candidate.resolve())
                for candidate in candidates
                if candidate.is_file() and candidate.suffix.lower() in extensions
            )
        if not expanded:
            self.message = "Choose supported TTTR or PTO photon files."
        self._model.add_files(expanded)

    def load_example(self):
        """Generate the demonstration stream, define its detectors, and queue it."""
        if self.job.running:
            return False
        from chisurf.plugins.tttr.workspace_io import add_setup, example_into_workspace

        from ..demo import demo_folder, make_demo

        try:
            path = make_demo(demo_folder())
        except OSError as exc:
            self.message = str(exc)
            return False
        setup = add_setup(
            demo_folder() / "count_rate_setup.json",
            {
                "setup_name": "ALEX demo",
                "detectors": {
                    "donor": {"chs": [0], "micro_time_ranges": [[0, 4095]]},
                    "acceptor": {"chs": [1], "micro_time_ranges": [[0, 4095]]},
                },
                "windows": {},
            },
        )
        # the stream and its setup row enter the workspace and are handed over as picked rows are
        example_into_workspace(
            path, receive_photons, self.app, key="files", many=True, extra={"setup": setup}
        )
        self.message = f"Example queued: {Path(path).name}. Press Calculate."
        return True

    def calculate(self):
        if self.channel_editor._future is not None:
            self.message = "Wait for the detector calibration read to finish."
            return False
        if self.job.running:
            return False
        model = CountRateViewModel()
        model.files = list(self._model.files)
        channels = deepcopy(self.channels())
        model.channels_provider = lambda: channels
        setup = deepcopy(self.channel_editor.model.get_settings())
        model.setup = setup
        reading = setup_lut_open_kwargs(setup)
        timing = setup.get("tttr_reading") or {}
        if timing.get("override_timing") and float(timing.get("macro_time_resolution", 0) or 0) > 0:
            model.macro_resolution_override = float(timing["macro_time_resolution"]) * 1e-9
        routine = (setup.get("tttr_reading") or {}).get("file_type")
        routine = None if routine in (None, "", "auto", "Auto") else routine
        model.loader = self.reader or (
            lambda path: open_tttr(
                path, routine=routine, cancel_cb=self.job.cancelled.is_set, **reading
            )
        )
        if model.can_compute():
            self.message = (
                "Select or edit a detector setup first."
                if model.files and not channels
                else model.can_compute()
            )
            return False

        def progress(index, count):
            self.progress = (index, count)

        def publish(result):
            self._model = result
            self._model.channels_provider = self.channels
            self.windows_check = _worst_check(result.window_checks)
            self.message = f"Analyzed {len(result.files)} files." + _warning_text(result.warnings)

        def work():
            model.compute(cancel_cb=self.job.cancelled.is_set, progress_cb=progress)
            return model

        self.message = "Calculating…"
        return self.job.start(work, publish, lambda exc: setattr(self, "message", str(exc)))

    def clear(self):
        self.job.stop()
        self._model.clear()
        self.windows_check = None
        self.progress = (0, 0)

    # -- the excitation windows against the data (the shared pre-flight) ---------------------- #
    def preflight_setup(self) -> dict:
        """The windows, detectors and reading routine the count rates use."""
        return deepcopy(self.channel_editor.model.get_settings())

    def take_preflight_setup(self, setup: dict) -> None:
        """The user took the detected windows (and gates, and their channel width): they become the
        detector definition of the next Calculate. The saved setup file is not changed."""
        full = deepcopy(self.channel_editor.model.get_settings())
        full.pop("channels", None)
        for key in ("windows", "detectors", "tttr_reading"):
            if setup.get(key):
                full[key] = deepcopy(setup[key])
        self.use_setup(full, self.selected_setup or "Custom setup")
        windows = format_ranges(full.get("windows"))
        self.message = f"Windows from the data: {windows}. Press Calculate."

    def run_windows_preflight(self, tttr):
        """Check the detector definition against *tttr*; the line for the warnings (``None``: fine)."""
        self.windows_check = window_check(tttr, self.preflight_setup())
        return windows_message(self.windows_check)

    def save_dialog(self):
        if self._model.can_save():
            self.message = self._model.can_save()
            return
        if self.job.running:
            return
        self.dialog = FileDialog(
            "Save count-rate table", mode="save", filters="Table (*.txt *.tsv)"
        )
        self.dialog_callback = lambda paths: self.save(paths[0])

    def save(self, path):
        if self.job.running:
            return False
        model = CountRateViewModel()
        for name in ("files", "_per_file", "_per_file_photons", "_meas_times", "_channel_order"):
            setattr(model, name, deepcopy(getattr(self._model, name)))
        return self.job.start(
            lambda: model.save_table(str(path)),
            lambda _: setattr(self, "message", f"Saved {path}"),
            lambda exc: setattr(self, "message", str(exc)),
        )

    def export_settings(self):
        fields = {
            "detectors",
            "windows",
            "tttr_reading",
            "channel_luts",
            "channel_shifts",
            "apply_lut",
        }
        setup = self.channel_editor.model.get_settings()
        return {
            "files": list(self._model.files),
            "selected_setup": self.selected_setup,
            "setups_path": str(self.channel_editor.model.file_path or self.setups_path or ""),
            "setup_definition": {
                key: deepcopy(value) for key, value in setup.items() if key in fields
            },
        }

    def restore_settings(self, state):
        setup = state.get("setup_definition") or {}
        name = str(state.get("selected_setup") or "Custom setup")
        self.restore_state(
            {
                "files": state.get("files", []),
                "selected_setup": name,
                "setups_path": state.get("setups_path", ""),
                "setups": {name: setup} if setup else {},
            }
        )
        self.setups_ready = bool(setup)

    def export_state(self):
        return {
            "files": list(self._model.files),
            "setups": deepcopy(self._setups),
            "selected_setup": self.selected_setup,
            "setups_path": self.setups_path,
            "per_file": deepcopy(self._model._per_file),
            "per_file_photons": deepcopy(self._model._per_file_photons),
            "measurement_times": dict(self._model._meas_times),
            "channel_order": list(self._model._channel_order),
        }

    def restore_state(self, state):
        self.job.stop()
        self._model.clear()
        self.windows_check = None
        self._model.files = list(state.get("files", []))
        self._setups = deepcopy(state.get("setups", {}))
        self.selected_setup = str(state.get("selected_setup", ""))
        self.setups_path = str(state.get("setups_path", ""))
        self._model._per_file = deepcopy(state.get("per_file", {}))
        self._model._per_file_photons = deepcopy(state.get("per_file_photons", {}))
        self._model._meas_times = dict(state.get("measurement_times", {}))
        self._model._channel_order = list(state.get("channel_order", []))
        self.adopt_editor_definition(self._setups.get(self.selected_setup, {}), self.selected_setup)


def _worst_check(checks: dict):
    """The check the tool shows: the first file whose windows do not match, else the first note."""
    found = [c for c in checks.values() if c is not None]
    return next((c for c in found if c.mismatch), next(iter(found), None))


def _warning_text(lines: list[str]) -> str:
    """The pre-flight in the status line: which files it has something to say about (the line
    itself is shown under the results, with the offer)."""
    if not lines:
        return ""
    names = ", ".join(line.split(": ", 1)[0] for line in lines[:3])
    more = f" and {len(lines) - 3} more" if len(lines) > 3 else ""
    return f" Excitation-window check: see Results per channel ({names}{more})."


class _StandaloneApp(RestsWhenIdle, CountRateApp):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._file_window = DialogWindow("Choose analysis path", size=(760.0, 520.0), key="cr-file")
        self._file_window.show()

    def _render(self):
        self.tool.job.poll()
        self.tool.channel_editor.poll()
        super()._render()
        frame = (0.0, 0.0, *im.get_main_viewport().size)
        self.tool.channel_editor.draw_dialogs(frame)
        if self.tool.dialog:
            # A sized window over the app (an unsized ``im.begin`` covered the whole viewport),
            # closed by its x, Escape or the dialog's own Cancel.
            pressed = self._file_window.begin(frame)
            result = self.tool.dialog.draw()
            self._file_window.end()
            if result:
                callback = self.tool.dialog_callback
                self.tool.dialog = None
                callback(result)
            elif result is False or pressed == "close":
                self.tool.dialog = None
        if self.tool.setup_editor is not None:
            if im.begin("Detector channel setup"):
                _, self.tool.setup_editor = im.input_text_multiline(
                    "Definition", self.tool.setup_editor, (-1, 300)
                )
                im.set_item_tooltip(
                    tr(
                        "Define detector routing channels, inclusive micro-time gates and excitation-window ranges."
                    )
                )
                if im.button(tr("Apply setup")):
                    self.tool.apply_setup()
                im.set_item_tooltip(tr("Validate and adopt this detector/window definition."))
                if im.button(tr("Cancel setup")):
                    self.tool.setup_editor = None
                im.set_item_tooltip(tr("Discard the current channel-definition edit."))
            im.end()

    def export_settings(self):
        return self.tool.export_settings()

    def restore_settings(self, state):
        self.tool.restore_settings(state)

    def export_state(self):
        return self.tool.export_state()

    def restore_state(self, state):
        self.tool.restore_state(state)

    def close(self):
        self.tool.job.close()
        self.tool.channel_editor.close()


def create_app(reader=None, setups=None):
    return CountRateController(reader=reader, setups=setups).app


def receive_photons(app, payload: dict) -> None:
    """Hand-off receiver (manifest ``accepts`` ``photons``): queue ``payload["files"]`` -- TTTR files
    or container photon streams, as the workspace hands them; a ``setup`` row chosen with them
    becomes the detector definition."""
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.tttr.workspace_io import read_setup

    tool = app.tool
    if tool.job.running:
        raise RuntimeError(tr("the tool is busy; try again when it has finished"))
    given = payload["files"]
    addresses = [read_address(str(a)) for a in ([given] if isinstance(given, str) else given)]
    if payload.get("setup"):
        setup = read_setup(str(payload["setup"]))
        tool.use_setup(setup, setup.get("setup_name", ""))
    tool.add_paths(addresses)
    tool.message = tr("{n} photon stream(s) queued. Press Calculate.").format(
        n=len(tool._model.files)
    )
