"""The emtk shell's data and fit docks: Read data, Datasets, Analysis, Plot settings and the fit windows.

These are the Qt shell's ``dockWidgetReadData``, ``dockWidgetDatasets``,
``dockWidgetAnalysis`` and ``dockWidgetPlot`` and its MDI fit sub-windows, drawn
by emtk inside :class:`chisurf.emtk.main_app.EmtkShellApp`. Every panel is a
``view.json`` spec beside this module (``views/``), rendered by
:func:`emtk.view_form.draw_form` over a small model object here; tables are the
spec's ``table`` sections.

Nothing here edits a fit, a dataset or a parameter itself. Changes go through
:class:`chisurf.core.api.ChiSurfAPI` (a JSON-RPC call to the in-process server
of :mod:`chisurf.emtk.session`) on a worker thread -- a fit runs inside one call
and must not freeze the window -- and what changed comes back as server events,
drained once per frame. The cached rows the panels show are re-read after an
event, and only while no call is under way: the server answers one request at a
time, so a read during a running fit would wait for the fit.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from emtk import im
from emtk import style as _style
from emtk.i18n import mark, tr
from emtk.view_form import FormState, draw_form

from chisurf.core.fitting import prior_families
from chisurf.core.support.help_topics import pages_for_message
from chisurf.core.support.messages import plain_message
from chisurf.emtk.background_build import BackgroundBuild
from chisurf.emtk.fit_quality import start_is_far

_log = logging.getLogger("chisurf.emtk.fit_docks")

VIEWS = Path(__file__).with_name("views")
#: Dock keys of the four panels, in the Qt shell's tab order.
READ_KEY, DATASETS_KEY, ANALYSIS_KEY, PLOT_KEY = (
    "data.read",
    "data.sets",
    "fit.analysis",
    "fit.plot",
)
#: The least height the Read data dock gives a reader's settings form, in logical pixels.
MIN_READER_FORM_H = 260.0
#: The size a new fit window has where the workspace has the room (pixels).
WINDOW_W, WINDOW_H = 720.0, 460.0


def load_view(name: str) -> dict:
    """The parsed ``views/<name>.view.json``."""
    return json.loads((VIEWS / f"{name}.view.json").read_text(encoding="utf-8"))


class _Rows(list):
    """Table rows with a ``revision`` the table compares, so a refresh rebinds it once."""

    revision = 0


def _dataset_display_name(dto: dict) -> str:
    """Make legacy burst-search labels readable without changing their stored identity."""
    name = str(dto.get("name", ""))
    if dto.get("kind") != "bursts":
        return name
    match = re.fullmatch(
        r"(cusum_sprt|sliding_window|coincident)_(.+?)\s+([0-9.]+)#(\d+)(\s*\(\d+\))?", name
    )
    if match is None:
        return name
    algorithm, channels, setting, minimum, suffix = match.groups()
    label = {"cusum_sprt": "CUSUM", "sliding_window": "Sliding window", "coincident": "Coincident"}[
        algorithm
    ]
    return f"{label} · {channels} · {setting} · ≥{minimum} photons{suffix or ''}"


def _kind_and_source(dto: dict) -> dict:
    """The row fields of a dataset's kind and source: ``kind``, ``kind_label`` (icon and word), the
    source's file name ``source`` and its full address ``source_address`` (the row's tooltip)."""
    from chisurf.core.data_kinds import KINDS

    kind = str(dto.get("kind") or "")
    found = KINDS.get(kind)
    address = str(dto.get("filename") or "")
    name = address.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] if address else ""
    if address and kind in ("bursts", "table"):
        # A run of an analysis container (``…/m.pto/<run>``), or an analysis of a run
        # (``…/m.pto/<run>/<table>``): its source is the container -- the row's name is already
        # the run or the analysis -- not the run once more.
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        container, _run = split_container_path(address)
        if container is not None:
            name = container.name
    if address.startswith("mmfdb://"):
        name = f"MMFDB {name.split('?', 1)[0]}"  # an object of an MMFDB database, by its id
    tooltip = address or str(dto.get("name") or "")
    if kind == "burst_ids" and dto.get("type") == "ExperimentDataGroup":
        # The *Burst IDs* folder under a burst run: it is not a selection of its own.
        count = len(dto.get("members") or [])
        name = ""
        tooltip = tr(
            "{n} Burst IDs selection(s) exported from this burst run; unfold to see them."
        ).format(n=count)
    elif kind == "burst_ids" and address:
        # Exported Burst IDs: the selection (gates, bursts, source run) and how it was made; its
        # source is the measurement container, not the selection's SHA-256 object name.
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        container, _target = split_container_path(address)
        if container is not None:
            name = container.name
        try:
            from chisurf.plugins.ndxplorer.selection_provenance import burst_selection_tooltip

            tooltip = burst_selection_tooltip(address)
        except ImportError:
            pass
    status = dto.get("link_status")
    if status not in (None, "ok"):
        # A linked MMFDB object not fetched yet, or waiting for a sign-in; a linked file that is
        # missing or changed. Marked, and the tooltip says why (or what to do).
        mark = {"fetching": "⏳", "sign-in needed": "🔑"}.get(str(status), "⚠")
        name = f"{mark} {name}"
        tooltip = f"{address}\n{dto.get('link_problem') or status}"
        if status == "sign-in needed":
            tooltip += "\n" + tr("Right-click: Sign in to MMFDB…, then Fetch again.")
    linked = dto.get("link_status") is not None
    if dto.get("embedded"):
        name = f"📦 {name}"  # stored inside the project
        tooltip = f"{tooltip}\n{tr('Embedded in the project')}"
    label = f"{found.icon} {tr(found.label)}" if found else ""
    representation = str(dto.get("representation") or "")
    if label and representation:
        # An image says which it is: photon events with a position, or intensity frames.
        label = f"{label} · {tr(representation)}"
    from chisurf.core.plugin.workspace_input import address_of

    return {
        "address": address_of(dto),
        "kind": kind,
        "kind_label": label,
        "representation": representation,
        "source": name,
        "source_address": tooltip,
        "linked": linked,
        "embedded": bool(dto.get("embedded")),
    }


def _results_under_sources(tree: _Rows, listed: list) -> _Rows:
    """Move each result row (a burst run of a photon stream: ``result_of`` in its DTO) under its
    source dataset's row, as that row's child, right after it and its other children."""
    result_of = {str(d.get("uid", "")): str(d.get("result_of") or "") for d in listed}
    for r in tree:
        if r.get("uid") and r.get("result_of"):
            result_of[str(r["uid"])] = str(r["result_of"])
    uids = {str(r.get("uid")) for r in tree}
    moved = [r for r in tree if result_of.get(str(r.get("uid"))) in uids]
    if not moved:
        return tree
    out = _Rows(r for r in tree if r not in moved)
    waiting = list(moved)
    while waiting:  # a result of a result (a fusion of a run) waits until its parent is placed
        placed = [
            r for r in waiting if any(str(o.get("uid")) == result_of[str(r["uid"])] for o in out)
        ]
        if not placed:  # a cycle cannot happen; never loop on one
            out.extend(waiting)
            break
        for row in placed:
            waiting.remove(row)
            parent = result_of[str(row["uid"])]
            row["parent"] = parent
            at = next(i for i, r in enumerate(out) if str(r.get("uid")) == parent)
            # after the parent and everything nested under it
            inside = {parent}
            while at + 1 < len(out) and str(out[at + 1].get("parent")) in inside:
                at += 1
                inside.add(str(out[at].get("uid")))
            out.insert(at + 1, row)
    return out


def _is_run_row(row: dict) -> bool:
    """Whether *row* is an analysis of the project's analysis containers -- a burst run, or an
    analysis of a run (BVA, 2CDE, lifetimes, ...) -- whose record is the container, so removing it
    removes it there; a run of a dropped user file is not."""
    from chisurf.core.project.analysis import is_derived
    from chisurf.plugins.core.formats.analysis_path import split_container_path

    address = str(row.get("address") or "")
    if row.get("kind") not in ("bursts", "table") or not address or not is_derived(address):
        return False
    return bool(split_container_path(address)[1])


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


# ── panel models (what the specs read and write) ─────────────────────────────


class ReadDataModel:
    """The Read data panel: experiment, file type, file, and the reader's own settings below."""

    def __init__(self, docks: DataDocks) -> None:
        self.docks = docks
        self.experiment = ""
        self.setup = ""
        self.path = ""

    @property
    def import_mode(self) -> str:
        """How read or dropped data enters the project (*Add as*): ``"link"`` or ``"embed"``."""
        return self.docks.import_mode

    @import_mode.setter
    def import_mode(self, value: str) -> None:
        self.docks.import_mode = value

    def import_mode_options(self) -> list:
        """The *Add as* choices: link (the file stays where it is) or embed (copied into the project)."""
        return [("link", tr("Link to the file")), ("embed", tr("Embed in the project"))]

    def experiment_names(self) -> list[str]:
        """The visible experiments."""
        return list(self.docks.experiments())

    def setup_names(self) -> list[str]:
        """The file types (readers) of the selected experiment."""
        experiment = self.docks.experiments().get(self.experiment)
        return [str(r.name) for r in getattr(experiment, "readers", ())] if experiment else []

    def experiment_changed(self, value: str) -> None:
        names = self.setup_names()
        if self.setup not in names:
            self.setup = names[0] if names else ""
        self.docks.datasets.model = ""

    def setup_changed(self, value: str) -> None:
        self.docks.request_frame()

    def reader(self) -> Any:
        """The selected reader object, ``None`` before a session is up."""
        experiment = self.docks.experiments().get(self.experiment)
        for reader in getattr(experiment, "readers", ()) if experiment else ():
            if str(reader.name) == self.setup:
                return reader
        return None

    @property
    def reader_note(self) -> str:
        """What the panel says about the reader's own settings (none drawn, or why not)."""
        if self.docks.session is None:
            return self.docks.session_status()
        return self.docks.reader_settings_error(self.reader())

    def add_role(self) -> str:
        """*Add data…* is the thing to press until there is data."""
        listed = self.docks.datasets.datasets
        return "" if any(r["experiment"] != "Global" for r in listed) else "primary"

    def enabled(self, name: str) -> bool:
        if name in ("load", "use_demo", "browse"):
            return self.docks.session is not None and not self.docks.busy
        return True

    def browse(self) -> None:
        """*Add data…*: the keyboard twin of a drop -- the chosen files enter the workspace exactly
        as dropped ones do (:meth:`DataDocks.drop`)."""
        self.docks.open_file_dialog(
            title=tr("Add data"), done=self.docks.shell.add_files, multiselect=True
        )

    def use_demo(self) -> None:
        """Write the demo curve, select it with its file type and read it."""
        from chisurf.core.experiments.fcs.demo import DEMO, make_demo

        self.experiment = DEMO["experiment"]
        self.setup = DEMO["reader"]
        self.path = str(make_demo())
        self.docks.datasets.model = DEMO["model"]
        self.docks.show_new_data()
        self.load()

    def load(self) -> None:
        """Read the file with the selected reader and add it to the datasets."""
        self.docks.load(self.reader(), self.path)


class DatasetsModel:
    """The Datasets panel: datasets, fits, the model to fit with and *+ Analysis*."""

    def __init__(self, docks: DataDocks) -> None:
        self.docks = docks
        self.model = ""
        self.selected: dict = {}
        #: Every selected dataset row (click, ctrl/shift-click): the table writes it, + Analysis reads it.
        self.selection: list = []
        #: The unfolded rows (the table's ``expanded_attr``): a photon dataset opens when a result of
        #: it arrives, so a new burst run is seen under its photons; the user folds it again.
        self.expanded: set = set()
        #: The results already shown once (each unfolds its parent only when it first arrives).
        self.seen_results: set = set()
        self.datasets = _Rows()
        self.fits = _Rows()
        #: The kind the table is narrowed to (``""``: every kind), from the filter above it.
        self.kind_filter = ""
        #: The datasets table's share of the height the two tables have, as the user set it with the
        #: grip between them; ``None``: by their rows. Kept with the shell's settings.
        self.split: float | None = None
        #: The share by their rows, of the last frame (:meth:`share_by_rows`).
        self._by_rows: float | None = None
        self._shown: tuple = ((), _Rows())

    @property
    def share(self) -> float | None:
        """The datasets table's share of the height of the two tables."""
        return self.split if self.split is not None else self._by_rows

    @share.setter
    def share(self, value: float) -> None:
        self.split = value

    def share_by_rows(self, datasets: float, fits: float, height: float) -> None:
        """Share *height* by what the tables need (*datasets*, *fits*): the fits get their rows, the
        datasets the rest; where both do not fit, the one that needs less than half gets that."""
        half = 0.5 * height
        if datasets + fits <= height or fits <= half:
            lower = fits
        else:
            lower = height - datasets if datasets <= half else half
        self._by_rows = 1.0 - lower / height if 0.0 < lower < height else None

    def can_embed(self, record: Any = None) -> bool:
        """*Embed in project* acts on selected linked datasets that are not embedded yet."""
        rows = self.selected_rows()
        return (
            bool(rows)
            and all(r.get("linked") and not r.get("embedded") for r in rows)
            and not self.docks.busy
        )

    def can_link(self, record: Any = None) -> bool:
        """*Link to file* acts on selected embedded datasets."""
        rows = self.selected_rows()
        return bool(rows) and all(r.get("embedded") for r in rows) and not self.docks.busy

    def embed_selected(self, record: Any = None) -> None:
        """Mark the selected linked datasets to be stored inside the project (checked by sha256)."""
        self.docks.change_links([str(r["uid"]) for r in self.selected_rows()], embed=True)

    def link_selected(self, record: Any = None) -> None:
        """Write the selected embedded datasets back out to their files and link them again."""
        self.docks.change_links([str(r["uid"]) for r in self.selected_rows()], embed=False)

    def can_sign_in(self, record: Any = None) -> bool:
        """*Sign in to MMFDB…* is offered while a linked MMFDB object waits for a sign-in."""
        return self.docks.can_sign_in()

    def sign_in(self, record: Any = None) -> None:
        """Open the MMFDB sign-in; *Fetch again* afterwards fetches the waiting objects."""
        self.docks.sign_in()

    def can_fetch_again(self, record: Any = None) -> bool:
        """*Fetch again* is offered while a linked MMFDB object is not fetched."""
        return self.docks.can_fetch_again() and not self.docks.busy

    def fetch_again(self, record: Any = None) -> None:
        """Fetch the selected (or all unfetched) linked MMFDB objects again."""
        self.docks.fetch_again()

    def add_from_mmfdb(self) -> None:
        """Pick an MMFDB photon stream or image and link it into the workspace."""
        self.docks.add_from_mmfdb()

    def dataset_rows(self) -> list:
        """The rows of the kind filter: a group stays when it or one of its members is of the kind."""
        kind = self.kind_filter
        if not kind:
            return self.datasets
        key = (id(self.datasets), self.datasets.revision, len(self.datasets), kind)
        if self._shown[0] == key:
            return self._shown[1]
        keep_groups = {
            str(r.get("parent")) for r in self.datasets if r.get("parent") and r.get("kind") == kind
        }
        shown = _Rows(
            r
            for r in self.datasets
            if r.get("kind") == kind
            or str(r.get("uid")) in keep_groups
            or (r.get("parent") and str(r.get("parent")) in keep_groups and r.get("kind") == kind)
        )
        shown.revision = hash(key)
        self._shown = (key, shown)
        return shown

    @property
    def several_kinds(self) -> bool:
        """Whether there is a choice of kinds, the members of a group included: without one the
        filter is not shown."""
        kinds = {r["kind"] for r in self.datasets if r.get("kind")}
        return len(kinds) > 1 or bool(self.kind_filter)

    def kind_options(self) -> list:
        """The filter's choices: every kind, then the kinds the loaded datasets have (with their count)."""
        from chisurf.core.data_kinds import KINDS

        counts: dict[str, int] = {}
        for r in self.datasets:
            if not r.get("parent") and r.get("kind"):
                counts[str(r["kind"])] = counts.get(str(r["kind"]), 0) + 1
        options = [("", tr("All kinds"))]
        for key, kind in KINDS.items():
            if key in counts or key == self.kind_filter:
                options.append((key, f"{kind.icon} {tr(kind.plural)} ({counts.get(key, 0)})"))
        return options

    def selected_kind_is_fittable(self) -> bool:
        """Whether the selected dataset is a kind a fit takes (a photon stream is not)."""
        from chisurf.core.data_kinds import is_fittable

        return is_fittable(str(self.selected.get("kind") or "") or None)

    def fit_rows(self) -> list:
        return self.fits

    def selected_experiment(self) -> Any:
        """The experiment of the selected dataset (the hidden *Global* one too), else of Read data."""
        name = str(self.selected.get("experiment") or self.docks.read.experiment)
        found = self.docks.experiments().get(name)
        if found is None and self.docks.session is not None:
            lookup = getattr(self.docks.session, "experiment", None)
            found = lookup(name) if callable(lookup) else None
        return found

    def selected_dataset(self) -> Any:
        """The dataset object of the selected row (read only), ``None`` when absent.

        A member of a group stands for its group, which is what a fit is added to.
        """
        uid = str(self.selected.get("parent") or self.selected.get("uid") or "")
        state = getattr(getattr(self.docks.session, "server", None), "state", None)
        for dataset in list(getattr(state, "datasets", None) or ()):
            if uid and str(getattr(dataset, "unique_identifier", "")) == uid:
                return dataset
        return None

    def model_names(self) -> list[str]:
        """The models the selected dataset can be fitted with, as the Qt shell lists them.

        One experiment holds data of more than one shape (PDA reads two- and three-colour data), so
        the experiment's list is filtered by the dataset; models the user disabled are left out.
        """
        experiment = self.selected_experiment()
        if experiment is None or not self.selected_kind_is_fittable():
            return []
        dataset = self.selected_dataset()
        try:
            names = [str(n) for n in experiment.get_model_names(dataset)]
        except Exception:  # noqa: BLE001 - an experiment that cannot filter lists everything
            names = [str(n) for n in getattr(experiment, "model_names", ())]
        try:
            from chisurf.core import settings

            disabled = settings.cs_settings.get("plugins", {}).get("disabled_models", [])
        except Exception:  # noqa: BLE001 - no settings: nothing is disabled
            disabled = []
        return [name for name in names if name not in disabled]

    def select_dataset(self, record: Any) -> None:
        self.selected = dict(record) if isinstance(record, dict) else {}
        names = self.model_names()
        if self.model not in names:
            self.model = names[0] if names else ""

    def inspect_dataset(self, record: Any) -> None:
        """Open a table or curve on double-click, using the workspace handoff."""
        if isinstance(record, dict) and record.get("group"):
            # A multi-curve file or an explicit group is a container, not one
            # curve. Give each member to the viewer so none is silently lost.
            for row in self.datasets:
                if row.get("parent") == record.get("uid"):
                    self.inspect_dataset(row)
            return
        if isinstance(record, dict) and record.get("kind") == "photons":
            self.docks.shell.feed_from_workspace("photon_table", [record])
        elif isinstance(record, dict) and record.get("kind") in {
            "table",
            "bursts",
            "decay",
            "correlation",
            "histogram",
            "trace",
            "burst_ids",
        }:
            self.docks.shell.feed_from_workspace("table_viewer", [record])

    def curve_preview(self, record: Any):
        """The hovered curve's x/y data, for the table's compact tooltip plot."""
        if not isinstance(record, dict) or record.get("kind") not in {
            "decay",
            "correlation",
            "histogram",
            "trace",
        }:
            return None
        from chisurf.core.plugin.workspace_input import resolve_dataset

        dataset = resolve_dataset("@" + str(record.get("uid", "")))
        if dataset is None:
            return None
        x, y = getattr(dataset, "x", None), getattr(dataset, "y", None)
        if x is None or y is None:
            return None
        return (x, y, "log") if record.get("kind") == "correlation" else (x, y)

    def select_fit(self, record: Any) -> None:
        if isinstance(record, dict) and record.get("uid"):
            self.docks.show_fit(str(record["uid"]))

    def enabled(self, name: str) -> bool:
        if name == "add_fit":
            return (
                bool(self.selected and self.model)
                and self.selected_kind_is_fittable()
                and not self.docks.busy
            )
        if name == "remove_selected":
            return bool(self.selected) and not self.docks.busy
        if name == "add_from_mmfdb":
            return not self.mmfdb_tooltip()
        return True

    def mmfdb_tooltip(self) -> str:
        """Spec hook: why *Add from MMFDB…* is greyed, "" where it can be used."""
        from chisurf.emtk.dataset_picker import no_database

        return no_database()

    def selected_rows(self) -> list:
        """The rows + Analysis acts on: the table's selection, else (a program chose) the one selected."""
        uid = str(self.selected.get("uid") or "")
        chosen = [r for r in self.selection if isinstance(r, dict) and r.get("uid")]
        if not any(str(r["uid"]) == uid for r in chosen):
            chosen = [self.selected] if uid else []
        live = {str(r["uid"]): r for r in self.datasets}
        # A member of a group stands for its group: a fit, a removal or a save acts on whole datasets.
        tops: dict[str, dict] = {}
        for r in chosen:
            # only a group's member stands for its group; a result row (a correlation, decay or
            # burst run under the photons it came from) is a dataset of its own
            parent = live.get(str(r.get("parent") or ""))
            row = parent if parent is not None and parent.get("group") else live.get(str(r["uid"]))
            if row is not None:
                tops.setdefault(str(row["uid"]), row)
        return list(tops.values())

    # -- the context menu (Save, Load, Remove, Group, Ungroup, Refresh) ---------- #
    def remove_selected_row(self, record: Any = None) -> None:
        """*Remove* in the context menu: every selected dataset."""
        self.remove_selected()

    def can_remove(self, record: Any = None) -> bool:
        """Remove acts on the selected datasets."""
        return bool(self.selected_rows()) and not self.docks.busy

    def can_group(self, record: Any = None) -> bool:
        """Group needs two or more selected datasets."""
        return len(self.selected_rows()) > 1 and not self.docks.busy

    def can_ungroup(self, record: Any = None) -> bool:
        """Ungroup acts on selected groups."""
        return any(r.get("group") for r in self.selected_rows()) and not self.docks.busy

    def can_save(self, record: Any = None) -> bool:
        """Save writes one dataset (the first selected)."""
        return bool(self.selected_rows()) and not self.docks.busy

    def save_dataset(self, record: Any = None) -> None:
        """*Save*: the first selected dataset to a pickle file, as the Qt list did."""
        rows = self.selected_rows()
        if rows:
            self.docks.save_dataset(str(rows[0]["uid"]), str(rows[0].get("name", "")))

    def load_dataset(self, record: Any = None) -> None:
        """*Load*: a pickled dataset file into the session."""
        self.docks.load_dataset_file()

    def group_datasets(self, record: Any = None) -> None:
        """*Group*: the selected datasets into one group (a fit over it has one curve per member)."""
        rows = self.selected_rows()
        if len(rows) > 1:
            self.docks.group_datasets([int(r["index"]) for r in rows])

    def ungroup_datasets(self, record: Any = None) -> None:
        """*Ungroup*: the selected groups back into their members."""
        rows = [r for r in self.selected_rows() if r.get("group")]
        if rows:
            self.docks.ungroup_datasets([int(r["index"]) for r in rows])

    def refresh_datasets(self, record: Any = None) -> None:
        """*Refresh*: read the dataset and fit lists from the session again."""
        self.docks.refresh()

    def add_fit(self) -> None:
        """Add a fit of the chosen model to each selected dataset (one fit per curve, as the Qt shell does).

        Datasets of a kind no fit takes (a photon stream, a burst run) are left out.
        """
        from chisurf.core.data_kinds import is_fittable

        rows = [r for r in self.selected_rows() if is_fittable(str(r.get("kind") or "") or None)]
        if rows:
            self.docks.add_fit([int(r["index"]) for r in rows], self.model)

    def remove_selected(self) -> None:
        """Remove every selected dataset (a member of a group removes its group)."""
        rows = self.selected_rows()
        if rows:
            self._remove(rows)
            self.selected, self.selection = {}, []

    def _remove(self, rows: list) -> None:
        """Remove *rows*: a burst run of the project's analysis container is removed from the
        container with the analyses derived from it (after a warning); the rest from the session."""
        runs = [r for r in rows if _is_run_row(r)]
        others = [str(r["uid"]) for r in rows if r not in runs]
        if runs:
            self.docks.remove_runs(runs, others)
        else:
            self.docks.remove_datasets(others)

    def open_in_items(self, record: Any = None) -> list:
        """The context menu's *Open in…* entries: one per tool that takes the selected rows
        (their manifests' ``from_workspace``); picking one feeds the tool from the workspace."""
        rows = self._feed_rows(record)
        shell = self.docks.shell
        if not rows or not hasattr(shell, "tools_for_rows"):
            return []
        return [
            {
                "label": tr(label),
                "call": (
                    lambda _row, pid=plugin_id: (
                        shell.feed_from_workspace(pid, rows, new=True)
                        if pid == "ndxplorer"
                        else shell.feed_from_workspace(pid, rows)
                    )
                ),
                "description": tr("Give the selected data to {tool}.").format(tool=tr(label)),
                "group": tr(shell.tool_group(plugin_id)) if hasattr(shell, "tool_group") else "",
            }
            for plugin_id, label in sorted(
                shell.tools_for_rows(rows),
                key=lambda t: (
                    getattr(shell, "tool_group", lambda _p: "")(t[0]).lower(),
                    t[1].lower(),
                ),
            )
        ]

    def read_as_items(self, record: Any = None) -> list:
        """The context menu's *Read as…* entries: every reader the register says takes the
        selected rows' kind (TCSPC, PCH and image correlation of photon streams); picking one
        opens the settings window over the selected files. PDA histograms are made of photon
        streams by a tool, *Open in… PDA histograms*."""
        from chisurf.core.plugin.workspace_input import address_of, read_address
        from chisurf.core.registry.data_types import readers_for

        rows = self._feed_rows(record)
        kinds = {str(r.get("kind")) for r in rows}
        if len(kinds) != 1 or not hasattr(self.docks.shell, "read_as"):
            return []
        kind = kinds.pop()
        paths = [read_address(address_of(r)) for r in rows]
        offered = set(self.docks.experiments())
        return [
            {
                "label": f"{tr(experiment)} · {tr(reader)}",
                "call": (
                    lambda _row, e=experiment, n=reader: self.docks.shell.read_as(paths, e, n, kind)
                ),
                "description": tr("Read the selected data with {reader} ({experiment}).").format(
                    reader=tr(reader), experiment=tr(experiment)
                ),
                "group": tr(experiment),
            }
            for experiment, reader in readers_for(kind)
            if experiment in offered
        ]

    def _feed_rows(self, record: Any = None) -> list:
        """The rows a feed hands over: the selection (members included), else the row clicked."""
        chosen = [r for r in self.selection if isinstance(r, dict) and r.get("uid")]
        if (
            isinstance(record, dict)
            and record.get("uid")
            and not any(str(r["uid"]) == str(record["uid"]) for r in chosen)
        ):
            chosen = [record]
        return [r for r in chosen if r.get("kind")]

    def drag_dataset(self, record: Any, x: float, y: float, dropped: bool) -> None:
        """A dataset row dragged out of the table; dropped on a fit window, the fit takes it."""
        self.docks.dataset_dragged(record if isinstance(record, dict) else None, x, y, dropped)

    def remove_dataset(self, record: Any) -> None:
        """Delete on a row: the whole selection when the row is in it, else that row."""
        if not (isinstance(record, dict) and record.get("uid")):
            return
        live = {str(r["uid"]): r for r in self.datasets}
        parent = live.get(str(record.get("parent") or ""))
        # only a group's member stands for its group; a result row is removed itself
        row = parent if parent is not None and parent.get("group") else live.get(str(record["uid"]))
        if row is None:
            return
        rows = self.selected_rows()
        if any(str(r["uid"]) == str(row["uid"]) for r in rows):
            self.remove_selected()
        else:
            self._remove([row])
            self.selected = {}


def _group_dropped(api: Any, datasets: list) -> dict:
    """Several files dropped at once stay together: the top-level datasets of one drop (not the
    burst runs, which are their streams' children) become one group, named after their folder.

    Returns the API's answer (``{"ok": True}`` when there is nothing to group).
    """
    tops = [d for d in datasets if not str(getattr(d, "result_of", "") or "")]
    if len(tops) < 2:
        return {"ok": True}
    from chisurf.plugins.core.formats.address import container_of

    uids = {str(d.unique_identifier) for d in tops}
    indices = [int(r["index"]) for r in api.list_datasets() or [] if str(r.get("uid")) in uids]
    if len(indices) < 2:
        return {"ok": True}
    folders = {container_of(str(getattr(d, "address", "") or d.name)).parent.name for d in tops}
    name = f"{folders.pop() if len(folders) == 1 else tr('Dropped files')} ({len(indices)})"
    return api.group_datasets(dataset_indices=indices, group_name=name)


def _mcts_setting(key: str, default: Any) -> Any:
    """One ``optimization.mcts`` user setting, or *default*."""
    from chisurf.core import settings

    try:
        return type(default)(settings.cs_settings["optimization"]["mcts"].get(key, default))
    except (KeyError, TypeError, AttributeError, ValueError):
        return default


class AnalysisModel:
    """The Analysis panel: the current fit, its controller (actions, dataset, result, range) and parameters."""

    def __init__(self, docks: DataDocks) -> None:
        self.docks = docks
        self.info: dict = {}
        self.parameters = _Rows()
        self.xmin = 0
        self.xmax = 0
        #: The rectangle of a fit on gridded data; every edge is included.
        self.column_first = self.column_last = self.row_first = self.row_last = 0
        self.dataset_index = 0
        self.result_index = 1
        self.local_first = True
        self.search_fit_settings = bool(_mcts_setting("search_fit_settings", False))
        #: Whether BFF can search the current fit's model (MCTS is shown only then).
        self.model_search = False

    def set_info(self, info: dict) -> None:
        """Adopt the server's description of the current fit."""
        self.info = dict(info or {})
        fit_range = self.info.get("fit_range") or [0, 0]
        self.xmin, self.xmax = int(fit_range[0]), int(fit_range[1])
        grid_range = self.info.get("grid_range")
        if grid_range:
            self.column_first, self.column_last, self.row_first, self.row_last = map(
                int, grid_range
            )
        members = self.info.get("members") or []
        selected = next((i for i, m in enumerate(members) if m.get("selected")), 0)
        self.dataset_index = int(self.info.get("selected_member", selected) or 0)
        self.result_index = int(self.info.get("result_idx", 0) or 0) + 1
        rows = _Rows()
        # The model's own order (``parameters_all``); the name-keyed dict only for an older server.
        listed = (self.info.get("model") or {}).get("parameters_all") or [
            {"name": name, **entry} for name, entry in (self.info.get("parameters") or {}).items()
        ]
        for entry in listed:
            bounds = entry.get("bounds") or (None, None)
            rows.append(
                {
                    "uid": str(entry.get("uid") or entry.get("name")),
                    "name": str(entry.get("name", "")),
                    "value": _number(entry.get("value")),
                    "fixed": bool(entry.get("fixed")),
                    "lo": _number(bounds[0]) if len(bounds) > 0 else None,
                    "hi": _number(bounds[1]) if len(bounds) > 1 else None,
                    "bounds_on": bool(entry.get("bounds_on")),
                    "prior": prior_families.describe(entry.get("prior")),
                    "error": _number(entry.get("error_estimate")),
                    "linked": str(entry.get("linked_to") or ""),
                    "output": bool(entry.get("is_output")),
                    "muted": bool(entry.get("fixed") or entry.get("is_output")),
                }
            )
        rows.revision = self.parameters.revision + 1
        self.parameters = rows

    def parameter_rows(self) -> list:
        return self.parameters

    @property
    def has_editor(self) -> bool:
        """Whether the model's own editor is drawn (the flat parameter table is then not)."""
        return self.docks.editor.editor is not None

    @property
    def flat_table_hidden(self) -> bool:
        """The flat parameter table stands in only for a fit whose model has no editor."""
        return self.has_editor or not self.info

    @property
    def has_fit(self) -> bool:
        """Whether there is a current fit to run and configure."""
        return bool(self.info)

    @property
    def several_datasets(self) -> bool:
        """Whether the fit joins several datasets: only then can each be fitted on its own first."""
        members = self.info.get("members") or []
        return len(members) > 1 or self.info.get("model_name") == "Global fit"

    @property
    def several_results(self) -> bool:
        """Whether the fit has more than one stored result to go back to."""
        return int(self.info.get("n_results", 0) or 0) > 1

    @property
    def one_fit(self) -> bool:
        """Whether the fit shown is the only one: the title of its window says which it is."""
        return bool(self.info) and len(self.docks.windows) == 1

    def fit_title(self) -> str:
        if self.docks.session is None:
            return self.docks.session_status()
        if not self.info:
            return self.docks.no_fit_hint()
        return str(self.info.get("name") or "")

    def fit_summary(self) -> str:
        if not self.info:
            return ""
        chi2r = _number(self.info.get("chi2r_current"))
        if chi2r is None:
            chi2r = _number(self.info.get("chi2r"))
        fitted = bool(self.info.get("n_results")) or _number(self.info.get("chi2r")) is not None
        text = tr("χ²ᵣ = {chi2r}  ·  {n} data points  ·  {free} free parameters")
        if start_is_far(chi2r, fitted):
            text = tr("Not fitted yet  ·  {n} data points  ·  {free} free parameters")
        return text.format(
            chi2r="—" if chi2r is None else f"{chi2r:.4g}",
            n=self.info.get("n_points", "—"),
            free=self.info.get("n_free", "—"),
        )

    def fit_notes(self) -> str:
        """What the fit has to say beside its numbers: one note a line."""
        return "\n".join(str(note) for note in self.info.get("notes") or ())

    @property
    def no_notes(self) -> bool:
        return not self.info.get("notes")

    @property
    def is_2d(self) -> bool:
        """Whether the data of the fit is a grid: its range is a rectangle, not two points."""
        return bool(self.info.get("grid_shape"))

    def dataset_options(self) -> list:
        """The fit's datasets as ``(index, name)``: a global fit's members, else its one dataset."""
        members = self.info.get("members") or []
        if len(members) > 1:
            return [
                (i, str(m.get("dataset_name") or m.get("name") or i)) for i, m in enumerate(members)
            ]
        return [(0, str(self.info.get("dataset_name") or "—"))]

    def enabled(self, name: str) -> bool:
        live = bool(self.info) and not self.docks.busy
        if name in (
            "run_fit",
            "auto_range",
            "remove_fit",
            "xmin",
            "xmax",
            "column_first",
            "column_last",
            "row_first",
            "row_last",
            "sample",
            "select_dataset",
            "dataset_index",
        ):
            return live
        if name == "mcts":
            return live and self.model_search
        if name == "result_index":
            return live and self.several_results
        return True

    def dataset_changed(self, value: Any) -> None:
        """Pick which member of a global fit the controls (and the editor) act on."""
        if len(self.info.get("members") or []) > 1:
            self.docks.select_member(int(value))

    def result_changed(self, value: Any) -> None:
        self.docks.set_result(max(0, int(value) - 1))

    def search_fit_settings_changed(self, value: Any) -> None:
        """Keep *Search fit settings* in the user settings, as the Qt controller does."""
        self.docks.store_mcts_setting("search_fit_settings", bool(value))

    def mcts(self) -> None:
        self.docks.run_model_search(bool(self.search_fit_settings))

    def sample(self) -> None:
        self.docks.ask_sampling_folder()

    def settings(self) -> None:
        self.docks.open_settings()

    def select_dataset(self) -> None:
        self.docks.open_dataset_picker()

    def cell_editable(self, record: Any, key: str) -> bool:
        record = record or {}
        return (
            bool(self.info)
            and not self.docks.busy
            and not record.get("linked")
            and not record.get("output")
        )

    def edit_parameter(self, record: Any, key: str, value: Any) -> None:
        """A cell of the parameter table was changed: send it to the server."""
        if isinstance(record, dict):
            self.docks.edit_parameter(str(record["name"]), key, value, record)

    def run_fit(self) -> None:
        self.docks.run_fit(local_first=bool(self.local_first))

    def range_changed(self, _value: Any = None) -> None:
        if self.is_2d:
            self.docks.set_grid_range(
                int(self.column_first),
                int(self.column_last),
                int(self.row_first),
                int(self.row_last),
            )
        else:
            self.docks.set_range(int(self.xmin), int(self.xmax))

    def auto_range(self) -> None:
        self.docks.auto_range()

    def remove_fit(self) -> None:
        self.docks.remove_fit(str(self.info.get("uid") or ""))


# ── the docks ────────────────────────────────────────────────────────────────


@dataclass
class _Job:
    """An API call under way on the worker."""

    label: str
    after: Callable[[Any], None] | None = None
    build: BackgroundBuild = field(default_factory=BackgroundBuild)
    #: Called with the error text when the call fails (the status line says it regardless).
    failed: Callable[[str], None] | None = None
    #: Ends the call early (✕ on the status strip); without one it runs to its end.
    stop: Callable[[], None] | None = None


class DataDocks:
    """The data and fit docks of one shell.

    Parameters
    ----------
    shell : EmtkShellApp
        The shell drawing the docks (its dock manager, frame request and child hosting).
    session_factory : callable, optional
        ``session_factory(wake=...) -> ShellSession``, run on a worker thread by
        :meth:`start`; without one the docks say there is no session.
    """

    def __init__(self, shell: Any, session_factory: Callable[..., Any] | None = None) -> None:
        self.shell = shell
        self.session: Any = None
        self.status = ""
        #: The status text that reports a failure (drawn in the warning colour while it stands).
        self.failure = ""
        #: The frame whose first dock has shown :attr:`failure` (:meth:`_failure_line`).
        self._failure_drawn = -1
        self.error = ""
        #: Bring Datasets forward when the data being added arrives (:meth:`show_new_data`).
        self._show_new = False
        self.read = ReadDataModel(self)
        self.datasets = DatasetsModel(self)
        self.analysis = AnalysisModel(self)
        from chisurf.emtk.model_editor import ModelEditor

        self.editor = ModelEditor(self)
        self.specs = {name: load_view(name) for name in ("read_data", "datasets", "analysis")}
        self.forms = {name: FormState() for name in self.specs}
        self.windows: dict[str, Any] = {}
        self.current_uid = ""
        self.job: _Job | None = None
        self.file_dialog: Any = None
        self._file_window: Any = None
        #: What the open file dialog's choice is for: ``callback(path)``.
        self._file_done: Callable[[Any], object] | None = None
        #: Whether that choice may be several files (``callback([path, ...])``).
        self._file_many = False
        #: The open sampling/fitting settings dialog (``chisurf.emtk.fit_controls.SettingsDialog``).
        self.settings_dialog: Any = None
        #: The open dataset picker of the controller's ``…`` (or of a curve picker's).
        self.dataset_picker: Any = None
        #: An MMFDB dataset picker opened by a model-editor file list.
        self.model_dialog: Any = None
        #: The MMFDB sample question after a file is chosen (``chisurf.emtk.sample_picker``).
        self.sample_dialog: Any = None
        #: The MMFDB client the sample question lists samples with (``None``: the session's).
        self.sample_client: Any = None
        #: A dataset row being dragged (``(row, x, y)``), drawn under the pointer.
        self.dragged: tuple[dict, float, float] | None = None
        #: A sampling job under way on the server, polled while the docks draw.
        self.sampling_job = ""
        #: The sampling job's percentage as of the last poll (the status strip's bar).
        self.sampling_progress = 0
        self._sampling_polled = 0.0
        #: Data points per dataset uid (groups and their members), for the range's *auto*.
        self._lengths: dict[str, int] = {}
        self._dirty: set[str] = set()
        self._known_datasets: set[str] = set()
        #: ``(focused window, centre tab)`` as of the last frame: a change is the user's choice of a fit.
        self._seen_focus: tuple = (None, None)
        self._reader_apps: dict[int, Any] = {}
        self._reader_errors: dict[int, str] = {}
        self._starting = BackgroundBuild(wake=self.request_frame)
        #: Files dropped before the session was up; :meth:`adopt` adds them.
        self._pending_drops: list[str] = []
        self._session_factory = session_factory
        #: The arguments of the :meth:`_start` calls that wait for the one under way.
        self._job_queue: list[tuple] = []
        #: Running imports (hashing, header reads) beside the job queue, with their progress.
        self._imports: list[tuple[_Job, dict]] = []
        self._link_jobs: list[_Job] = []
        #: Running fetches of MMFDB link targets: ``(job, progress)``.
        self._fetch_jobs: list[tuple[_Job, dict]] = []
        # The Project data tool finds the session's linked datasets here.
        from chisurf.emtk.session_sources import register_source

        register_source("project_links", self)
        docks = shell.docks
        # core: they belong to the window, so closing a project keeps them.
        #: The menu a ``?`` of these docks opened (:meth:`open_help`), ``None`` without one.
        self.help_menu: Any = None
        docks.add_window(
            READ_KEY,
            mark("Read data"),
            self._draw_read,
            dock="left",
            closable=False,
            core=True,
            title_buttons=self._help_button("read_data"),
        )
        docks.add_window(
            DATASETS_KEY,
            mark("Datasets"),
            self._draw_datasets,
            dock="left",
            closable=False,
            core=True,
            title_buttons=self._help_button("datasets"),
        )
        docks.add_window(
            ANALYSIS_KEY,
            mark("Analysis"),
            self._draw_analysis,
            dock="left",
            closable=False,
            core=True,
            title_buttons=self._help_button("analysis"),
        )
        docks.add_window(
            PLOT_KEY,
            mark("Plot settings"),
            self._draw_plot,
            dock="left",
            closable=False,
            core=True,
            title_buttons=self._help_button("plot_settings"),
        )

    # -- help ---------------------------------------------------------------- #
    def _help_button(self, panel: str) -> list:
        """The ``?`` in the title of a dock: the pages about what the dock shows now."""
        return [("?", lambda: self.open_help(panel), lambda: self.help_topic(panel)[2])]

    def help_topic(self, panel: str) -> tuple[str, list, str]:
        """``(title, pages, tooltip)`` of the ``?`` of *panel*: the file type, the model or the plot
        in view, then the pages about the panel itself."""
        from chisurf.core.support.help_topics import pages_for
        from chisurf.emtk.help_menu import fit_page_key, model_key

        title, pages = "", []
        if panel == "read_data":
            reader = self.read.reader()
            title = self.read.setup
            pages = pages_for("readers", self.read.experiment, title)
            if reader is not None and not pages:
                pages = pages_for("readers", self.read.experiment, type(reader).__name__)
        elif panel == "datasets":
            title = self.datasets.model
            experiment = self.datasets.selected_experiment()
            classes = getattr(experiment, "model_classes", None) or ()
            found = next((c for c in classes if str(getattr(c, "name", "")) == title), None)
            pages = pages_for("models", model_key(found)) if title and found else []
        elif panel == "analysis":
            window = self.current_window()
            model = getattr(getattr(window, "fit", None), "model", None)
            title = str(getattr(model, "name", "") or "")
            pages = pages_for("models", model_key(type(model))) if model is not None else []
        elif panel == "plot_settings":
            window = self.current_window()
            page = window.current_page() if window is not None else None
            title = str(getattr(page, "name", "") or "")
            pages = pages_for("fit_pages", fit_page_key(page)) if page is not None else []
        known = {page.path for page in pages}
        pages = pages + [p for p in pages_for("panels", panel) if p.path not in known]
        if len(known) == 0 or not title:
            return tr("Help"), pages, tr("What this panel is for and how to use it.")
        return title, pages, tr("Theory, guide and manual pages about {name}.").format(name=title)

    def open_window_help(self, uid: str) -> None:
        """The ``?`` of a fit window: the plot in view first, then the model it shows."""
        from chisurf.core.support.help_topics import pages_for
        from chisurf.emtk.help_menu import HelpMenu, fit_page_key, model_key

        window = self.windows.get(uid)
        if window is None:
            return
        page = window.current_page()
        pages = pages_for("fit_pages", fit_page_key(page)) if page is not None else []
        known = {p.path for p in pages}
        model = pages_for("models", model_key(type(getattr(window.fit, "model", None))))
        pages += [p for p in model if p.path not in known]
        title = str(getattr(page, "name", "") or window.title)
        self.help_menu = HelpMenu(title, pages, self.shell.io.mouse_pos)
        self.request_frame()

    def open_help(self, panel: str) -> None:
        """Open the ``?`` menu of *panel* at the pointer."""
        from chisurf.emtk.help_menu import HelpMenu

        title, pages, _ = self.help_topic(panel)
        self.help_menu = HelpMenu(title, pages, self.shell.io.mouse_pos)
        self.request_frame()

    # -- plumbing ------------------------------------------------------------ #
    def request_frame(self) -> None:
        self.shell.request_frame()

    def start(self) -> bool:
        """Start the session on its worker thread; ``False`` without a factory or when started already.

        The shell calls this as the *last* step of its construction, not here in ``__init__``: the
        worker imports half of ChiSurf (experiments, server services, plugin backends) and a main
        thread still importing what it builds would race it for CPython's per-module import locks
        (``_DeadlockError``; :mod:`chisurf.emtk.session`).
        """
        factory = self._session_factory
        if factory is None or self._starting.busy or self.session is not None:
            return False
        wake = self.request_frame
        shell = self.shell
        # The shell's splash follows the startup stages the session runs through.
        # (and so does the status strip: the shell's ``stage_started`` forwards to both).
        on_stage = getattr(shell, "stage_started", None)
        if not callable(on_stage):
            splash = getattr(shell, "splash", None)
            on_stage = splash.stage_started if splash is not None else None
        self._starting.start(
            {"session": lambda: factory(wake=wake, on_stage=on_stage)},
            name="chisurf-shell-session",
        )
        self.status = tr("Starting the session…")
        return True

    @property
    def starting(self) -> bool:
        """Whether the session has not been adopted yet (its worker runs, or its result waits for a frame)."""
        return self._starting.busy

    @property
    def session_settled(self) -> bool:
        """Whether the session's worker has ended (made the session or failed); the next frame adopts it."""
        return not self._starting.running

    @property
    def busy(self) -> bool:
        """Whether an API call is under way (or the session is still starting)."""
        return self.job is not None or self._starting.busy or bool(self._link_jobs)

    def experiments(self) -> dict[str, Any]:
        return self.session.experiments() if self.session is not None else {}

    def session_status(self) -> str:
        if self.error:
            return self.error
        if self._starting.busy:
            return tr("Starting the session…")
        return tr("No session: data and fits are not available in this window.")

    def adopt(self, session: Any) -> None:
        """Use *session* (the factory's result, or one a test made): subscribe and read its state."""
        self.session = session
        session.events.wake = self.request_frame
        session.events.subscribe("", self._on_event)
        ensure = getattr(session, "ensure_global_dataset", None)
        if callable(ensure):
            try:
                ensure()
            except Exception:  # noqa: BLE001 - local fits still work without it
                _log.exception("adding the global-fit dataset failed")
        names = list(self.experiments())
        if names and self.read.experiment not in names:
            self.read.experiment = "FCS" if "FCS" in names else names[0]
            self.read.experiment_changed(self.read.experiment)
        self._dirty |= {"datasets", "fits", "current", "windows"}
        self.status = tr("Ready")
        pending, self._pending_drops = self._pending_drops, []
        if pending:
            self.drop(pending)  # files dropped while the session was starting

    def poll(self) -> None:
        """Once per frame, before drawing: adopt the session, finish calls, handle events, re-read."""
        if self._starting.busy:
            results = self._starting.collect()
            if results is not None:
                made, error = results.get("session", (None, None))
                if error is not None:
                    self.error = tr("The session could not start: {error}").format(error=error)
                    _log.error("session start failed: %s", error)
                elif made is not None:
                    self.adopt(made)
        if self.job is not None:
            results = self.job.build.collect()
            if results is not None:
                job, self.job = self.job, None
                result, error = results.get("call", (None, None))
                self._finished(job, result, error)
                if self._job_queue and self.session is not None and self.job is None:
                    self._start(*self._job_queue.pop(0))
        if self._imports:
            self._poll_imports()
        if self._link_jobs:
            self._poll_link_jobs()
        if self._fetch_jobs:
            self._poll_fetch_jobs()
        if self.session is not None:
            self.session.drain()
        if self._dirty and self.session is not None and self.job is None:
            self._sync()
        self._poll_sampling()
        for window in self.windows.values():
            window.poll()

    def _poll_sampling(self) -> None:
        """Follow a sampling job: its progress in the status line, its verdict when it ends."""
        import time

        if not self.sampling_job or self.session is None or self.job is not None:
            return
        now = time.monotonic()
        if now - self._sampling_polled < 1.0:
            return
        self._sampling_polled = now
        try:
            status = self.session.api.sampling_status(self.sampling_job) or {}
        except Exception as exc:  # noqa: BLE001
            self.status = tr("Sampling: {error}").format(error=exc)
            self.sampling_job = ""
            return
        state = str(status.get("status", ""))
        if state in ("running", "queued", "cancelling"):
            self.sampling_progress = int(status.get("progress") or 0)
            self.status = tr("Sampling… {progress}%").format(progress=self.sampling_progress)
            self.request_frame()
            return
        self.sampling_job = ""
        warnings = list(status.get("warnings") or [])
        if state == "completed" and not warnings:
            self.status = tr("Sampling done; the chains converged.")
        elif state == "completed":
            self.status = tr("Sampling done, but: {warnings}").format(warnings="; ".join(warnings))
        else:
            self.status = tr("Sampling {state}: {error}").format(
                state=state or "?", error=status.get("error", "")
            )
        self._dirty |= {"current"}

    def run_job(self, label: str, call: Callable[[], Any], after=None, failed=None) -> bool:
        """Run *call* on the shell's worker with *label* in the status line, one job at a time.

        Parameters
        ----------
        label : str
            What the status line shows while the job runs.
        call : callable
            The work; it may return ``{"ok": False, "error": ...}`` to report a failure.
        after, failed : callable, optional
            Called on the UI thread with the result, or with the error text.

        Returns
        -------
        bool
            ``False`` when the shell has no session to run on.
        """
        return self._start(label, call, after, failed)

    def _start(
        self, label: str, call: Callable[[], Any], after=None, failed=None, stop=None
    ) -> bool:
        """Run *call* on the worker; one at a time, queueing if already busy."""
        if self.session is None:
            return False
        if self.busy:
            self._job_queue.append((label, call, after, failed, stop))
            self.status = label
            return True
        job = _Job(label, after, BackgroundBuild(wake=self.request_frame), failed, stop)
        self.job = job
        self.status = label
        job.build.start({"call": call}, name="chisurf-shell-call")
        return True

    def _finished(self, job: _Job, result: Any, error: BaseException | None) -> None:
        if error is not None:
            self._report_failure(job.label, error)
            _log.error("%s", self.failure)
            _log.debug("%s: the whole message: %s", job.label, error)
            if job.failed is not None:
                job.failed(str(error))
        elif isinstance(result, dict) and result.get("ok") is False:
            self._report_failure(job.label, result.get("error", "?"))
            _log.error("%s", self.failure)
            _log.debug("%s: the whole message: %s", job.label, result.get("error"))
            if job.failed is not None:
                job.failed(str(result.get("error", "?")))
        else:
            self.status = tr("{label} done.").format(label=job.label.rstrip("…"))
            if job.after is not None:
                job.after(result)
        # Whatever the call changed is announced by events; re-read once more regardless.
        self._dirty |= {"datasets", "fits", "current"}
        self.request_frame()

    def _report_failure(self, label: str, error: Any) -> None:
        """Say on the status line that *label* failed and why; it stays marked as a failure."""
        self.status = tr("{label} failed: {error}").format(
            label=label.rstrip("…"), error=plain_message(error)
        )
        self.failure = self.status
        self._show_new = False

    def show_new_data(self) -> None:
        """Data is being added on the user's word: when it arrives, Datasets comes forward.

        The next step (choose a model, add a fit, give it to a tool) is there, not in the dock
        the file was chosen in.
        """
        self._show_new = True

    def no_fit_hint(self) -> str:
        """What the Analysis dock says without a fit: how to get one, from where the user stands."""
        if any(row["experiment"] != "Global" for row in self.datasets.datasets):
            return tr(
                "No fit yet. Select the data in the Datasets dock, choose a model there and press "
                "Add fit."
            )
        return tr(
            "No fit yet. Add data first: drop files on the window, or press Add data… in the "
            "Read data dock."
        )

    # -- events ---------------------------------------------------------------- #
    def _on_event(self, payload: dict) -> None:
        topic = str(payload.get("topic", ""))
        uid = str(payload.get("fit_uid") or "")
        if topic.startswith("dataset."):
            self._dirty.add("datasets")
        elif topic in ("fit.created", "fit.added"):
            self._dirty |= {"fits", "windows"}
            if uid:
                self.current_uid = uid
                self._dirty.add("current")
        elif topic in ("fit.removed", "fit.cleared", "fit.reordered"):
            self._dirty |= {"fits", "windows", "current"}
        elif topic in (
            "fit.ran",
            "fit.updated",
            "fit.dataset_changed",
            "fit.result_idx_changed",
            "fit.mask_changed",
            "fit.group.member_selected",
        ) or topic.startswith("parameter."):
            self._dirty |= {"fits", "current"}
            # A completed run names the fits it moved (a global fit's local fits): their windows too.
            moved = [uid, *(str(m) for m in payload.get("member_fit_uids") or ())]
            targets = [self.windows[u] for u in dict.fromkeys(moved) if u in self.windows]
            for window in targets or list(self.windows.values()):
                window.refresh()
        elif topic.startswith("model."):
            self._dirty |= {"current"}
        elif topic.startswith(("session.", "project.")):
            self._dirty |= {"datasets", "fits", "windows", "current"}
        self.request_frame()

    def _sync(self) -> None:
        """Re-read what is dirty from the server (main thread, no call under way)."""
        api = self.session.api
        dirty, self._dirty = self._dirty, set()
        try:
            if "datasets" in dirty:
                raw_listed = api.list_datasets() or []
                seen_listed: set[str] = set()
                listed = []
                for d in raw_listed:
                    key = str(d.get("uid") or d.get("address") or "")
                    if key and key in seen_listed:
                        continue
                    if key:
                        seen_listed.add(key)
                    listed.append(d)
                rows = _Rows(
                    {
                        "index": int(d.get("index", i)),
                        "uid": str(d.get("uid", "")),
                        "name": _dataset_display_name(d),
                        "experiment": str(d.get("experiment", "")),
                        "result_of": str(d.get("result_of") or ""),
                        **_kind_and_source(d),
                    }
                    for i, d in enumerate(listed)
                )
                tree = _Rows()
                seen_tree_uids: set[str] = set()
                for row, d in zip(rows, listed):
                    # A file read is a group of one curve; that is not drawn as a group. A group made by
                    # *Group*, or a file of several curves, is: it unfolds into its members.
                    members = d.get("members") or []
                    if row["experiment"] == "Global" or not (
                        len(members) > 1 or d.get("type") == "ExperimentDataGroup"
                    ):
                        members = []
                    row["group"] = bool(members)
                    row["number"] = str(row["index"])
                    row["parent"] = ""
                    uid = row["uid"]
                    if not uid or uid in seen_tree_uids:
                        uid = f"{uid or 'ds'}#{row['index']}"
                        row["uid"] = uid
                    seen_tree_uids.add(uid)
                    tree.append(row)
                    for position, member in enumerate(members):
                        muid = str(member.get("uid", ""))
                        if not muid or muid in seen_tree_uids:
                            muid = f"{muid or 'm'}#{row['index']}.{position + 1}"
                        seen_tree_uids.add(muid)
                        tree.append(
                            {
                                "index": row["index"],
                                "number": f"{row['index']}.{position + 1}",
                                "uid": muid,
                                "name": _dataset_display_name(member),
                                "experiment": str(member.get("experiment", "")),
                                **_kind_and_source(member),
                                "parent": row["uid"],
                                "group": False,
                            }
                        )
                tree = _results_under_sources(tree, listed)
                # a result that just arrived (a burst run, a fusion) is shown: its parent unfolds
                results = {str(d.get("uid", "")) for d in listed if d.get("result_of")}
                for row in tree:
                    uid = str(row.get("uid"))
                    if uid in results and uid not in self.datasets.seen_results:
                        self.datasets.expanded.add(str(row["parent"]))
                        self.datasets.seen_results.add(uid)
                tree.revision = self.datasets.datasets.revision + 1
                self.datasets.datasets = tree
                self._lengths = {}
                for d in listed:
                    members = d.get("members") or []
                    for member in members:
                        self._lengths[str(member.get("uid", ""))] = int(member.get("length") or 0)
                    if members:
                        self._lengths[str(d.get("uid", ""))] = int(members[0].get("length") or 0)
                uids = {row["uid"] for row in rows}
                # A dataset just read is the one the next fit is for, as in the Qt shell.
                fresh = [
                    row
                    for row in rows
                    if row["uid"] not in self._known_datasets and row["experiment"] != "Global"
                ]
                self._known_datasets = uids
                if fresh:
                    self.datasets.select_dataset(fresh[-1])
                    if self._show_new:
                        self._show_new = False
                        self.shell.docks.show(DATASETS_KEY)
                        self.shell.docks.focus(DATASETS_KEY)
                if (
                    self.datasets.selected.get("parent") or self.datasets.selected.get("uid")
                ) not in uids:
                    self.datasets.selected = {}
                    for row in rows:
                        if row["experiment"] and row["experiment"] != "Global":
                            self.datasets.select_dataset(row)
                if not self.datasets.selected and rows:
                    self.datasets.select_dataset(rows[-1])
            if "fits" in dirty or "windows" in dirty:
                fits = api.list_fits() or []
                rows = _Rows(
                    {
                        "index": int(f.get("index", i)),
                        "uid": str(f.get("uid", "")),
                        "name": str(f.get("name", "")),
                        "data": str(f.get("dataset_name", "")),
                        "model": str(f.get("model_name", "")),
                    }
                    for i, f in enumerate(fits)
                )
                from chisurf.core.fitting.fit_labels import unique_labels

                for row, label in zip(rows, unique_labels([(r["name"], r["data"]) for r in rows])):
                    row["label"] = label
                rows.revision = self.datasets.fits.revision + 1
                self.datasets.fits = rows
                live = {row["uid"]: row for row in rows}
                if self.current_uid not in live:
                    self.current_uid = rows[-1]["uid"] if rows else ""
                    dirty.add("current")
                if "windows" in dirty:
                    for uid in [uid for uid in self.windows if uid not in live]:
                        self.close_window(uid)
                    for uid, row in live.items():
                        if uid not in self.windows:
                            self.open_window(uid, row["label"])
                        else:
                            self._retitle(uid, row["label"])
            if "current" in dirty:
                if self.current_uid:
                    info = api.get_fit_info(fit_uid=self.current_uid) or {}
                    info = info.get("fit", info) if isinstance(info, dict) else {}
                    info["n_data"] = self._lengths.get(str(info.get("dataset_uid", "")), 0)
                    self.analysis.set_info(info)
                    try:
                        editor = api.model_editor(fit_uid=self.current_uid)
                    except Exception:  # noqa: BLE001 - the flat parameter table stands in
                        _log.exception("reading the model editor failed")
                        editor = None
                    self.editor.set_editor(self.current_uid, editor)
                    try:
                        self.analysis.model_search = bool(
                            api.model_search_available(fit_uid=self.current_uid)
                        )
                    except Exception:  # noqa: BLE001 - no search engine: no MCTS button
                        self.analysis.model_search = False
                else:
                    self.analysis.set_info({})
                    self.editor.set_editor("", None)
        except Exception as exc:  # noqa: BLE001 - a failed read keeps the last rows
            _log.exception("reading the session failed")
            self.status = tr("Reading the session failed: {error}").format(error=exc)

    # -- actions (each one API call on the worker) ------------------------------- #
    def load(self, reader: Any, path: str | list[str]) -> bool:
        """Read *path* with *reader* and add it to the datasets."""
        if reader is None:
            self.status = tr("Select an experiment and a file type first.")
            return False
        filename = getattr(reader, "filename", None) if not path else path
        api = self.session.api if self.session is not None else None
        if api is None:
            return False
        name = Path(str(path)).name if path else str(reader.name)
        kwargs = {"filename": str(filename)} if filename else {}

        def after(_result: Any) -> None:
            self.status = tr("{name} was read. It is listed in Datasets.").format(name=name)

        return self._start(
            tr("Reading {name}…").format(name=name),
            lambda: api.load_dataset(experiment_reader=reader, **kwargs),
            after,
        )

    def add_fit(self, dataset_index: int | list[int], model_name: str) -> bool:
        """Add a fit of *model_name* to the dataset at *dataset_index*, or one fit to each of a list."""
        api = self.session.api if self.session is not None else None
        indices = (
            [int(i) for i in dataset_index]
            if isinstance(dataset_index, (list, tuple))
            else [int(dataset_index)]
        )
        if api is None or not model_name or not indices:
            return False

        def after(result: Any) -> None:
            uid = str((result or {}).get("uid") or "")
            if uid:
                self.current_uid = uid
                self._dirty |= {"windows", "current"}

        def call() -> Any:
            # One fit per curve: the server's ``fit.create`` with several indices would build one fit
            # over all of them, which is a group, not what + Analysis on a selection means.
            result: Any = None
            for index in indices:
                result = api.add_fit([index], model_name=model_name)
                uid = str((result or {}).get("uid") or "") if isinstance(result, dict) else ""
                if uid:
                    # Compute the model once, so the new window shows its curve and χ² at once.
                    api.fit_update(fit_uid=uid)
                if isinstance(result, dict) and result.get("ok") is False:
                    break
            return result

        return self._start(tr("Adding a {model} fit…").format(model=model_name), call, after)

    def run_fit(self, local_first: bool | None = None) -> bool:
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        session = self.session

        def after(result: Any) -> None:
            if isinstance(result, dict) and result.get("cancelled"):
                self.status = tr("Fit stopped; the parameters are those of its last step.")

        def stop() -> None:
            # The server is inside the fit and hears no call until it is over.
            fit = session.presentation_fit(uid)
            if fit is not None:
                fit.stop()

        return self._start(
            tr("Fitting…"),
            lambda: session.api.run_fit(fit_uid=uid, local_first=local_first),
            after,
            stop=stop,
        )

    def auto_range(self) -> bool:
        """The fit range from the data, as the reader chooses it (``fit.range.auto``)."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._then_update(
            tr("Choosing the fit range…"), lambda: api.auto_fit_range(fit_uid=uid)
        )

    def set_grid_range(self, x0: int, x1: int, y0: int, y1: int) -> bool:
        """The rectangle of a 2-D grid dataset the fit uses."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._then_update(
            tr("Setting the fit range…"),
            lambda: api.set_fit_grid_range(x0, x1, y0, y1, fit_uid=uid),
        )

    def select_member(self, index: int) -> bool:
        """Show and edit member *index* of the current global fit."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._then_update(
            tr("Selecting the dataset…"), lambda: api.select_group_member(index, fit_uid=uid)
        )

    def set_result(self, index: int) -> bool:
        """Show stored result *index* (0-based) of the current fit."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._start(
            tr("Showing result {n}…").format(n=index + 1),
            lambda: api.set_fit_result_idx(index, fit_uid=uid),
        )

    def store_mcts_setting(self, key: str, value: Any) -> None:
        """Keep one ``optimization.mcts`` user setting for this session and the settings file."""
        from chisurf.core import settings
        from chisurf.core.settings.settings_utils import set_optimization_settings

        try:
            settings.cs_settings.setdefault("optimization", {}).setdefault("mcts", {})[key] = value
            if not set_optimization_settings(mcts={key: value}):
                _log.warning("optimization.mcts.%s could not be written to the settings file", key)
        except Exception:  # noqa: BLE001 - a settings file problem must not break the dock
            _log.exception("could not keep optimization.mcts.%s", key)

    def run_model_search(self, search_fit_settings: bool = False) -> bool:
        """MCTS: search the model structure on the server and apply the winner."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        self.store_mcts_setting("search_fit_settings", bool(search_fit_settings))

        def after(result: Any) -> None:
            result = result if isinstance(result, dict) else {}
            outcome = str(result.get("outcome", ""))
            if outcome == "selected":
                self.status = tr("Model search selected {structure} (reward {reward:.4g}).").format(
                    structure=result.get("structure", "?"), reward=float(result.get("reward", 0.0))
                )
            elif outcome == "request_information":
                self.status = tr(
                    "Model search needs {missing} to go further; the fit was not changed."
                ).format(missing=", ".join(result.get("missing") or []) or "?")
            else:
                self.status = tr("Model search cancelled; the fit was not changed.")

        return self._start(
            tr("Searching model space…"),
            lambda: api.model_search(fit_uid=uid, search_fit_settings=search_fit_settings),
            after,
        )

    def start_sampling(self, folder: str) -> bool:
        """Sample the current fit's posterior into *folder* (a server job, followed until it ends)."""
        uid = self.current_uid
        if not uid or self.session is None or not folder:
            return False
        from chisurf.core import settings

        api = self.session.api
        sampling = dict(
            (settings.cs_settings.get("optimization", {}) or {}).get("sampling", {}) or {}
        )
        n_steps = int(sampling.pop("steps", 1000))
        n_runs = int(sampling.pop("n_runs", 10))
        sampling.pop("samplers", None)

        def after(result: Any) -> None:
            job = str((result or {}).get("job_id") or "") if isinstance(result, dict) else ""
            if job:
                self.sampling_job = job
                self.status = tr("Sampling into {folder}…").format(folder=folder)

        return self._start(
            tr("Starting the sampling…"),
            lambda: api.start_sampling(
                folder, fit_uid=uid, n_steps=n_steps, n_runs=n_runs, **sampling
            ),
            after,
        )

    def set_range(self, xmin: int, xmax: int, auto: bool = False) -> bool:
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        xmin, xmax = max(0, int(xmin)), max(0, int(xmax))
        if xmax < xmin:
            xmin, xmax = xmax, xmin

        def call() -> Any:
            result = api.set_fit_range(xmin, xmax, fit_uid=uid)
            if isinstance(result, dict) and result.get("ok") is False:
                return result
            return api.fit_update(fit_uid=uid)

        return self._start(tr("Setting the fit range…"), call)

    def edit_parameter(self, name: str, key: str, value: Any, record: dict) -> bool:
        """Send one parameter-table edit to the server; the fit is updated with it."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api
        if key == "value":
            number = _number(value)
            if number is None:
                return False
            change = lambda: api.set_parameter_value(name, number, fit_uid=uid)  # noqa: E731
        elif key == "fixed":
            change = lambda: api.set_parameter_fixed(name, bool(value), fit_uid=uid)  # noqa: E731
        elif key in ("lo", "hi"):
            lo = _number(value) if key == "lo" else _number(record.get("lo"))
            hi = _number(value) if key == "hi" else _number(record.get("hi"))
            if lo is None and key != "lo":
                lo = -float("inf")
            if hi is None and key != "hi":
                hi = float("inf")
            if lo is None or hi is None:
                return False
            change = lambda: api.set_parameter_bounds(name, (lo, hi), fit_uid=uid)  # noqa: E731
        elif key == "bounds_on":
            change = lambda: api.set_parameter_bounds_on(name, bool(value), fit_uid=uid)  # noqa: E731
        elif key == "prior":
            state = self._typed_prior(value, record)
            if state is False:
                return False
            change = lambda: api.edit_parameter(  # noqa: E731
                str(record.get("uid") or name), fit_uid=uid, parameter_name=name, prior=state
            )
        else:
            return False

        def call() -> Any:
            result = change()
            # A value brings its curve and the fits that follow it up to date by itself.
            if key == "value" or (isinstance(result, dict) and result.get("ok") is False):
                return result
            return api.fit_update(fit_uid=uid)

        return self._start(tr("Setting {name}…").format(name=name), call)

    def _then_update(self, label: str, change: Callable[[], Any]) -> bool:
        """Run *change* on the worker, then update the current fit (its curve and χ²)."""
        uid = self.current_uid
        if not uid or self.session is None:
            return False
        api = self.session.api

        def call() -> Any:
            result = change()
            if isinstance(result, dict) and result.get("ok") is False:
                return result
            return api.fit_update(fit_uid=uid)

        return self._start(label, call)

    def set_model_state(self, key: str, value: Any, label: str = "") -> bool:
        """A control of the model editor changed: ``model.state.set`` on the server."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not key or api is None:
            return False
        return self._then_update(
            tr("Setting {name}…").format(name=tr(label) if label else key),
            lambda: api.model_state_set({key: value}, fit_uid=uid),
        )

    def _typed_prior(self, text: Any, record: dict) -> Any:
        """A typed *Prior* cell (``Gaussian(4, 0.4)``, ``Box``) as a prior state (``None``: Box).

        ``False`` when the text names no family; the status line then lists them.
        """
        ok, state = prior_families.parse(str(text or ""), _number(record.get("value")) or 1.0)
        if not ok:
            names = ", ".join(
                ["Box"] + [label for label, _k, _p in prior_families.PRIOR_FAMILY_SPECS]
            )
            self.status = tr("Unknown prior {text!r}; use one of: {names}").format(
                text=str(text), names=names
            )
            return False
        return state

    def edit_model_parameter(
        self, record: dict, key: str, value: Any, owner_uid: str | None = None
    ) -> bool:
        """A cell of a model-editor table changed: one ``parameter.*`` call by the parameter's uid."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if api is None:
            return False
        fields: dict[str, Any] = {}
        if key == "value":
            number = _number(value)
            if number is None:
                return False
            fields["value"] = number
        elif key == "fixed":
            fields["fixed"] = bool(value)
        elif key in ("lo", "hi"):
            lo = _number(value) if key == "lo" else _number(record.get("lo"))
            hi = _number(value) if key == "hi" else _number(record.get("hi"))
            if lo is None and key != "lo":
                lo = -float("inf")
            if hi is None and key != "hi":
                hi = float("inf")
            if lo is None or hi is None:
                return False
            fields["bounds"] = (lo, hi)
        elif key == "bounds_on":
            fields["bounds_on"] = bool(value)
        elif key == "prior":
            state = self._typed_prior(value, record)
            if state is False:
                return False
            fields["prior"] = state
        else:
            return False
        name = str(record.get("name", ""))
        owner = str(owner_uid or record.get("fit_uid") or uid)
        return self._then_update(
            tr("Setting {name}…").format(name=name),
            lambda: api.edit_parameter(
                str(record["uid"]), fit_uid=owner, parameter_name=name, **fields
            ),
        )

    def model_action(self, action: str) -> bool:
        """A button of the model editor (``model.action``), e.g. the global fit's *Add*."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not action or api is None:
            return False
        return self._then_update(
            tr("Running {action}…").format(action=action.replace("_", " ")),
            lambda: api.model_action(action, fit_uid=uid),
        )

    def change_components(self, target: str, add: bool, index: int = -1) -> bool:
        """*add* / *del* of a component group of the model editor."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not target or api is None:
            return False
        if add:
            return self._then_update(
                tr("Adding a component…"), lambda: api.model_component_add(target, fit_uid=uid)
            )
        return self._then_update(
            tr("Removing a component…"),
            lambda: api.model_component_remove(target, int(index), fit_uid=uid),
        )

    # -- the model editor's curve pickers and custom sections ---------------------- #
    def section_call(
        self,
        section: str,
        op: str,
        args: dict,
        label: str,
        after: Callable[[Any], None] | None = None,
        update: bool = True,
        failed: Callable[[str], None] | None = None,
    ) -> bool:
        """``model.section.call`` of the current fit; then the fit is updated unless *update* is off."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not uid or api is None:
            return False

        def call() -> Any:
            result = api.model_section_call(section, op, dict(args or {}), fit_uid=uid)
            if update and not (isinstance(result, dict) and result.get("ok") is False):
                api.fit_update(fit_uid=uid)
            return result

        return self._start(label, call, after=after, failed=failed)

    def pick_curve(self, curve: str, anchor: Any = None) -> None:
        """``…`` of a curve picker: the session's datasets as a popup; the pick goes to the model."""
        from chisurf.emtk.fit_controls import DatasetPicker

        rows = [r for r in self.datasets.datasets if r["experiment"] != "Global"]
        self.dataset_picker = DatasetPicker(
            rows,
            anchor,
            on_pick=lambda row: self.set_curve(curve, row),
            title=tr("Pick the curve"),
            allow_none=True,
        )
        self.request_frame()

    def set_curve(self, curve: str, row: dict | None) -> bool:
        """Give the curve picker *curve* the dataset *row* (``model.curve.set``)."""
        self.dataset_picker = None
        if not row or not row.get("uid"):
            return self.unload_curve(curve)
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not uid or api is None:
            return False
        dataset = str(row.get("uid", ""))
        return self._then_update(
            tr("Loading {name}…").format(name=row.get("name", "")),
            lambda: api.model_curve_set(curve, dataset, fit_uid=uid),
        )

    def unload_curve(self, curve: str, label: str = "") -> bool:
        """``✕`` of a curve picker (``model.curve.unload``)."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not uid or api is None:
            return False
        return self._then_update(
            tr("Unloading {name}…").format(name=tr(label) if label else curve),
            lambda: api.model_curve_unload(curve, fit_uid=uid),
        )

    def link_model_parameter(self, record: dict, target_uid: str) -> bool:
        """Link the parameter of *record* to the parameter *target_uid* (any fit's)."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if api is None or not record.get("uid") or not target_uid:
            return False
        owner = str(record.get("fit_uid") or record.get("owner_uid") or uid)
        self._dirty |= {"fits"}
        return self._then_update(
            tr("Linking {name}…").format(name=record.get("name", "")),
            lambda: api.link_parameter(str(record["uid"]), target_uid, fit_uid=owner),
        )

    def unlink_model_parameter(self, record: dict) -> bool:
        """Drop the link of the parameter of *record*."""
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if api is None or not record.get("uid"):
            return False
        owner = str(record.get("fit_uid") or record.get("owner_uid") or uid)
        return self._then_update(
            tr("Unlinking {name}…").format(name=record.get("name", "")),
            lambda: api.unlink_parameter(str(record["uid"]), fit_uid=owner),
        )

    def read_fits_for_links(self, done: Callable[[list], None]) -> bool:
        """Read every fit with its parameters (``fit.get``), then call *done* with the list."""
        api = self.session.api if self.session is not None else None
        if api is None:
            return False
        uids = [row["uid"] for row in self.datasets.fits]

        def call() -> Any:
            found = []
            for fit_uid in uids:
                info = api.get_fit_info(fit_uid=fit_uid) or {}
                found.append(info.get("fit", info) if isinstance(info, dict) else {})
            return found

        return self._start(tr("Reading the fits…"), call, after=done)

    def reread_current(self) -> None:
        """Re-read the current fit and its editor (a list of candidates may have changed)."""
        self._dirty |= {"current", "fits"}
        self.request_frame()

    def poll_model_job(self, interval_ms: int = 500) -> None:
        """While a model's own job runs (a sampler), re-read the editor every *interval_ms*."""
        import time

        now = time.monotonic()
        if now - getattr(self, "_model_job_polled", 0.0) >= max(0.05, interval_ms / 1000.0):
            self._model_job_polled = now
            self._dirty |= {"current"}
            for window in self.windows.values():
                window.refresh()
        self.request_frame()

    def pick_database_paths(self, kinds: list, done: Callable[[list], None]) -> None:
        """MMFDB's datasets (of *kinds*) as a popup; the picked one's local path goes to *done*."""
        from chisurf.emtk.dataset_picker import DatasetPicker as DatabasePicker

        def picked(paths: Any) -> None:
            if paths:
                done([str(p) for p in paths])

        picker = DatabasePicker(kinds=list(kinds) if kinds else None, on_paths=picked)
        picker.open()
        self.model_dialog = picker
        self.request_frame()

    def remove_fit(self, uid: str) -> bool:
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._start(tr("Removing the fit…"), lambda: api.remove_fits(fit_uids=[uid]))

    def remove_dataset(self, uid: str) -> bool:
        if not uid or self.session is None:
            return False
        api = self.session.api
        return self._start(
            tr("Removing the dataset…"), lambda: api.remove_datasets(dataset_uids=[uid])
        )

    def remove_datasets(self, uids: list[str]) -> bool:
        """Remove the datasets (or groups) with these uids in one call."""
        uids = [u for u in uids if u]
        if not uids or self.session is None:
            return False
        api = self.session.api
        return self._start(
            tr("Removing the dataset…"), lambda: api.remove_datasets(dataset_uids=uids)
        )

    def remove_runs(self, runs: list[dict], others: Sequence[str] = ()) -> bool:
        """Remove the analysis rows *runs* (burst runs, and analyses of a run: BVA, 2CDE, ...) from
        their analysis containers, with everything computed from them, after a warning that names
        what goes with them; *others* (dataset uids) go too.

        An analysis of the project's analysis container is not a dataset of its own: the container
        is its record, so one that only left the workspace would come back with the next restore.
        """
        from chisurf.core.project.analysis import dependents, remove_analysis
        from chisurf.plugins.core.formats.analysis_path import split_container_path

        if not runs or self.session is None:
            return False
        chosen = {str(r.get("address")) for r in runs}
        names, extra = [], []
        for row in runs:
            container, _ = split_container_path(str(row.get("address") or ""))
            where = f" ({container.name})" if container is not None else ""
            names.append(f"{row.get('name', '')}{where}")
            for node in dependents(row["address"]):
                if node["address"] not in chosen:
                    label = (
                        node["label"]
                        if node["kind"] == "bursts"
                        else f"{node['label']} of {node['run']}"
                    )
                    if f"• {label}{where}" not in extra:
                        extra.append(f"• {label}{where}")
        message = tr("Remove {runs} from the project's analysis container?").format(
            runs=", ".join(names)
        )
        if extra:
            message += "\n\n" + tr(
                "These analyses were computed from it and are removed with it:\n{dependents}"
            ).format(dependents="\n".join(extra))
        rows = [dict(r) for r in self.datasets.datasets]
        api = self.session.api

        def removal() -> Any:
            gone: set[str] = set()
            for row in runs:
                gone.update(remove_analysis(row["address"]))
            uids = list(others) + [
                str(r["uid"]) for r in rows if str(r.get("address") or "") in gone
            ]
            return api.remove_datasets(dataset_uids=uids) if uids else {"ok": True}

        def answered(yes: bool) -> None:
            if yes:
                self._start(tr("Removing the analysis…"), removal)

        dialogs = getattr(getattr(self.shell, "project", None), "dialogs", None)
        if dialogs is None:  # nothing can ask: an analysis is never removed unasked
            self.status = tr("Cannot ask before removing an analysis; nothing was removed.")
            return False
        dialogs.confirm(
            tr("Remove analysis"),
            message,
            answered,
            default=False,
            yes=tr("Remove"),
            no=tr("Cancel"),
        )
        return True

    def group_datasets(self, indices: list[int]) -> bool:
        """Group the datasets at *indices* (``dataset.group``, as the Qt list's *Group*)."""
        if len(indices) < 2 or self.session is None:
            return False
        api = self.session.api
        return self._start(
            tr("Grouping the datasets…"), lambda: api.group_datasets(dataset_indices=indices)
        )

    def ungroup_datasets(self, indices: list[int]) -> bool:
        """Ungroup the groups at *indices* (``dataset.ungroup``, as the Qt list's *Ungroup*)."""
        if not indices or self.session is None:
            return False
        api = self.session.api
        return self._start(
            tr("Ungrouping the datasets…"), lambda: api.ungroup_datasets(dataset_indices=indices)
        )

    def refresh(self) -> None:
        """Read the dataset and fit lists again."""
        self._dirty |= {"datasets", "fits"}
        self.request_frame()

    def _live_dataset(self, uid: str) -> Any:
        state = getattr(getattr(self.session, "server", None), "state", None)
        for dataset in list(getattr(state, "datasets", None) or ()):
            if str(getattr(dataset, "unique_identifier", "")) == uid:
                return dataset
        return None

    def save_dataset(self, uid: str, name: str = "") -> None:
        """Ask for a file, then pickle the dataset *uid* into it (the Qt list's *Save*)."""
        if not uid or self.session is None:
            return
        stem = Path(name or "dataset").stem or "dataset"

        def chosen(path: str) -> None:
            target = path if Path(path).suffix else path + ".pkl"
            dataset = self._live_dataset(uid)
            if dataset is None:
                self.status = tr("The dataset is no longer in the session.")
                return

            def write() -> Any:
                from chisurf.core.data_io.dataset_pickle import save_dataset

                save_dataset(dataset, target)
                return {"ok": True}

            self._start(tr("Saving {name}…").format(name=Path(target).name), write)

        self.open_file_dialog(
            tr("Save the dataset"), mode="save", done=chosen, filename=stem + ".pkl"
        )

    def load_dataset_file(self) -> None:
        """Ask for a pickle file, then add the dataset in it to the session (the Qt list's *Load*)."""
        if self.session is None:
            return
        api = self.session.api

        def chosen(path: str) -> None:
            def read() -> Any:
                from chisurf.core.data_io.dataset_pickle import load_dataset

                return api.load_dataset(dataset=load_dataset(path))

            self._start(tr("Loading {name}…").format(name=Path(path).name), read)

        self.open_file_dialog(tr("Load a dataset"), mode="open", done=chosen)

    def drop(self, paths: list[str]) -> bool:
        """Files dropped onto the shell enter the workspace by what they hold -- the one way in.

        A project opens (after the unsaved-work question); photon files, measurement containers
        (their photon streams and burst runs) and images are linked into the workspace on the
        worker (hashing is done once, there); structures and curve files are read -- a structure
        by the structure reader, a curve by the selected file type, as before.
        """
        if not paths:
            return False
        if self.session is None:
            if self._starting.busy:
                # The session is still starting: keep the files and add them once it is up
                # (adopt), rather than losing a drop made during start-up.
                self._pending_drops.extend(str(path) for path in paths)
                self.status = tr("Starting the session… {names} will be added then.").format(
                    names=", ".join(Path(p).name for p in self._pending_drops[:3])
                )
                return True
            self.status = self.session_status()
            return False
        from chisurf.plugins.core.formats.classify import classify

        groups: dict[str, list[str]] = {}
        chosen = self.read.reader()
        for path in paths:
            kind = classify(path)
            # A table the chosen reader reads itself (PDA and its .bur burst tables) goes to it.
            if kind == "table" and chosen is not None and chosen.reads_table(path):
                kind = "curve"
            groups.setdefault(kind, []).append(str(path))
        handled = False
        if groups.get("project"):
            project = getattr(self.shell, "project", None)
            if project is not None:
                handled = bool(project.open_recent(groups["project"][0])) or handled
        linked = [
            (kind, path)
            for kind in ("photons", "container", "image", "setup", "trace", "table", "trajectory")
            for path in groups.get(kind, [])
        ]
        if linked:
            handled = self.import_paths(linked) or handled
        for path in groups.get("burst_folder", []):
            handled = self._import_burst_folder(path) or handled
        for path in groups.get("structure", []):
            reader = self._structure_reader()
            if reader is not None:
                handled = self.load(reader, path) or handled
        for index, path in enumerate(groups.get("curve", [])):
            if index == 0:
                self.read.path = path
                self.shell.docks.focus(READ_KEY)
            handled = self.load(self._curve_reader(path), path) or handled
        return handled

    def _import_burst_folder(self, path: str) -> bool:
        """A legacy burstwise folder goes to Burstwise import, which brings its runs into the
        project's analysis containers as children of their photon streams."""
        from chisurf.core.plugin.handoff import HandoffError

        folder = Path(path)
        if folder.is_dir() and not (folder / "bi4_bur").is_dir() and not (folder / "bur").is_dir():
            try:
                candidates = [
                    d
                    for d in folder.iterdir()
                    if d.is_dir()
                    and not d.name.startswith(".")
                    and ((d / "bi4_bur").is_dir() or (d / "bur").is_dir())
                ]
                if candidates:
                    burstwise = [d for d in candidates if d.name.lower().startswith("burstwise")]
                    path = str(burstwise[0] if burstwise else candidates[0])
            except OSError:
                pass

        try:
            self.shell.hand_off("formats", "legacy_folder", {"folder": str(path)})
        except HandoffError as exc:
            self.status = tr("Cannot import the burst folder {path}: {why}").format(
                path=path, why=exc
            )
            return False
        return True

    def _curve_reader(self, path: str) -> Any:
        """The reader of a dropped curve: the one the file names
        (:func:`chisurf.plugins.core.formats.classify.curve_reader`), set up as the file shows it, and then shown
        in the Read data panel -- unless the panel has another experiment chosen, which wins."""
        from chisurf.plugins.core.formats.classify import curve_reader

        chosen = self.read.reader()
        found = curve_reader(path)
        if (
            found is None
            or found[0] not in self.experiments()
            or (
                chosen is not None
                and self.read.experiment != found[0]
                and Path(path).suffix.lower() != ".pqres"
            )
        ):
            if chosen is None:
                self.status = tr("Which experiment is {name}? Choose it in Read data.").format(
                    name=Path(path).name
                )
            return chosen
        experiment, setup, settings = found
        self.read.experiment, self.read.setup = experiment, setup
        reader = self.read.reader()
        for key, value in settings.items():
            if reader is not None and hasattr(reader, key):
                setattr(reader, key, value)
        return reader

    def _structure_reader(self) -> Any:
        """The structure reader of the experiments, for a dropped PDB/mmCIF."""
        from chisurf.core.experiments.modelling.reader import StructureReader

        for experiment in self.experiments().values():
            for reader in getattr(experiment, "readers", ()):
                if isinstance(reader, StructureReader):
                    return reader
        self.status = tr("No structure reader is available to read the dropped structure.")
        return None

    @property
    def import_mode(self) -> str:
        """How a dropped photon file enters the project: ``"link"`` (default) or ``"embed"``."""
        from chisurf.core.settings import cs_settings

        mode = str((cs_settings.get("data_loading") or {}).get("project_photons", "link"))
        return mode if mode in ("link", "embed") else "link"

    @import_mode.setter
    def import_mode(self, value: str) -> None:
        from chisurf.core.settings import cs_settings
        from chisurf.core.settings.settings_utils import update_settings_section

        value = value if value in ("link", "embed") else "link"
        cs_settings.setdefault("data_loading", {})["project_photons"] = value
        update_settings_section("data_loading", {"project_photons": value})

    def project_path(self) -> Path | None:
        """The ``.cs.pto`` the session was opened from or last saved to (embedded data lives there)."""
        project = getattr(self.shell, "project", None)
        path = getattr(getattr(project, "document", None), "path", None)
        return Path(path) if path else None

    def linked_datasets(self) -> list:
        """The session's datasets that carry a link (photon streams, images, burst runs)."""
        state = getattr(getattr(self.session, "server", None), "state", None)
        return [d for d in list(getattr(state, "datasets", None) or ()) if hasattr(d, "link")]

    def changed(self) -> None:
        """Links changed elsewhere (the Project data tool): show them again."""
        self.refresh()

    refreshed = changed  # a link's state was checked again: the Source column shows it

    def change_links(self, uids: list[str], *, embed: bool) -> bool:
        """Embed the datasets *uids* in the project, or write them back out and link them again.

        Embedding checks each file against its recorded sha256 first (it reads the whole file), so
        it runs as a job beside the queue; the bytes go into the project at the next save. Linking
        an embedded dataset writes it back to where it was linked from.
        """
        from chisurf.core.project import links

        # The session's own dataset objects (as Save reads them), not the rows' copies.
        targets = [d for d in map(self._live_dataset, uids) if d is not None and hasattr(d, "link")]
        if not targets:
            self.status = tr("Select linked datasets first.")
            return False
        project_path = self.project_path()
        label = tr("Embedding in the project…") if embed else tr("Writing back to the files…")

        def build() -> list[str]:
            problems: list[str] = []
            for dataset in targets:
                try:
                    if embed:
                        directory = project_path.parent if project_path else None
                        dataset.link = links.embed(dataset.link, directory)
                    elif links.is_embedded(dataset.link):
                        if project_path is None or not dataset.link.get("object"):
                            # Not saved since it was embedded: the file it came from is still read.
                            dataset.link = {
                                k: v for k, v in dataset.link.items() if k != "embedded"
                            }
                        else:
                            dataset.link = links.unembed(dataset.link, project_path)
                            dataset.address = links.resolve(
                                dataset.link, project_path.parent
                            ).address
                except Exception as exc:  # noqa: BLE001 - reported per dataset
                    problems.append(f"{getattr(dataset, 'name', '')}: {exc}")
            return problems

        job = _Job(label, None, BackgroundBuild(wake=self.request_frame), None)
        self._link_jobs.append(job)
        job.build.start({"build": build}, name="chisurf-shell-links")
        self.status = label
        return True

    def _poll_link_jobs(self) -> None:
        for job in list(self._link_jobs):
            results = job.build.collect()
            if results is None:
                continue
            self._link_jobs.remove(job)
            problems, error = results.get("build", (None, None))
            if error is not None or problems:
                self.status = tr("{label} failed: {error}").format(
                    label=job.label.rstrip("…"),
                    error=plain_message(error or "; ".join(problems)),
                )
            else:
                self.status = tr("{label} done; save the project to keep it.").format(
                    label=job.label.rstrip("…")
                )
            self.refresh()

    # -- MMFDB link targets (mmfdb://artifact/<id>) ---------------------------------- #
    def remote_datasets(self, statuses: tuple[str, ...] | None = None) -> list:
        """The session's linked datasets whose data is an MMFDB object (or falls back to one)."""
        from chisurf.core.project.remote_links import is_remote

        return [
            d
            for d in self.linked_datasets()
            if is_remote(d.link) and (statuses is None or getattr(d, "link_status", "") in statuses)
        ]

    def prefetch_links(self, datasets: list | None = None) -> bool:
        """Fetch the MMFDB objects of *datasets* (default: every remote link not fetched yet) into
        the local link cache, in the background, with progress on the status line.

        On the desktop the fetch runs beside the job queue with the user's MMFDB session; in the
        browser it is awaited on the page's event loop (it cannot block there). A link whose server
        has no session is marked *sign-in needed*; right-click it to sign in and fetch again.
        """
        from chisurf.core.project import remote_links

        targets = (
            datasets
            if datasets is not None
            else self.remote_datasets((remote_links.FETCHING, remote_links.SIGN_IN))
        )
        links = [d.link for d in targets if remote_links.is_remote(d.link)]
        if not links:
            return False
        label = tr("Fetching {n} linked object(s) from MMFDB…").format(n=len(links))
        self.status = label
        try:
            from mmfdb.links import is_web
        except ImportError:
            self.status = tr("MMFDB is not available: linked objects cannot be fetched.")
            return False
        if is_web():
            import asyncio

            future = asyncio.ensure_future(remote_links.prefetch_async(links))
            future.add_done_callback(lambda done: self._fetched(targets, done.result()))
            return True
        progress = {"done": 0, "total": len(links)}
        wake = self.request_frame

        def build() -> dict:
            def advance(done: int, total: int) -> None:
                progress["done"], progress["total"] = done, total
                wake()

            return remote_links.prefetch(links, progress=advance)

        job = _Job(label, None, BackgroundBuild(wake=self.request_frame), None)
        self._fetch_jobs.append((job, progress))
        job.build.start({"build": build}, name="chisurf-shell-fetch")
        self._fetch_targets = list(targets)
        return True

    def _poll_fetch_jobs(self) -> None:
        for item in list(self._fetch_jobs):
            job, progress = item
            results = job.build.collect()
            if results is None:
                self.status = tr("{label} {done}/{total}").format(
                    label=job.label.rstrip("…"), done=progress["done"], total=progress["total"]
                )
                continue
            self._fetch_jobs.remove(item)
            outcome, error = results.get("build", ({}, None))
            if error is not None:
                self.status = tr("{label} failed: {error}").format(
                    label=job.label.rstrip("…"), error=plain_message(error)
                )
                continue
            self._fetched(getattr(self, "_fetch_targets", []), outcome or {})

    def _fetched(self, targets: list, outcome: dict) -> None:
        """A fetch finished: check the fetched datasets' links again and say what is left."""
        from chisurf.core.project import remote_links

        for dataset in targets:
            if hasattr(dataset, "recheck"):
                dataset.recheck()
        sign_in = sorted({r for s, r in outcome.values() if s == remote_links.SIGN_IN})
        failed = [r for s, r in outcome.values() if s == "missing"]
        fetched = sum(1 for s, _r in outcome.values() if s == "ok")
        parts = [tr("Fetched {n} linked object(s).").format(n=fetched)] if fetched else []
        if sign_in:
            parts.append(
                tr("{servers} -- right-click the dataset: Sign in to MMFDB…").format(
                    servers="; ".join(s[:1].upper() + s[1:] for s in sign_in)
                )
            )
        if failed:
            parts.append(tr("Not fetched: {why}").format(why="; ".join(failed)))
        self.status = " ".join(parts)
        if sys.platform == "emscripten":  # the page keeps the cache in IndexedDB: write it through
            from chisurf.web import persist_link_cache

            persist_link_cache()
        self.refresh()

    def _selected_remote(self, status: str) -> list:
        selected = {
            str(r.get("uid"))
            for r in getattr(self.datasets, "selection", [])
            if isinstance(r, dict)
        }
        return [
            d
            for d in self.remote_datasets((status,))
            if not selected or str(getattr(d, "unique_identifier", "")) in selected
        ]

    def can_sign_in(self) -> bool:
        """Whether a remote link waits for a sign-in."""
        from chisurf.core.project.remote_links import SIGN_IN

        return bool(self.remote_datasets((SIGN_IN,)))

    def sign_in(self) -> bool:
        """Open the MMFDB sign-in (Switch User); fetch the waiting links again once it closes."""
        from chisurf.core.project.remote_links import SIGN_IN

        waiting = self._selected_remote(SIGN_IN) or self.remote_datasets((SIGN_IN,))
        shell = self.shell
        if "switch_user" not in getattr(shell, "by_id", {}):
            self.status = tr("The MMFDB sign-in (Switch User) is not available here.")
            return False
        shell.open_plugin("switch_user")
        self._retry_after_sign_in = list(waiting)
        self.status = tr("Sign in, then choose Fetch again (or close the sign-in window).")
        return True

    def can_fetch_again(self) -> bool:
        """Whether a remote link is not fetched (yet)."""
        from chisurf.core.project import remote_links

        return bool(self.remote_datasets((remote_links.FETCHING, remote_links.SIGN_IN, "missing")))

    def fetch_again(self) -> bool:
        """Fetch the selected (or all unfetched) remote links again: after a sign-in or a fix."""
        from chisurf.core.project import remote_links

        statuses = (remote_links.FETCHING, remote_links.SIGN_IN, "missing")
        targets = [d for s in statuses for d in self._selected_remote(s)] or self.remote_datasets(
            statuses
        )
        return self.prefetch_links(targets)

    def add_from_mmfdb(self) -> bool:
        """Pick an MMFDB artifact and add it as a LINKED dataset (``mmfdb://artifact/<id>``).

        Photon streams and images are linked, never downloaded into a loose file: the project
        records the URI, size and sha256 (the artifact's metadata) and the object is fetched into
        the local link cache. Other kinds go through the Read data panel as before.
        """
        from chisurf.emtk.dataset_picker import DatasetPicker as DatabasePicker

        picker = DatabasePicker(on_selected=self.link_selection)
        picker.open()
        self.model_dialog = picker
        self.request_frame()
        return True

    def link_selection(self, selection: Any) -> bool:
        """Add the picked MMFDB artifact *selection* as a linked dataset, then fetch it."""
        from chisurf.core.data import LinkedDataset, PhotonStreamDataset
        from chisurf.core.project.remote_links import link_for
        from chisurf.plugins.core.formats.classify import classify

        meta = dict(getattr(selection, "metadata", {}) or {})
        name = str(getattr(selection, "label", "") or meta.get("original_filename") or "")
        kind = classify(name) if name else ""
        if kind not in ("photons", "image"):
            self.status = tr(
                "{name} is not a photon stream or an image; read it with the Read data panel."
            ).format(name=name or selection.artifact_id)
            return False
        sha = str(meta.get("checksum") or meta.get("content_sha256") or "")
        size = meta.get("size_bytes")
        uri = f"mmfdb://artifact/{selection.artifact_id}"
        try:
            if size is None:
                raise ValueError("no size recorded")
            link = link_for(uri, size=int(size), sha256=sha, name=name)
        except Exception:  # noqa: BLE001 - no size/hash recorded for the artifact
            self.status = tr(
                "{name}: the database records no size and checksum for it, so it cannot be linked."
            ).format(name=name)
            return False
        if kind == "photons":
            dataset: LinkedDataset = PhotonStreamDataset(uri, link=link, name=name)
        else:
            dataset = LinkedDataset(uri, data_kind=kind, link=link, name=name)
        dataset.link_status, dataset.link_problem = "fetching", f"fetching {uri}…"
        api = self.session.api if self.session is not None else None
        if api is None:
            return False

        def add() -> Any:
            return api.load_dataset(dataset=dataset)

        def after(_result: Any) -> None:
            self.prefetch_links()

        return self._start(tr("Linking {name}…").format(name=name), add, after)

    def import_paths(self, entries: list[tuple[str, str]]) -> bool:
        """Link photon files, containers' photon streams and burst runs, and images into the workspace.

        The expensive part -- hashing each file once (its link) and reading a photon stream's header
        and channels -- runs as an import of its own, beside the shell's job queue, with its progress
        on the status line, so a multi-gigabyte file holds up nothing else. Only adding the finished
        datasets to the session goes through the queue (one API call at a time), through the API seam.
        """
        if self.session is None or not entries:
            return False
        names = ", ".join(Path(path).name for _kind, path in entries[:3])
        more = "…" if len(entries) > 3 else ""
        embed = self.import_mode == "embed"
        label = (tr("Embedding {names}{more}") if embed else tr("Linking {names}{more}")).format(
            names=names, more=more
        )
        progress: dict[str, Any] = {"name": "", "done": 0, "total": 0, "shown": 0.0}
        wake = self.request_frame

        def build() -> tuple[list, list[str]]:
            from chisurf.core.data import LinkedDataset, PhotonStreamDataset
            from chisurf.core.experiments.linked import BurstRunReader, reader_for_kind
            from chisurf.core.project.links import add_link
            from chisurf.plugins.core.formats.address import container_of, split_address
            from chisurf.plugins.core.formats.classify import container_entries

            items: list[tuple[str, str]] = []
            problems: list[str] = []
            for kind, path in entries:
                try:
                    items.extend(container_entries(path) if kind == "container" else [(kind, path)])
                except Exception as exc:  # noqa: BLE001 - reported per file
                    problems.append(f"{Path(path).name}: {exc}")
            sizes = {}
            for _kind, address in items:
                box = container_of(address)
                if box is not None and box.is_file():
                    sizes[str(box)] = box.stat().st_size
            progress["total"] = sum(sizes.values()) or 1
            datasets: list[LinkedDataset] = []
            base = 0
            hashed: dict[str, dict] = {}
            streams: dict[str, Any] = {}  # container -> its (first) photon dataset
            for kind, address in items:
                progress["name"] = Path(address).name
                container = str(container_of(address) or "")

                def advance(done: int, base: int = base) -> None:
                    progress["done"] = base + done
                    if (progress["done"] - progress["shown"]) / progress["total"] > 0.01:
                        progress["shown"] = progress["done"]
                        wake()

                try:
                    if container in hashed:
                        # Another stream of a container already hashed: the same file, once.
                        link = {**hashed[container], "member": split_address(address)[1] or ""}
                    else:
                        link = add_link(address, progress=advance)
                        hashed[container] = link
                        base += sizes.get(container, 0)
                    if embed:
                        # Hashed just now: stored in the project at the next save.
                        link = {**link, "embedded": True}
                    # Read by the experiment that reads the kind (chisurf.core.experiments.linked),
                    # so the dataset carries its experiment like any other.
                    reader = reader_for_kind(kind)
                    if isinstance(reader, BurstRunReader):
                        # A burst run is a result of its container's photon stream: its child.
                        parent = streams.get(container)
                        dataset = reader.make_dataset(
                            address,
                            link=link,
                            result_of=str(parent.unique_identifier) if parent else "",
                        )
                        dataset.data_reader = reader
                    elif reader is not None:
                        dataset = reader.make_dataset(address, link=link)
                        dataset.data_reader = reader
                    elif kind == "photons":
                        dataset = PhotonStreamDataset.from_address(address, link=link)
                    else:
                        dataset = LinkedDataset(address, data_kind=kind, link=link)
                    if kind == "photons":
                        streams.setdefault(container, dataset)
                    datasets.append(dataset)
                except Exception as exc:  # noqa: BLE001 - reported per file, the rest still go in
                    problems.append(f"{Path(address).name}: {exc}")
            return datasets, problems

        job = _Job(label, None, BackgroundBuild(wake=self.request_frame), None)
        self._imports.append((job, progress))
        job.build.start({"build": build}, name="chisurf-shell-import")
        self.status = label
        return True

    def _poll_imports(self) -> None:
        """Show the running imports' progress; hand finished ones to the queue to be added."""
        for item in list(self._imports):
            job, progress = item
            results = job.build.collect()
            if results is None:
                if progress["total"]:
                    percent = 100.0 * progress["done"] / progress["total"]
                    self.status = tr("{label}: {name} {percent:.0f} %").format(
                        label=job.label.rstrip("…"), name=progress["name"], percent=percent
                    )
                continue
            self._imports.remove(item)
            (datasets, problems), error = results.get("build", ((None, None), None))
            if error is not None:
                self._report_failure(job.label, error)
                _log.error("%s failed: %s", job.label, error)
                continue
            if problems and not datasets:
                self._report_failure(job.label, "; ".join(problems))
                continue
            api = self.session.api if self.session is not None else None
            if api is None:
                continue

            def add(datasets=datasets) -> dict:
                for dataset in datasets:
                    result = api.load_dataset(dataset=dataset)
                    if isinstance(result, dict) and result.get("ok") is False:
                        return result
                return _group_dropped(api, datasets)

            def after(_result: Any, problems=problems) -> None:
                if problems:
                    self.status = tr("Added {n}; not added: {problems}").format(
                        n=len(datasets), problems="; ".join(problems)
                    )

            self._start(job.label, add, after)

    # -- fit windows --------------------------------------------------------------- #
    def _retitle(self, uid: str, title: str) -> None:
        """Give fit *uid*'s window *title* (a second fit of the same name was added or removed)."""
        window = self.windows.get(uid)
        if window is None:
            return
        dock = self.shell.workspace_docks.window(window.key)
        if dock is not None and dock.title != title:
            dock.title = dock.tooltip = window.title = title

    def open_window(self, uid: str, title: str) -> Any:
        """Open (or bring forward) the window of fit *uid*."""
        from chisurf.emtk.fit_window import FitWindow

        if uid in self.windows:
            self.shell.docks.show("workspace")
            self.shell.docks.focus("workspace")
            self.shell.workspace_docks.show(self.windows[uid].key)
            self.shell.workspace_docks.focus(self.windows[uid].key)
            return self.windows[uid]
        fit = self.session.presentation_fit(uid) if self.session is not None else None
        if fit is None:
            return None
        window = FitWindow(uid, fit, title, request_frame=self.request_frame)
        self.windows[uid] = window
        tabbed = self._workspace_is_tabbed()
        self.shell.workspace_docks.add_window(
            window.key,
            title,
            lambda box, u=uid: self._draw_window(u, box),
            # A window inside the workspace, at the next cascade place (the Qt MDI's new
            # subwindow); a tab only while the user keeps the workspace's fits tabbed.
            dock="center" if tabbed else None,
            box=None if tabbed else self._next_workspace_box(),
            scrollable=False,
            padding=0.0,
            min_size=(240.0, 160.0),
            tooltip=title,
            core=True,
            # A fit window is a document of the workspace: it lives there and nowhere else.
            workspace=True,
            title_buttons=[
                (
                    "?",
                    lambda u=uid: self.open_window_help(u),
                    lambda: tr("What this plot shows, and the theory of the model."),
                ),
                (
                    lambda u=uid: (
                        tr("Plots")
                        if self.windows.get(u) and self.windows[u].code_shown()
                        else tr("Code")
                    ),
                    lambda u=uid: self.toggle_code(u),
                    lambda: tr(
                        "Show the model's source and view.json, editable; or the plots again."
                    ),
                ),
            ],
        )
        self.shell.docks.show("workspace")
        self.shell.docks.focus("workspace")
        self.shell.workspace_docks.focus(window.key)
        return window

    def _workspace_is_tabbed(self) -> bool:
        """Whether the workspace shows its fits as tabs (*Tabbed*): every open fit window is
        docked there. With none open, or any floating, a new fit is a window."""
        docks = self.shell.workspace_docks
        keys = [w.key for w in self.windows.values() if docks.window(w.key) is not None]
        keys = [k for k in keys if docks.window(k).visible]
        return bool(keys) and all(docks.region_of(k) is not None for k in keys)

    def _next_workspace_box(self) -> tuple[float, float, float, float]:
        """The next cascade place in the workspace: a title bar below and right of the last floating
        window (as *Cascade* lays them out, wrapping when it runs out of room), 60 % of the
        workspace or :data:`WINDOW_W` x :data:`WINDOW_H`, whichever is larger."""
        docks = self.shell.workspace_docks
        bx, by, bw, bh = docks.floating_bounds()
        if bw <= 1.0 or bh <= 1.0:  # not laid out yet: the window's last-known box
            window_w, window_h = self.shell.window_size
            bx, by, bw, bh = 0.0, 0.0, float(window_w), float(window_h)
        step = docks._title_h + 8.0
        # Large enough for the plots' axes and the tabs to be read whole, where the workspace has
        # that room; never so large that it hides the workspace.
        w = max(bw * 0.6, min(WINDOW_W, bw * 0.9), 240.0)
        h = max(bh * 0.6, min(WINDOW_H, bh * 0.9), 160.0)
        floating = [
            k
            for k in docks.workspace_children()
            if k in docks.z and docks.window(k).visible and not docks.window(k).minimized
        ]
        # Across and down each wrap on their own, so the places repeat late in a flat workspace.
        across = max(int((bw - w) // step), 0) + 1
        down = max(int((bh - h) // step), 0) + 1
        n = len(floating)
        return (bx + step * (n % across), by + step * (n % down), w, h)

    def show_fit(self, uid: str) -> None:
        """Make *uid* the current fit and bring its window forward (reopening a closed one)."""
        self.current_uid = uid
        self._dirty.add("current")
        row = next((r for r in self.datasets.fits if r["uid"] == uid), None)
        window = self.open_window(uid, row["label"] if row else uid)
        if window is not None:
            self.shell.docks.show("workspace")
            self.shell.docks.focus("workspace")
            self.shell.workspace_docks.show(window.key)
            self.shell.workspace_docks.focus(window.key)
        self.request_frame()

    def close_window(self, uid: str) -> None:
        window = self.windows.pop(uid, None)
        if window is None:
            return
        window.close()
        self.shell.workspace_docks.remove_window(window.key)

    def closed_by_user(self) -> None:
        """A fit window closed with its ``×`` only closes the window; the fit stays in the session."""
        for uid, window in list(self.windows.items()):
            dock = self.shell.workspace_docks.window(window.key)
            if dock is not None and not dock.visible:
                self.close_window(uid)

    def focused_window(self) -> None:
        """The fit window the user last worked in becomes the current fit.

        That is the window pressed in (any tile, floating or tabbed) or named by ``focus``, and the
        tab on top of the centre when it changes; each is acted on once, when it changes, so the
        Datasets panel's own choice of a fit is not undone by the window that was focused before.
        """
        docks = self.shell.workspace_docks
        seen = (docks.focused, docks.active_tab("center"))
        before = self._seen_focus
        self._seen_focus = seen
        for index, key in enumerate(seen):
            if key is None or key == before[index]:
                continue
            for uid, window in self.windows.items():
                if window.key == key and uid != self.current_uid:
                    self.current_uid = uid
                    self._dirty.add("current")

    def current_window(self) -> Any:
        return self.windows.get(self.current_uid)

    # -- reader settings ----------------------------------------------------------- #
    def reader_settings_app(self, reader: Any) -> Any:
        """The reader's native settings app, or ``None`` when its settings have no native form."""
        if reader is None:
            return None
        key = id(reader)
        if key in self._reader_apps:
            return self._reader_apps[key]
        if key in self._reader_errors:
            return None
        try:
            from chisurf.emtk.reader_settings import reader_settings_app

            api = self.session.api if self.session is not None else None
            app = reader_settings_app(reader, context=api)
        except Exception as exc:  # noqa: BLE001 - shown as a note, the reader's defaults are used
            self._reader_errors[key] = str(exc)
            return None
        app.set_frame_request_callback(self.request_frame)
        # A form with its own file list (the PDA reader's) reads it through the dock, as + Data does.
        app.load_files = lambda filename, r=reader: self.load(r, filename)
        self._reader_apps[key] = app
        return app

    def reader_settings_error(self, reader: Any) -> str:
        if reader is None:
            return ""
        self.reader_settings_app(reader)
        error = self._reader_errors.get(id(reader))
        if not error:
            return ""
        return tr(
            "{name}: its settings have no native form yet ({error}); its defaults are used."
        ).format(name=reader.name, error=error)

    # -- file dialog ------------------------------------------------------------- #
    def open_file_dialog(
        self,
        title: str = "",
        mode: str = "open",
        directory: str | None = None,
        done: Callable[[Any], object] | None = None,
        filename: str = "",
        multiselect: bool = False,
    ) -> None:
        """Open a file dialog over the shell; *done* gets the chosen path (default: the file to read).

        With *multiselect* several files can be chosen and *done* gets the list of their paths.
        """
        from emtk.dialog_window import DialogWindow
        from emtk.file_dialog import FileDialog

        title = title or tr("Read data")
        if directory is None and self.read.path:
            directory = str(Path(self.read.path).expanduser().parent)
        self.file_dialog = FileDialog(
            title, mode=mode, directory=directory, filename=filename, multiselect=multiselect
        )
        self._file_window = DialogWindow(title, size=(760, 540))
        self._file_done = done
        self._file_many = multiselect
        self.request_frame()

    def ask_sampling_folder(self) -> None:
        """*Sample*: ask for the folder the chains, diagnostics and project go to, then start."""
        if not self.current_uid:
            return
        self.open_file_dialog(
            tr("Select the folder for the sampling results"),
            mode="folder",
            done=self.start_sampling,
        )

    def open_settings(self) -> None:
        """⚙: the sampling and fitting settings, written to the user settings on OK."""
        from chisurf.emtk.fit_controls import SettingsDialog

        self.settings_dialog = SettingsDialog(on_close=self._settings_closed)
        self.request_frame()

    def _settings_closed(self, written: bool | None) -> None:
        self.settings_dialog = None
        if written is True:
            self.status = tr("Sampling and fitting settings saved.")
        elif written is False:
            self.status = tr(
                "The settings apply to this session but could not be written to your settings file."
            )

    def open_dataset_picker(self) -> None:
        """``…``: pick another dataset for the current fit."""
        from chisurf.emtk.fit_controls import DatasetPicker

        rows = [r for r in self.datasets.datasets if r["experiment"] != "Global"]
        anchor = self.shell.item_rects.get("analysis.select_dataset")
        self.dataset_picker = DatasetPicker(rows, anchor, on_pick=self.attach_dataset)
        self.request_frame()

    def attach_dataset(self, row: dict | None) -> bool:
        """Attach the dataset *row* to the current fit (``fit.set_dataset``)."""
        self.dataset_picker = None
        uid, api = self.current_uid, self.session.api if self.session is not None else None
        if not row or not uid or api is None:
            return False
        dataset = str(row.get("uid", ""))

        def change() -> Any:
            return api.set_fit_dataset(dataset, fit_uid=uid)

        self._dirty |= {"windows"}
        return self._then_update(tr("Attaching {name}…").format(name=row.get("name", "")), change)

    def window_at(self, x: float, y: float) -> str:
        """The uid of the fit window drawn under (x, y), ``""`` if none."""
        for uid, window in self.windows.items():
            box = window.box
            dock = self.shell.workspace_docks.window(window.key)
            if box is None or dock is None or not self.shell.workspace_docks.is_shown(window.key):
                continue
            bx, by, bw, bh = box
            if bx <= x <= bx + bw and by - 30.0 <= y <= by + bh:
                return uid
        return ""

    def dataset_dragged(self, row: dict | None, x: float, y: float, dropped: bool) -> None:
        """Follow a dataset dragged out of the Datasets table; on a fit window's drop, attach it."""
        if not dropped:
            self.dragged = (row, x, y) if row else None
            self.request_frame()
            return
        self.dragged = None
        uid = self.window_at(x, y)
        if row and not uid and row.get("experiment") != "Global":
            self._feed_dragged(row, x, y)
            return
        if not row or not uid or row.get("experiment") == "Global":
            return
        self.show_fit(uid)
        self.current_uid = uid
        self.attach_dataset(row)

    def _feed_dragged(self, row: dict, x: float, y: float) -> None:
        """Rows dropped on a tool (not a fit window): the tool takes them from the workspace."""
        tool = getattr(self.shell, "tool_at", lambda *_: None)(x, y)
        if not tool or not hasattr(self.shell, "feed_from_workspace"):
            return
        self.shell.feed_from_workspace(tool, self.datasets._feed_rows(row))

    def _drag_target(self, row: dict, x: float, y: float) -> str:
        """What a drop at (x, y) would do, said beside the pointer: a fit, a tool, or nothing."""
        target = self.window_at(x, y)
        name = str(row.get("name", ""))
        if target:
            return tr("{name} → {fit}").format(name=name, fit=self.windows[target].title)
        tool = getattr(self.shell, "tool_at", lambda *_: None)(x, y)
        if not tool:
            return name
        label = (
            tr(self.shell.by_id[tool].label) if tool in getattr(self.shell, "by_id", {}) else tool
        )
        offered = {pid for pid, _ in self.shell.tools_for_rows(self.datasets._feed_rows(row))}
        if tool in offered:
            return tr("{name} → {tool}").format(name=name, tool=label)
        return tr("{name}: not accepted by {tool}").format(name=name, tool=label)

    def _draw_drag(self) -> None:
        """The dragged dataset's name under the pointer, and the fit it would go to."""
        if self.dragged is None:
            return
        row, x, y = self.dragged
        text = self._drag_target(row, x, y)
        draw = im.get_foreground_draw_list()
        w, h = im.calc_text_size(text)[:2]
        style = im.get_style()
        # Beside the pointer, kept inside the window.
        right = float(im.get_main_viewport().size[0])
        x = max(0.0, min(x + 12.0, right - w - 12.0)) - 12.0
        draw.add_rect_filled(
            (x + 12, y + 8), (x + 20 + w, y + 12 + h), style.color(im.Col.POPUP_BG)
        )
        draw.add_rect((x + 12, y + 8), (x + 20 + w, y + 12 + h), style.color(im.Col.BORDER))
        draw.add_text((x + 16, y + 10), style.color(im.Col.TEXT), text)

    @property
    def modal_open(self) -> bool:
        """Whether a dialog over the shell takes the input (file dialog, settings)."""
        return (
            self.file_dialog is not None
            or self.settings_dialog is not None
            or self.sample_dialog is not None
            or self.model_dialog is not None
            or self.editor.modal_open()
            or (self.help_menu is not None and self.help_menu.open)
        )

    def draw_file_dialog(self, box) -> None:
        """The open dialogs over the whole shell (drawn last, on top)."""
        self._draw_drag()
        if self.dataset_picker is not None:
            self.dataset_picker.draw()
        if self.settings_dialog is not None:
            self.settings_dialog.draw(box)
        if self.sample_dialog is not None:
            self.sample_dialog.draw(box)
        self.editor.draw_dialogs(box)
        if self.help_menu is not None:
            self.help_menu.draw(box)
            if not self.help_menu.open:
                self.help_menu = None
        if self.model_dialog is not None:
            self.model_dialog.render(box)
            if not self.model_dialog.is_open:
                self.model_dialog = None
        if self.file_dialog is None:
            return
        window = self._file_window
        from chisurf.emtk.shell_session import escape_pressed

        closed = window.begin(box) or escape_pressed()
        paths = self.file_dialog.draw()
        window.end()
        if closed or paths is False:
            self.file_dialog = None
            self._file_done = None
        elif paths:
            self.file_dialog = None
            done, self._file_done = self._file_done, None
            if done is not None:
                done([str(path) for path in paths] if self._file_many else str(paths[0]))
            else:
                self.read.path = str(paths[0])
                self.ask_sample(self.read.reader())

    def ask_sample(self, reader: Any) -> bool:
        """After a file is chosen: which MMFDB sample it is of, for a reader that records one."""
        if reader is None or not getattr(reader, "asks_sample", False):
            return False
        from chisurf.emtk.sample_picker import SamplePickerDialog

        def closed(_sample_id: str | None) -> None:
            self.sample_dialog = None
            self.request_frame()

        self.sample_dialog = SamplePickerDialog(
            reader, client=self.sample_client, on_close=closed, wake=self.request_frame
        )
        self.request_frame()
        return True

    # -- drawing --------------------------------------------------------------- #
    def _form(self, name: str, model: Any, prefix: str) -> None:
        form = self.forms[name]
        draw_form(self.specs[name], model, form, titles=True)
        for key, rect in form.rects.items():
            self.shell.item_rects[f"{prefix}.{key}"] = rect

    def _failure_line(self) -> None:
        """What went wrong, whole (wrapped), in the first of these docks a frame draws.

        Every other message is on the window's status bar alone: a line under each dock that says
        the same took their rows.
        """
        frame = im.get_frame_count()
        if not self.failure or self.status != self.failure or self._failure_drawn == frame:
            return
        self._failure_drawn = frame
        im.separator()
        im.push_style_color(im.Col.TEXT, _style.TEXT_DANGER)
        im.text_wrapped(self.status)
        im.pop_style_color()
        self.shell.item_rects["data.status"] = im.get_item_rect()
        pages = pages_for_message(self.status)
        if pages:
            im.same_line()
            if im.small_button("?##status help"):
                from chisurf.emtk.doc_links import open_link

                open_link(pages[0].link)
            self.shell.item_rects["data.status_help"] = im.get_item_rect()
            im.set_item_tooltip(tr("What this message means and what to do about it."))

    def _draw_read(self, box) -> None:
        self._form("read_data", self.read, "read")
        app = self.reader_settings_app(self.read.reader()) if self.session is not None else None
        if app is not None:
            im.separator_text(tr("File parameters"))
            x, y = im.get_cursor_screen_pos()
            w, _ = im.get_content_region_avail()
            # What the dock has left after the status line under it (measured, not a guessed number of
            # pixels), but never less than a form can be used in: a small window used to leave the reader
            # form one pixel, and its controls were unreachable. The dock scrolls instead -- but the floor
            # is never taller than the dock's own view: a form that overhangs the dock (a short window,
            # 800 x 600) can never be seen whole, its lower half lies under the next dock, and its last
            # control is reached only by trading the dock's scroll against the form's.
            floor = min(MIN_READER_FORM_H, float(box[3]))
            room = im.stretch_height(f"reader.{id(app)}", minimum=floor)
            self.shell.host_child(READ_KEY, f"reader.{id(app)}", app, (x, y, float(w), room))
            im.dummy((float(w), room))
        self._failure_line()

    def _draw_datasets(self, box) -> None:
        self._form("datasets", self.datasets, "datasets")
        self._share_lists(box)
        self._failure_line()

    def _share_lists(self, box) -> None:
        """Tell the datasets model how high its two tables would be with all rows and one to spare,
        and the height the dock (*box*) has for them."""
        state = self.forms["datasets"]
        names = ("dataset_rows", "fit_rows")
        tables = [state.tables[name] for name in names if name in state.tables]
        if len(tables) == 2 and tables[0].fill.tail is not None:
            line = im.get_text_line_height()
            need = [max(t.control.natural_height(line) + line, t.min_height) for t in tables]
            top = float(state.rects[names[0]][1]) + im.get_scroll_y()
            room = float(box[1]) + float(box[3]) - top - tables[0].fill.tail
            self.datasets.share_by_rows(*need, room)

    def _draw_analysis(self, box) -> None:
        self._form("analysis", self.analysis, "analysis")
        self.editor.draw(self.shell.item_rects)
        self._failure_line()

    def _draw_plot(self, box) -> None:
        window = self.current_window()
        page = window.current_page() if window is not None else None
        if page is None:
            im.text_disabled(tr("No plot selected."))
            return
        has = getattr(page, "has_settings", None)
        if not callable(has) or not has():
            im.text_disabled(tr("{name}: this page has no settings.").format(name=page.name))
            return
        try:
            page.draw_settings()
        except Exception as exc:  # noqa: BLE001 - a broken form must not take the dock down
            _log.exception("drawing the settings of %s failed", page.name)
            im.text_colored(
                _style.TEXT_DANGER,
                tr("{name}: settings failed ({error}).").format(name=page.name, error=exc),
            )

    def _draw_window(self, uid: str, box) -> None:
        window = self.windows.get(uid)
        if window is None:
            return
        x, y, w, h = (float(v) for v in box)
        docks = self.shell.workspace_docks
        win = docks.window(window.key)
        if win is not None and win.title_button_rects:
            self.shell.item_rects[f"{window.key}.help"] = win.title_button_rects.get(0)
            self.shell.item_rects[f"{window.key}.code"] = win.title_button_rects.get(1)
        window.box = (x, y, max(1.0, w), max(1.0, h))
        self.shell.host_child(window.key, window.key, window.app, window.box)

    def toggle_code(self, uid: str) -> bool:
        """*Code* / *Plots* of a fit window: the model's files are asked of the server first."""
        window = self.windows.get(uid)
        if window is None or self.session is None:
            return False
        if window.code_shown():
            window.show_code(False)
            return True
        api = self.session.api

        def after(files: Any) -> None:
            if isinstance(files, dict) and files.get("files"):
                window.show_code(
                    True, files, on_apply=lambda path, text: self.apply_code(uid, path, text)
                )
            else:
                self.status = tr("The model's source could not be found.")

        return self._start(
            tr("Opening the model's code…"), lambda: api.model_code_files(fit_uid=uid), after
        )

    def apply_code(self, uid: str, path: str, text: str) -> str:
        """Save and apply an edit made on a window's Code face (``model.code.apply``)."""
        window = self.windows.get(uid)
        api = self.session.api if self.session is not None else None
        if window is None or api is None:
            return tr("No session.")

        def after(result: Any) -> None:
            if window.code_face is not None and isinstance(result, dict):
                window.code_face.status = str(result.get("message", ""))

        def call() -> Any:
            result = api.model_code_apply(path, text, fit_uid=uid)
            api.fit_update(fit_uid=uid)
            return result

        if not self._start(tr("Applying the model's code…"), call, after):
            return tr("Busy: {label}").format(label=self.job.label if self.job else "")
        return tr("Applying…")

    def close(self) -> None:
        """Close the windows, the reader settings and the session."""
        for uid in list(self.windows):
            self.close_window(uid)
        for app in self._reader_apps.values():
            try:
                app.close()
            except Exception:  # noqa: BLE001
                _log.exception("closing reader settings failed")
        self._reader_apps.clear()
        if self.job is not None:
            self.job.build.collect(wait=True)
            self.job = None
        if self._starting.busy:
            results = self._starting.collect(wait=True) or {}
            made, _error = results.get("session", (None, None))
            if made is not None and self.session is None:
                self.session = made
        if self.session is not None:
            self.session.close()
            self.session = None


__all__ = [
    "ANALYSIS_KEY",
    "AnalysisModel",
    "DATASETS_KEY",
    "DataDocks",
    "DatasetsModel",
    "PLOT_KEY",
    "READ_KEY",
    "ReadDataModel",
    "load_view",
]
