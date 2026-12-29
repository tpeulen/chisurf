"""A plugin takes its input from the Datasets workspace, never from a file dialog.

Data enters ChiSurf one way -- dropped on the window -- and lives in the workspace (and the
project). A plugin says what it takes in its manifest, on one of its ``accepts`` hand-off kinds::

    "accepts": [{
        "name": "tttr_trace", "receive": "...gui.app:receive_trace", "required": ["file"],
        "from_workspace": {"kinds": ["photons"], "key": "file"}
    }]

``from_workspace`` (:class:`WorkspaceInput`) names the data ``kinds`` (:mod:`chisurf.core.data_kinds`)
and/or ``experiments`` it takes, for images which ``representations`` (``photons``/``intensity``),
whether it takes ``many`` datasets at once, the payload ``key`` the chosen addresses go under, and
whether the shared detector setup comes along (``with_setup``). Everything else is generic:

* the shell feeds a plugin from the workspace -- *Open in…* on a row, or a row dragged onto the
  plugin (:meth:`chisurf.emtk.main_app.EmtkShellApp.feed_from_workspace`), through the existing
  hand-off and the plugin's own receive hook;
* the plugin's form shows a generated *Input* section listing the workspace rows it takes
  (:func:`input_section`, :class:`WorkspaceInputMixin`, :func:`with_workspace_input`);
* what the plugin writes goes back into the workspace with :func:`register_result`.

A payload value is an **address** (:mod:`chisurf.plugins.core.formats.address`): a linked dataset's file or
container member (``m000.pto/m000.spc``, ``m000.pto/<run>``), or ``@<uid>`` for a dataset that lives
only in the session (a decay read from a text file, a fitted curve). The receive hook resolves it
with :func:`resolve_dataset` / :func:`read_address`. This module imports no toolkit.
"""

from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from chisurf.core.plugin.handoff import HandoffRefused

_log = logging.getLogger(__name__)

__all__ = [
    "SESSION_PREFIX",
    "WorkspaceInput",
    "WorkspaceInputMixin",
    "address_of",
    "build_payload",
    "described",
    "input_section",
    "matches",
    "parse",
    "plugins_accepting",
    "read_address",
    "register_result",
    "resolve_dataset",
    "spec_for",
    "validate",
    "with_workspace_input",
    "workspace_rows",
]

#: The address of a dataset that lives only in the session: ``@<uid>`` (``project.cs.pto/@<uid>``
#: names the same dataset once the project is saved).
SESSION_PREFIX = "@"

_KEYS = {
    "kinds",
    "experiments",
    "representations",
    "many",
    "key",
    "with_setup",
    "defaults",
    "example",
}


@dataclass
class WorkspaceInput:
    """What a hand-off kind takes from the workspace (``accepts[].from_workspace``)."""

    #: Data kinds taken (``photons``, ``decay``, ``bursts``, ...); empty: any kind of the experiments.
    kinds: list[str] = field(default_factory=list)
    #: Experiment names taken (``TCSPC``, ``Single photon counting``, ...); empty: any.
    experiments: list[str] = field(default_factory=list)
    #: For images: ``photons`` and/or ``intensity``; empty: either.
    representations: list[str] = field(default_factory=list)
    #: Whether several datasets go in one payload (a list under :attr:`key`).
    many: bool = False
    #: The payload key the chosen address (or list of addresses) goes under.
    key: str = "address"
    #: Whether a detector/channel setup goes along: a workspace row of kind ``setup`` chosen beside
    #: the data travels as ``setup`` (its address).
    with_setup: bool = False
    #: Payload values filled in when the workspace does not provide them (a bin width, a window).
    defaults: dict = field(default_factory=dict)
    #: ``module:function`` that adds example data to the workspace and returns ``{"datasets": [uid],
    #: "note": what it holds}``; the Input section then has a *Load example* button.
    example: str = ""


def validate(raw: Any, prefix: str = "from_workspace") -> list[str]:
    """The problems of a raw ``from_workspace`` declaration (empty when it is well formed)."""
    from chisurf.core.data_kinds import KINDS

    if not isinstance(raw, dict):
        return [f"{prefix} must be an object"]
    errors = [f"{prefix}: unknown field {key!r}" for key in raw if key not in _KEYS]
    for name in ("kinds", "experiments", "representations"):
        value = raw.get(name, [])
        if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
            errors.append(f"{prefix}.{name} must be an array of strings")
    unknown = [k for k in raw.get("kinds", []) or [] if isinstance(k, str) and k not in KINDS]
    if unknown:
        errors.append(f"{prefix}.kinds names unknown kinds {unknown}")
    if not (raw.get("kinds") or raw.get("experiments")):
        errors.append(f"{prefix} must name kinds or experiments")
    bad = [r for r in raw.get("representations", []) or [] if r not in ("photons", "intensity")]
    if bad:
        errors.append(f"{prefix}.representations must be 'photons' or 'intensity', not {bad}")
    for name in ("many", "with_setup"):
        if name in raw and not isinstance(raw[name], bool):
            errors.append(f"{prefix}.{name} must be true or false")
    if "key" in raw and (not isinstance(raw["key"], str) or not raw["key"]):
        errors.append(f"{prefix}.key must be a non-empty string")
    if "example" in raw and not re.fullmatch(r"chisurf(\.\w+)+:\w+", str(raw["example"])):
        errors.append(f"{prefix}.example must be 'chisurf.<module>:<function>'")
    if "defaults" in raw and not isinstance(raw["defaults"], dict):
        errors.append(f"{prefix}.defaults must be an object")
    return errors


def parse(raw: Any) -> WorkspaceInput | None:
    """A :class:`WorkspaceInput` from a raw declaration (``None`` when there is none)."""
    if not isinstance(raw, dict):
        return None
    return WorkspaceInput(
        kinds=[str(k) for k in raw.get("kinds", []) or []],
        experiments=[str(e) for e in raw.get("experiments", []) or []],
        representations=[str(r) for r in raw.get("representations", []) or []],
        many=bool(raw.get("many", False)),
        key=str(raw.get("key") or "address"),
        with_setup=bool(raw.get("with_setup", False)),
        defaults=dict(raw.get("defaults") or {}),
        example=str(raw.get("example") or ""),
    )


# -- rows and addresses ---------------------------------------------------------------- #
def address_of(dto: dict) -> str:
    """The address a workspace row is handed to a plugin by.

    A linked dataset (photons, a burst run, an image, a setup: it has a ``link_status``) is its file
    or container member; any other dataset lives in the session and is ``@<uid>``.
    """
    if dto.get("address"):
        return str(dto["address"])
    if dto.get("link_status") is not None and dto.get("filename"):
        return str(dto["filename"])
    return f"{SESSION_PREFIX}{dto.get('uid', '')}"


def matches(spec: WorkspaceInput, dto: dict) -> bool:
    """Whether the workspace row *dto* is something *spec* takes."""
    kind = str(dto.get("kind") or "")
    if not kind:
        return False
    if spec.kinds and kind not in spec.kinds:
        return False
    if spec.experiments and str(dto.get("experiment") or "") not in spec.experiments:
        return False
    if spec.representations and kind == "image":
        if str(dto.get("representation") or "") not in spec.representations:
            return False
    return True


def _flatten(dtos: Iterable[dict]) -> list[dict]:
    """Datasets and the members of their groups, one row each (a group itself is not data)."""
    out: list[dict] = []
    for dto in dtos or ():
        members = dto.get("members") or []
        if len(members) > 1:
            out.extend(members)
        elif members and not dto.get("kind"):
            out.extend(members)
        else:
            out.append(dto)
    return out


def _api() -> Any:
    """The session's API (the shell's, when one runs), else a local one."""
    import chisurf as cs

    api = getattr(cs, "api", None)
    if api is None:
        from chisurf.core.api import ChiSurfAPI

        api = ChiSurfAPI(mode="local")
    return api


def _api_rows() -> list[dict]:
    try:
        return list(_api().list_datasets() or [])
    except Exception:  # noqa: BLE001 - no session yet: an empty workspace
        _log.debug("listing the workspace failed", exc_info=True)
        return []


def _unique_display_names(rows: list[dict]) -> list[dict]:
    """Distinguish duplicate labels without changing dataset names or addresses."""
    from collections import Counter, defaultdict

    names = Counter(row["name"] for row in rows)
    paths = defaultdict(list)
    for row in rows:
        address = row.get("address", "").replace("\\", "/")
        parents = address.rsplit("/", 1)[0].strip("/").split("/") if "/" in address else []
        paths[row["name"]].append(parents)
    used = {name for name, count in names.items() if count == 1}
    result = []
    for row in rows:
        name = row["name"]
        if names[name] > 1:
            address = row.get("address", "").replace("\\", "/")
            parents = address.rsplit("/", 1)[0].strip("/").split("/") if "/" in address else []
            candidate = name
            for depth in range(1, len(parents) + 1):
                candidate = "/".join(parents[-depth:] + [name])
                if (
                    candidate not in used
                    and sum(other[-depth:] == parents[-depth:] for other in paths[name]) == 1
                ):
                    break
            base, suffix = candidate, 2
            while candidate in used:
                candidate = f"{base} ({suffix})"
                suffix += 1
            name = candidate
        used.add(name)
        result.append({**row, "name": name})
    return result


def workspace_rows(
    spec: WorkspaceInput, dtos: Iterable[dict] | None = None, *, tree: bool = False
) -> list[dict]:
    """The workspace rows *spec* takes: ``uid``, ``name``, ``kind``, ``kind_label``,
    ``experiment``, ``source`` (file name), ``address`` and ``result_of``.

    With *tree*, a group of datasets (several files dropped together) is one row (``group``:
    its member count, no ``address``) and the members it holds that *spec* takes are its children
    (``parent``: the group's uid) -- shown folded, as in Datasets; without, the members are listed
    flat.
    """
    from chisurf.core.data_kinds import KINDS

    dtos = list(_api_rows() if dtos is None else dtos)
    if tree:
        out: list[dict] = []
        for dto in dtos:
            members = dto.get("members") or []
            if len(members) > 1:
                children = workspace_rows(spec, members)
                if children:
                    uid = str(dto.get("uid", ""))
                    out.append(
                        {
                            "uid": uid,
                            "name": str(dto.get("name", "")),
                            "kind": "",
                            "kind_label": f"🗂  {len(children)} × {children[0]['kind_label'].split('  ', 1)[-1]}",
                            "experiment": str(dto.get("experiment", "")),
                            "source": "",
                            "address": "",
                            "result_of": "",
                            "parent": "",
                            "group": len(children),
                        }
                    )
                    out.extend({**child, "parent": uid} for child in children)
            else:
                out.extend(workspace_rows(spec, [dto]))
        return out
    rows = []
    for dto in _flatten(dtos):
        if not (matches(spec, dto) or (spec.with_setup and dto.get("kind") == "setup")):
            continue
        address = address_of(dto)
        found = KINDS.get(str(dto.get("kind") or ""))
        label = f"{found.icon}  {found.label}" if found else ""
        if dto.get("representation"):
            label = f"{label} · {dto['representation']}"
        source = "" if address.startswith(SESSION_PREFIX) else address.replace("\\", "/")
        rows.append(
            {
                "uid": str(dto.get("uid", "")),
                "name": str(dto.get("name", "")),
                "kind": str(dto.get("kind", "")),
                "kind_label": label,
                "experiment": str(dto.get("experiment", "")),
                "source": source.rsplit("/", 1)[-1],
                "address": address,
                "result_of": str(dto.get("result_of", "") or ""),
            }
        )
    return rows


def build_payload(spec: WorkspaceInput, rows: list[dict]) -> dict[str, Any]:
    """The hand-off payload for *rows*: the data rows' address (or list of addresses) under
    :attr:`WorkspaceInput.key`, their uids under ``datasets``, a chosen setup row's address under
    ``setup`` (when the spec takes one), and the declared defaults for the rest."""
    setups = [
        r for r in rows if spec.with_setup and r.get("kind") == "setup" and not matches(spec, r)
    ]
    data = [r for r in rows if r not in setups]
    if not data and setups:
        raise HandoffRefused(
            "a setup alone is no data; select it and a measurement in Datasets, then drag both "
            "onto this tool or use Open in…"
        )
    if not data:
        raise HandoffRefused("no workspace data chosen")
    if len(data) > 1 and not spec.many:
        raise HandoffRefused("this tool takes one dataset at a time")
    if len(setups) > 1:
        raise HandoffRefused("choose one setup")
    addresses = [address_of(row) for row in data]
    payload: dict[str, Any] = dict(spec.defaults)
    payload[spec.key] = addresses if spec.many else addresses[0]
    payload["datasets"] = [str(row.get("uid", "")) for row in data]
    if setups:
        payload["setup"] = address_of(setups[0])
    return payload


def resolve_dataset(address: str) -> Any:
    """The session dataset named by *address* (``@<uid>``, or a linked dataset's address); ``None``
    when no dataset of the session has it."""
    from pathlib import Path

    from chisurf.core.api import dataset_objects
    from chisurf.core.data import DataGroup
    from chisurf.plugins.core.formats.address import container_of

    address = str(address)
    pool: list[Any] = []
    for dataset in dataset_objects():
        pool.append(dataset)
        if isinstance(dataset, DataGroup) or (
            hasattr(dataset, "__iter__") and not hasattr(dataset, "x")
        ):
            pool.extend(dataset)
    if address.startswith(SESSION_PREFIX):
        uid = address[len(SESSION_PREFIX) :]
        return next((d for d in pool if str(getattr(d, "unique_identifier", "")) == uid), None)

    # 1. Exact string match on address or filename
    for d in pool:
        d_addr: Any = str(getattr(d, "address", "") or "")
        d_fn = str(getattr(d, "filename", "") or "")
        if d_addr == address or d_fn == address:
            return d

    # 2. Path normalization match (.resolve() handles macOS /var -> /private/var and symlinks)
    try:
        target_p = Path(address).resolve()
        for d in pool:
            d_addr = getattr(d, "address", None) or getattr(d, "filename", None)
            if d_addr:
                try:
                    if Path(str(d_addr)).resolve() == target_p:
                        return d
                except Exception:
                    pass
    except Exception:
        pass

    # 3. Container and stem match (e.g. .pto container of a .ptu photon stream)
    try:
        cont = container_of(address)
        if cont is not None:
            cont_res = Path(cont).resolve()
            for d in pool:
                d_addr = getattr(d, "address", None) or getattr(d, "filename", None)
                if d_addr:
                    try:
                        d_cont = container_of(d_addr)
                        if d_cont is not None and Path(d_cont).resolve() == cont_res:
                            return d
                        # m.ptu and its m.pto: the same stem in the same folder. A file of
                        # the same name in another folder is another measurement.
                        d_path = Path(str(d_addr)).resolve()
                        if d_path.stem == cont_res.stem and d_path.parent == cont_res.parent:
                            return d
                    except Exception:
                        pass
    except Exception:
        pass

    return None


def read_address(address: str) -> str:
    """Where the data of *address* is read from: the address itself, or -- for a linked dataset
    the session holds -- its local read address (an MMFDB object's cached copy)."""
    from chisurf.plugins.core.formats.address import canonical_address

    dataset = resolve_dataset(address)
    read = getattr(dataset, "read_address", None)
    return canonical_address(read if read else address)


# -- which plugins take what ------------------------------------------------------------ #
def spec_for(
    manifest: dict | None, *, kind: str | None = None
) -> tuple[Any, WorkspaceInput] | None:
    """The first hand-off spec of *manifest* that takes workspace data (of *kind*, when given),
    with its parsed :class:`WorkspaceInput`."""
    from chisurf.core.plugin.handoff import specs_of

    for spec in specs_of(manifest):
        found = spec.from_workspace
        if found is None:
            continue
        if kind is None or not found.kinds or kind in found.kinds:
            return spec, found
    return None


def plugins_accepting(catalog: dict[str, dict], rows: list[dict]) -> list[tuple[str, Any]]:
    """``[(plugin_id, handoff_spec), ...]`` of the plugins that take every row of *rows*: data, and
    one setup beside it where the plugin takes one."""
    out: list[tuple[str, Any]] = []
    if not rows:
        return out
    from chisurf.core.plugin.handoff import specs_of

    for plugin_id, manifest in sorted(catalog.items()):
        for spec in specs_of(manifest):
            found = spec.from_workspace
            if found is None:
                continue
            data = [r for r in rows if matches(found, r)]
            others = [r for r in rows if not matches(found, r)]
            if not data or (len(data) > 1 and not found.many):
                continue
            if not others or (
                found.with_setup and len(others) == 1 and others[0].get("kind") == "setup"
            ):
                out.append((plugin_id, spec))
                break
    return out


def described(spec: WorkspaceInput, last: str = ", ") -> str:
    """What *spec* takes, in words: ``"photon streams, burst runs"`` (else its experiments).

    *last* stands before the last one: ``" or "`` in "No trajectories or structures yet".
    """
    from chisurf.core.data_kinds import KINDS

    kinds = [KINDS[k].plural.lower() for k in spec.kinds if k in KINDS] or list(spec.experiments)
    return last.join([", ".join(kinds[:-1]), kinds[-1]]) if len(kinds) > 1 else "".join(kinds)


# -- the generated Input section --------------------------------------------------------- #
def input_section(spec: WorkspaceInput, *, title: str = "Input") -> dict:
    """The AutoForm section a plugin's form shows for *spec*: the workspace rows it takes.

    One dataset: picking a row hands it over. Several: rows are selected, then *Use selected*.
    """
    kinds = described(spec)
    # Saved settings are an extra: without any in the workspace one line stands for the empty list.
    listed: dict[str, Any] = {}
    if tuple(spec.kinds) == ("setup",):
        listed = {"hidden_when": {"attr": "workspace_input_none", "equals": True}}
    table: dict[str, Any] = {
        "type": "custom",
        "key": "data_table",
        **listed,
        "description": (
            f"The {kinds} in the workspace this tool takes. Data enters ChiSurf by dropping files "
            "on the window; pick here what this tool works on, drag rows down into the tool, or "
            "right-click them and Add to this tool."
        ),
        "options": {
            "source": "workspace_input_rows",
            "row_key": "uid",
            "tooltip_key": "address",
            # The row's tooltip and the line below ("Using …") name the file: no path under the rows.
            "selection_note": False,
            # a group of files dropped together is one folded row, its files under it
            "tree_key": "parent",
            "expanded_attr": "workspace_input_expanded",
            "editable": False,
            # as high as its rows, and from here on it scrolls
            "fit_rows": True,
            "height": 110,
            "filter": True,
            "drag_call": "workspace_input_drag",
            "context_menu": [
                {
                    "label": "Add to this tool",
                    "call": "workspace_input_add",
                    "description": "Hand this row (or the selected rows) to this tool.",
                }
            ],
            "columns": [
                {
                    "key": "name",
                    "title": "Data name",
                    "width": 180,
                    "tooltip": "The dataset's name in the workspace.",
                },
                {
                    "key": "kind_label",
                    "title": "Kind",
                    "width": 120,
                    "tooltip": "What the dataset is (and, for an image, which representation).",
                },
                {
                    "key": "source",
                    "title": "Source",
                    "width": 160,
                    "tooltip": "The file it comes from; empty for data that lives in the session.",
                },
            ],
        },
    }
    hint: dict[str, Any] = {
        "type": "info",
        "key": "workspace_input_hint",
        "source": "workspace_input_hint",
        "wrap": True,
        "description": "What is chosen, or how to add data.",
    }
    if spec.many:
        table["options"]["selection_attr"] = "workspace_input_selection"
        section = {
            "type": "panel",
            "title": title,
            "sections": [
                table,
                {
                    # one row: the button as wide as its caption, what to do beside it
                    "type": "panel",
                    "title": "",
                    "n_col": 2,
                    "sections": [
                        {
                            "type": "button_row",
                            **listed,
                            "weight": 0,
                            "buttons": [
                                {
                                    "action": "workspace_input_use",
                                    "label": "Use selected",
                                    "description": "Hand the selected workspace data to this tool.",
                                }
                            ],
                        },
                        hint,
                    ],
                },
            ],
        }
        return _with_example(spec, section)
    table["options"]["selected_call"] = "workspace_input_selected"
    section = {
        "type": "panel",
        "title": title,
        "sections": [
            table,
            hint,
        ],
    }
    return _with_example(spec, section)


def _with_example(spec: WorkspaceInput, section: dict) -> dict:
    """*section* with a *Load example* button when the plugin has an example for this input."""
    if spec.example:
        from chisurf.plugins.emtk_layout import ACTIONS

        section["sections"].append(
            {
                "type": "button_row",
                "buttons": [
                    {
                        "action": "workspace_input_example",
                        "label": ACTIONS["example"].label,
                        "icon": ACTIONS["example"].icon,
                        "description": "Add example data with a known answer to the workspace "
                        "and use it here.",
                    }
                ],
            }
        )
    return section


def with_workspace_input(spec: dict, inputs: WorkspaceInput, *, title: str = "Input") -> dict:
    """*spec* (a loaded view spec, not modified) with the Input section first, once."""
    out = copy.deepcopy(spec)
    top = out.setdefault("sections", [])

    def present(sections: list) -> bool:
        return any(
            isinstance(s, dict)
            and (
                (s.get("options") or {}).get("source") == "workspace_input_rows"
                or present(s.get("sections") or [])
            )
            for s in sections
        )

    if not present(top):
        top.insert(0, input_section(inputs, title=title))
    return out


class WorkspaceInputMixin:
    """The model half of the generated Input section.

    A plugin's form model inherits this and sets :attr:`workspace_input_plugin` (its id); the
    section reads :meth:`workspace_input_rows`, and a pick hands the chosen rows to the plugin's own
    receive hook (:attr:`workspace_input_app` is the app the hook gets; the model itself by
    default) -- exactly what *Open in…* or a drag from the workspace does.
    """

    workspace_input_plugin: str = ""
    workspace_input_kind: str | None = None
    workspace_input_app: Any = None
    workspace_input_status: str = ""
    #: The tool works on its built-in example, not on data of the workspace.
    workspace_input_example_used: bool = False

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """*Use selected* is grey until something is selected, in every tool: the form asks the
        model's ``enabled(name)``, which most tools define for their own buttons only."""
        super().__init_subclass__(**kwargs)
        own = getattr(cls, "enabled", None)
        if getattr(own, "_knows_workspace_input", False):
            return

        def enabled(self, name: str) -> bool:
            if name == "workspace_input_use":
                return bool(self.workspace_input_selection)
            return bool(own(self, name)) if callable(own) else True

        enabled.__doc__ = getattr(own, "__doc__", None)
        enabled._knows_workspace_input = True  # type: ignore[attr-defined]
        cls.enabled = enabled  # type: ignore[attr-defined]

    #: Called with ``"workspace_input_rows"`` after a pick was handed over (a guided tour awaits it).
    workspace_input_on_used: Any = None

    def _workspace_input(self) -> tuple[Any, WorkspaceInput] | None:
        from chisurf.emtk.plugins import manifest

        return spec_for(manifest(self.workspace_input_plugin), kind=self.workspace_input_kind)

    def workspace_input_rows(self) -> list[dict]:
        """The workspace rows this plugin takes, a group as one folded row (a method: AutoForm
        calls its sources)."""
        found = self._workspace_input()
        rows = _unique_display_names(workspace_rows(found[1], tree=True)) if found else []
        self._workspace_input_members = {
            str(r["uid"]): [c for c in rows if c.get("parent") == r["uid"]]
            for r in rows
            if r.get("group")
        }
        return rows

    @property
    def workspace_input_expanded(self) -> set:
        """The groups unfolded in the Input table (folded at first)."""
        if not hasattr(self, "_workspace_input_expanded"):
            self._workspace_input_expanded: set = set()
        return self._workspace_input_expanded

    @workspace_input_expanded.setter
    def workspace_input_expanded(self, value) -> None:
        self._workspace_input_expanded = set(value or ())

    def _workspace_input_data(self, rows: Iterable[dict]) -> list[dict]:
        """*rows* with every group replaced by its members (a group is not data; once each)."""
        members = getattr(self, "_workspace_input_members", {})
        out, seen = [], set()
        for row in rows:
            for item in members.get(str(row.get("uid")), [row]) if row.get("group") else [row]:
                if item.get("uid") not in seen:
                    seen.add(item.get("uid"))
                    out.append(item)
        return out

    @property
    def workspace_input_selection(self) -> list:
        return getattr(self, "_workspace_input_selection", [])

    @workspace_input_selection.setter
    def workspace_input_selection(self, value: list) -> None:
        self._workspace_input_selection = list(value or [])

    @property
    def workspace_input_none(self) -> bool:
        """The workspace holds nothing this section takes, and nothing was handed over."""
        return not self.workspace_input_status and not self.workspace_input_rows()

    def workspace_input_hint(self) -> str:
        """What is chosen, else what to do: pick a row, or -- none there -- add data first."""
        if self.workspace_input_status:
            return self.workspace_input_status
        found = self._workspace_input()
        if not self.workspace_input_rows():
            if found and tuple(found[1].kinds) == ("setup",):
                return "None saved. A settings file dropped on the ChiSurf window is listed here."
            what = described(found[1], " or ") if found else "data"
            how = "drop the files on the ChiSurf window, or use File, Add data…"
            if self.workspace_input_example_used:
                return (
                    f"The example is in use, the workspace has no {what}. For your own data, {how}"
                )
            return f"The workspace has no {what} yet: {how}"
        example = "The example is in use. " if self.workspace_input_example_used else ""
        if found and found[1].many:
            return f"{example}Select the rows to work on, then press Use selected."
        return f"{example}Click a row to work on it."

    def workspace_input_selected(self, row: Any) -> None:
        """A row picked in a one-dataset Input section: hand it over."""
        if isinstance(row, dict) and row.get("uid"):
            self._workspace_input_deliver(self._workspace_input_data([row]))

    def _workspace_input_rows_of(self, record: Any) -> list[dict]:
        """*record*, or every selected row when it is one of them (a right click or a drag
        on a selection acts on all of it)."""
        if not (isinstance(record, dict) and record.get("uid")):
            return []
        chosen = [r for r in self.workspace_input_selection if isinstance(r, dict) and r.get("uid")]
        if any(r.get("uid") == record.get("uid") for r in chosen):
            return self._workspace_input_data(chosen)
        return self._workspace_input_data([record])

    def workspace_input_add(self, record: Any) -> None:
        """*Add to this tool* from the Input table's context menu."""
        rows = self._workspace_input_rows_of(record)
        if rows:
            self._workspace_input_deliver(rows)

    def workspace_input_drag(
        self, record: Any, x: float, y: float, dropped: bool, on_table: bool = False
    ) -> None:
        """A row dragged out of the Input table: let go anywhere in the tool but on the table
        itself, it is handed over -- dragged down into the tool's own list."""
        if dropped and not on_table:
            rows = self._workspace_input_rows_of(record)
            if rows:
                self._workspace_input_deliver(rows)

    def workspace_input_use(self) -> None:
        """*Use selected* in a many-dataset Input section."""
        rows = [r for r in self.workspace_input_selection if isinstance(r, dict) and r.get("uid")]
        rows = self._workspace_input_data(rows)
        if rows:
            self._workspace_input_deliver(rows)

    def workspace_input_example(self) -> None:
        """*Load example*: the example enters the workspace, then this tool, as picked data does."""
        import importlib

        found = self._workspace_input()
        if found is None or not found[1].example:
            return
        module, function = found[1].example.split(":", 1)
        try:
            example = getattr(importlib.import_module(module), function)()
        except Exception as exc:  # noqa: BLE001 - said in the section, never raised into the frame
            _log.exception("the example of %s could not be made", self.workspace_input_plugin)
            self.workspace_input_status = f"The example could not be made: {exc}"
            return
        wanted = [str(uid) for uid in example.get("datasets") or ()]
        rows = [r for r in workspace_rows(found[1]) if str(r.get("uid")) in wanted]
        if rows:
            self._workspace_input_deliver(rows)
        if example.get("note") and not self.workspace_input_status.startswith("Could not"):
            self.workspace_input_status = str(example["note"])
        if callable(self.workspace_input_on_used):
            self.workspace_input_on_used("workspace_input_example")

    def _workspace_input_deliver(self, rows: list[dict]) -> None:
        found = self._workspace_input()
        if found is None:
            return
        handoff, inputs = found
        from chisurf.core.plugin.handoff import check_payload, deliver, log_failure

        try:
            payload = build_payload(inputs, rows)
            check_payload(handoff, payload)
            deliver(self.workspace_input_app or self, handoff, payload)
        except Exception as exc:  # noqa: BLE001 - said in the section, never raised into the frame
            log_failure(_log, exc, "workspace data", self.workspace_input_plugin)
            self.workspace_input_status = f"Could not use it: {exc}"
            return
        self.workspace_input_example_used = False
        names = ", ".join(str(r.get("name", "")) for r in rows[:3])
        self.workspace_input_status = f"Using {names}{'…' if len(rows) > 3 else ''}"
        if callable(self.workspace_input_on_used):
            self.workspace_input_on_used("workspace_input_rows")


# -- results back into the workspace ---------------------------------------------------------- #
def register_result(
    result: Any,
    *,
    kind: str | None = None,
    result_of: str = "",
    name: str = "",
) -> Any:
    """Put what a plugin wrote into the workspace (and so the project), through the API seam.

    *result* is a dataset object (a curve the tool computed: its kind comes from its experiment) or
    an address the tool wrote -- a burst run ``m000.pto/<run>``, a map or image, a setup file --
    read by the experiment that reads *kind* (:mod:`chisurf.core.experiments.linked`) and linked
    like a dropped file (embedded at the next save when the project embeds). *result_of* is the uid
    of the dataset it was computed from: a burst run of a photon stream is that dataset's child.

    Returns the dataset that was added.
    """
    from chisurf.plugins.core.formats.address import canonical_address

    address = canonical_address(
        str(result)
        if isinstance(result, (str, bytes)) or hasattr(result, "__fspath__")
        else str(getattr(result, "address", "") or "")
    )
    uid = (
        ""
        if isinstance(result, (str, bytes)) or hasattr(result, "__fspath__")
        else str(getattr(result, "unique_identifier", "") or "")
    )
    if address or uid:
        # one row per address/uid: a run listed by the container notification is not added again
        # by the tool that wrote it (and the other way round)
        try:
            from chisurf.core.api import dataset_objects

            listed = next(
                (
                    d
                    for d in dataset_objects()
                    if (address and str(getattr(d, "address", "")) == address)
                    or (uid and str(getattr(d, "unique_identifier", "")) == uid)
                ),
                None,
            )
        except Exception:  # noqa: BLE001 - no workspace to ask: add it
            listed = None
        if listed is not None:
            if result_of and not getattr(listed, "result_of", ""):
                try:
                    listed.result_of = str(result_of)
                except (AttributeError, TypeError):
                    pass
            return listed
    dataset = result
    if isinstance(result, (str, bytes)) or hasattr(result, "__fspath__"):
        from chisurf.core.experiments.linked import BurstRunReader, reader_for_kind

        if not kind:
            raise ValueError("an address needs its kind to enter the workspace")
        reader = reader_for_kind(kind)
        if reader is None:
            from chisurf.core.data import LinkedDataset

            dataset = LinkedDataset(address, data_kind=kind)
        elif isinstance(reader, BurstRunReader):
            dataset = reader.make_dataset(address, result_of=result_of)
        else:
            dataset = reader.make_dataset(address)
        if reader is not None:
            dataset.data_reader = reader
    if result_of and not getattr(dataset, "result_of", ""):
        try:
            dataset.result_of = str(result_of)
        except AttributeError:
            pass
    if name:
        dataset.name = str(name)
    import chisurf as cs

    added_to_emtk = False
    try:
        from chisurf.emtk.datasets import register_dataset as emtk_register_dataset

        emtk_register_dataset(dataset)
        added_to_emtk = True
    except Exception:
        pass

    if not added_to_emtk:
        if getattr(cs, "cs", None) is None and getattr(cs, "api", None) is None:
            # No running session (a script, the agent runtime): the session-less dataset list.
            from chisurf.core.api.live_edit import add_dataset

            add_dataset(dataset)
        else:
            try:
                _api().load_dataset(dataset=dataset, name=str(getattr(dataset, "name", "") or ""))
            except Exception:
                from chisurf.core.api.live_edit import add_dataset

                add_dataset(dataset)
    return dataset
