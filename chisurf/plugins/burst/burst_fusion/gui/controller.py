"""Native burst fusion execution, configuration and workflow handoff."""

import copy
import json
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from threading import Event

from emtk.i18n import tr

from chisurf.core.support.messages import error_line


class FusionController:
    def __init__(self, model):
        self.model = model
        self.running = False
        self.writing = False
        self.status = ""
        self._cancel = Event()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="burst-fusion")
        self._future = None
        self.action = "save"
        self.dialog = None
        self.channel_text = json.dumps(model.definition(), indent=2)
        #: The definition the editor text was last written from (see :meth:`sync_channel_text`).
        self._shown_definition = copy.deepcopy(model.definition())

    def adopt_run(self, address) -> bool:
        """Take the burst run *address* (from the workspace) as the bursts to fuse."""
        from chisurf.plugins.burst.workspace_io import is_burst_source

        if not is_burst_source(address):
            self.status = tr("Burst fusion reads a burst run; {name} is not one.").format(
                name=Path(str(address)).name
            )
            return False
        self.model.set_folder(str(address))
        self.status = ""
        return True

    def progress(self, fraction=0, message=""):
        if self._cancel.is_set():
            raise CancelledError()
        if message:
            self.status = message

    def _execute(self, snapshot, action):
        self.progress()
        if action == "demo":
            snapshot.load_demo(progress=self.progress)
        else:
            snapshot.analyze(cancel_check=self.progress)
            self.progress()
            if action == "fuse":
                # Finish the writer as one operation; stopping halfway could leave
                # an incomplete output folder and source grouping companions.
                self.writing = True
                try:
                    snapshot.write()
                finally:
                    self.writing = False
        return snapshot

    def run(self, action="fuse"):
        if self.running:
            return
        if action != "demo":
            reason = self.model.can_run()
            if reason:
                self.status = reason
                return
        self._cancel.clear()
        snapshot = copy.copy(self.model)
        snapshot.settings = copy.deepcopy(self.model.settings)
        snapshot.set_definition(copy.deepcopy(self.model.definition()))
        snapshot._observers = []
        snapshot.folder_written = None
        self.running = True
        self._action = action
        self.status = {
            "demo": "Generating demo …",
            "fuse": "Estimating and fusing bursts …",
            "estimate": "Estimating same-molecule probability …",
        }[action]
        self._future = self._executor.submit(self._execute, snapshot, action)

    def estimate(self):
        self.run("estimate")

    def demo(self):
        self.run("demo")

    def poll(self):
        if self._future is None or not self._future.done():
            return
        future, self._future = self._future, None
        try:
            snapshot = future.result()
            if self._cancel.is_set() and not (self._action == "fuse" and snapshot._written):
                raise CancelledError()
            observers, handoff = self.model._observers, self.model.folder_written
            previous_definition = copy.deepcopy(self.model.definition())
            self.model.__dict__.update(snapshot.__dict__)
            self.model._observers, self.model.folder_written = observers, handoff
            definition = self.model.definition()
            if definition != previous_definition:
                # A new authoritative definition replaces the old editor draft.
                # Unchanged result delivery preserves deliberate unapplied edits.
                self.channel_text = json.dumps(definition, indent=2)
            if self._action == "fuse" and snapshot._written and callable(handoff):
                handoff(snapshot._written)
            self.model.notify(
                "written"
                if self._action == "fuse"
                else ("demo" if self._action == "demo" else "analyzed")
            )
            # The model's status is drawn under the actions; a copy here doubled it.
            self.status = ""
        except CancelledError:
            self.status = "Fusion cancelled before writing; previous results retained."
        except Exception as exc:
            self.status = error_line(exc)
        finally:
            self.running = False

    def stop(self):
        if self.running:
            self._cancel.set()
            self.status = (
                "Finishing the current output write …" if self.writing else "Stopping fusion …"
            )

    def apply_channels(self, text):
        data = json.loads(text)
        detectors, windows = data.get("detectors", {}), data.get("windows", {})
        if not isinstance(detectors, dict) or not isinstance(windows, dict):
            raise ValueError("detectors and windows must be JSON objects.")
        for name, detector in detectors.items():
            channels = detector.get("chs", [])
            if not channels or any(not isinstance(ch, int) or ch < 0 for ch in channels):
                raise ValueError(f"{name}: provide nonnegative routing channels in chs.")
        width = data.get("micro_time_resolution_ps")
        if width is not None and (not isinstance(width, (int, float)) or width <= 0):
            raise ValueError(
                "micro_time_resolution_ps: the channel width (ps) the windows and "
                "gates are in, or null when it is not known."
            )
        self.model.set_definition(
            {"detectors": detectors, "windows": windows, "micro_time_resolution_ps": width}
        )
        # The window check was made against the previous definition.
        self.model.windows_check = None
        self.model._preflight_definition = None
        self.channel_text = json.dumps(data, indent=2)
        self._shown_definition = copy.deepcopy(self.model.definition())
        self.status = "Detector and PIE window definitions applied."

    def save_settings(self, path):
        # The schema makes the file a setup row the workspace hands back to this tool.
        data = {"schema": "chisurf.tool/burst_fusion/1", **self.model.settings.to_dict()}
        data.update(self.model.definition())
        Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.status = "Fusion settings saved."

    def load_settings(self, path):
        from ..api.models import FusionSettings

        data = json.loads(Path(path).read_text(encoding="utf-8"))
        settings = FusionSettings.from_dict(data)
        if (
            not 0 <= settings.threshold <= 1
            or settings.tau_min_s <= 0
            or settings.tau_max_s <= settings.tau_min_s
            or settings.n_bins < 5
            or settings.min_pairs < 1
            or settings.max_group < 0
            or settings.max_gap_ms < 0
        ):
            raise ValueError("Invalid fusion parameters.")
        if "detectors" in data or "windows" in data:
            self.apply_channels(json.dumps(data))
        self.model.settings = settings
        self.model._invalidate()
        self.model.notify("changed")
        self.status = "Fusion settings loaded."

    def export_summary(self, path):
        if not self.model.has_analysis():
            raise ValueError("Estimate or fuse bursts first.")
        Path(path).write_text(
            json.dumps(
                {
                    "settings": self.model.settings.to_dict(),
                    "statistics": self.model.analysis.statistics,
                    "summary": self.model.summary_rows(),
                    "output_folder": self.model.written_folder,
                },
                indent=2,
                default=lambda value: value.tolist() if hasattr(value, "tolist") else str(value),
            ),
            encoding="utf-8",
        )
        self.status = "Fusion report exported."

    #: Per action: the dialog's title, mode and file filters.
    DIALOGS = {
        "save": ("Save fusion settings", "save", [("JSON", ["*.json"])]),
        "export": ("Export fusion report", "save", [("JSON", ["*.json"])]),
    }

    def browse(self, action="save"):
        """Open the file dialog for *action* (save, export); saved settings come back as setup rows."""
        from emtk.dialog_window import DialogWindow
        from emtk.file_dialog import FileDialog

        title, mode, filters = self.DIALOGS[action]
        self.action = action
        options = {"filters": filters} if filters else {}
        filename = {"save": "fusion.json", "export": "fusion_report.json"}.get(action)
        # not-input: saved settings and the fusion report (outputs)
        self.dialog = FileDialog(title, mode=mode, filename=filename, **options)
        self._dialog_window = DialogWindow(title, size=(640.0, 460.0), key="burst-fusion-file")
        self._dialog_window.show()

    def sync_channel_text(self) -> None:
        """Rewrite the editor text when the model's definition changed elsewhere (*Use detected
        windows*, a workflow's setup); a draft typed against an unchanged definition is kept."""
        definition = self.model.definition()
        if definition != self._shown_definition:
            self.channel_text = json.dumps(definition, indent=2)
            self._shown_definition = copy.deepcopy(definition)

    def draw_controls(self, remember=None, draw_input=None):
        """The Input section (the workspace's burst runs), the TTTR file type and the detector
        definitions."""
        from emtk import im

        from chisurf.plugins.emtk_layout import TEXT_WIDTH

        self.sync_channel_text()
        im.begin_disabled(self.running)
        if callable(draw_input):
            draw_input()
        im.align_text_to_frame_padding()
        im.text(tr("TTTR file type"))
        im.same_line()
        im.set_next_item_width(TEXT_WIDTH / 2)
        changed, file_type = im.input_text("##fusion_type", self.model.settings.file_type)
        im.set_item_tooltip(
            tr(
                "Use auto for header detection or specify SPC-130, PTU, HT3 or HDF; a source manifest takes precedence."
            )
        )
        if changed:
            self.model.settings.file_type = file_type
        expanded = im.collapsing_header("Detector definitions")
        im.set_item_tooltip(
            tr(
                "Define detector routing and PIE windows when a legacy source folder has no reading manifest."
            )
        )
        if expanded:
            changed, text = im.input_text_multiline(
                "##fusion_channels", self.channel_text, size=(0, 140)
            )
            im.set_item_tooltip(
                tr(
                    "JSON with named detectors (chs and micro_time_ranges), named PIE windows and "
                    "micro_time_resolution_ps, the channel width (ps) the windows and gates are in "
                    "(null: applied as raw channels of the data)."
                )
            )
            if changed:
                self.channel_text = text
            if im.button(tr("Apply detector definitions")):
                try:
                    self.apply_channels(self.channel_text)
                except Exception as exc:
                    self.status = f"Invalid detector definitions: {exc}"
            im.set_item_tooltip(
                tr("Validate and apply detector definitions used to regenerate fused burst tables.")
            )
        im.end_disabled()

    def draw_status(self):
        """The last status line of the controller (an invalid definition, a refused run)."""
        from emtk import im

        if self.status:
            im.text_wrapped(self.status)

    def draw_dialogs(self, frame):
        """The file dialog in a sized window over *frame*."""
        if self.dialog is not None:
            pressed = self._dialog_window.begin(frame)
            result = self.dialog.draw()
            self._dialog_window.end()
            if result:
                try:
                    if self.action == "save":
                        self.save_settings(result[0])
                    else:
                        self.export_summary(result[0])
                except Exception as exc:
                    self.status = error_line(exc)
                self.dialog = None
            elif result is False or pressed == "close":
                self.dialog = None

    def close(self):
        self.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
