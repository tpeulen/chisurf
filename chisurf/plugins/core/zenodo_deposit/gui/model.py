"""GUI-free model of the Zenodo deposit tool: review a record, then upload it.

Every record that goes to Zenodo is checked here first. A record is a folder
with its review state beside it (``<record>.deposit.json``, see
:mod:`mmfdb.deposit`): one item per measurement folder, calibration folder and
metadata file, each with where it came from, what it holds and the flags that
say why it needs a closer look. The reviewer approves or rejects item by
item; an approval is bound to the item's content, so anything that changes
afterwards is pending again. Upload and publish stay grey until
:func:`mmfdb.deposit.blockers` is empty -- the same gate the CLI uses.

Package builds, uploads and remote checks run on a worker so the window stays
live while a gigabyte moves.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from typing import Any

from mmfdb.deposit import (
    DepositRecord,
    GateError,
    ZenodoClient,
    blockers,
    build_package,
    compare,
    credentials,
    host_of,
    metadata_plan,
    publish,
    record_status,
    refresh_metadata_item,
    refresh_remote,
    remote_view,
    reserve_doi,
    scan,
    upload,
    upload_history,
    upload_kind,
    upload_metadata,
    upload_plan,
)
from mmfdb.deposit.compose import (
    ACCESS_RIGHTS,
    LICENSES,
    UPLOAD_TYPES,
    add_data,
    new_record,
    template,
    valid_name,
    zenodo_problems,
)
from mmfdb.deposit.record import METADATA_ITEM

from chisurf.plugins.tttr.tttr_splitter.gui.jobs import BackgroundJob

HERE = Path(__file__).resolve().parent


def default_root() -> str:
    """Where records are made until the user names another folder (*Records folder*)."""
    from chisurf.core.settings import get_path

    return str(get_path("settings") / "zenodo_records")


def default_configs() -> str:
    """The folder of record build configs until the user names another one."""
    from chisurf.core.settings import get_path

    return str(get_path("settings") / "zenodo_records" / "configs")


#: Where packages are written: beside the records folder.
ZIPS = "zips"

STATUS_LABELS = {"pending": "Pending", "approved": "Approved", "rejected": "Rejected"}
SANDBOX = "https://sandbox.zenodo.org/api"
PRODUCTION = "https://zenodo.org/api"


def _md(text: str) -> str:
    """Text shown verbatim inside markdown.

    File globs carry ``*``, which markdown would read as emphasis, and emtk's
    renderer has no backslash escapes -- so a word holding one is shown as
    code instead. (Underscores inside words are kept as they are.)
    """
    return " ".join(f"`{w}`" if "*" in w and "`" not in w else w for w in str(text).split(" "))


def _size(n: int) -> str:
    for unit, scale in (("GB", 1e9), ("MB", 1e6), ("kB", 1e3)):
        if n >= scale:
            return f"{n / scale:,.1f} {unit}"
    return f"{n} B"


#: The running number of a file in a series: the last digit run before the
#: extension (and an optional ``_<n>`` analysis suffix): ``m_012.spc``,
#: ``Split_irf-0003_10.dat``.
_NUMBERED = re.compile(r"\d+(?=(?:_\d+)?\.[^./]+$)")

#: What a file is, by extension -- the Type column of the file list.
_KINDS = {
    ".ht3": "PicoQuant HT3 photons",
    ".ptu": "PicoQuant PTU photons",
    ".spc": "B&H SPC photons",
    ".set": "B&H settings",
    ".sdt": "B&H SDT",
    ".pto": "analysis container (PTO.MFDB)",
    ".dat": "analysis table (Paris)",
    ".bur": "burst table (Paris)",
    ".bg4": "burst table (Paris)",
    ".txt": "text",
    ".json": "JSON",
    ".cif": "mmCIF",
    ".md": "Markdown",
    ".csv": "CSV",
    ".doc": "protocol (Word)",
    ".docx": "protocol (Word)",
}


def _file_kind(name: str) -> str:
    suffix = Path(name).suffix.lower()
    return _KINDS.get(suffix, suffix.lstrip(".") or "file")


def _linked_data_override(rec: DepositRecord, gates: list) -> dict:
    """The record's logged override for exactly the projects (and data) *gates* lists, if any."""
    if not gates:
        return {}
    wanted = sorted(f"{g.label}:{r.name or r.location}" for g in gates for r in g.linked)
    for entry in reversed(rec.log or []):
        if entry.get("event") == "linked_data_override":
            return entry if sorted(entry.get("data", [])) == wanted else {}
    return {}


def _projects_carry_their_data(rec: DepositRecord) -> bool:
    """Whether every ChiSurf project in *rec* is self-contained, or overridden explicitly."""
    from chisurf.core.project.export_gate import check

    gates = check(rec.folder)
    return not gates or bool(_linked_data_override(rec, gates))


class ZenodoDepositModel:
    """The records under a folder, the selected record's items and its gate."""

    def __init__(
        self,
        client_factory=None,
        ndx_opener=None,
        runner=None,
        mmfdb_factory=None,
        list_in_background: bool = False,
    ) -> None:
        #: The window opens before its records are read: their status needs a stat of every
        #: file, 1.5 s on an external disk. Only opening does this; every later
        #: :meth:`refresh_records` is done when it returns.
        self._list_in_background = list_in_background
        #: The running background listing, ``None`` when there is none or a newer list replaced it.
        self._listing: Future | None = None
        self._records: list[dict] = []
        self.data_root = os.environ.get("MMFDB_DEPOSIT_ROOT") or default_root()
        #: Where record build configs live (one JSON per record) and the commands
        #: that turn one into a record and then scan it. ``{python}``, ``{config}`` and
        #: ``{record}`` are filled in. There is no built-in script: a project names its own.
        self.configs_dir = os.environ.get("MMFDB_DEPOSIT_CONFIGS") or default_configs()
        self.build_command = ""
        self.scan_command = ""
        #: The records folder to return to while the example is shown; never saved as the user's.
        self._root_before_example = ""
        #: per-item file rows for the review tree (cleared when the record changes)
        self._files_of: dict[str, list[dict]] = {}
        self.config_name = ""
        #: The config being edited (an example, or changes to the selected one); ``None``: none.
        self.config_draft: str | None = None
        self.build_log = ""
        #: Step 1 -- a new record by hand.
        self.new_name = ""
        self.new_title = ""
        #: Step 2 -- what the next files are added as.
        self.add_role = "measurement"
        self.add_name = ""
        self.add_group = ""
        #: The records checked in the record table (*Upload / update checked*).
        self.picked: set[str] = set()
        #: Which of the three publish questions is up (0: none).
        self.publish_stage = 0
        #: The measurements whose calibrations the review table shows (row keys).
        self.expanded: set[str] = set()
        #: How a selected Markdown file is shown: ``Preview`` (rendered) or ``Source``.
        self.md_mode = "Preview"
        #: ``"files"`` or ``"folder"`` while the host should show its file dialog.
        self.pick = ""
        #: Where the file dialog opens: the last folder something was added from.
        self.pick_directory = os.path.expanduser("~")
        self._runner = runner
        self.note = ""
        #: The file shown in the modal viewer: {"path", "title", "language",
        #: "text", "markdown"} -- set by open_file_view, cleared by close_file_view.
        self.file_view: dict | None = None
        self._sandbox = False
        #: Build the archive WITHOUT the metadata files (the editable README.md
        #: and metadata.cif AND the provenance, origins.json and
        #: manifest_sha256.csv): they ride beside it as sidecars, so correcting
        #: or regenerating any of them later is a metadata-only swap and never
        #: re-sends the raw data.
        self.separate_metadata = False
        #: What is typed in the token field; cleared once it is stored.
        self.token_entry = ""
        self.token_check = ""
        self.record: DepositRecord | None = None
        self.item_id = ""
        self.message = ""
        self.job = BackgroundJob()
        #: The export gate: projects in the record that would leave without their data
        #: (chisurf.core.project.export_gate), cached per record folder; and the override box.
        self._link_gates: tuple[tuple, list] | None = None
        self.accept_linked_data = False
        self.busy_what = ""
        #: The step the running job is on (a build's last output line), for the progress window.
        self.busy_step = ""
        self._busy_since = 0.0
        #: The build's process while it runs: the one job that can be cancelled.
        self._proc: subprocess.Popen[str] | None = None
        self._client_factory = client_factory or (lambda base: ZenodoClient(base=base))
        #: ``opener(path)`` -- ndX's ``open_in_ndx`` unless a test supplies one.
        self._ndx_opener = ndx_opener
        #: ``factory() -> client`` of the local mmfdb (``list_experiments``, ``get_experiment``);
        #: the user editor's authenticated client unless a test supplies one.
        self._mmfdb_factory = mmfdb_factory
        #: The experiments of the local mmfdb (*From mmfdb*), and the one picked.
        self.mmfdb_experiments: list[dict] = []
        self.mmfdb_selected = ""
        self._list_on_open()

    # ── records under the root ───────────────────────────────────────────
    def refresh_records(self) -> None:
        """Re-list the records under the data root (the action and Enter in the field)."""
        self._listing = None
        self._show_records(self._list_records(Path(self.data_root), host_of(self._base)))

    @property
    def records_folder(self) -> str:
        """The folder that holds the records, as shown and typed."""
        return self.data_root

    @records_folder.setter
    def records_folder(self, folder: str) -> None:
        folder = os.path.expanduser(str(folder).strip())
        if not folder or folder == self.data_root:
            return
        self.data_root, self._root_before_example = folder, ""
        self.record, self.item_id = None, ""
        self.picked.clear()
        self.refresh_records()

    def load_example(self) -> None:
        """Open a small finished record of made-up files, in a folder of its own.

        The user's records folder is remembered: it is what the next start shows.
        """
        from ..demo import make_demo

        before = self._root_before_example or self.data_root
        try:
            self.records_folder = str(make_demo())
        except (OSError, ValueError) as exc:
            self.message = f"could not write the example: {exc}"
            return
        self._root_before_example = before
        self.refresh_records()
        self.message = "Example record with made-up files. Click it in the list to review it."

    def leave_example(self) -> None:
        """Show the user's own records folder again."""
        self.records_folder = self._root_before_example

    def _list_on_open(self) -> None:
        """:meth:`refresh_records`, on a thread that :meth:`poll` collects if the window asked so."""
        if not self._list_in_background:
            self.refresh_records()
            return
        root, host = Path(self.data_root), host_of(self._base)
        listing: Future = Future()

        def work() -> None:
            try:
                listing.set_result(self._list_records(root, host))
            except Exception as exc:  # noqa: BLE001 - reported by poll()
                listing.set_exception(exc)

        try:
            threading.Thread(target=work, name="zenodo-records", daemon=True).start()
        except RuntimeError:  # no threads here (Pyodide)
            self.refresh_records()
            return
        self._records = []
        self._listing = listing
        self.message = self.LISTING

    #: The message while the records are read on opening.
    LISTING = "Reading the records…"

    def _collect_listing(self) -> None:
        listing = self._listing
        if self.message == self.LISTING and (listing is None or listing.done()):
            self.message = ""
        if listing is None or not listing.done():
            return
        self._listing = None
        try:
            self._show_records(listing.result())
        except Exception as exc:  # noqa: BLE001 - shown to the user
            self.message = f"could not read the records: {exc}"

    def _show_records(self, rows: list[dict]) -> None:
        for row in rows:
            row["pick"] = row["name"] in self.picked
        self._records = rows

    @classmethod
    def _list_records(cls, root: Path, host: str) -> list[dict]:
        rows: list[dict] = []
        for p in sorted(root.glob("*.deposit.json")) if root.is_dir() else []:
            try:
                rec = DepositRecord.load(p)
            except (ValueError, OSError) as exc:
                rows.append(
                    {
                        "name": p.name,
                        "state": f"unreadable: {exc}",
                        "review": "",
                        "remote": "",
                        "pick": False,
                    }
                )
                continue
            rows.append(cls._record_row(rec, host))
        unscanned = (
            [
                d
                for d in sorted(root.iterdir())
                if d.is_dir() and not (root / f"{d.name}.deposit.json").exists()
            ]
            if root.is_dir()
            else []
        )
        for d in unscanned:
            rows.append(
                {"name": d.name, "state": "not scanned", "review": "", "remote": "", "pick": False}
            )
        return rows

    #: What the Upload column says for each upload_kind: is it on Zenodo, and as what.
    UPLOAD_STATUS = {
        "new": "not uploaded",
        "update": "changed since upload",
        "current": "✓ uploaded, current",
        "new version": "published",
        "no package": "no package yet",
    }

    @staticmethod
    def _record_row(rec: DepositRecord, host: str) -> dict:
        st = record_status(rec, host)
        c = rec.counts()
        return {
            "name": rec.name,
            "pick": False,
            "state": (
                ("cleared for upload" if _projects_carry_their_data(rec) else "projects link data")
                if st["gate"] == "cleared"
                else st["gate"]
            ),
            "review": f"{c['approved']}/{len(rec.items)} approved"
            + (f", {c['rejected']} rejected" if c["rejected"] else ""),
            "remote": (
                f"draft {st['deposition']}"
                if st["state"] == "draft"
                else f"published {st['deposition']}"
                if st["state"] == "published"
                else "legacy remote (migrate)"
                if st.get("legacy")
                else "not uploaded"
            ),
            "upload": ZenodoDepositModel.UPLOAD_STATUS.get(st["upload"], st["upload"]),
            "kind": st["upload"],
            "doi": st["doi"] or (f"{st['reserved_doi']} (reserved)" if st["reserved_doi"] else ""),
            "last": st["last_upload"] + (f" ({st['uploads']}×)" if st["uploads"] > 1 else ""),
            "detail": (f"md5 {st['md5']}" if st["md5"] else "no package built")
            + (f"; last upload {st['last_upload']}" if st["last_upload"] else ""),
        }

    # ── several records at once ──────────────────────────────────────────
    def pick_record(self, row: dict, key: str, value) -> None:
        """The record table's check box: pick a record for *Upload checked*."""
        (self.picked.add if value else self.picked.discard)(row["name"])
        row["pick"] = bool(value)

    def _picked_uploads(self) -> list[str]:
        """The checked records an upload would change: cleared, and not current."""
        return [
            r["name"]
            for r in self._records
            if r["name"] in self.picked
            and r.get("state") == "cleared for upload"
            and r.get("kind") in ("new", "update", "new version")
        ]

    def upload_checked_label(self) -> str:
        n, m = len(self._picked_uploads()), len(self.picked)
        return f"Upload / update checked ({n} of {m})" if m else "Upload / update checked"

    def upload_checked(self) -> None:
        """Upload every checked record that is cleared and not current, one after another.

        Each goes as what it needs (a new draft, an update, a new version); a
        record that is current or not cleared is left and said.
        """
        names = self._picked_uploads()
        skipped = sorted(self.picked - set(names))
        make = self._client()
        host = self._host
        root = Path(self.data_root)

        def work():
            done = []
            for i, name in enumerate(names, 1):
                rec = DepositRecord.load(root / name)
                kind = upload_kind(rec, host)
                self.busy_step = f"{i}/{len(names)}: {name} ({kind})"
                if not _projects_carry_their_data(rec):
                    done.append(f"{name}: refused (its projects only link their data)")
                    continue
                try:
                    upload(rec, make())
                    done.append(f"{name}: {kind} ok")
                except Exception as exc:  # noqa: BLE001 - reported per record
                    done.append(f"{name}: {kind} FAILED ({exc})")
                finally:
                    rec.save()
            return done

        def finish(lines):
            self.refresh_records()
            if self.record is not None:
                self.record = DepositRecord.load(self.record.folder)
            self.message = "; ".join(
                lines
                + ([f"left: {', '.join(skipped)} (current or not cleared)"] if skipped else [])
            )

        self._busy(f"uploading {len(names)} record(s) to Zenodo")
        self.job.start(work, finish, lambda exc: setattr(self, "message", f"upload failed: {exc}"))

    @property
    def records(self) -> list[dict]:
        return self._records

    def select_record(self, row: dict | None) -> None:
        self._files_of = {}
        """Open the record a row names (scanning it first when it has no review yet)."""
        if not row:
            return
        folder = Path(self.data_root) / row["name"]
        try:
            self.record = (
                DepositRecord.load(folder) if row["state"] != "not scanned" else scan(folder)
            )
            if not self.record.metadata:
                # The form shows what is stored: an empty record gets the template
                # (dataset, open, cc-by-4.0, today), not choices that only look set.
                self.record.metadata = template(self.record.title)
                refresh_metadata_item(self.record)
                row = {**row, "state": "not scanned"}
            if row["state"] == "not scanned":
                self.record.save()
                self.refresh_records()
        except Exception as exc:  # noqa: BLE001 - shown to the reviewer
            self.record, self.message = None, f"could not open {row['name']}: {exc}"
            return
        self.item_id = ""
        # every measurement opens with its calibrations shown (the set is the table's own)
        self.expanded.clear()
        self.expanded.update(i.id for i in self.record.items if i.role == "measurement")
        self.message = f"opened {self.record.name}"

    # ── step 1: a new record by hand ─────────────────────────────────────
    @property
    def has_record(self) -> str:
        """``"yes"`` while a record is open: steps 2-4 are shown only then."""
        return "yes" if self.record is not None else "no"

    no_record_hint = (
        "The panels below (add data, Zenodo metadata, scan) appear once a record is "
        "open: create one above, or click one in the list at the top."
    )

    @property
    def new_name_problem(self) -> str:
        name = self.new_name.strip()
        if not name:
            return (
                "Type a name: lower case, no spaces, e.g. `t4l-unfolding-smfret-k60-n132c`. "
                "It becomes the folder and the archive name."
            )
        if (Path(self.data_root) / name).exists():
            return f"**{name}** exists already: pick it in the list of records instead."
        problem = valid_name(name)
        return (
            f"**Not a valid name:** {problem}."
            if problem
            else (
                f"Creates `{Path(self.data_root) / name}` with empty measurements/ and calibrations/."
            )
        )

    def create_record(self) -> None:
        """Make the empty record, open it, and fill the metadata template with the title."""
        try:
            rec = new_record(self.data_root, self.new_name.strip(), self.new_title.strip())
        except (ValueError, FileExistsError, OSError) as exc:
            self.message = f"could not create the record: {exc}"
            return
        self.record = scan(rec.folder)
        self.record.save()
        self.item_id = ""
        self.new_name = self.new_title = ""
        self.refresh_records()
        self.message = (
            f"created {rec.name} -- now add its data (step 2) and fill in the "
            "Zenodo metadata (step 3)"
        )

    # ── step 2: data into the record ─────────────────────────────────────
    ADD_ROLES = ("measurement", "calibration")

    @property
    def add_target(self) -> str:
        """Where the next files land, in words, or why they cannot be added yet."""
        if self.record is None:
            return "Create or pick a record first."
        name = self.add_name.strip()
        if not name:
            return (
                "Name the item first: one folder, e.g. `2014-08-12_0M-urea` for a "
                "measurement or `h2o-scatter` for a calibration."
            )
        if self.add_role == "calibration":
            if not self.add_group.strip():
                return (
                    "A calibration belongs to a group: the setup and day it calibrates, "
                    "e.g. `2014-08-12_pq-hydraharp`."
                )
            rel = f"calibrations/{self.add_group.strip()}/{name}"
        else:
            rel = f"measurements/{name}"
        return (
            f"Files and folders you choose go to `{rel}/` -- hard-linked when on the same "
            "disk, copied otherwise. Nothing is overwritten."
        )

    def _can_add(self) -> bool:
        return (
            self.record is not None
            and bool(self.add_name.strip())
            and (self.add_role != "calibration" or bool(self.add_group.strip()))
        )

    def add_files(self) -> None:
        self.pick = "files"

    def add_folder(self) -> None:
        self.pick = "folder"

    def add_paths(self, paths) -> None:
        """The file dialog's answer: put *paths* into the record as the named item."""
        self.pick = ""
        if not paths or self.record is None:
            return
        try:
            r = add_data(
                self.record, paths, self.add_role, self.add_name.strip(), self.add_group.strip()
            )
        except (ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            self.message = f"nothing added: {exc}"
            return
        self.record = scan(self.record.folder)
        self.record.save()
        self.refresh_records()
        self.message = f"{r['item']}: {r['linked']} linked, {r['copied']} copied" + (
            f", {r['present']} already there" if r["present"] else ""
        )

    # ── step 2 from the local mmfdb ──────────────────────────────────────
    def _mmfdb_client(self):
        if self._mmfdb_factory is not None:
            return self._mmfdb_factory()
        from chisurf.plugins.core.user_editor.api.client import make_mmfdb_client

        return make_mmfdb_client()

    def load_mmfdb(self) -> None:
        """List the experiments of the local mmfdb (on the worker: it is a server call)."""

        def work():
            client = self._mmfdb_client()
            try:
                return client.list_experiments()
            finally:
                getattr(client, "close", lambda: None)()

        def done(rows):
            self.mmfdb_experiments = [
                {
                    "id": str(e.get("experiment_id", "")),
                    "sample": str(e.get("sample_id") or ""),
                    "project": str(e.get("project_id") or ""),
                    "started": str(e.get("started_at") or "")[:16].replace("T", " "),
                    "by": str(e.get("measured_by_user_id") or ""),
                    "device": str(e.get("measured_by_device_id") or ""),
                    "detail": str(e.get("description") or e.get("details") or ""),
                }
                for e in rows or []
            ]
            self.message = f"{len(self.mmfdb_experiments)} experiment(s) in the local mmfdb"

        def fail(exc):
            self.mmfdb_experiments = []
            self.message = (
                f"the local mmfdb did not answer ({exc}) -- start its server "
                "(MMFDB Admin) and load again"
            )

        self._busy("reading the local mmfdb")
        self.job.start(work, done, fail)

    def select_mmfdb_experiment(self, row: dict | None) -> None:
        self.mmfdb_selected = row["id"] if row else ""

    @staticmethod
    def _mmfdb_path(entry: dict) -> Path | None:
        """Where an experiment's data entry is on this machine: absolute, else under the
        mmfdb object store. ``None`` for data held in the database itself."""
        raw = entry.get("file_path") or entry.get("folder_path")
        if not raw:
            return None
        p = Path(str(raw)).expanduser()
        if p.is_absolute():
            return p
        try:
            from chisurf.plugins.core.user_editor.api.client import mmfdb_settings

            root = Path(str((mmfdb_settings().get("object_store") or {}).get("root", "objects")))
        except Exception:  # noqa: BLE001 - no settings: the default store
            root = Path("objects")
        if not root.is_absolute():
            from chisurf.core.settings.path_utils import get_path

            root = get_path("settings") / "flr" / root
        return root / p

    def add_from_mmfdb(self) -> None:
        """Add the picked experiment's data files as the item named in step 2 (its id when
        none is named), with the same role and group as *Add files*."""
        exp_id = self.mmfdb_selected
        if not exp_id or self.record is None:
            return

        def work():
            client = self._mmfdb_client()
            try:
                return client.get_experiment(exp_id) or {}
            finally:
                getattr(client, "close", lambda: None)()

        def done(exp):
            entries = exp.get("data") or []
            paths = [self._mmfdb_path(e) for e in entries]
            held = sum(1 for p in paths if p is None)
            missing = [str(p) for p in paths if p is not None and not p.exists()]
            found = [str(p) for p in paths if p is not None and p.exists()]
            if missing or not found:
                self.message = (
                    f"{exp_id}: nothing added -- "
                    + (
                        f"not on this machine: {', '.join(missing[:3])}"
                        if missing
                        else "no data files"
                    )
                    + (f"; {held} entry(ies) held in the database" if held else "")
                )
                return
            if not self.add_name.strip():
                self.add_name = re.sub(r"[^A-Za-z0-9._+-]", "_", exp_id)[:100]
            self.add_paths(found)
            self.message += f" (from mmfdb experiment {exp_id})"

        def fail(exc):
            self.message = f"could not read {exp_id} from the local mmfdb: {exc}"

        self._busy(f"reading {exp_id} from the local mmfdb")
        self.job.start(work, done, fail)

    def show_folder(self) -> None:
        """Open the record folder in the file manager (files dropped there count on Rescan)."""
        if self.record is None:
            return
        import subprocess
        import sys

        opener = {"darwin": "open", "win32": "explorer"}.get(sys.platform, "xdg-open")
        subprocess.Popen([opener, str(self.record.folder)])

    @property
    def record_tree(self) -> str:
        """The record's layout: every item folder with its file count and size."""
        if self.record is None:
            return ""
        lines = []
        for i in self.record.items:
            if i.id == METADATA_ITEM:
                continue
            noun = "file " if i.files == 1 else "files"
            lines.append(f"{i.id:<60} {i.files:>5} {noun} {_size(i.bytes):>10}")
        return "\n".join(lines) or "(empty -- add a measurement and its calibrations)"

    # ── step 3: the Zenodo metadata ──────────────────────────────────────
    UPLOAD_TYPES = UPLOAD_TYPES
    LICENSES = LICENSES
    ACCESS_RIGHTS = ACCESS_RIGHTS

    def _meta(self) -> dict:
        return self.record.metadata if self.record is not None else {}

    def _set_meta(self, key: str, value) -> None:
        """Write one field, re-check it, and void its approval if it changed -- no rescan."""
        if self.record is None:
            return
        m = self.record.metadata
        empty = value in ("", [], None)
        if (m.get(key) == value) or (empty and key not in m):
            return
        if empty:
            m.pop(key, None)
        else:
            m[key] = value
        refresh_metadata_item(self.record)
        self.record.save()
        self.refresh_records()

    @staticmethod
    def _text_field(key: str) -> Any:  # a property factory used in the class body
        return property(
            lambda self: str(self._meta().get(key, "")),
            lambda self, v: self._set_meta(key, str(v).strip()),
        )

    _META_EDITOR_KEYS = (
        "title",
        "upload_type",
        "publication_date",
        "version",
        "access_right",
        "license",
        "embargo_date",
    )

    def metadata_values(self) -> dict:
        """The record's metadata as the shared editor shows it (string fields)."""
        if self.record is None:
            return {}
        return {k: str(getattr(self, f"meta_{k}") or "") for k in self._META_EDITOR_KEYS} | {
            "description": self.meta_description,
            "creators": self.meta_creators,
            "keywords": self.meta_keywords,
            "related": self.meta_related,
        }

    def apply_metadata(self, entries: dict) -> None:
        """Apply the shared editor's entries to the selected record's metadata."""
        if self.record is None:
            return
        for key, value in entries.items():
            if key in self._META_EDITOR_KEYS or key in (
                "description",
                "creators",
                "keywords",
                "related",
            ):
                setattr(self, f"meta_{key}", str(value).strip())
            else:
                self._set_meta(key, value)

    meta_title = _text_field("title")
    meta_upload_type = _text_field("upload_type")
    meta_publication_date = _text_field("publication_date")
    meta_license = _text_field("license")
    meta_access_right = _text_field("access_right")
    meta_version = _text_field("version")
    meta_embargo_date = _text_field("embargo_date")
    del _text_field

    @property
    def meta_description(self) -> str:
        return str(self._meta().get("description", ""))

    @meta_description.setter
    def meta_description(self, v: str) -> None:
        self._set_meta("description", str(v).strip())

    @property
    def meta_creators(self) -> str:
        """One creator per line: ``Family, Given; Affiliation; ORCID``."""
        lines = []
        for c in self._meta().get("creators", []):
            parts = [c.get("name", ""), c.get("affiliation", ""), c.get("orcid", "")]
            while parts and not parts[-1]:
                parts.pop()
            lines.append("; ".join(parts))
        return "\n".join(lines)

    @meta_creators.setter
    def meta_creators(self, text: str) -> None:
        creators = []
        for line in str(text).splitlines():
            parts = [p.strip() for p in line.split(";")]
            if not parts or not parts[0]:
                continue
            c = {"name": parts[0]}
            if len(parts) > 1 and parts[1]:
                c["affiliation"] = parts[1]
            if len(parts) > 2 and parts[2]:
                c["orcid"] = parts[2]
            creators.append(c)
        self._set_meta("creators", creators)

    @property
    def meta_keywords(self) -> str:
        return ", ".join(self._meta().get("keywords", []))

    @meta_keywords.setter
    def meta_keywords(self, text: str) -> None:
        self._set_meta("keywords", [k.strip() for k in str(text).split(",") if k.strip()])

    @property
    def meta_related(self) -> str:
        """One related identifier per line: ``relation identifier`` (e.g. a paper DOI)."""
        return "\n".join(
            f"{r.get('relation', '')} {r.get('identifier', '')}"
            for r in self._meta().get("related_identifiers", [])
        )

    @meta_related.setter
    def meta_related(self, text: str) -> None:
        rel = []
        for line in str(text).splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2:
                rel.append({"relation": parts[0], "identifier": parts[1].strip()})
            elif parts:
                rel.append({"relation": "", "identifier": parts[0]})
        self._set_meta("related_identifiers", rel)

    @property
    def meta_access_is_embargoed(self) -> str:
        return "yes" if self._meta().get("access_right") == "embargoed" else "no"

    @property
    def metadata_status(self) -> str:
        """Whether the metadata is a complete deposition, and where it comes from."""
        if self.record is None:
            return "Create or pick a record first."
        problems = zenodo_problems(self.record.metadata)
        built = (Path(self.configs_dir) / f"{self.record.name}.json").is_file()
        head = (
            "**This record is built from a config:** edits here are replaced the next time "
            'it is built -- change the config\'s "zenodo" block instead.\n\n'
            if built
            else ""
        )
        if problems:
            return (
                head
                + f"**{len(problems)} to fix before upload:**\n"
                + "\n".join(f"- {_md(p)}" for p in problems)
            )
        return head + (
            "**Complete.** It is reviewed like any item: approve *Zenodo metadata* in "
            "*2 · Review*. Any later edit voids that approval."
        )

    @property
    def metadata_json(self) -> str:
        """Exactly what is sent to Zenodo as the deposition metadata."""
        import json

        return json.dumps(self._meta(), indent=2, ensure_ascii=False) if self.record else ""

    # ── step 4 ───────────────────────────────────────────────────────────
    def scan_for_review(self) -> None:
        """Re-read the record after adding data: the items a reviewer then judges."""
        self.rescan()
        if self.record is not None:
            self.message = f"{len(self.record.items)} items to review -- open *2 · Review*"

    # ── creating a record from its build config ──────────────────────────
    @property
    def configs(self) -> list[dict]:
        """One row per build config: has its record been built, scanned, uploaded?"""
        d = Path(self.configs_dir)
        rows = []
        for p in sorted(d.glob("*.json")) if d.is_dir() else []:
            name = p.stem
            folder = Path(self.data_root) / name
            review = Path(self.data_root) / f"{name}.deposit.json"
            state = (
                "not built"
                if not folder.is_dir()
                else "built, not scanned"
                if not review.is_file()
                else "built and scanned"
            )
            built = (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(folder.stat().st_mtime))
                if folder.is_dir()
                else ""
            )
            rows.append({"name": name, "state": state, "built": built, "config": str(p)})
        return rows

    def select_config(self, row: dict | None) -> None:
        self.config_name = row["name"] if row else ""
        self.config_draft = None

    @property
    def config_text(self) -> str:
        p = Path(self.configs_dir) / f"{self.config_name}.json"
        return p.read_text(encoding="utf-8") if self.config_name and p.is_file() else ""

    @property
    def config_edit(self) -> str:
        """The config editor: the text being edited, else the selected config."""
        return self.config_draft if self.config_draft is not None else self.config_text

    @config_edit.setter
    def config_edit(self, text: str) -> None:
        if text != self.config_edit:
            self.config_draft = text

    def show_example(self) -> None:
        """Put the example config (one measurement, its calibrations, the Zenodo block) in the
        editor, to adapt and save under its own record name."""
        self.config_draft = (HERE / "example_config.json").read_text(encoding="utf-8")
        self.config_name = ""
        self.message = (
            'example config in the editor: change "record" and the units, then Save config'
        )

    @property
    def config_status(self) -> str:
        if self.config_draft is None:
            return ""
        try:
            name = json.loads(self.config_draft).get("record", "")
        except (ValueError, AttributeError) as exc:
            return f"**Not valid JSON:** {exc}"
        problem = valid_name(str(name))
        if problem:
            return f'**"record" is not a record name:** {problem}'
        target = Path(self.configs_dir) / f"{name}.json"
        if target.is_file() and name != self.config_name:
            return f"**{name}.json exists already** -- give the record another name"
        return f"Unsaved -- *Save config* writes `{name}.json` to the configs folder."

    def save_config(self) -> None:
        if self.config_draft is None or not self.config_status.startswith("Unsaved"):
            self.message = "cannot save: " + (self.config_status or "nothing edited")
            return
        name = json.loads(self.config_draft)["record"]
        target = Path(self.configs_dir) / f"{name}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            self.config_draft if self.config_draft.endswith("\n") else self.config_draft + "\n",
            encoding="utf-8",
        )
        self.config_name, self.config_draft = name, None
        self.message = f"saved {target.name}: Build record builds it"

    def discard_config_edit(self) -> None:
        self.config_draft = None

    def build_record(self) -> None:
        """Build the selected config into a record, then scan it -- on the worker.

        Rebuilding replaces the record folder: approvals of items whose content
        changed are void (they are bound to the content), the others stand.
        """
        if not self.config_name:
            return
        import sys

        from chisurf.core.support.paths import quote_argument

        cfg = str(Path(self.configs_dir) / f"{self.config_name}.json")
        rec = str(Path(self.data_root) / self.config_name)
        cmds = [
            c.format(
                python=quote_argument(sys.executable),
                config=quote_argument(cfg),
                record=quote_argument(rec),
            )
            for c in (self.build_command, self.scan_command)
            if c.strip()
        ]
        run = self._runner or self._stream
        self._busy(f"building {self.config_name}")
        self.build_log = ""

        def work():
            log = []
            for cmd in cmds:
                r = run(cmd)
                out = (r.stdout or "") + (r.stderr or "")
                log.append(
                    f"$ {cmd}\n"
                    + "\n".join(ln for ln in out.splitlines() if "Removed 1 path" not in ln)[-6000:]
                )
                if r.returncode != 0:
                    raise RuntimeError("\n\n".join(log))
            return "\n\n".join(log)

        def done(log):
            self.build_log = log
            self.message = f"built {self.config_name}" + (
                " -- VERIFY_OK" if "VERIFY_OK" in log else " -- check the log"
            )
            self.refresh_records()

        def fail(exc):
            self.build_log = str(exc)
            self.message = (
                f"building {self.config_name} cancelled"
                if self.job.cancelled.is_set()
                else f"building {self.config_name} failed (see the log)"
            )

        self.job.start(work, done, fail)

    # ── what is submitted to Zenodo ───────────────────────────────────────
    @property
    def zenodo_text(self) -> str:
        """The deposition metadata of the selected record, for review before upload."""
        if self.record is None:
            return ""
        m = self.record.metadata or {}
        if not m:
            return "**No Zenodo metadata** -- complete it in *1 · Create*."
        lines = (
            [f"**Title:** {_md(m.get('title', ''))}", "", "**Creators:**", ""]
            + [f"- {c.get('name')} -- {c.get('affiliation', '')}" for c in m.get("creators", [])]
            + [
                "",
                f"**License:** {m.get('license', '')} · **Type:** {m.get('upload_type', '')} · "
                f"**Access:** {m.get('access_right', '')}",
                "",
                "**Keywords:** " + ", ".join(m.get("keywords", [])),
            ]
        )
        if m.get("notes"):
            lines += ["", f"**Notes:** {_md(m['notes'])}"]
        return "\n".join(lines)

    @property
    def zenodo_description(self) -> str:
        """The description, one sentence per line (it is a single HTML paragraph)."""
        text = (self.record.metadata or {}).get("description", "") if self.record else ""
        return re.sub(r"(?<=[.;]) (?=[A-Z<])", "\n", text)

    # ── items of the selected record ─────────────────────────────────────
    def uses(self, it) -> list[str]:
        """The calibrations a measurement uses: its container's links, else its group's."""
        if it.uses:
            return list(it.uses)
        if it.role == "measurement" and it.group and self.record is not None:
            return [
                c.id for c in self.record.items if c.role == "calibration" and c.group == it.group
            ]
        return []

    def _row(self, i, key: str, parent: str = "", shown: str = "", shared: int = 0) -> dict:
        return {
            "key": key,
            "parent": parent,
            "id": i.id,
            "item": shown or i.id,
            "status": STATUS_LABELS.get(i.status, i.status)
            + (" (changed)" if i.review.status == "approved" and i.status != "approved" else ""),
            "role": i.role + (f" · shared ×{shared}" if shared > 1 else ""),
            "group": i.group,
            "files": i.files,
            "size": _size(i.bytes),
            "holds": (f"{i.files} file{'s' if i.files != 1 else ''} · " if i.files else "JSON · ")
            + _size(i.bytes),
            # an approval answers the flags: the ⚠ goes, the reasons stay in the tooltip
            "flags": ("✖ " if i.errors else "")
            + (f"⚠ {len(i.flags)}" if i.flags and i.status != "approved" else ""),
            "act": "" if i.status == "approved" or self.job.running else "Approve",
            "detail": self._item_tooltip(i),
        }

    @property
    def items(self) -> list[dict]:
        """The review table: each measurement with its calibrations nested under it.

        A calibration serves every measurement of its set-up and day, so it is
        listed under each one (``shared ×2``) -- it is one item, stored once,
        and one decision covers every place it is shown. A calibration no
        measurement uses is listed on its own, before the metadata files.
        """
        if self.record is None:
            return []
        items = self.record.items
        by_id = {i.id: i for i in items}
        measurements = [i for i in items if i.role == "measurement"]
        uses = {m.id: [c for c in self.uses(m) if c in by_id] for m in measurements}
        count: dict[str, int] = {}
        for cs in uses.values():
            for c in cs:
                count[c] = count.get(c, 0) + 1
        rows = []
        for m in measurements:
            rows.append(self._row(m, m.id))
            rows += self._file_rows(m, m.id)
            for c in uses[m.id]:
                label = (
                    c.removeprefix("calibrations/")
                    if c.startswith("calibrations/")
                    else "ref: " + c.removeprefix("measurements/")
                )
                key = f"{m.id}>{c}"
                rows.append(self._row(by_id[c], key, m.id, label, count[c]))
                rows += self._file_rows(by_id[c], key)
        rows += [self._row(i, i.id) for i in items if i.role == "calibration" and i.id not in count]
        rows += [
            r
            for i in items
            if i.role == "calibration" and i.id not in count
            for r in self._file_rows(i, i.id)
        ]
        # the other items (the metadata files, the Zenodo metadata, stray
        # files): a file item keeps its one file row, so it stays viewable
        tail = [i for i in items if i.role not in ("measurement", "calibration")]
        rows += [self._row(i, i.id) for i in tail]
        rows += [r for i in tail for r in self._file_rows(i, i.id)]
        return rows

    def _file_rows(self, item, parent_key: str) -> list[dict]:
        """An item's files as leaf rows of the review tree, under *parent_key*.

        A numbered series (one acquisition over rollover files) is one foldable
        row with its files under it. A file item -- README.md, metadata.cif,
        origins.json, the manifest: in the metadata-separate mode they are the
        draft's sidecars -- is one row of its own, so it stays viewable in the
        tree. The rows carry the owning item's id, so selecting one selects the
        item and its review; double-click opens the file in the modal viewer.
        """
        if self.record is None:
            return []
        cached = self._files_of.get(f"{parent_key}")
        if cached is not None:
            return cached
        p = self.open_record.folder / item.id
        if p.is_file():
            rows = [
                self._file_row(
                    item.id,
                    item.id,
                    parent_key,
                    _file_kind(item.id),
                    _size(p.stat().st_size),
                    item.id,
                )
            ]
            self._files_of[parent_key] = rows
            return rows
        rows = []
        if p.is_dir():
            from mmfdb.deposit.record import content_files

            folder = self.open_record.folder / item.id
            series: dict[tuple[str, str], list] = {}
            for f in content_files(folder):
                rel = f.relative_to(folder).as_posix()
                m = _NUMBERED.search(rel)
                key = (rel[: m.start()], rel[m.end() :]) if m else (rel, "")
                series.setdefault(key, []).append((rel, m.group(0) if m else "", f.stat().st_size))
            for (head, tail), files in series.items():
                kind = _file_kind(files[0][0])
                if len(files) == 1:
                    rel, _, size = files[0]
                    rows.append(self._file_row(rel, rel, parent_key, kind, _size(size), item.id))
                    continue
                nums = sorted(n for _, n, _ in files)
                name = f"{head}{{{nums[0]}…{nums[-1]}}}{tail}"
                skey = f"{parent_key}|{name}"
                rows.append(
                    self._file_row(
                        name,
                        name,
                        parent_key,
                        kind,
                        f"{len(files)} files · " + _size(sum(s for *_, s in files)),
                        item.id,
                        count=len(files),
                    )
                )
                rows += [
                    self._file_row(rel.rsplit("/", 1)[-1], rel, skey, kind, _size(sz), item.id)
                    for rel, _, sz in sorted(files)
                ]
        self._files_of[parent_key] = rows
        return rows

    @staticmethod
    def _file_row(
        shown: str, rel: str, parent: str, kind: str, size: str, item_id: str, count: int = 1
    ) -> dict:
        return {
            "key": f"{parent}|{rel}",
            "parent": parent,
            "id": item_id,
            "item": shown,
            "status": "",
            "flags": "",
            "role": kind,
            "holds": size,
            "act": "",
            "detail": rel,
            "file": rel,
            "count": count,
        }

    @staticmethod
    def _item_tooltip(it) -> str:
        """The row's tooltip: what the item is and where it came from, its flags first."""
        mark = "✓ checked:" if it.status == "approved" else "⚠"
        lines = [f"✖ {e}" for e in it.errors[:6]] + [f"{mark} {f}" for f in it.flags]
        if it.description:
            lines.append(it.description)
        if it.origin:
            lines.append(f"from {it.origin}")
        r = it.review
        if r.status != "pending" or r.by:
            lines.append(f"{r.status} by {r.by} at {r.at}" + (f": {r.note}" if r.note else ""))
        return "\n".join(lines)

    def select_item(self, row: dict | None) -> None:
        self.item_id = row["id"] if row else ""
        self.note = ""

    @property
    def item(self):
        if self.record is None or not self.item_id:
            return None
        try:
            return self.record.item(self.item_id)
        except KeyError:
            return None

    @property
    def item_text(self) -> str:
        """The selected item in a few lines: what to check first, then what it is.

        Where it came from and the review so far are in the row's tooltip.
        """
        it = self.item
        if it is None:
            return "Select a row; approve it with its button or right-click it for more."
        lines = [f"✖ blocks the upload: {_md(e)}" for e in it.errors[:12]] + [
            f"{'✓ checked:' if it.status == 'approved' else '⚠'} {_md(f)}" for f in it.flags
        ]
        about = [_md(it.id), f"{it.files} file{'s' if it.files != 1 else ''}, {_size(it.bytes)}"]
        if it.description:
            about.append(_md(it.description))
        r = it.review
        if r.status != "pending":
            about.append(r.status + (" (content changed since)" if it.status != r.status else ""))
        lines.append(" · ".join(about))
        return "\n\n".join(lines)

    @property
    def open_record(self) -> DepositRecord:
        """The record being reviewed; raises when none is open (callers gate on ``has_rec``)."""
        if self.record is None:
            raise RuntimeError("no deposit record is open")
        return self.record

    # ── the selected metadata file, for the code editor ──────────────────
    @property
    def preview_kind(self) -> str:
        """``json``, ``mmcif``, ``markdown``, ``text``, ``listing`` (a folder) or ``none``."""
        it = self.item
        if it is None:
            return "none"
        if it.id == METADATA_ITEM:
            return "json"
        p = self.open_record.folder / it.id
        if p.is_dir():
            return "listing"
        if not p.is_file():
            return "none"
        return {".json": "json", ".cif": "mmcif", ".md": "markdown"}.get(p.suffix.lower(), "text")

    @property
    def editor_kind(self) -> str:
        """Which code editor shows the selection: a folder listing is plain text."""
        kind = self.preview_kind
        return kind

    @property
    def preview_text(self) -> str:
        kind = self.preview_kind
        if kind == "none":
            return ""
        if self.item.id == METADATA_ITEM:
            return self.metadata_json
        p = self.open_record.folder / self.item.id
        if kind == "listing":
            from mmfdb.deposit.record import content_files

            files = content_files(p)
            width = max((len(f.relative_to(p).as_posix()) for f in files), default=0)
            return "\n".join(
                f"{f.relative_to(p).as_posix():<{width}}  {_size(f.stat().st_size):>10}"
                for f in files
            )
        text = p.read_text(errors="replace", encoding="utf-8")
        return text if len(text) < 2_000_000 else text[:2_000_000] + "\n… (truncated)"

    # ── ndX ──────────────────────────────────────────────────────────────
    @property
    def ndx_container(self) -> Path | None:
        """The burst-analysis container of the selected item, if it has one."""
        it = self.item
        return None if it is None else self._container_of(it.id)

    def _container_of(self, item_id: str) -> Path | None:
        if self.record is None or not item_id or item_id == METADATA_ITEM:
            return None
        p = self.record.folder / item_id
        if p.is_file():
            return p if p.name.endswith(".pto") else None
        return next(iter(sorted(p.glob("*.mmfdb.pto"))), None) if p.is_dir() else None

    def open_in_ndx(self, row: dict | None = None) -> None:
        """Open the item's container in ndX, to look at the bursts before approving."""
        self._pick_row(row)
        path = self.ndx_container
        if path is None:
            return
        try:
            if self._ndx_opener is not None:
                self._ndx_opener(path)
            else:
                from chisurf.plugins.ndxplorer.gui.app import open_in_ndx

                open_in_ndx(path, new=True)  # never over what ndX shows already
            self.message = f"opened {path.name} in ndX"
        except Exception as exc:  # noqa: BLE001 - shown to the reviewer
            self.message = f"could not open {path.name} in ndX: {exc}"

    # One attribute per editor: an emtk code editor is keyed by its target and
    # keeps the language it was created with.
    @property
    def preview_json(self) -> str:
        return self.preview_text if self.preview_kind == "json" else ""

    @property
    def preview_cif(self) -> str:
        return self.preview_text if self.preview_kind == "mmcif" else ""

    @property
    def md_view(self) -> str:
        """``preview`` or ``source`` for a selected Markdown file, else ``""``."""
        if self.preview_kind != "markdown":
            return ""
        return "source" if self.md_mode == "Source" else "preview"

    @property
    def preview_md_rendered(self) -> str:
        return self.preview_md if self.md_view == "preview" else ""

    @property
    def preview_md(self) -> str:
        return self.preview_text if self.preview_kind == "markdown" else ""

    @property
    def preview_txt(self) -> str:
        return self.preview_text if self.preview_kind in ("text", "listing") else ""

    # ── the file viewer (double click in the file listing) ────────────────
    _VIEW_LANGUAGES = {
        ".json": "JSON",
        ".yaml": "YAML",
        ".yml": "YAML",
        ".py": "Python",
        ".md": "Markdown",
        ".cif": "mmCIF",
        ".sql": "SQL",
        ".txt": None,
        ".csv": None,
        ".log": None,
        ".ini": None,
        ".dat": None,
        ".set": None,
    }
    _VIEW_TEXT_CAP = 2_000_000  # bytes read as text at most
    _VIEW_TTTR = {".ht3", ".ptu", ".pt3", ".spc", ".sdt"}  # read as photon tables
    _VIEW_PHOTON_ROWS = 400  # events shown in the table

    @property
    def file_view_photons(self) -> list[dict]:
        """The photon-table rows of the open file view (source of its table)."""
        fv = self.file_view or {}
        return fv.get("photons", [])

    def open_file_view(self, row: dict | None) -> None:
        """Show a file of the selected item's folder in the modal viewer.

        A numbered-series row (one acquisition split over rollover files)
        shows its first file; the title says which of how many.
        """
        if not row or self.record is None:
            return
        if row.get("file") and row.get("id"):
            # a file row of the review tree: resolve against its owning item
            owner = self.open_record.folder / str(row["id"])
            folder = owner if owner.is_dir() else self.open_record.folder
            key = str(row["file"])
        else:
            if self.item is None:
                return
            folder = (
                self.open_record.folder / self.item.id
                if self.preview_kind == "listing"
                else self.open_record.folder
            )
            key = str(row.get("key") or row.get("name") or "")
        path = folder / key
        part, of = "", ""
        if not path.is_file():
            # a series row: its key is head{first…last}tail -- show the first file
            head, _, rest = key.partition("{")
            if not head or not rest:
                return
            import glob as _glob

            cand = sorted(Path(p) for p in _glob.glob(str(folder / (_glob.escape(head) + "*"))))
            cand = [c for c in cand if c.is_file()]
            if not cand:
                return
            path = cand[0]
            part = key
            of = f"1 of {len(cand)}"
        rel = path.relative_to(folder).as_posix()
        suffix = path.suffix.lower()
        language = self._VIEW_LANGUAGES.get(suffix, "")
        data = path.open("rb").read(self._VIEW_TEXT_CAP + 1)
        truncated = len(data) > self._VIEW_TEXT_CAP
        try:
            text = data[: self._VIEW_TEXT_CAP].decode("utf-8")
            binary = text.count("\x00") + sum(1 for ch in text[:4000] if ord(ch) < 9) > 8
        except UnicodeDecodeError:
            text, binary = "", True
        if suffix in self._VIEW_TTTR:
            title = rel + (f"  ({of}, series {part})" if of else "")
            self.file_view = {"kind": "tttr", "path": str(path), "title": title, "series": of}
            return
        if binary:
            info = (
                f"**{rel}** -- {_file_kind(rel)}, {path.stat().st_size:,} bytes.\n\n"
                "Binary raw data: not shown as text. The measurement's sidecar "
                "JSON and the protocol carry its parameters; the manifest holds its "
                "sha256."
            )
            self.file_view = {
                "path": str(path),
                "title": rel,
                "language": "Markdown",
                "text": info,
                "markdown": True,
            }
        else:
            if truncated:
                text += "\n… (truncated)"
            self.file_view = {
                "path": str(path),
                "title": rel if not of else f"{rel}  ({of}, series {part})",
                "language": language or None,
                "text": text,
                "markdown": suffix == ".md",
            }

    def open_tree_row(self, row: dict | None) -> None:
        """Double click in the review tree: a file row opens the file in the
        modal viewer (a series shows its first file), an item row opens ndX."""
        if row and row.get("file"):
            self.open_file_view(row)
        else:
            self.open_in_ndx(row)

    def close_file_view(self) -> None:
        self.file_view = None

    @property
    def item_files(self) -> list[dict]:
        """The selected folder's files, a numbered series as one foldable row.

        ``Split_..._sm-0000.ht3`` … ``-0075.ht3`` is one acquisition: one row
        ``Split_..._sm-{0000…0075}.ht3`` with its count and total size, the
        files under it; a file alone is a row of its own.
        """
        if self.preview_kind != "listing":
            # A file item (README, metadata.cif, a sidecar): one row, double
            # click opens it in the modal viewer like any listed file.
            if self.preview_kind in ("markdown", "json", "mmcif", "text"):
                path = self.open_record.folder / self.item.id
                return [
                    {
                        "key": self.item.id,
                        "parent": "",
                        "name": self.item.id,
                        "count": "",
                        "size": _size(path.stat().st_size),
                        "kind": _file_kind(self.item.id),
                    }
                ]
            return []
        from mmfdb.deposit.record import content_files

        folder = self.open_record.folder / self.item.id
        series: dict[tuple[str, str], list] = {}
        for f in content_files(folder):
            rel = f.relative_to(folder).as_posix()
            m = _NUMBERED.search(rel)
            key = (rel[: m.start()], rel[m.end() :]) if m else (rel, "")
            series.setdefault(key, []).append((rel, m.group(0) if m else "", f.stat().st_size))
        rows = []
        for (head, tail), files in series.items():
            kind = _file_kind(files[0][0])
            if len(files) == 1:
                rel, _, size = files[0]
                rows.append(
                    {
                        "key": rel,
                        "parent": "",
                        "name": rel,
                        "count": "",
                        "size": _size(size),
                        "kind": kind,
                    }
                )
                continue
            nums = sorted(n for _, n, _ in files)
            name = f"{head}{{{nums[0]}…{nums[-1]}}}{tail}"
            rows.append(
                {
                    "key": name,
                    "parent": "",
                    "name": name,
                    "count": f"{len(files)} files",
                    "size": _size(sum(sz for *_, sz in files)),
                    "kind": kind,
                }
            )
            rows += [
                {
                    "key": rel,
                    "parent": name,
                    "name": rel.rsplit("/", 1)[-1],
                    "count": "",
                    "size": _size(sz),
                    "kind": kind,
                }
                for rel, _, sz in sorted(files)
            ]
        return rows

    # ── review ───────────────────────────────────────────────────────────
    def _pick_row(self, row: dict | None) -> None:
        """Act on *row* (a table button or menu); the note typed stays with its own item."""
        if row and row.get("id") != self.item_id:
            self.select_item(row)

    def can_approve(self, row: dict | None = None) -> bool:
        return bool(row and row.get("act")) if row is not None else self.enabled("approve_item")

    def can_approve_all(self, row: dict | None = None) -> bool:
        return self.enabled("approve_all")

    def can_decide(self, row: dict | None = None) -> bool:
        return not self.job.running and self.record is not None

    def has_ndx(self, row: dict | None = None) -> bool:
        if row is None:
            return self.ndx_container is not None
        return self._container_of(row.get("id", "")) is not None

    def _review(self, status: str, row: dict | None = None) -> None:
        self._pick_row(row)
        if self.record is None or self.item is None:
            return
        self.record.set_review(self.item_id, status, self.note.strip())
        self.record.save()
        self.message = f"{status}: {self.item_id}"
        self.note = ""
        self.refresh_records()

    def approve_item(self, row: dict | None = None) -> None:
        self._review("approved", row)

    def _approvable(self) -> list:
        """What *Approve all* approves: every item not decided yet that passes the machine check.

        A rejection stands (it was a decision); an item failing the check is left
        to be fixed -- approving it would not clear the gate.
        """
        if self.record is None:
            return []
        return [
            i
            for i in self.record.items
            if i.status != "approved" and i.review.status != "rejected" and not i.errors
        ]

    def approve_all_label(self) -> str:
        n = len(self._approvable())
        return f"Approve all ({n})" if n else "Approve all"

    def approve_all(self, row: dict | None = None) -> None:
        """Approve every open item at its current content, each with the note "approve all"."""
        todo = self._approvable()
        if self.record is None or not todo or self.job.running:
            return
        note = self.note.strip()
        for it in todo:
            self.record.set_review(it.id, "approved", "approve all" + (f": {note}" if note else ""))
        self.record.save()
        flagged = sum(1 for it in todo if it.flags)
        self.message = f"approved {len(todo)} item(s)" + (
            f", {flagged} of them flagged" if flagged else ""
        )
        self.note = ""
        self.refresh_records()

    def reject_item(self, row: dict | None = None) -> None:
        self._review("rejected", row)

    def reset_item(self, row: dict | None = None) -> None:
        self._review("pending", row)

    def rescan(self) -> None:
        """Re-read the record folder: new digests, kept reviews, changed items pending."""
        if self.record is None:
            return
        self._files_of = {}
        self._link_gates = None
        self.record = scan(self.record.folder)
        self.record.save()
        self.refresh_records()
        self.message = "rescanned: approvals of changed items are void"

    # ── the export gate: projects must carry their data ─────────────────────
    def link_gates(self) -> list:
        """The record's ChiSurf projects that still only link data (cached per record folder)."""
        if self.record is None:
            return []
        # Keyed by the folder and its items' digests: any rescan that saw a change re-checks.
        folder = (str(self.record.folder), tuple(i.digest for i in self.record.items))
        if self._link_gates is None or self._link_gates[0] != folder:
            from chisurf.core.project.export_gate import check

            self._link_gates = (folder, check(self.record.folder))
        return self._link_gates[1]

    def _override_entry(self) -> dict:
        """The recorded override for exactly the projects (and data) the gate lists now."""
        if self.record is None:
            return {}
        return _linked_data_override(self.record, self.link_gates())

    def _blockers(self, for_publish: bool = False) -> list[str]:
        """mmfdb's blockers, plus every project that would leave without its data (unless the
        user overrode exactly that)."""
        if self.record is None:
            return ["open a record"]
        out = list(
            blockers(self.record, for_publish=for_publish, host=self._host)
            if for_publish
            else blockers(self.record)
        )
        if not self._override_entry():
            from chisurf.core.project.export_gate import blocker_lines

            out.extend(blocker_lines(self.link_gates()))
        return out

    @property
    def links_text(self) -> str:
        """What the export gate found: projects that link data, and whether that was overridden."""
        gates = self.link_gates()
        if not gates:
            return "Every ChiSurf project in the record carries its data (or there is none)."
        from chisurf.core.project.export_gate import blocker_lines

        lines = "\n".join(f"- {_md(x)}" for x in blocker_lines(gates))
        if self._override_entry():
            return (
                f"**Overridden:** these projects are deposited without their linked data; the "
                f"deposit's notes say so.\n{lines}"
            )
        return (
            "**These projects only link their data** -- copied to Zenodo the links point "
            "nowhere. *Make projects self-contained* stores the data inside them; or tick the "
            f"box below and confirm to deposit them as they are.\n{lines}"
        )

    def make_projects_self_contained(self) -> None:
        """Embed every linked data file into the record's projects, then rescan the folder."""
        gates = self.link_gates()
        if not gates:
            return

        def work():
            from chisurf.core.project.export_gate import make_self_contained

            failures = make_self_contained(gates)
            if failures:
                return (
                    "not self-contained: "
                    + "; ".join(
                        f"{name} ({', '.join(missing)})" for name, missing in failures.items()
                    )
                    + " -- locate the missing files (File > Project > Locate Missing Data…)"
                )
            return "projects made self-contained; rescanned -- review the changed items again"

        def done(text):
            self._link_gates = None
            self.rescan()
            self.message = text

        self._busy("making the projects self-contained")
        self.job.start(work, done, lambda exc: setattr(self, "message", f"failed: {exc}"))

    def confirm_linked_override(self) -> None:
        """Deposit the projects as they are: recorded in the record's log and the deposit's notes."""
        gates = self.link_gates()
        if not (self.accept_linked_data and gates and self.record is not None):
            return
        from datetime import datetime, timezone

        from chisurf.core.project.export_gate import override_note

        rec = self.record
        rec.log.append(
            {
                "event": "linked_data_override",
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "data": [f"{g.label}:{r.name or r.location}" for g in gates for r in g.linked],
                "consequence": "deposited without the data files these projects link",
            }
        )
        note = override_note(gates)
        notes = str(rec.metadata.get("notes") or "")
        self.accept_linked_data = False
        if note not in notes:
            # Through the one metadata writer: the changed notes void the metadata's approval,
            # so the reader-facing text is reviewed again before anything is sent.
            self._set_meta("notes", (notes + "\n\n" + note).strip())
        else:
            rec.save()
            self.refresh_records()
        self.message = (
            "override recorded: the deposit's notes say which data is not included -- "
            "review the changed metadata, then upload"
        )

    # ── the gate ─────────────────────────────────────────────────────────
    @property
    def gate_text(self) -> str:
        if self.record is None:
            return "Open a record."
        b = self._blockers()
        pkg = self.record.package
        head = "Package: not built"
        if pkg.get("path"):
            head = f"Package: `{Path(pkg['path']).name}`, {pkg['bytes']:,} B, md5 `{pkg['md5']}`"
            if pkg.get("mode") == "metadata-separate":
                names = ", ".join(sc["name"] for sc in pkg.get("sidecars", []))
                names = names or "the metadata files"
                head += f" -- metadata separate: {names} ride beside the zip"
        if not b:
            return f"{head}\n\n**Cleared for upload.**"
        shown = "\n".join(f"- {_md(x)}" for x in b[:8]) + (
            f"\n- … {len(b) - 8} more" if len(b) > 8 else ""
        )
        return f"{head}\n\n**{len(b)} blocking:**\n{shown}"

    @property
    def remote_text(self) -> str:
        if self.record is None:
            return ""
        r = self._r()
        if not r.get("deposition_id"):
            if "_legacy" in self.record.remote:
                return (
                    "This record has a **legacy remote state** (deposition ids from "
                    "before the two repositories were tracked separately) whose host "
                    "is not recorded. Nothing uploads to it or publishes it. Attach it "
                    "to the repository it belongs to: `python -m mmfdb.deposit "
                    "migrate-remote <record-folder> --sandbox|--production`."
                )
            return "Zenodo: not uploaded."
        diff = compare(self.record, self._host)
        return (
            f"Zenodo draft {r['deposition_id']} ({r.get('state', '?')}), checked "
            f"{r.get('checked_at', 'never')}: "
            + ("matches the package." if not diff else "; ".join(diff))
            + (f" DOI {r['doi']}" if r.get("doi") else "")
            + (
                f" Reserved DOI {r['reserved_doi']} (registered when published)."
                if r.get("reserved_doi") and not r.get("doi")
                else ""
            )
        )

    def upload_label(self) -> str:
        """The upload button says what it will do."""
        if self.record is None:
            return "Upload draft"
        return {
            "new": "Upload draft",
            "update": "Update draft",
            "new version": "Upload new version",
            "current": "Draft is up to date",
        }[upload_kind(self.record, self._host)]

    @property
    def uploads_text(self) -> str:
        """Every upload of this record and every published version, newest first."""
        if self.record is None:
            return ""
        r = self._r()
        ups, pubs = upload_history(self.record, self._host), list(r.get("published", []))
        if r.get("doi"):
            pubs.append(
                {
                    "deposition_id": r["deposition_id"],
                    "doi": r["doi"],
                    "published_at": r.get("published_at", ""),
                }
            )
        if not ups and not pubs:
            return "*Nothing uploaded yet.*"
        lines = [
            "| When | What | Deposition | Package | md5 | Verified |",
            "|---|---|---|---|---|---|",
        ]
        for u in reversed(ups):
            lines.append(
                f"| {u['at'][:16].replace('T', ' ')} | {u['kind']} | {u['deposition_id']} | "
                f"{_md(u['name']) + ', ' + _size(u['bytes']) if u['name'] else '(before tracking)'} | "
                f"`{u['md5'][:12]}…` | "
                f"{'yes' if u.get('verified') else '**no**'} |"
            )
        for v in reversed(pubs):
            lines.append(
                f"| {str(v.get('published_at', ''))[:16].replace('T', ' ')} | **published** | "
                f"{v['deposition_id']} | DOI {v['doi']} | | |"
            )
        return "\n".join(lines)

    # ── publishing: asked three times ───────────────────────────────────
    #: The three questions before publishing, each with its button; Cancel is the default.
    PUBLISH_QUESTIONS = (
        (
            "Publish {name} on {host}?",
            "Publishing is **irreversible**: the record gets a DOI and can never be deleted.",
            "Yes, publish (1/3)",
        ),
        (
            "Are you sure?",
            "The published files ({size}, md5 `{md5}`) can never be changed or removed -- a "
            "correction is only possible as a new version beside them.",
            "Yes, I am sure (2/3)",
        ),
        ("Last question: publish now?", "This cannot be undone.", "Publish now (3/3)"),
    )

    def publish_question(self) -> tuple[str, str, str]:
        """``(title, text, button)`` of the question being asked; ``("", "", "")`` when none."""
        if not self.publish_stage or self.record is None:
            return "", "", ""
        title, text, button = self.PUBLISH_QUESTIONS[self.publish_stage - 1]
        pkg = self.record.package
        fill = {
            "name": self.record.name,
            "host": "sandbox.zenodo.org" if self.sandbox else "zenodo.org",
            "size": _size(int(pkg.get("bytes", 0) or 0)),
            "md5": pkg.get("md5", ""),
        }
        return title.format(**fill), text.format(**fill), button

    def confirm_publish(self) -> None:
        """One more yes; the third publishes."""
        if self.publish_stage < len(self.PUBLISH_QUESTIONS):
            self.publish_stage += 1
            return
        self.publish_stage = 0
        self._publish()

    def cancel_publish(self) -> None:
        self.publish_stage = 0
        self.message = "publishing cancelled"

    @property
    def status_text(self) -> str:
        if self.job.running:
            return f"{self.busy_what}…"
        return self.message

    def enabled(self, name: str) -> bool:
        has_item = self.item is not None
        has_rec = self.record is not None
        idle = not self.job.running
        if name in ("approve_item", "reject_item", "reset_item"):
            return has_item and idle
        if name == "approve_all":
            return has_rec and idle and bool(self._approvable())
        if name == "build_record":
            return (
                idle
                and bool(self.config_name)
                and self.config_draft is None
                and bool(self.build_command.strip())
            )
        if name == "save_config":
            return idle and self.config_status.startswith("Unsaved")
        if name == "discard_config_edit":
            return self.config_draft is not None
        if name == "create_record":
            return idle and not self.new_name_problem.startswith(("Type", "**"))
        if name in ("load_mmfdb", "load_example"):
            return idle
        if name == "leave_example":
            return idle and bool(self._root_before_example)
        if name == "add_from_mmfdb":
            # the item name may be left empty: the experiment's id names it
            return (
                idle
                and bool(self.mmfdb_selected)
                and self.record is not None
                and (self.add_role != "calibration" or bool(self.add_group.strip()))
            )
        if name in ("add_files", "add_folder"):
            return idle and self._can_add()
        if name in ("show_folder", "scan_for_review"):
            return has_rec and idle
        if name.startswith("meta_"):
            return has_rec and idle
        if name == "open_in_ndx":
            return self.ndx_container is not None
        if name in ("rescan", "build_package"):
            return has_rec and idle
        if name == "check_remote":
            return has_rec and idle and bool(self._r().get("deposition_id"))
        if name == "reserve_doi_action":
            if not (has_rec and idle and bool(self.token_source)):
                return False
            r, meta = self._r(), self.open_record.item(METADATA_ITEM)
            return (
                not r.get("reserved_doi")
                and not r.get("doi")
                and meta.status == "approved"
                and not meta.errors
            )
        if name == "upload_checked":
            return idle and bool(self.token_source) and bool(self._picked_uploads())
        if name == "upload_draft":
            return (
                has_rec
                and idle
                and bool(self.token_source)
                and not self._blockers()
                and upload_kind(self.record, self._host) != "current"
            )
        if name == "make_projects_self_contained":
            return has_rec and idle and bool(self.link_gates())
        if name == "confirm_linked_override":
            return (
                has_rec
                and idle
                and self.accept_linked_data
                and bool(self.link_gates())
                and not self._override_entry()
            )
        if name == "upload_metadata_only":
            if not (has_rec and idle and bool(self.token_source)):
                return False
            plan = metadata_plan(self.record, self._host)
            return not plan["refused"] and (
                plan["metadata"] == "push"
                or any(o["action"] in ("upload", "replace") for o in plan["ops"])
            )
        if name in ("save_token",):
            return idle and bool(self.token_entry.strip())
        if name == "test_token":
            return idle and bool(self.token_source)
        if name == "forget_token":
            return idle and self.token_source in ("keychain", credentials.UNCHECKED)
        if name == "approve_publish":
            return (
                has_rec
                and idle
                and bool(self._r().get("deposition_id"))
                and not compare(self.record, self._host)
                and not self._r().get("doi")
            )
        if name == "publish_record":
            return (
                has_rec
                and idle
                and bool(self.token_source)
                and not self._blockers(for_publish=True)
                and not self._r().get("doi")
            )
        return True

    # ── the one line that says what to do next ───────────────────────────
    @property
    def next_step(self) -> str:
        """The single next thing to do, in words -- shown above everything."""
        if self.job.running:
            return f"**Working:** {self.busy_what}…"
        if self.token_source == "":
            return (
                "**Enter your Zenodo token** in the *Token* tab. "
                "Reviewing works without it; uploading does not."
            )
        if self.record is None:
            return "**Pick a record** in the list of records, or make a new one in *1 · Create*."
        rec = self.record
        r = self._r()
        if r.get("doi"):
            return f"**Done:** {rec.name} is published, DOI {r['doi']}."
        if not any(i.role in ("measurement", "calibration") for i in rec.items):
            return "**Add data** (*1 · Create*): name an item, then *Add files…* or *Add folder…*."
        if zenodo_problems(rec.metadata):
            return (
                "**Complete the Zenodo metadata** (*1 · Create*): "
                f"{len(zenodo_problems(rec.metadata))} field(s) missing or wrong, listed "
                "under the form."
            )
        c = rec.counts()
        open_items = [i for i in rec.items if i.status != "approved"]
        if c["rejected"]:
            return (
                f"**Fix {c['rejected']} rejected item(s)** in the record folder, then "
                "*Rescan* (*3 · Upload*) and review them again."
            )
        if open_items:
            flagged = sum(1 for i in open_items if i.flags)
            return (
                f"**Review** (*2 · Review*): {len(open_items)} of {len(rec.items)} items still "
                "to check"
                + (
                    f", {flagged} of them flagged (Check column) -- start with those"
                    if flagged
                    else ""
                )
                + ". Approve a row with its button; right-click it to reject."
            )
        if self.link_gates() and not self._override_entry():
            return (
                "**Make the projects self-contained** (*3 · Upload*): "
                f"{len(self.link_gates())} ChiSurf project(s) only link their data -- or "
                "override explicitly."
            )
        b = blockers(rec)
        if b:
            return (
                "**Build the package** (*3 · Upload*): everything is approved, the "
                "archive must be built from exactly this content."
            )
        if not self._r().get("deposition_id"):
            return (
                "**Upload the draft** (*3 · Upload*). Nothing is published; you can "
                "still look at the draft on Zenodo afterwards."
            )
        diff = compare(rec, self._host)
        if diff:
            return f"**Check the draft:** {'; '.join(diff)}. Upload again or *Check Zenodo*."
        if rec.publish.status != "approved" or rec.publish.digest != rec.package.get("md5"):
            return (
                "**Draft uploaded and verified.** Look at it on Zenodo; when it is right, "
                "*Approve publish*, then *Publish* (irreversible)."
            )
        return "**Ready to publish.** *Publish* is irreversible."

    # ── the Zenodo token ─────────────────────────────────────────────────
    @property
    def sandbox(self) -> bool:
        """The sandbox switch: sandbox.zenodo.org instead of zenodo.org.

        Flipping it re-reads the records for the other repository -- the two
        keep separate remote states, so a trial run on the sandbox never
        touches what the tool knows (or would upload) about production.
        """
        return self._sandbox

    @sandbox.setter
    def sandbox(self, on: bool) -> None:
        if on == self._sandbox:
            return
        self._sandbox = bool(on)
        self.refresh_records()
        if self.record is not None:
            self.record = DepositRecord.load(self.record.folder)

    @property
    def _base(self) -> str:
        return SANDBOX if self.sandbox else PRODUCTION

    @property
    def _host(self) -> str:
        """Which repository the tool talks to now (sandbox or production)."""
        return host_of(self._base)

    def _r(self) -> dict:
        """The open record's remote state for THIS repository: a sandbox trial
        run never mixes with the production state (and the other way round)."""
        return remote_view(self.open_record, self._host)

    @property
    def token_source(self) -> str:
        """Where the token comes from, without reading the keychain (this is drawn every frame).

        ``"unchecked"`` until something needs the token: the keychain is read only when a
        client is built (Test, Upload, Check, Publish), never just to draw the window.
        """
        return credentials.known_token(self._base)[1]

    @property
    def token_text(self) -> str:
        where = "sandbox.zenodo.org" if self.sandbox else "zenodo.org"
        src = self.token_source
        state = {
            "keychain": "stored in the system keychain",
            "environment": f"taken from the {'ZENODO_SANDBOX_TOKEN' if self.sandbox else 'ZENODO_TOKEN'} environment variable",
            credentials.UNCHECKED: "not looked up yet -- the system keychain is read "
            "when you press *Test token* or upload",
            "": "**not set** -- uploading is impossible until you enter one",
        }[src]
        check = f"\n\nLast test: {self.token_check}" if self.token_check else ""
        return (
            f"Token for **{where}**: {state}.\n\nCreate one on Zenodo under *Account → "
            "Applications → Personal access tokens* with the scopes **deposit:write** and "
            "**deposit:actions**. It is kept in the system keychain only -- never in a file "
            "or in ChiSurf's settings." + check
        )

    def lookup_token(self) -> None:
        """Read the keychain once, in the background, so :attr:`token_source` is known."""
        base = self._base
        self._busy("looking up the token")
        self.job.start(
            lambda: credentials.stored_token(base),
            lambda _tok: None,
            lambda exc: setattr(self, "message", f"keychain: {exc}"),
        )

    def save_token(self) -> None:
        tok = self.token_entry.strip()
        self.token_entry = ""
        if not tok:
            self.message = "the token field is empty"
            return
        ok = credentials.store_token(self._base, tok)
        self.message = (
            "token stored in the system keychain"
            if ok
            else (
                f"no system keychain available: set "
                f"{'ZENODO_SANDBOX_TOKEN' if self.sandbox else 'ZENODO_TOKEN'} instead"
            )
        )
        self.token_check = ""

    def forget_token(self) -> None:
        credentials.delete_token(self._base)
        self.token_check = ""
        self.message = "stored token removed"

    def test_token(self) -> None:
        self._busy("testing the token")
        make = self._client()

        def work():
            # building the client reads the keychain: off the UI thread, on the user's press
            return make().check_token()

        def done(problem):
            self.token_check = problem or "accepted: the token can create depositions"
            self.message = self.token_check

        def fail(exc):
            self.token_check = (
                str(exc) if isinstance(exc, RuntimeError) else f"could not reach Zenodo: {exc}"
            )

        self.job.start(work, done, fail)

    # ── the plan: what an upload would send, before anything is sent ─────
    @property
    def preflight_rows(self) -> list[dict]:
        """One row per file operation the upload would do now.

        Read from the review state (the remote as last checked); *Check*
        refreshes the remote and with it this table.
        """
        if self.record is None or not self.record.package.get("md5"):
            return []
        rows = []
        for op in upload_plan(self.record, self._host)["ops"]:
            act = {
                "upload": "→ upload",
                "replace": "→ replace",
                "keep": "= identical",
                "delete": "× delete",
            }[op["action"]]
            rows.append(
                {
                    "file": op["file"],
                    "action": act,
                    "size": _size(op["bytes"])
                    if op["bytes"]
                    else ("" if op["action"] != "delete" else _size(op["remote_bytes"])),
                    "md5": (op["md5"] or op["remote_md5"] or "")[:12],
                    "state": {
                        "upload": "new",
                        "replace": "changed",
                        "keep": "same",
                        "delete": "extra on remote",
                    }[op["action"]],
                }
            )
        return rows

    @property
    def preflight_text(self) -> str:
        """The plan in one line: what will be sent, deleted, and pushed."""
        if self.record is None:
            return ""
        if not self.record.package.get("md5"):
            return "No package yet. Press *Build package* below; the table then lists every file."
        plan = upload_plan(self.record, self._host)
        c, where = plan["counts"], plan["deposition"]
        if plan["kind"] == "current":
            return "Draft is up to date -- nothing to send. " + (f"Draft {where}." if where else "")
        head = {
            "new": "First upload",
            "update": "Update of draft",
            "new version": "New version of",
        }[plan["kind"]]
        parts = []
        if c["upload"]:
            parts.append(f"send {c['upload']} new file(s)")
        if c["replace"]:
            parts.append(f"replace {c['replace']}")
        if c["delete"]:
            parts.append(f"delete {c['delete']} remote file(s)")
        parts.append(
            "push the Zenodo metadata" if plan["metadata"] == "push" else "metadata unchanged"
        )
        return (
            f"**{head}** ({_size(plan['bytes'])} to transfer): "
            + ", ".join(parts)
            + "."
            + (
                f" Checked against draft {where} as of its last *Check*."
                if where
                else " Nothing is on Zenodo yet."
            )
        )

    # ── why a button is grey ─────────────────────────────────────────────
    @property
    def upload_hint(self) -> str:
        if self.record is None:
            return ""
        if self.token_source == "":
            return "Upload needs a token (Zenodo token tab)."
        b = self._blockers()
        if b:
            return f"Upload is locked: {len(b)} thing(s) block it -- see the list above."
        return "Upload is unlocked."

    # ── the progress window ──────────────────────────────────────────────
    def _busy(self, what: str) -> None:
        self.busy_what, self.busy_step, self._busy_since = what, "", time.monotonic()

    @property
    def busy_elapsed(self) -> str:
        s = int(time.monotonic() - self._busy_since) if self.job.running else 0
        return f"{s // 60}:{s % 60:02d}"

    @property
    def busy_cancellable(self) -> bool:
        """Only the build can be stopped: its process is killed and nothing is left half-built
        that the next build does not replace. An upload runs to its end (a draft is never
        left half-filled)."""
        return self._proc is not None

    def cancel_job(self) -> None:
        proc = self._proc
        if proc is not None:
            self.job.cancelled.set()
            proc.terminate()

    def _stream(self, cmd: str):
        """Run *cmd*, its output line by line into :attr:`busy_step`; like ``subprocess.run``."""
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
        proc = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            env=env,
            bufsize=1,
        )
        self._proc = proc
        assert proc.stdout is not None  # piped
        lines = []
        try:
            for line in proc.stdout:
                lines.append(line)
                if line.strip() and "Removed 1 path" not in line:
                    self.busy_step = line.strip()[:200]
            proc.wait()
        finally:
            self._proc = None
        return subprocess.CompletedProcess(cmd, proc.returncode, "".join(lines), "")

    # ── worker steps ─────────────────────────────────────────────────────
    def _run(self, what: str, work) -> None:
        rec = self.record
        self._busy(what)

        def done(msg):
            rec.save()
            self.message = msg
            self.refresh_records()

        def fail(exc):
            rec.save()
            self.message = (
                f"{what} refused: " if isinstance(exc, GateError) else f"{what} failed: "
            ) + str(exc)

        self.job.start(work, done, fail)

    def _client(self):
        """A builder for this host's client, bound now; call it in the worker.

        Building reads the keychain, so it runs off the UI thread, and binding the host first
        keeps a sandbox toggle during the job from switching repositories under it.
        """
        base = self._base
        return lambda: self._client_factory(base)

    def build_package(self) -> None:
        rec = self.open_record
        out = rec.folder.parent.parent / ZIPS
        separate = self.separate_metadata

        def work():
            p = build_package(rec, out, separate_metadata=separate)
            msg = f"package built: {p.name}, md5 {rec.package['md5']}"
            if separate:
                names = ", ".join(sc["name"] for sc in rec.package.get("sidecars", []))
                msg += f" -- metadata separate: {names or 'the metadata files'} ride beside the zip"
            return msg

        self._run("building the package", work)

    def upload_metadata_only(self) -> None:
        """Swap the metadata of the unpublished draft -- the raw archive is not sent.

        Same gate as an upload (the edited metadata must be reviewed again);
        refused for a published record and when the draft does not hold the raw
        archive unchanged (:meth:`mmfdb.deposit.upload_metadata`).
        """
        rec, make, host = self.record, self._client(), self._host

        def work():
            remote = upload_metadata(rec, make())
            return (
                f"metadata swapped on draft {remote['deposition_id']}: the raw archive "
                "was not sent, " + ("; ".join(compare(rec, host)) or "md5 verified")
            )

        self._run("swapping the draft's metadata", work)

    def metadata_label(self) -> str:
        """The metadata-swap button says what it will do."""
        if self.record is None:
            return "Swap metadata"
        plan = metadata_plan(self.record, self._host)
        work = plan["metadata"] == "push" or any(
            o["action"] in ("upload", "replace") for o in plan["ops"]
        )
        return "Swap metadata" if work else "Metadata is current"

    @property
    def metadata_only_text(self) -> str:
        """The metadata-only swap in one line: what it sends, why it refuses."""
        if self.record is None or not self.record.package.get("md5"):
            return ""
        plan = metadata_plan(self.record, self._host)
        if plan["refused"]:
            return "**No metadata-only swap:** " + "; ".join(plan["refused"]) + "."
        sent = [o["file"] for o in plan["ops"] if o["action"] in ("upload", "replace")]
        parts = [f"replace {', '.join(sent)}" if sent else "no file changed"]
        parts.append(
            "push the Zenodo metadata" if plan["metadata"] == "push" else "metadata unchanged"
        )
        pkg = self.record.package
        return (
            f"**Metadata-only swap** ({_size(plan['bytes'])} to transfer): "
            + ", ".join(parts)
            + f". The raw archive stays as it is (`{Path(pkg['path']).name}`, "
            f"md5 `{pkg['md5'][:12]}…`)."
        )

    def upload_draft(self) -> None:
        if self.record is not None and self._blockers():
            # The button is grey then; a script or the agent calling this is refused the same way.
            self.message = "upload refused: " + "; ".join(self._blockers()[:3])
            return
        rec, make = self.record, self._client()
        host = self._host
        kind = upload_kind(rec, host)
        what = {
            "new": "uploading to a new Zenodo draft",
            "update": "updating the Zenodo draft",
            "new version": "uploading a new version to Zenodo",
        }.get(kind, "uploading")

        def work():
            remote = upload(rec, make())
            return f"{kind}: draft {remote['deposition_id']}, " + (
                "; ".join(compare(rec, host)) or "md5 verified"
            )

        self._run(what, work)

    def reserve_doi_action(self) -> None:
        """Reserve the DOI now (a draft is made from the reviewed metadata if there is none)."""
        rec, make = self.record, self._client()

        def work():
            doi = reserve_doi(rec, make())
            return f"DOI reserved: {doi} -- registered when the record is published"

        self._run("reserving a DOI on Zenodo", work)

    @property
    def reserved_doi_text(self) -> str:
        if self.record is None:
            return ""
        r = self._r()
        if r.get("doi"):
            return f"**DOI:** {r['doi']} (published)"
        if r.get("reserved_doi"):
            return (
                f"**Reserved DOI:** `{r['reserved_doi']}` -- final, usable in a manuscript now; "
                "it resolves once the record is published."
            )
        return (
            "No DOI reserved. *Reserve DOI* gets the record's final DOI before publishing "
            "(it sends the approved Zenodo metadata into a draft; no files needed)."
        )

    def check_remote(self) -> None:
        rec, make, host = self.record, self._client(), self._host

        def work():
            refresh_remote(rec, make())
            return "; ".join(compare(rec, host)) or "remote matches the package"

        self._run("checking Zenodo", work)

    def approve_publish(self) -> None:
        self.open_record.approve_publish(self.note.strip())
        self.open_record.save()
        self.message = f"publishing approved for md5 {self.open_record.package['md5']}"

    def publish_record(self) -> None:
        """Ask before publishing -- three times (:meth:`confirm_publish`); never at once."""
        if self.enabled("publish_record"):
            self.publish_stage = 1

    def _publish(self) -> None:
        rec, make = self.record, self._client()

        def work():
            remote = publish(rec, make())
            return f"published: DOI {remote.get('doi')}"

        self._run("publishing", work)

    def poll(self) -> None:
        self.job.poll()
        self._collect_listing()

    # ── persistence ──────────────────────────────────────────────────────
    def export_settings(self) -> dict:
        return {
            "data_root": self._root_before_example or self.data_root,
            "sandbox": self.sandbox,
            "configs_dir": self.configs_dir,
            "build_command": self.build_command,
            "scan_command": self.scan_command,
        }

    def restore_settings(self, state: dict) -> None:
        self.data_root = str(state.get("data_root") or self.data_root)
        self.configs_dir = str(state.get("configs_dir") or self.configs_dir)
        self.build_command = str(state.get("build_command") or self.build_command)
        self.scan_command = str(state.get("scan_command") or self.scan_command)
        # not the property: it would read the records too, before _list_on_open does
        changed = self._sandbox != bool(state.get("sandbox", False))
        self._sandbox = bool(state.get("sandbox", False))
        if changed and self.record is not None:
            self.record = DepositRecord.load(self.record.folder)
        self._list_on_open()

    def close(self) -> None:
        self._listing = None
        self.job.stop()
