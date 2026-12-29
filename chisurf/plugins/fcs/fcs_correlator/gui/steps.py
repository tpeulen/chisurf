"""The native FCS correlator steps: Files & Steps, Photon / Burst Filter and Correlator, as emtk apps.

Each step draws its model (:mod:`..filter_model`, :mod:`..correlator_model`) from its ``view.json``; the
spec's custom sections are drawn here. The hand-over between the steps is
:class:`..workflow.FcsWorkflow`'s, called by the workflow rail when a step is opened (:mod:`.app`).
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Callable

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.emtk import job_gate
from chisurf.emtk.plot_ink import ink, readable
from chisurf.plugins.emtk_layout import action_caption, begin_with_margin, plot_hint

from ..correlator_model import CorrelatorSettingsModel, apply_channel_key, preset_names
from ..filter_model import FilterSettingsModel
from ..regions import TimeRegions, count_rate_trace
from ..workflow import FILE_EXTENSIONS, expand_paths, filter_step_allowed
from .handoffs import FILTER_CALCULATOR

HERE = Path(__file__).resolve().parents[1]
TTTR_FILTER = "TTTR files (" + " ".join(f"*{e}" for e in FILE_EXTENSIONS) + ");;All files (*)"
#: Correlation curve colours (one per chunk / species), RGBA.
CURVES = [
    (228, 26, 28, 255),
    (255, 221, 0, 255),
    (55, 126, 184, 255),
    (77, 175, 74, 255),
    (152, 78, 163, 255),
    (255, 127, 0, 255),
    (166, 86, 40, 255),
    (247, 129, 191, 255),
]
SELECTED, REMOVED = (0, 220, 220, 255), (230, 200, 0, 255)
#: Time regions on the Files step's count-rate trace: fill, edge and the region being drawn.
REGION_FILL, REGION_EDGE = (0, 220, 220, 48), (0, 220, 220, 255)
#: Height of the Files step's regions panel (its toolbar and trace).
REGIONS_HEIGHT = 290.0


def _body(name: str, pad: float = 6.0) -> None:
    """Open a padded, scrolling region filling the window (emtk windows do not scroll, a child region does)."""
    x, y = im.get_cursor_screen_pos()
    w, h = im.get_content_region_avail()
    im.set_cursor_screen_pos((x + pad, y + pad))
    im.begin_child(name, (max(1.0, w - 2 * pad), max(1.0, h - 2 * pad)))


def _same_line_if_fits(label: str, used: float) -> float:
    """Put the next button on this line if it fits, else on the next; the width used on the line after it."""
    width = im.calc_text_size(tr(label))[0] + 2 * im.get_style().frame_padding[0]
    room = im.get_content_region_avail()[0]
    if used > 0 and used + im.get_style().item_spacing[0] + width <= room:
        im.same_line()
        return used + im.get_style().item_spacing[0] + width
    return width


class FilesStepApp(ImApp):
    """The checked file list (filled from the workspace's Input section; All, None, Remove, Clear), the optional steps, and the
    count-rate trace of each file to draw its time regions on (only photons inside them are correlated)."""

    def __init__(
        self,
        on_change: Callable[[], Any] | None = None,
        client: Any = None,
        on_used: Callable[[str], Any] | None = None,
        regions: TimeRegions | None = None,
        reader: Callable[[str], Any] | None = None,
    ) -> None:
        self.on_used = on_used or (lambda _name: None)
        self.paths: list[str] = []
        self.checked: set[str] = set()
        self.current = -1
        self.use_filter = False
        self.use_merger = True
        #: Several files: correlate each on its own and average the curves (else stack the photons, then correlate).
        self.per_file = False
        self.on_change = on_change
        self.client = client
        self.item_rects: dict[str, tuple] = {}
        #: The workspace datasets the files were picked from (results become their children).
        self.source_datasets: list[str] = []
        #: The Input section: the workspace's photon streams (manifest ``accepts`` entry "files").
        self.workspace_input: Any = None
        #: Time regions per file (the workflow's), and how a file is read for its trace.
        self.regions = regions if regions is not None else TimeRegions()
        self.reader = reader
        self.trace_file: str | None = None
        self.draw_mode = False
        self._traces: dict[str, tuple | None] = {}
        self._reading: set[str] = set()
        self._expanded: tuple[tuple[str, ...], list[str]] = ((), [])
        self._drag_start: float | None = None
        self._view: tuple[float, float, float, float] | None = None
        #: The file table (``files.view.json``): its rows, rebuilt only when what they show changes, the folders
        #: shown open, and the selected row (the table writes it; :meth:`select_trace_file` sets it too).
        self.expanded_folders: set[str] = set()
        self.selected_file: dict | None = None
        self._rows: list[dict] = []
        self._rows_token: tuple | None = None
        self._table: Any = None  # the TableBinding, made when first drawn
        super().__init__(gui=self.render, continuous=False)

    @property
    def current(self) -> int:
        """The added path selected in the table (the one Remove takes); -1 when none is, or a folder's file is."""
        key = (self.selected_file or {}).get("key")
        return self.paths.index(key) if key in self.paths else -1

    @current.setter
    def current(self, index: int) -> None:
        self.selected_file = {"key": self.paths[index]} if 0 <= index < len(self.paths) else None

    # what the workflow reads
    @property
    def checked_files(self) -> list[str]:
        return [p for p in self.paths if p in self.checked]

    @property
    def filter_allowed(self) -> bool:
        return filter_step_allowed(self.checked_files)

    def changed(self) -> None:
        if not self.filter_allowed:
            self.use_filter = False
        if self.on_change is not None:
            self.on_change()
        self.request_frame()

    # actions
    def add_paths(self, paths) -> int:
        added = 0
        for p in paths:
            p = str(Path(str(p)).resolve())
            if p not in self.paths and (
                Path(p).is_dir() or Path(p).suffix.lower() in FILE_EXTENSIONS
            ):
                self.paths.append(p)
                self.checked.add(p)
                added += 1
        if added:
            self.expanded_folders.update(p for p in self.paths if Path(p).is_dir())
            self.changed()
        return added

    # time regions
    def region_files(self) -> list[str]:
        """The files whose photons the correlator gets: the ticked ones, folders expanded."""
        checked = tuple(self.checked_files)
        if self._expanded[0] != checked:
            try:
                self._expanded = (checked, expand_paths(checked))
            except Exception:  # noqa: BLE001 - no tttrlib: list the ticked paths themselves
                self._expanded = (checked, list(checked))
        return self._expanded[1]

    def listed_files(self) -> list[str]:
        """Every file the table lists (ticked or not), folders expanded: the files a trace can be drawn for."""
        return [r["key"] for r in self.file_rows() if not Path(r["key"]).is_dir()]

    def trace(self, path: str):
        """``(x_s, rate_kHz, duration_s)`` of *path*, ``None`` while it is read (on a worker) or when unreadable."""
        if path in self._traces:
            return self._traces[path]
        if path not in self._reading:
            self._reading.add(path)

            def run() -> None:
                result = None
                try:
                    from ..workflow import FcsWorkflow

                    read = self.reader or (lambda f: FcsWorkflow.read_tttr(f, ""))
                    tttr = read(path)
                    if tttr is not None and len(tttr):
                        result = count_rate_trace(tttr)
                except Exception:  # noqa: BLE001 - an unreadable file has no trace to draw on
                    result = None
                self._traces[path] = result
                self._reading.discard(path)
                self.request_frame()

            threading.Thread(target=run, daemon=True).start()
        return None

    def select_trace_file(self, path: str) -> None:
        if path != self.trace_file:
            self.trace_file, self._view, self._drag_start = path, None, None
            self.selected_file = {"key": path}
            self.request_frame()

    # the file table (files.view.json)
    def _folder_files(self, folder: str) -> list[str]:
        try:
            return expand_paths([folder])
        except Exception:  # noqa: BLE001 - no tttrlib: a folder without listed files
            return []

    def file_rows(self) -> list[dict]:
        """One row per added path (``use`` ticks it), a folder's files as its children; ``regions`` counts the
        time regions drawn (a folder: on its files)."""
        token = (
            tuple(self.paths),
            frozenset(self.checked),
            tuple(sorted((k, tuple(v)) for k, v in self.regions.by_file.items())),
        )
        if token == self._rows_token:
            return self._rows
        rows = []
        for path in self.paths:
            if Path(path).is_dir():
                children = self._folder_files(path)
                rows.append(
                    {
                        "key": path,
                        "parent": "",
                        "path": path,
                        "use": path in self.checked,
                        "name": Path(path).name + "/",
                        "regions": sum(len(self.regions.get(f)) for f in children),
                    }
                )
                rows += [
                    {
                        "key": f,
                        "parent": path,
                        "path": f,
                        "use": "",
                        "name": Path(f).name,
                        "regions": len(self.regions.get(f)),
                    }
                    for f in children
                ]
            else:
                rows.append(
                    {
                        "key": path,
                        "parent": "",
                        "path": path,
                        "use": path in self.checked,
                        "name": Path(path).name,
                        "regions": len(self.regions.get(path)),
                    }
                )
        self._rows, self._rows_token = rows, token
        return rows

    def file_cell_editable(self, record, key) -> bool:
        return key == "use" and not record.get("parent")

    def file_edited(self, record, key, value) -> None:
        if key == "use" and not record.get("parent"):
            (self.checked.add if value else self.checked.discard)(record["key"])
            self.on_used(f"check.{self.paths.index(record['key'])}")
            self.changed()

    def file_selected(self, record) -> None:
        """A row was clicked: its file's trace is drawn (a folder's: its first file's); a top-level row is the one
        Remove takes."""
        if not record:
            return
        key = record["key"]
        if key in self.paths:
            self.on_used(f"row.{self.paths.index(key)}")
        if Path(key).is_dir():
            self.expanded_folders.add(key)
            children = self._folder_files(key)
            if children:
                self.select_trace_file(children[0])
        else:
            self.select_trace_file(key)
        self.selected_file = record

    def _table_binding(self):
        if self._table is None:
            from emtk.widgets.data_table import TableBinding

            spec = json.loads((HERE / "files.view.json").read_text(encoding="utf-8"))
            self._table = TableBinding(spec["sections"][0], self)
        return self._table

    def add_region(self, start: float, stop: float, path: str | None = None) -> None:
        path = path or self.trace_file
        if path is not None:
            self.regions.add(path, max(0.0, start), max(0.0, stop))
            self.changed()

    def clear_regions(self) -> None:
        if self.trace_file is not None:
            self.regions.clear(self.trace_file)
            self.changed()

    def copy_regions_to_all(self) -> None:
        if self.trace_file is not None:
            self.regions.copy_to(self.trace_file, self.region_files())
            self.changed()

    def remove_current(self) -> None:
        index = self.current
        if 0 <= index < len(self.paths):
            self.checked.discard(self.paths.pop(index))
            self.current = min(index, len(self.paths) - 1)
            self.changed()

    def clear(self) -> None:
        self.paths, self.checked, self.current = [], set(), -1
        self.changed()

    def set_all(self, on: bool) -> None:
        self.checked = set(self.paths) if on else set()
        self.changed()

    def load_example(self) -> None:
        """The demonstration photon stream (:mod:`..demo`), cached in the settings demos folder, added and ticked."""
        from chisurf.plugins.tttr.workspace_io import add_photons

        from ..demo import demo_folder, make_demo

        path = make_demo(demo_folder())
        add_photons(str(path))  # the example is a workspace dataset, as a dropped file would be
        self.add_paths([path])

    def export_settings(self) -> dict:
        return {
            "paths": list(self.paths),
            "checked": self.checked_files,
            "use_filter": self.use_filter,
            "use_merger": self.use_merger,
            "per_file": self.per_file,
            "regions": self.regions.export_settings(),
        }

    def restore_settings(self, state: dict) -> None:
        self.paths = [p for p in state.get("paths", []) if Path(p).exists()]
        self.checked = {p for p in state.get("checked", []) if p in self.paths}
        self.use_filter = bool(state.get("use_filter", False))
        self.use_merger = bool(state.get("use_merger", True))
        self.per_file = bool(state.get("per_file", False))
        self.regions.restore_settings(state.get("regions", {}))
        self.changed()

    def _button(self, label: str, key: str, tip: str, enabled: bool = True) -> bool:
        im.begin_disabled(not enabled)
        pressed = im.button(label)
        im.end_disabled()
        im.set_item_tooltip(tip)
        self.item_rects[key] = im.get_item_rect()
        if pressed and enabled:
            self.on_used(key)
        return pressed and enabled

    def render(self) -> None:
        w, h = im.get_main_viewport().size
        frame = (0.0, 0.0, w, h)
        if begin_with_margin(
            "Files & Steps", frame, flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE
        ):
            _body("files_body")
            if self.workspace_input is not None:
                # The input: the workspace's photon streams (files dropped on ChiSurf land there).
                from emtk.view_form import draw_form

                named = self.workspace_input
                draw_form(named.spec, named, named.form)
                if "workspace_input_rows" in named.form.rects:
                    self.item_rects["workspace_input_rows"] = named.form.rects[
                        "workspace_input_rows"
                    ]
            im.text(tr("Files to correlate"))
            im.set_item_tooltip(
                tr("Photon files (or folders of them) to correlate; only the ticked ones are used.")
            )
            x, y = im.get_cursor_screen_pos()
            regions_h = REGIONS_HEIGHT if self.paths else 0.0
            list_h = max(80.0, im.get_content_region_avail()[1] - 90.0 - regions_h)
            if not self.paths:
                im.begin_child("files_list", (im.get_content_region_avail()[0], list_h))
                im.push_style_color(im.Col.TEXT, im.get_style().color(im.Col.TEXT_DISABLED))
                im.text_wrapped(
                    tr(
                        "None chosen yet: select photon files above and press Use selected, or "
                        "press Load example."
                    )
                )
                im.pop_style_color()
                im.end_child()
            else:
                from emtk.widgets.data_table import draw_table

                draw_table(self._table_binding(), "fcs_files", height=list_h)
                self._row_rects()
            self.item_rects["files"] = (x, y, im.get_content_region_avail()[0], list_h)
            used = 0.0
            for label, key, tip, enabled, act in (
                ("All", "all", "Tick every file.", bool(self.paths), lambda: self.set_all(True)),
                (
                    "None",
                    "none",
                    "Untick every file.",
                    bool(self.paths),
                    lambda: self.set_all(False),
                ),
                (
                    "Remove",
                    "remove",
                    "Remove the highlighted file from the list (the file is kept).",
                    0 <= self.current < len(self.paths),
                    self.remove_current,
                ),
                (
                    "Clear",
                    "clear",
                    "Empty the list (no file is deleted).",
                    bool(self.paths),
                    self.clear,
                ),
            ):
                used = _same_line_if_fits(label, used)
                if self._button(label, key, tip, enabled):
                    act()
            im.align_text_to_frame_padding()
            im.text(tr("Steps:"))
            im.same_line()
            im.begin_disabled(not self.filter_allowed)
            changed, value = im.checkbox(tr("Photon / Burst Filter"), self.use_filter)
            im.end_disabled()
            if changed and self.filter_allowed:
                self.use_filter = value
                self.on_used("use_filter")
                self.changed()
            im.set_item_tooltip(
                "Correlate only the photons a count-rate or burst filter keeps (step 3)."
                if self.filter_allowed
                else "Disabled when Burst-ID (.bst) files are selected."
            )
            self.item_rects["use_filter"] = im.get_item_rect()
            im.same_line()
            changed, value = im.checkbox(tr("FCS Merger"), self.use_merger)
            if changed:
                self.use_merger = value
                self.on_used("use_merger")
                self.changed()
            im.set_item_tooltip(
                tr("Screen and merge the correlation curves after correlating (step 5).")
            )
            self.item_rects["use_merger"] = im.get_item_rect()
            im.same_line()
            several = len(self.region_files()) > 1
            im.begin_disabled(not several)
            changed, value = im.checkbox(tr("Correlate files separately"), self.per_file)
            im.end_disabled()
            if changed and several:
                self.per_file = value
                self.on_used("per_file")
                self.changed()
            im.set_item_tooltip(
                tr(
                    "On: each file is correlated on its own (Splits within each file) and the merger averages the "
                    "files' curves; a file that differs shows as its own curve. Off: the files' photons are stacked "
                    "into one stream, then correlated."
                )
                if several
                else tr("Needs two or more ticked files.")
            )
            self.item_rects["per_file"] = im.get_item_rect()
            if self.paths:
                self._draw_regions()
            im.end_child()
        im.end()

    def _row_rects(self) -> None:
        """``check.i`` / ``row.i``: the Use and File cells of the i-th added path, where the table drew them."""
        control = self._table.control
        body, widths = control._body_box, control._widths
        if body is None or len(widths) < 2:
            return
        top = control._rows_top if getattr(control, "_rows_top", None) is not None else body[1]
        order = control.order()
        for i, path in enumerate(self.paths):
            pos = next((n for n, idx in enumerate(order) if control.key_of(idx) == path), None)
            if pos is None or not (control.bar.top <= pos < control.bar.top + control._visible):
                continue
            y = top + (pos - control.bar.top) * control._row_h
            self.item_rects[f"check.{i}"] = (body[0], y, widths[0], control._row_h)
            self.item_rects[f"row.{i}"] = (body[0] + widths[0], y, widths[1], control._row_h)

    def _draw_regions(self) -> None:
        """The file to draw on, Draw / Clear / To all, and its count-rate trace with the regions shaded."""
        im.separator()
        files = self.listed_files()
        im.align_text_to_frame_padding()
        im.text(tr("Regions:"))
        im.set_item_tooltip(
            tr(
                "Which stretches of each measurement are correlated. Select a file in the table, switch on Draw and "
                "drag on its "
                "count-rate trace; a file without regions is used whole."
            )
        )
        if not files:
            im.same_line()
            im.text_disabled(tr("Add a file to draw its regions."))
            return
        if self.trace_file not in files:
            self.select_trace_file(files[0])
        path = self.trace_file
        assert path is not None  # one of files
        im.same_line()
        im.text(Path(path).name)
        im.set_item_tooltip(tr("The file selected in the table above: {path}").format(path=path))
        self.item_rects["region_file"] = im.get_item_rect()
        im.same_line()
        changed, value = im.checkbox(tr("✏ Draw"), self.draw_mode)
        if changed:
            self.draw_mode, self._drag_start = value, None
            self.on_used("draw_regions")
        im.set_item_tooltip(
            tr(
                "Drawing mode: drag on the trace to add a region, drag a region's edge to move it, right-click a "
                "region to remove it. Off: drag and scroll to pan and zoom."
            )
        )
        self.item_rects["draw_regions"] = im.get_item_rect()
        regions = self.regions.get(path)
        im.same_line()
        if self._button(
            tr("Clear regions"),
            "clear_regions",
            tr("Remove this file's regions (it is used whole)."),
            bool(regions),
        ):
            self.clear_regions()
        im.same_line()
        if self._button(
            tr("To all files"),
            "copy_regions",
            tr("Give every file passed to the correlator this file's regions."),
            len(files) > 1,
        ):
            self.copy_regions_to_all()
        trace = self.trace(path)
        if trace is None:
            im.same_line()
            im.text_disabled(
                tr("Reading…") if path in self._reading else tr("No photons to draw on.")
            )
            self.item_rects["region_plot"] = im.get_item_rect()
            return
        x, y, duration = trace
        if regions:
            summary = tr("{n} region(s), {t:.2f} s of {d:.2f} s").format(
                n=len(regions), t=self.regions.total(path), d=duration
            )
        else:
            summary = tr("whole file, {d:.2f} s").format(d=duration)
        # On this line when it fits, else below the buttons (a narrow window clips it otherwise).
        im.same_line()
        if im.get_content_region_avail()[0] < im.calc_text_size(summary)[0]:
            im.new_line()
        (im.text if regions else im.text_disabled)(summary)
        self.item_rects["region_summary"] = im.get_item_rect()
        self._draw_trace(path, x, y, duration, regions)

    def _draw_trace(self, path: str, x, y, duration: float, regions: list) -> None:
        drawing = self.draw_mode
        lock = implot.AXIS_FLAGS_LOCK if drawing else 0
        height = max(120.0, im.get_content_region_avail()[1] - 4.0)
        box = (*im.get_cursor_screen_pos(), im.get_content_region_avail()[0], height)
        if implot.begin_plot(
            "Count rate##fcsregions", (-1, height), implot.FLAGS_NO_BOX_SELECT if drawing else 0
        ):
            implot.setup_axes(tr("Time (s)"), tr("Intensity (kHz)"), lock, lock)
            # A new file opens on its whole trace, set here: an auto-fit lands a frame late, and its first-frame
            # limits (0..1) are what a view captured then would hold. Locked (drawing) axes hold the last panned view.
            if self._view is None:
                top_rate = float(np.max(y)) if len(y) else 1.0
                self._view = (0.0, max(duration, 1e-6), 0.0, 1.05 * max(top_rate, 1e-6))
                implot.setup_axes_limits(*self._view, implot.COND_ALWAYS)
            elif drawing:
                implot.setup_axes_limits(*self._view, implot.COND_ALWAYS)
            implot.set_next_line_style(readable(REMOVED), 1.0)
            implot.plot_line("count rate", np.asarray(x, float), np.asarray(y, float))
            pos, size = implot.get_plot_pos(), implot.get_plot_size()
            top, bottom = pos[1], pos[1] + size[1]
            self.item_rects["region_plot_area"] = (*pos, *size)
            draw = implot.get_plot_draw_list()
            for a, b in regions:
                draw.add_rect_filled(
                    (implot.plot_to_pixels(a, 0.0)[0], top),
                    (implot.plot_to_pixels(b, 0.0)[0], bottom),
                    REGION_FILL,
                )
            on_edge = False
            if drawing:
                moved, edges = False, []
                for i, (a, b) in enumerate(regions):
                    ra = implot.drag_line_x(2 * i + 1, a, readable(REGION_EDGE), 1.0)
                    rb = implot.drag_line_x(2 * i + 2, b, readable(REGION_EDGE), 1.0)
                    on_edge = on_edge or ra.hovered or rb.hovered or ra.held or rb.held
                    moved = moved or ra.modified or rb.modified
                    clamp = lambda v: min(max(float(v), 0.0), duration)  # noqa: E731
                    edges.append((clamp(ra.value), clamp(rb.value)))
                if moved:
                    self.regions.set(path, edges)
                    self.changed()
                if implot.is_plot_hovered() and not on_edge:
                    at = implot.get_plot_mouse_pos().x
                    if im.is_mouse_clicked(0):
                        self._drag_start = min(max(at, 0.0), duration)
                    elif im.is_mouse_clicked(1) and self.regions.remove_at(path, at):
                        self.on_used("remove_region")
                        self.changed()
            if self._drag_start is not None:
                at = min(max(implot.get_plot_mouse_pos().x, 0.0), duration)
                draw.add_rect_filled(
                    (implot.plot_to_pixels(min(self._drag_start, at), 0.0)[0], top),
                    (implot.plot_to_pixels(max(self._drag_start, at), 0.0)[0], bottom),
                    ink(40),
                )
                if not im.is_mouse_down(0):
                    start, self._drag_start = self._drag_start, None
                    span = implot.plot_to_pixels(at, 0.0)[0] - implot.plot_to_pixels(start, 0.0)[0]
                    if abs(span) > 3.0:  # a click is not a region
                        self.add_region(start, at, path)
                        self.on_used("draw_region")
            if not drawing:
                lim = implot.get_plot_limits()
                self._view = (lim.x_min, lim.x_max, lim.y_min, lim.y_max)
            implot.end_plot()
        im.set_item_tooltip(
            tr("Drag to add a region; right-click a region to remove it.")
            if drawing
            else tr("Switch on Draw to add regions; only the photons inside them are correlated.")
        )
        self.item_rects["region_plot"] = box


# ── 3. Photon / Burst Filter ─────────────────────────────────────────────────


#: Most markers the dT scatter draws per series and frame (each is a painter call).
MAX_SCATTER_POINTS = 4000


class FilterStepApp(ImApp):
    """The filter parameters (mode-pruned spec), the kept-photon count and the dT / count-rate plots."""

    def __init__(
        self, model: FilterSettingsModel | None = None, on_used: Callable[[str], Any] | None = None
    ) -> None:
        self.model = model or FilterSettingsModel()
        self.form = FormState(on_used=on_used)
        self.form.custom["filter_info"] = self._draw_info
        self.form.custom["filter_dt_plot"] = self._draw_dt
        self.form.custom["filter_cr_plot"] = self._draw_cr
        self.item_rects: dict[str, tuple] = {}
        self._spec_mode: str | None = None
        self._spec: dict | None = None
        super().__init__(gui=self.render, continuous=False)

    def spec(self) -> dict:
        spec = self._spec
        if spec is None or self._spec_mode != self.model.filter_mode:
            spec, self._spec_mode = self.model.view_spec_dict(), self.model.filter_mode
            for section in _walk(spec["sections"]):
                if section.get("type") == "panel":
                    section.setdefault("collapsible", True)
            self._spec = spec
        return spec

    def _draw_info(self, section, model, state, width) -> None:
        im.text(self.model.info_text())
        self.item_rects["filter_info"] = im.get_item_rect()

    def _draw_dt(self, section, model, state, width) -> None:
        series = self.model.dt_scatter_series()
        if implot.begin_plot("Delta macro-time##fcsdt", (-1, 220)):
            implot.setup_axes("Photon index", "dT (ms)")
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
            for s in series:
                colour = readable(SELECTED if s["name"] == "selected" else REMOVED)
                implot.set_next_marker_style(implot.MARKER_CIRCLE, 1.5, colour, 0.0, colour)
                x, y = np.asarray(s["x"], float), np.asarray(s["y"], float)
                keep = y > 0
                x, y = x[keep], y[keep]
                if len(x) > MAX_SCATTER_POINTS:
                    # One marker is one painter call per frame: draw an even sample, not every photon.
                    pick = np.linspace(0, len(x) - 1, MAX_SCATTER_POINTS).astype(np.int64)
                    x, y = x[pick], y[pick]
                implot.plot_scatter(s["name"], x, y)
            lo, hi = float(self.model.min_dmt), float(self.model.max_dmt)
            a = implot.drag_line_y(1, lo, (80, 180, 255, 255), 1.0)
            b = implot.drag_line_y(2, hi, (80, 180, 255, 255), 1.0)
            if a.modified or b.modified:
                lo, hi = a.value, b.value
                self.model.min_dmt, self.model.max_dmt = float(min(lo, hi)), float(max(lo, hi))
                self.model.use_min = self.model.use_max = True
                self.model.on_param_changed()
            implot.end_plot()
        im.set_item_tooltip(
            tr("dT between consecutive photons; drag the blue lines to set min / max dMT.")
        )
        self.item_rects["filter_dt_plot"] = im.get_item_rect()

    def _draw_cr(self, section, model, state, width) -> None:
        series = self.model.count_rate_series()
        if implot.begin_plot("Count rate##fcscr", (-1, 200)):
            implot.setup_axes("Time (s)", "Intensity (kHz)")
            for s in series:
                implot.set_next_line_style(
                    readable(SELECTED if s["name"] == "selected" else REMOVED), 1.0
                )
                implot.plot_line(s["name"], np.asarray(s["x"], float), np.asarray(s["y"], float))
            implot.end_plot()
        im.set_item_tooltip(tr("Count rate of all photons and of the photons the filter keeps."))
        self.item_rects["filter_cr_plot"] = im.get_item_rect()

    def render(self) -> None:
        w, h = im.get_main_viewport().size
        if begin_with_margin(
            "Photon / Burst Filter",
            (0.0, 0.0, w, h),
            flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE,
        ):
            _body("filter_body")
            if self.model._tttr is None:
                im.text_wrapped(tr("No photons: tick files in Files & Steps first."))
            self.form.rects.clear()
            draw_form(self.spec(), self.model, self.form)
            self.item_rects.update(self.form.rects)
            im.end_child()
        im.end()


# ── 4. Correlator ────────────────────────────────────────────────────────────


class CorrelatorStepApp(ImApp):
    """Correlation channels and settings (left), the correlation curves (right); Correlate runs on a worker."""

    def __init__(
        self,
        model: CorrelatorSettingsModel | None = None,
        open_tool: Callable[[str], Any] | None = None,
        on_used: Callable[[str], Any] | None = None,
        tool_available: Callable[[str], bool] | None = None,
    ) -> None:
        self.on_used = on_used or (lambda _name: None)
        self.model = model or CorrelatorSettingsModel()
        #: ``open_tool(plugin_id)`` opens another tool for this step (``Filter Calc...``); ``tool_available(plugin_id)``
        #: says whether it can be opened now (no window to open it in greys the button).
        self.open_tool = open_tool
        self.tool_available = tool_available
        self.status = "No data loaded."
        self.filter_status = ""
        self.preset = ""
        self.item_rects: dict[str, tuple] = {}
        self._worker: threading.Thread | None = None
        self._stop = False
        self._done = 0
        #: ``source_of() -> (uid, name)`` of the photons' workspace dataset (set by the hub): a
        #: correlation is added to Datasets as its child, ready to fit
        self.source_of: Callable[[], tuple[str, str]] | None = None
        spec = json.loads((HERE / "correlator.view.json").read_text(encoding="utf-8"))
        dock = spec["sections"][0]
        controls = next(s for s in dock["sections"] if s.get("title") == "Controls")
        self.controls_spec = {"sections": controls["sections"]}
        self.plot_section = next(s for s in _walk(dock["sections"]) if s.get("type") == "plot")
        self.form = FormState(on_used=self.on_used)
        self.form.custom.update(
            {
                "fcs_presets": self._draw_presets,
                "lifetime_filter_controls": self._draw_filter_controls,
                "channel_combos": self._draw_channel_combos,
                "correlate_controls": self._draw_correlate,
            }
        )
        self.docks = DockManager(Split("h", 0.42, Region("controls"), Region("plot")))
        self.docks.add_window(
            "controls", "Controls", self._draw_controls, dock="controls", closable=False
        )
        self.docks.add_window(
            "filters", "Lifetime filters", self._draw_filters_tab, dock="controls", closable=False
        )
        self.docks.add_window(
            "plot", "FCS Correlation", self._draw_plot, dock="plot", closable=False
        )
        self.native_layouts = {"main": self.docks}
        super().__init__(gui=self.render, continuous=False)

    # worker
    @property
    def running(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def correlate(self, wait: bool = False) -> None:
        if self.running:
            return
        self._stop, self._done = False, 0

        def progress(done, total):
            self._done = done
            self.status = f"Correlating chunk {done} of {total}..."
            self.request_frame()
            return not self._stop

        ticket = job_gate.admit()

        def run():
            with job_gate.hold(ticket, lambda: self._stop) as go:
                self.status = (
                    self.model.correlate_data(progress=progress)
                    if go
                    else "Stopped before it started."
                )
                if go:
                    self._to_workspace()
            self.request_frame()

        self.status = "Computing correlations..."
        self._worker = threading.Thread(target=run, daemon=True)
        self._worker.start()
        if wait:
            self._worker.join()

    def stop(self) -> None:
        self._stop = True

    def _to_workspace(self) -> None:
        """The averaged correlation into Datasets, a child of the photons it came from."""
        corrs = list(getattr(self.model, "_correlations", []) or [])
        if not corrs or self.source_of is None:
            return
        try:
            from chisurf.plugins.fcs.fcs_correlator.workspace_result import register_correlation

            uid, name = self.source_of()
            seconds = float(sum(float(c.get("duration", 0.0)) for c in corrs))
            counts = float(sum(float((c.get("channel_a") or {}).get("counts", 0.0)) for c in corrs))
            added = register_correlation(
                corrs,
                source_uid=uid,
                source_name=name,
                acquisition_s=seconds,
                count_rate_khz=counts / seconds / 1e3 if seconds > 0 else 0.0,
            )
            if added is not None:
                self.status = f"{self.status} " + tr("Added to Datasets: {name}.").format(
                    name=getattr(added, "name", "")
                )
        except Exception:  # noqa: BLE001 - the curves stand; the workspace row is the hand-off
            logging.getLogger(__name__).exception("adding the correlation to Datasets failed")

    def cannot_run(self) -> str:
        """Why there is nothing to correlate (the hub says it); empty when there are photons."""
        if self.model._tttr is None or len(self.model._tttr) == 0:
            return tr("Add photon files in 2. Files & Steps first.")
        return ""

    def run_step(self) -> bool:
        """The step's run for the hub's Next / fast-forward: Correlate (only when there are photons)."""
        if self.model._tttr is None or len(self.model._tttr) == 0:
            return False
        self.correlate()
        return True

    def animating(self) -> bool:
        return self.running or super().animating()

    def close(self) -> None:
        self._stop = True

    # filters
    def load_filters(self, path: str) -> None:
        try:
            n = self.model.load_lifetime_filter_file(path)
        except Exception as exc:  # noqa: BLE001 - shown beside the buttons
            self.filter_status = f"Filter load failed: {exc}"
            return
        self.filter_status = f"{n} species loaded."

    # custom sections
    def _draw_presets(self, section, model, state, width) -> None:
        names = ["", *preset_names(self.model)]
        idx = names.index(self.preset) if self.preset in names else 0
        im.align_text_to_frame_padding()
        im.text(tr("FCS Preset:"))
        im.same_line()
        im.set_next_item_width(-1)
        changed, new = im.combo("##fcs_preset", idx, names)
        if changed:
            self.preset = names[new]
            self.model.apply_preset(new)
        im.set_item_tooltip(
            tr(
                "A correlation pair of the detector setup's FCS presets (step 1): fills the channels, "
                "micro-time ranges and correlator settings."
            )
        )
        self.item_rects["fcs_preset"] = im.get_item_rect()

    def _draw_filters_tab(self, box) -> None:
        """The Lifetime filters tab: filters picked from the Datasets workspace."""
        im.text_wrapped(
            tr(
                "Pick lifetime (FLCS) filters -- a Filter-Calculator export or a .npy/.npz filter "
                "matrix -- from the Datasets workspace. Correlation then gives species "
                "auto-/cross-correlations; A/B pick species."
            )
        )
        named = getattr(self, "filter_input", None)
        if named is not None:
            draw_form(named.spec, named, named.form)
            rect = named.form.rects.get("workspace_input_rows")
            if rect is not None:
                self.item_rects["load_filters"] = tuple(rect)
        if self.filter_status:
            im.text_wrapped(self.filter_status)

    def _draw_filter_controls(self, section, model, state, width) -> None:
        used = im.calc_text_size(tr("Unload filters"))[0] + 2 * im.get_style().frame_padding[0]
        im.begin_disabled(not self.model.filter_mode)
        if im.button(tr("Unload filters")):
            self.model.clear_lifetime_filter()
            self.filter_status = ""
        im.end_disabled()
        im.set_item_tooltip(
            tr("Remove the lifetime filters and return to detector-channel correlation.")
        )
        self.item_rects["unload_filters"] = im.get_item_rect()
        _same_line_if_fits("Filter Calc...", used)
        can_open = self.open_tool is not None and (
            self.tool_available is None or self.tool_available(FILTER_CALCULATOR)
        )
        im.begin_disabled(not can_open)
        if im.button(tr("Filter Calc...")) and can_open and self.open_tool is not None:
            self.open_tool(FILTER_CALCULATOR)
        im.end_disabled()
        im.set_item_tooltip(
            tr("Open the fFCS Filter Calculator to compute lifetime filters from decay patterns.")
        )
        self.item_rects["filter_calc"] = im.get_item_rect()
        if self.model.filter_mode:
            src = self.model._filter_source or "filters"
            im.text_wrapped(
                f"Species mode: {src} ({len(self.model._filter_labels or [])} species)."
            )
        elif self.filter_status:
            im.text_wrapped(self.filter_status)

    def _draw_channel_combos(self, section, model, state, width) -> None:
        m = self.model
        species = m.filter_mode
        names = list(m._filter_labels or []) if species else sorted(m._channel_defs)
        for side in ("a", "b"):
            label = f"Species {side.upper()}:" if species else f"Detector {side.upper()}:"
            if species:
                idx = int(getattr(m, f"_species_{side}", 0))
            else:
                idx = getattr(self, f"_combo_{side}", 0)
            idx = idx if 0 <= idx < len(names) else 0
            im.align_text_to_frame_padding()
            im.text(label)
            im.same_line()
            im.set_next_item_width(-1)
            changed, new = im.combo(f"##combo_{side}", idx, names or [""])
            if changed and names:
                if species:
                    setattr(m, f"_species_{side}", new)
                else:
                    setattr(self, f"_combo_{side}", new)
                    apply_channel_key(m, side, names[new])
            im.set_item_tooltip(
                "The species (filter row) to correlate."
                if species
                else "A logical channel of the detector setup: fills the routing channels and "
                "micro-time ranges below."
            )
            self.item_rects[f"combo_{side}"] = im.get_item_rect()

    def _draw_correlate(self, section, model, state, width) -> None:
        if self.running:
            if im.button(tr("Stop"), role="danger"):
                self.stop()
            im.set_item_tooltip(tr("Stop after the current chunk (the chunks done are kept)."))
            self.item_rects["stop"] = im.get_item_rect()
        else:
            pressed = im.button(tr("Correlate"), role="primary")
            im.set_item_tooltip(
                tr("Correlate the photons of the ticked files (or the filtered photons).")
            )
            self.item_rects["correlate"] = im.get_item_rect()
            if pressed:
                self.on_used("correlate")
                self.correlate()
        im.same_line()
        im.text_wrapped(self.status)
        self.item_rects["correlate_status"] = im.get_item_rect()

    # docks
    def _draw_controls(self, box) -> None:
        self.form.rects.clear()
        draw_form(self.controls_spec, self.model, self.form)
        self.item_rects.update(self.form.rects)

    def _draw_plot(self, box) -> None:
        s = self.plot_section
        if implot.begin_plot("FCS Correlation##fcscorr", (-1, -1)):
            implot.setup_axes(s.get("x_label", ""), s.get("y_label", ""))
            implot.setup_axis_scale(implot.AXIS_X1, implot.SCALE_LOG10)
            series = self.model.correlation_series()
            for i, c in enumerate(series):
                implot.set_next_line_style(CURVES[i % len(CURVES)], 1.5)
                implot.plot_line(
                    f"{c['name']}##{i}", np.asarray(c["x"], float), np.asarray(c["y"], float)
                )
            if not series:
                plot_hint(tr("Press Correlate to see the curves."))
            implot.end_plot()
        im.set_item_tooltip(s.get("description", ""))
        self.item_rects["plot"] = tuple(box)

    def render(self) -> None:
        w, h = im.get_main_viewport().size
        frame = (0.0, 0.0, w, h)
        self.docks.draw(frame)
        if self.docks.active_tab("controls") != "filters":
            # The filters tab is behind Controls: a step about loading filters points at its tab.
            tab = self.docks.tab_rect("filters")
            if tab is not None:
                self.item_rects["load_filters"] = tuple(tab)


def _walk(sections):
    for s in sections:
        yield s
        yield from _walk(s.get("sections", []))


__all__ = ["CorrelatorStepApp", "FilesStepApp", "FilterStepApp"]
