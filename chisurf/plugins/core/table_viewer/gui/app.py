"""Inspect and edit copies of table and curve datasets."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
from emtk import im
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.file_dialog import FileDialog
from emtk.i18n import tr
from emtk.widgets.data_table import TableBinding, TableModel, draw_table

from chisurf.core.datastore import column_names, column_values
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import action_button

HERE = Path(__file__).parent


def _json_columns(document):
    """Flatten a JSON document into inspectable field/value rows without dropping values."""
    fields, values = [], []

    def visit(value, path):
        if isinstance(value, dict) and value:
            for key, item in value.items():
                visit(item, f"{path}.{key}" if path else str(key))
        elif isinstance(value, list) and value:
            for index, item in enumerate(value):
                visit(item, f"{path}[{index}]")
        else:
            fields.append(path or "value")
            values.append(
                value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            )

    visit(document, "")
    return {"Field": np.asarray(fields, dtype=object), "Value": np.asarray(values, dtype=object)}


class BurstIdsModel(TableModel):
    """An exported Burst IDs selection as *Field / Value* rows, served on demand.

    The summary and provenance rows first, then one row per burst. A selection of a million bursts
    is held as three arrays; a burst's row text is made when it is drawn, or once for the whole
    column when the filter box searches it.
    """

    def __init__(self, details: dict) -> None:
        self.summary = [(str(f), str(v)) for f, v in details["summary"]]
        self.files = list(details.get("files") or [])
        bursts = details.get("bursts") or {}
        self.file = np.asarray(bursts.get("file", ()), dtype=np.int64)
        self.first = np.asarray(bursts.get("first", ()), dtype=np.int64)
        self.last = np.asarray(bursts.get("last", ()), dtype=np.int64)

    def keys(self):
        return ["Field", "Value"]

    def row_count(self) -> int:
        return len(self.summary) + len(self.first)

    def value(self, index, key):
        index = int(index)
        n = len(self.summary)
        if index < n:
            return self.summary[index][0 if key == "Field" else 1]
        j = index - n
        if key == "Field":
            return f"Burst {j + 1}"
        first, last = int(self.first[j]), int(self.last[j])
        return f"{self.files[int(self.file[j])]}: photons {first} .. {last} ({last - first + 1})"

    def column_text(self, key):
        head = [row[0 if key == "Field" else 1] for row in self.summary]
        if key == "Field":
            return head + [f"Burst {j}" for j in range(1, len(self.first) + 1)]
        names = self.files
        return head + [
            f"{names[f]}: photons {a} .. {b} ({b - a + 1})"
            for f, a, b in zip(self.file.tolist(), self.first.tolist(), self.last.tolist())
        ]

    def rows(self):
        """Every ``(field, value)`` pair, in order (for a test or an export)."""
        return [(self.value(i, "Field"), self.value(i, "Value")) for i in range(self.row_count())]


def _burst_ids_columns(address):
    """An exported Burst IDs selection: its summary and provenance, then one row per burst."""
    from chisurf.plugins.ndxplorer.selection_provenance import burst_selection_details

    return BurstIdsModel(burst_selection_details(address))


def columns_for_dataset(address, uid=""):
    """Return named columns of a workspace curve or an on-disk analysis table."""
    from chisurf.core.plugin.workspace_input import resolve_dataset

    dataset = resolve_dataset("@" + uid) if uid else resolve_dataset(str(address))
    if dataset is not None and hasattr(dataset, "x") and hasattr(dataset, "y"):
        out = {}
        for name in ("x", "y", "ex", "ey"):
            value = getattr(dataset, name, None)
            if value is not None:
                arr = np.asarray(value)
                if arr.ndim == 1 and (not out or len(arr) == len(next(iter(out.values())))):
                    out[name] = arr
        return out
    if dataset is not None and str(address).startswith("@"):
        address = getattr(dataset, "read_address", None) or getattr(dataset, "address", address)
    if str(address).lower().endswith(".bcif"):
        from chisurf.plugins.core.formats.fluorescence.burst_bcif import read_burst_bcif

        store, _provenance = read_burst_bcif(address)
        return {name: column_values(store, i) for i, name in enumerate(column_names(store))}
    from chisurf.plugins.core.formats.analysis_path import read_tables, split_container_path

    container, target = split_container_path(address)
    if container is not None and str(target).startswith("ndx_selection/"):
        return _burst_ids_columns(address)
    if container is not None:
        from chisurf.plugins.core.formats.pto import Measurement

        with Measurement.open(container, writable=False) as measurement:
            artifact = measurement._f.find(target) if target else 0
            if (
                artifact
                and str(measurement.tag(artifact, "_mmfdb_artifact.data_format")).lower() == "json"
            ):
                return _json_columns(json.loads(measurement.get_blob(artifact).decode("utf-8")))
            if (
                artifact
                and str(measurement.tag(artifact, "_mmfdb_artifact.data_format")).lower() == "cif"
            ):
                from mmfdb.schema.cif_validate import read_cif

                _block, categories = read_cif(measurement.get_blob(artifact).decode("utf-8"))
                fields, rows, values = [], [], []
                for category, entry in categories.items():
                    for index, row in enumerate(entry["rows"], start=1):
                        for item, value in zip(entry["items"], row):
                            fields.append(f"_{category}.{item}")
                            rows.append(index)
                            values.append(value)
                return {
                    "Field": np.asarray(fields, dtype=object),
                    "Row": np.asarray(rows),
                    "Value": np.asarray(values, dtype=object),
                }
            try:
                store = measurement.get_store(target)
            except Exception:
                store = None
        if store is None:
            tables = read_tables(address)
            store = next((v for k, v in tables.items() if str(k).endswith(".bur")), None)
            if store is None:
                store = next(iter(tables.values()), None)
            if store is None:
                raise ValueError(f"No table found in {address}")
    else:
        from chisurf.core.datastore import read_csv_table

        store = read_csv_table(
            str(address), delimiter="\t" if str(address).lower().endswith((".tsv", ".bur")) else ","
        )
    return {name: column_values(store, i) for i, name in enumerate(column_names(store))}


def _dataset_title(address, uid=""):
    """A compact dataset label, including its measurement when it is in a PTO."""
    from chisurf.core.plugin.workspace_input import resolve_dataset
    from chisurf.plugins.core.formats.analysis_path import split_container_path

    dataset = resolve_dataset("@" + uid) if uid else resolve_dataset(str(address))
    name = str(getattr(dataset, "name", "") or "")
    container, target = split_container_path(str(address))
    if container is not None and not name and str(target).startswith("ndx_selection/"):
        from chisurf.plugins.ndxplorer.selection_provenance import burst_selection_name

        name = burst_selection_name(address)
    if container is not None:
        return f"{container.stem}: {name or Path(target).name}"
    return name or (Path(str(address)).name if not str(address).startswith("@") else str(address))


class _TableTab:
    def __init__(self, address, uid, payload, serial):
        from chisurf.core.plugin.workspace_input import resolve_dataset

        self.address, self.uid, self.serial = str(address), uid, serial
        #: A :class:`TableModel` is shown as it is: read only, its rows served on demand.
        self.read_only = isinstance(payload, TableModel)
        if self.read_only:
            self.payload = payload
            names = list(payload.keys())
        else:
            self.payload = {
                key: np.array(
                    value, dtype=object if np.asarray(value).dtype.kind in "US" else None, copy=True
                )
                for key, value in payload.items()
            }
            names = list(payload)
        self.edited = False
        self.edits = []
        self.title = _dataset_title(address, uid)
        self.payload_columns = [{"key": name, "title": name, "width": 130} for name in names]
        dataset = resolve_dataset("@" + uid) if uid else resolve_dataset(self.address)
        self.source_address = (
            str(
                getattr(dataset, "read_address", "")
                or getattr(dataset, "address", "")
                or self.address
            )
            if self.address.startswith("@")
            else self.address
        )
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        container, target = split_container_path(self.source_address)
        self.container_path = container if target else None
        self.container_target = target
        try:
            stat = container.stat() if self.container_path else None
            self.source_revision = (stat.st_size, stat.st_mtime_ns) if stat else None
        except OSError:
            self.source_revision = None
        origin = str(getattr(dataset, "filename", "") or getattr(dataset, "read_address", "") or "")
        if not origin and not self.address.startswith("@"):
            origin = self.address
        if origin == self.title:
            origin = ""
        self._source_status = " — ".join(
            part
            for part in (
                self.title if not self.title.startswith("@") else "Dataset",
                origin,
                f"{payload.row_count() if self.read_only else len(next(iter(payload.values()), []))} rows",
            )
            if part
        )
        self.table = TableBinding(
            {
                "source": "payload",
                "columns_source": "payload_columns",
                "editable": not self.read_only,
                "edited_call": "edit_cell",
                "filter": True,
                "column_picker": True,
                "expand": True,
                "min_column_width": 100,
            },
            self,
        )

    @property
    def status(self):
        return self._source_status + (" — edited locally; not saved" if self.edited else "")

    def edit_cell(self, row, key, value):
        try:
            column = self.payload[key]
            old = column[int(row)]
            if column.dtype.kind in "iu" and (not np.isfinite(value) or int(value) != value):
                raise ValueError("an integer is required")
            column[int(row)] = value
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            return
        self.edited = True

        def plain(item):
            item = item.item() if isinstance(item, np.generic) else item
            if isinstance(item, float) and not np.isfinite(item):
                return str(item)
            return item

        self.edits.append(
            {
                "row": int(row),
                "column": str(key),
                "previous": plain(old),
                "value": plain(column[int(row)]),
            }
        )

    def save_copy(self, path):
        """Save a new CSV and its edit history, without replacing existing files."""
        path = Path(path)
        if path.suffix.lower() != ".csv":
            path = path.with_suffix(".csv")
        provenance_path = path.with_name(path.name + ".provenance.json")
        # Exclusive creation prevents accidental replacement of either a source
        # measurement or a previous edited copy.
        if path.exists() or provenance_path.exists():
            raise FileExistsError(f"A file already exists at {path} or its provenance path")
        names = list(self.payload)
        lengths = {len(self.payload[name]) for name in names}
        if len(lengths) > 1:
            raise ValueError("Table columns have different lengths")
        record = {
            "operation": "manual table edit",
            "source_address": self.address,
            "source_dataset_id": self.uid,
            "saved_at_utc": datetime.now(timezone.utc).isoformat(),
            "changes": self.edits,
        }
        created = False
        provenance_created = False
        try:
            with path.open("x", newline="", encoding="utf-8") as output:
                created = True
                writer = csv.writer(output)
                writer.writerow(names)
                writer.writerows(zip(*(self.payload[name] for name in names)))
            with provenance_path.open("x", encoding="utf-8") as output:
                provenance_created = True
                json.dump(record, output, ensure_ascii=True, indent=2, allow_nan=False)
        except Exception:
            if created:
                path.unlink(missing_ok=True)
            if provenance_created:
                provenance_path.unlink(missing_ok=True)
            raise
        self.edited = False
        return path

    def save_in_project(self):
        """Add an edited table as a separate PTO artifact with its source edge."""
        if not self.edited:
            raise ValueError("There are no unsaved edits")
        if self.container_path is None or not self.container_target or self.source_revision is None:
            raise ValueError("This dataset is not a table in a measurement container")
        from chisurf.core.datastore import set_cell
        from chisurf.plugins.core.formats.pto import Measurement

        with Measurement.open(self.container_path, writable=True) as measurement:
            stat = self.container_path.stat()
            if (stat.st_size, stat.st_mtime_ns) != self.source_revision:
                raise ValueError("The source container changed; reopen the table before saving")
            source = measurement._f.find(self.container_target)
            if not source:
                raise ValueError("The original table could not be found")
            if measurement.tag(source, "_mmfdb_artifact.data_format") != "dstore":
                raise ValueError("This view is not a stored table; use Save edited copy instead")
            grain = str(measurement.tag(source, "_mmfdb_artifact.row_grain") or "")
            if not grain:
                raise ValueError("The source table has no recorded row grain; use Save edited copy")
            store = measurement.get_store(source)
            names = column_names(store)
            if names != list(self.payload):
                raise ValueError("The source table columns changed; reopen it before saving")
            for change in self.edits:
                name, row = change["column"], change["row"]
                if name not in names or not set_cell(
                    store, row, names.index(name), self.payload[name][row]
                ):
                    raise ValueError(f"Cannot apply edit to {name} at row {row}")
            name = f"table_edits/{uuid4().hex}"
            measurement.put_table(
                name,
                store,
                artifact_kind="table_export",
                operation_type="analysis",
                row_grain=grain,
                parameters={
                    "method": "manual_table_edit",
                    "source": self.source_address,
                    "changes": self.edits,
                    "saved_at_utc": datetime.now(timezone.utc).isoformat(),
                },
                derived_from=int(source),
            )
        stat = self.container_path.stat()
        self.source_revision = (stat.st_size, stat.st_mtime_ns)
        self.edited = False
        from chisurf.plugins.core.formats.address import join_address

        return join_address(self.container_path, name)


class TableViewerApp(ImApp):
    window_title = "Table Viewer"
    window_size = (1000, 650)

    def __init__(self):
        self.tabs = []
        self.active_tab = None
        self._next_serial = 0
        self._select_active = False
        self.dialog = None
        self.dialog_window = None
        self.message = ""
        self.item_rects: dict[str, tuple] = {}
        self.help_window = EmTkHelpWindow(
            title="Table Viewer — Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=self.item_rects.get,
        )
        super().__init__(self.render, continuous=False)

    @property
    def payload(self):
        return self.active_tab.payload if self.active_tab else {}

    @property
    def status(self):
        return (
            self.active_tab.status
            if self.active_tab
            else tr("Select a table or curve in Datasets.")
        )

    @property
    def address(self):
        return self.active_tab.address if self.active_tab else ""

    @property
    def table(self):
        return self.active_tab.table if self.active_tab else None

    def open_data(self, address, uid=""):
        existing = next(
            (tab for tab in self.tabs if (tab.address, tab.uid) == (str(address), uid)), None
        )
        if existing is None:
            payload = columns_for_dataset(address, uid)
            self._next_serial += 1
            existing = _TableTab(address, uid, payload, self._next_serial)
            self.tabs.append(existing)
        self.active_tab = existing
        self._select_active = True
        self.request_frame()

    def load_example(self):
        """Open the example table: the bursts of a made-up measurement."""
        from ..demo import make_demo

        try:
            self.open_data(str(make_demo()))
        except OSError as exc:
            self.message = f"{tr('Could not write the example')}: {exc}"
            return
        self.tour.notify_used("load_example")

    def close_tab(self, tab):
        if tab not in self.tabs:
            return
        index = self.tabs.index(tab)
        self.tabs.remove(tab)
        if self.active_tab is tab:
            self.active_tab = self.tabs[min(index, len(self.tabs) - 1)] if self.tabs else None
            self._select_active = True
        self.request_frame()

    def close_tabs_side(self, tab, side):
        """Close the tabs strictly to the left or right of *tab*."""
        if tab not in self.tabs or side not in ("left", "right"):
            return
        index = self.tabs.index(tab)
        for other in list(self.tabs[:index] if side == "left" else self.tabs[index + 1 :]):
            self.close_tab(other)

    def render(self):
        vp = im.get_main_viewport()
        im.begin(self.window_title, (*vp.pos, *vp.size))
        self.item_rects.clear()
        if action_button("guide"):
            self.tour.start()
        im.same_line()
        if action_button("help"):
            self.help_window.show()
        if self.tabs and im.begin_tab_bar("table_viewer_tabs"):
            requested = self.active_tab if self._select_active else None
            self._select_active = False
            for tab in list(self.tabs):
                flags = im.TabItemFlags.SET_SELECTED if tab is requested else 0
                active = im.begin_tab_item(
                    f"{tab.title}###table_{tab.serial}",
                    flags=flags,
                    on_close=lambda tab=tab: self.close_tab(tab),
                )
                im.set_item_tooltip(tr("One table. Right-click closes the tabs beside it."))
                if im.begin_popup_context_item(f"table_tab_menu_{tab.serial}"):
                    if im.menu_item("Close tabs to the left"):
                        self.close_tabs_side(tab, "left")
                    if im.menu_item("Close tabs to the right"):
                        self.close_tabs_side(tab, "right")
                    im.end_popup()
                if active:
                    if tab in self.tabs and (requested is None or tab is requested):
                        self.active_tab = tab
                        im.text_wrapped(tab.status)
                        self.item_rects["status"] = im.get_item_rect()
                        save_in_project = save_copy = False
                        if not tab.read_only and tab.container_path is not None:
                            save_in_project = im.button(tr("Save in project"))
                            im.set_item_tooltip(
                                tr(
                                    "Store the edited table in the measurement's container, beside "
                                    "the original."
                                )
                            )
                        if save_in_project:
                            try:
                                address = tab.save_in_project()
                            except Exception as exc:
                                self.message = f"Could not save: {exc}"
                            else:
                                self.message = "Saved an edited table in the measurement."
                                try:
                                    from chisurf.core.plugin.workspace_input import register_result

                                    register_result(
                                        address,
                                        kind="table",
                                        result_of=str(tab.uid or ""),
                                        name=f"{tab.title} (edited)",
                                    )
                                except Exception as exc:
                                    self.message += f" Could not add it to Datasets: {exc}"
                            self.request_frame()
                        if not tab.read_only:
                            save_copy = im.button(tr("Save edited copy…"))
                            im.set_item_tooltip(
                                tr(
                                    "Write the edited table to a CSV file; the original stays as it is."
                                )
                            )
                        if save_copy:
                            self.dialog = FileDialog(
                                "Save edited table",
                                mode="save",
                                filename="edited.csv",
                                filters="CSV (*.csv)",
                            )
                            self.dialog_window = DialogWindow("Save edited table", size=(720, 520))
                            self.tour.notify_used("save_copy")
                        if not tab.read_only:
                            self.item_rects["save_copy"] = im.get_item_rect()
                        if self.message:
                            im.text_wrapped(self.message)
                        x, y = im.get_cursor_screen_pos()
                        self.item_rects["table"] = (x, y, *im.get_content_region_avail()[:2])
                        draw_table(tab.table, f"data_{tab.serial}")
                    im.end_tab_item()
                im.set_item_tooltip(tab.address)
            im.end_tab_bar()
        elif not self.tabs:
            im.text_wrapped(self.message or self.status)
            if action_button(
                "example", tooltip=tr("Open a small table of made-up bursts, to try the viewer on.")
            ):
                self.load_example()
            self.item_rects["load_example"] = im.get_item_rect()
        im.end()
        if self.dialog is not None:
            pressed = self.dialog_window.begin((0.0, 0.0, *vp.size))
            result = self.dialog.draw()
            self.dialog_window.end()
            if result:
                self.dialog = None
                try:
                    saved = self.active_tab.save_copy(result[0])
                    self.message = f"Saved {saved.name} and its provenance."
                except Exception as exc:
                    self.message = f"Could not save: {exc}"
                self.request_frame()
            elif result is False or pressed == "close":
                self.dialog = None
        self.help_window.draw((*vp.pos, *vp.size))
        self.tour.draw(*vp.size)

    def close(self):
        """No external resources are held after reading the selected data."""


def make_app(**_kwargs):
    return TableViewerApp()


def receive_data(app, payload):
    app.open_data(payload["address"], str((payload.get("datasets") or [""])[0]))
