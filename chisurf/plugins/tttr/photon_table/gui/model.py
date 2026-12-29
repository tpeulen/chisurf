"""View model of the Photon Table emtk app.

Wraps :class:`~..core.model.PhotonTableModel` (every record of one TTTR file --
photons and marker records -- paged, channel- and kind-filtered) with what the
window edits: the first record shown, the page size, the channel and kind
filters, the status line, the request of the Copy button and the Input section (the
workspace's photon streams; files enter ChiSurf by the shell's drop, never here). The
numbers come from the core model, unchanged.
"""

from __future__ import annotations

from typing import Any, Callable

from emtk.i18n import tr

from chisurf.core.plugin.workspace_input import WorkspaceInputMixin
from chisurf.core.support.messages import short_address

from ..core.model import KIND_ALL, KIND_MARKERS, PhotonTableModel, record_kinds

#: The "All channels" sentinel of the channel filter (the core model's too).
CHANNEL_ANY = -1
#: Largest page, as the core model clamps it.
MAX_ROWS = 20_000


class _Rows(list):
    """The rows of the table, with a ``revision`` the table notices a change by."""

    revision = 0


class PhotonTableViewModel(WorkspaceInputMixin):
    """State and actions of the photon table window; the Input section's rows are the
    workspace's photon streams (:class:`WorkspaceInputMixin`)."""

    workspace_input_plugin = "photon_table"

    def __init__(self, table: PhotonTableModel | None = None) -> None:
        self.table = table or PhotonTableModel()
        self.first_index = 0
        self.rows_per_page = 200
        self.channel_filter = CHANNEL_ANY
        #: The kind filter: ``"all"``, ``"markers"`` or a kind key of ``record_kinds.yaml``.
        self.kind_filter = KIND_ALL
        #: The status line: what was loaded, what failed, what was copied.
        self.notice = ""
        #: ``"copy"`` while the app has to act on the Copy button.
        self.request = ""
        #: The last photon stream opened successfully (a file or a container's stream).
        self.input_file = ""
        self.busy = False
        self._observers: list[Callable[[str], None]] = []
        self._rows = _Rows()
        self._rows_key: tuple | None = None
        self._revision = 0

    # ── observers (the SnapshotJob listens) ───────────────────────────
    def notify(self, event: str = "updated") -> None:
        """Tell the observers that something changed."""
        for observer in list(self._observers):
            observer(event)

    @property
    def status_text(self) -> str:
        """The status line."""
        return self.notice

    # ── state read by the spec ────────────────────────────────────────
    @property
    def loaded(self) -> bool:
        return self.table.n_records > 0

    @property
    def not_loaded(self) -> bool:
        return not self.loaded

    @property
    def file_name(self) -> str:
        return short_address(self.table.filename)

    @property
    def file_path(self) -> str:
        """The whole path of the file, the tooltip of its name."""
        return self.table.filename

    @property
    def summary_text(self) -> str:
        """Photon count (and marker count), acquisition time and micro-time channels.

        A file without markers reads ``N photons, T s, K µ-channels``.
        """
        t = self.table
        text = f"{t.n_photons:,} photons"
        if t.n_markers:
            text += f" + {t.n_markers:,} markers"
        acq = t.acquisition_time_s()
        if acq > 0:
            text += f", {acq:.3g} s"
        if t.n_micro_channels:
            text += f", {t.n_micro_channels} µ-channels"
        return text

    @property
    def channels_text(self) -> str:
        channels = self.table.used_channels
        return f"Routing channels: {', '.join(str(c) for c in channels) or '—'}"

    @property
    def kinds_text(self) -> str:
        """The records of each kind the file holds, in declaration order (kinds with none left out)."""
        counts = self.table.kind_counts()
        parts = [f"{tr(k.label)} {counts[k.key]:,}" for k in record_kinds() if counts[k.key]]
        return "Records: " + (" · ".join(parts) or "—")

    @property
    def count(self) -> int:
        """How many records the channel and kind filters let through."""
        return self.table.filtered_count(self.channel_filter, self.kind_filter)

    @property
    def range_text(self) -> str:
        count = self.count
        if not count:
            return "no records"
        last = min(count, self.first_index + self.rows_per_page)
        return f"records {self.first_index:,}:{last:,}"

    def channel_labels(self) -> list[list]:
        """``[value, label]`` of the channel choice: All channels, then each used channel."""
        return [[CHANNEL_ANY, tr("All channels")]] + [[c, str(c)] for c in self.table.used_channels]

    def kind_labels(self) -> list[list]:
        """``[value, label]`` of the kind choice: all, photons, markers, then each marker kind present."""
        counts = self.table.kind_counts()
        options = [[KIND_ALL, tr("All records")], ["photon", tr("Photons")]]
        options.append([KIND_MARKERS, tr("Markers")])
        options += [
            [k.key, tr(k.label)] for k in record_kinds() if k.is_marker and counts.get(k.key)
        ]
        return options

    @property
    def rows(self) -> list[dict]:
        """The visible page as table records (rebuilt only when the page changes)."""
        key = (
            id(self.table),
            self.first_index,
            self.rows_per_page,
            self.channel_filter,
            self.kind_filter,
        )
        if key != self._rows_key:
            self._revision += 1
            page = self.table.page(
                self.first_index, self.rows_per_page, self.channel_filter, self.kind_filter
            )
            for record in page:
                record["kind"] = tr(record["kind"])
            rows = _Rows(page)
            rows.revision = self._revision
            self._rows, self._rows_key = rows, key
        return self._rows

    def enabled(self, name: str) -> bool:
        """Which buttons can be pressed now."""
        if name in ("load_example", "workspace_input_use"):
            return not self.busy
        if name in ("go_first", "go_prev", "go_next", "go_last", "request_copy"):
            return self.loaded and not self.busy
        return True

    def bounds(self, name: str):
        """Dynamic limits of the page fields."""
        if name == "first_index":
            return (0, max(self.count - 1, 0))
        return None

    # ── loading ───────────────────────────────────────────────────────
    def load_path(self, path: str) -> bool:
        """Open a photon stream (a TTTR file or a container's stream) and show its photons from
        the first page.

        A failed load leaves the table that was shown and says why in the status line.
        """
        from chisurf.plugins.core.formats.address import container_of

        path = str(path)
        if not container_of(path).is_file():
            self.notice = f"Could not open {short_address(path)}: file does not exist"
            return False
        table = PhotonTableModel()
        try:
            table.load_file(path)
        except Exception as exc:  # noqa: BLE001 - tttrlib raises RuntimeError and others
            self.notice = f"Could not open {short_address(path)}: {exc}"
            return False
        self.table = table
        self.first_index = 0
        self.channel_filter = CHANNEL_ANY
        self.kind_filter = KIND_ALL
        self.input_file = path
        if table.n_markers:
            self.notice = f"{table.n_records:,} records ({table.n_photons:,} photons) from {short_address(path)}"
        else:
            self.notice = f"{table.n_photons:,} photons from {short_address(path)}"
        self.notify("loaded")
        return True

    # ── buttons ───────────────────────────────────────────────────────
    def load_example(self) -> None:
        """Generate the demonstration stream, add it to the workspace and show its photons, as a
        picked row would be."""
        if self.busy:
            return
        from chisurf.plugins.tttr.workspace_io import example_into_workspace

        from ..demo import demo_folder, make_demo

        path = str(make_demo(demo_folder()))
        app = self.workspace_input_app
        if app is None:  # the model alone (scripts): read it directly
            self.load_path(path)
            return
        from .app import receive_photons

        example_into_workspace(path, receive_photons, app, key="file")

    def request_copy(self) -> None:
        self.request = "copy"

    def copy_text(self) -> str:
        """The visible rows as tab-separated text (the Copy visible button's text)."""
        return self.table.page_tsv(
            self.first_index, self.rows_per_page, self.channel_filter, self.kind_filter
        )

    def go_first(self) -> None:
        self.first_index = 0

    def go_prev(self) -> None:
        self.first_index = self._clamp(self.first_index - self.rows_per_page)

    def go_next(self) -> None:
        self.first_index = self._clamp(self.first_index + self.rows_per_page)

    def go_last(self) -> None:
        self.first_index = self._clamp(max(self.count - self.rows_per_page, 0))

    # ── fields ────────────────────────────────────────────────────────
    def _clamp(self, first: int) -> int:
        return self.table.clamp_first(
            first, self.rows_per_page, self.channel_filter, self.kind_filter
        )

    def set_first(self, value: Any) -> None:
        """The first photon typed into the field, clamped into the filtered range."""
        self.first_index = self._clamp(_to_int(value, self.first_index))

    def set_rows(self, value: Any) -> None:
        """The page size typed into the field (1 to 20000), keeping the page inside the data."""
        self.rows_per_page = max(1, min(_to_int(value, self.rows_per_page), MAX_ROWS))
        self.first_index = self._clamp(self.first_index)

    def set_channel(self, value: Any) -> None:
        """The routing channel to show (-1: all); the table goes back to the top."""
        value = _to_int(value, CHANNEL_ANY)
        valid = [CHANNEL_ANY] + self.table.used_channels
        self.channel_filter = value if value in valid else CHANNEL_ANY
        self.first_index = self._clamp(0)

    def set_kind(self, value: Any) -> None:
        """The kind of record to show (``"all"``, ``"markers"`` or a kind key); back to the top."""
        value = str(value or KIND_ALL)
        valid = [v for v, _ in self.kind_labels()]
        self.kind_filter = value if value in valid else KIND_ALL
        self.first_index = self._clamp(0)

    # ── persistence ───────────────────────────────────────────────────
    def export_settings(self) -> dict:
        """What is remembered: the page size and the last file."""
        return {"rows_per_page": int(self.rows_per_page), "input_file": self.input_file}

    def restore_settings(self, settings: dict) -> None:
        """Restore :meth:`export_settings`; the file is not reopened."""
        if "rows_per_page" in settings:
            self.rows_per_page = max(1, min(_to_int(settings["rows_per_page"], 200), MAX_ROWS))
        self.input_file = str(settings.get("input_file", "") or "")


def _to_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)
