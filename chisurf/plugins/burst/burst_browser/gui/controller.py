"""Native browser loading, cancellation and gated/selected table export."""

import copy
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from threading import Event

import numpy as np
from emtk.i18n import tr

from chisurf.core.support.messages import error_line, short_address
from chisurf.plugins.core.formats.fluorescence import burst_tree


class BurstBrowserController:
    def __init__(self, model):
        self.model = model
        self.running = False
        self.status = ""
        self._cancel = Event()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="burst-browser")
        self._future = None
        self.dialog = None
        self.action = "export_gate"

    def check_cancel(self):
        if self._cancel.is_set():
            raise CancelledError()

    def load(self, path):
        if self.running:
            return
        path = Path(path)
        # A burst run inside a .pto container is not a file on disk, but the model opens it.
        if not path.exists() and not burst_tree.is_container_path(path):
            self.status = f"Input does not exist: {short_address(path)}"
            return
        self._cancel.clear()
        snapshot = copy.copy(self.model)
        snapshot._observers = []
        snapshot.table, snapshot.mask, snapshot.selected_indices = None, None, []
        self.running = True
        self.status = f"Loading bursts: {path.name} …"
        self._future = self._executor.submit(self._load, snapshot, path)

    def _load(self, snapshot, path):
        self.check_cancel()
        if path.suffix.lower() == ".bur":
            snapshot.load_bur(path)
        else:
            snapshot.load_folder(path, cancel_check=self.check_cancel)
        self.check_cancel()
        if snapshot.table is None:
            raise ValueError(f"No readable bursts found in {path}")
        return snapshot

    def poll(self):
        if self._future is None or not self._future.done():
            return
        future, self._future = self._future, None
        try:
            snapshot = future.result()
            self.check_cancel()
            observers = self.model._observers
            self.model.__dict__.update(snapshot.__dict__)
            self.model._observers = observers
            self.model.notify("data")
            # The gates pane shows the live count; a copy here went stale at the first gate change.
            self.status = ""
        except CancelledError:
            self.status = "Loading cancelled; previous data retained."
        except Exception as exc:
            # the bursts shown before are not those of the run that was asked for
            self.model.table, self.model.mask, self.model.selected_indices = None, None, []
            self.model.path_text = ""
            self.model.notify("data")
            self.status = error_line(exc)
        finally:
            self.running = False

    def stop(self):
        if self.running:
            self._cancel.set()
            self.status = "Stopping burst read …"

    def clear(self):
        self.stop()
        observers = self.model._observers
        self.model.__dict__.update(type(self.model)().__dict__)
        self.model._observers = observers
        self.model.notify("data")
        self.status = "Data cleared."

    def export(self, path, selected=False):
        from chisurf.core.datastore import take_rows
        from chisurf.plugins.core.formats.fluorescence.burst import write_csv_table

        if self.model.table is None:
            raise ValueError("Load bursts before exporting.")
        rows = (
            np.asarray(self.model.selected_indices, dtype=int)
            if selected
            else self.model.masked_row_indices()
        )
        rows = np.intersect1d(rows, self.model.masked_row_indices())
        write_csv_table(Path(path), take_rows(self.model.table, rows))
        self.status = f"Exported {len(rows)} bursts: {path}"

    #: Per action: the dialog's title, mode and file filters (only exports: the bursts come from
    #: the Datasets workspace).
    DIALOGS = {
        "export_gate": ("Export gated bursts", "save", [("CSV", ["*.csv"])]),
        "export_selected": ("Export selected bursts", "save", [("CSV", ["*.csv"])]),
    }

    def browse(self, action="export_gate"):
        """Open the save dialog for *action* (export_gate, export_selected)."""
        from emtk.dialog_window import DialogWindow
        from emtk.file_dialog import FileDialog

        title, _mode, filters = self.DIALOGS[action]
        self.action = action
        options = {"filters": filters} if filters else {}
        self.dialog = FileDialog(title, mode="save", filename="bursts.csv", **options)
        self._dialog_window = DialogWindow(title, size=(640.0, 460.0), key="burst-browser-file")
        self._dialog_window.show()

    def draw_controls(self, remember=None, track=None):
        """The controller's buttons and status; *remember*/*track* record rects and use for the tour."""
        from emtk import im

        from chisurf.plugins.emtk_layout import button_row

        loaded = self.model.table is not None
        no_bursts = tr("No bursts yet. Pick a burst run in the Input section.")
        picked = loaded and len(self.model.selected_indices) > 0
        calls = {
            "export_gated": lambda: self.browse("export_gate"),
            "export_selected": lambda: self.browse("export_selected"),
            "clear": self.clear,
            "stop": self.stop,
        }
        pressed = button_row(
            [
                {
                    "label": "Export gated bursts",
                    "key": "export_gated",
                    "enabled": loaded,
                    "tip": tr("Save every burst passing the current gates as CSV.")
                    if loaded
                    else no_bursts,
                },
                {
                    "label": "Export selected bursts",
                    "key": "export_selected",
                    "enabled": picked,
                    "tip": tr("Save selected table rows that also pass the current gates.")
                    if picked
                    else (tr("Select rows in the bursts table first.") if loaded else no_bursts),
                },
                {
                    "label": "Clear data",
                    "key": "clear",
                    "enabled": loaded and not self.running,
                    "tip": tr("Remove the current table, histogram and row selection.")
                    if loaded
                    else no_bursts,
                },
                {
                    "label": "Stop loading",
                    "key": "stop",
                    "enabled": self.running,
                    "tip": tr("Cancel between input files and retain the previous table.")
                    if self.running
                    else tr("Nothing is loading; a load in progress can be stopped here."),
                },
            ],
            remember=remember,
        )
        if pressed is not None:
            if track is not None:
                track(pressed)
            calls[pressed]()
        if self.status:
            im.text_wrapped(self.status)

    def draw_dialogs(self, frame):
        """The export's save dialog in a sized window over *frame*."""
        if self.dialog is not None:
            pressed = self._dialog_window.begin(frame)
            result = self.dialog.draw()
            self._dialog_window.end()
            if result:
                try:
                    self.export(result[0], selected=self.action == "export_selected")
                except Exception as exc:
                    self.status = error_line(exc)
                self.dialog = None
            elif result is False or pressed == "close":
                self.dialog = None

    def close(self):
        self.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
