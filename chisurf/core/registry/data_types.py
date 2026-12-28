"""ChiSurf's data types -- the MIME-type analogue: what a file is, and which tool opens it.

Written 2026-11-12 by claude-code/Opus 5.5 for the owner ("is there a MIME types eqival sys in
chisurf ... central type register in json or similar should exist, if not chreate").

A **data type** names a kind of file by its name ending (``suffixes``) and, for a ``.pto``
container -- a generic format that holds many different things -- by the profile the container
names in its root tag ``chisurf.profile`` (``pto_profile``). It says how a dropped file of that type
enters the workspace (``classify``: one of :func:`chisurf.plugins.core.formats.classify.classify`'s results),
the data kind of its workspace row, its label and icon, and the tool a double click opens it in
(``opens_with``, a plugin id).

ChiSurf's own types are in ``data_types.json`` beside this module; a plugin adds its own in its
``manifest.json`` under ``data_types`` (same keys; ``opens_with`` defaults to the plugin), so a
plugin that writes a file format registers it without touching core code. Two types with one id, or
two claiming the same suffix with the same profile, are an error at load -- reported, never
resolved by order.

Matching (:func:`data_type`): a ``.pto`` whose root profile is registered is of that type whatever
its name; otherwise the longest registered ending of the file name decides (``.ucfret.pto`` before
``.pto``). Reading the profile opens only ``.pto`` files and reads only the root tags.
"""

from __future__ import annotations

import json
import logging
import pathlib
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

__all__ = [
    "CLASSIFY_RESULTS",
    "DataType",
    "DataTypeError",
    "clear_cache",
    "data_type",
    "data_types",
    "default_tool",
    "load_data_types",
    "pto_profile",
]

_FILE = pathlib.Path(__file__).resolve().parent / "data_types.json"

#: What :func:`chisurf.plugins.core.formats.classify.classify` returns -- the ways a file enters the workspace.
CLASSIFY_RESULTS: frozenset[str] = frozenset(
    {
        "project",
        "container",
        "photons",
        "image",
        "structure",
        "trajectory",
        "trace",
        "table",
        "setup",
        "curve",
        "companion",
        "burst_folder",
    }
)

_KEYS = {
    "id",
    "label",
    "classify",
    "kind",
    "suffixes",
    "pto_profile",
    "opens_with",
    "icon",
    "description",
}


class DataTypeError(ValueError):
    """A data type is malformed, or two types claim the same identity."""


@dataclass(frozen=True)
class DataType:
    """One data type (see the module docstring); ``source`` is ``core`` or the contributing plugin id."""

    id: str
    label: str
    classify: str
    suffixes: tuple[str, ...] = ()
    pto_profile: str = ""
    kind: str = ""
    opens_with: str = ""
    icon: str = ""
    description: str = ""
    source: str = "core"
    extra: dict = field(default_factory=dict, compare=False, repr=False)


def _parse(entry: Any, source: str) -> DataType:
    if not isinstance(entry, dict):
        raise DataTypeError(f"{source}: a data type must be an object, not {entry!r}")
    unknown = set(entry) - _KEYS
    if unknown:
        raise DataTypeError(
            f"{source}: data type {entry.get('id')!r} has unknown keys {sorted(unknown)}"
        )
    for key in ("id", "label", "classify"):
        if not str(entry.get(key) or "").strip():
            raise DataTypeError(f"{source}: a data type needs {key!r} ({entry!r})")
    if entry["classify"] not in CLASSIFY_RESULTS:
        raise DataTypeError(
            f"{source}: {entry['id']}: classify {entry['classify']!r} is not one of "
            f"{sorted(CLASSIFY_RESULTS)}"
        )
    suffixes = tuple(str(s).lower() for s in entry.get("suffixes") or ())
    if any(not s.startswith(".") for s in suffixes):
        raise DataTypeError(f"{source}: {entry['id']}: a suffix starts with a dot ({suffixes})")
    profile = str(entry.get("pto_profile") or "")
    if not suffixes and not profile:
        raise DataTypeError(
            f"{source}: {entry['id']}: give suffixes or a pto_profile to recognise it by"
        )
    kind = str(entry.get("kind") or "")
    if kind:
        from chisurf.core.data_kinds import KINDS

        if kind not in KINDS:
            raise DataTypeError(
                f"{source}: {entry['id']}: kind {kind!r} is not a data kind ({sorted(KINDS)})"
            )
    opens_with = str(entry.get("opens_with") or ("" if source == "core" else source))
    return DataType(
        id=str(entry["id"]),
        label=str(entry["label"]),
        classify=str(entry["classify"]),
        suffixes=suffixes,
        pto_profile=profile,
        kind=kind,
        opens_with=opens_with,
        icon=str(entry.get("icon") or ""),
        description=str(entry.get("description") or ""),
        source=source,
    )


def load_data_types(
    core: list | None = None, plugins: dict[str, list] | None = None
) -> list[DataType]:
    """Parse and check ChiSurf's types (``core``, default: ``data_types.json``) and the plugins'
    (``{plugin_id: [entry, ...]}``, default: every discovered manifest's ``data_types``).

    Raises :class:`DataTypeError` on a malformed entry, a duplicate id, or two types claiming the
    same (suffix, profile).
    """
    if core is None:
        core = json.loads(_FILE.read_text(encoding="utf-8"))["types"]
    if plugins is None:
        plugins = _plugin_entries()
    types = [_parse(e, "core") for e in core]
    for plugin_id, entries in sorted(plugins.items()):
        types += [_parse(e, plugin_id) for e in entries or ()]
    seen: dict[str, DataType] = {}
    claims: dict[tuple[str, str], DataType] = {}
    for t in types:
        if t.id in seen:
            raise DataTypeError(
                f"data type {t.id!r} is declared by {seen[t.id].source} and {t.source}"
            )
        seen[t.id] = t
        for claim in [(s, t.pto_profile) for s in t.suffixes] or [("", t.pto_profile)]:
            if claim in claims:
                raise DataTypeError(
                    f"{t.id} ({t.source}) and {claims[claim].id} ({claims[claim].source}) "
                    f"both claim suffix {claim[0]!r} with profile {claim[1]!r}"
                )
            claims[claim] = t
    return types


def _plugin_entries() -> dict[str, list]:
    """``{plugin_id: data_types}`` of the discovered plugin manifests (no plugin is imported)."""
    from chisurf.core.plugin.registry import PluginRegistry

    registry = PluginRegistry()
    try:
        registry.discover()
    except Exception:  # noqa: BLE001 - no plugins: ChiSurf's own types still work
        logger.debug("plugin discovery failed", exc_info=True)
    return {
        m.id: list(m.data_types) for m in registry.all_manifests if getattr(m, "data_types", None)
    }


_TYPES: list[DataType] | None = None


def data_types(*, refresh: bool = False) -> list[DataType]:
    """Every registered type (cached; ``refresh`` re-reads the files and manifests). A broken
    register is logged and leaves ChiSurf's own types, so a bad plugin manifest cannot stop a drop."""
    global _TYPES
    if _TYPES is None or refresh:
        try:
            _TYPES = load_data_types()
        except DataTypeError:
            logger.exception(
                "the data-type register is inconsistent; using ChiSurf's own types only"
            )
            _TYPES = load_data_types(plugins={})
    return _TYPES


def experiments_config() -> dict:
    """ChiSurf's experiments as the register declares them, in the mapping layout the experiment
    loaders read: ``{"experiment_types": {key: {name, hidden}}, key: {readers: [{reader_class,
    reader_params}], models: [...]}, ...}`` (``global`` keeps its name and hidden flag in its own
    section)."""
    declared = json.loads(_FILE.read_text(encoding="utf-8")).get("experiments") or {}
    out: dict = {"experiment_types": {}}
    for key, entry in declared.items():
        section: dict[str, Any] = {
            "readers": [
                {"reader_class": r["class"], "reader_params": dict(r.get("params") or {})}
                for r in entry.get("readers") or ()
            ],
            "models": list(entry.get("models") or ()),
        }
        if key == "global":
            section.update(name=entry.get("name", key), hidden=bool(entry.get("hidden", False)))
        else:
            out["experiment_types"][key] = {
                "name": entry.get("name", key),
                "hidden": bool(entry.get("hidden", False)),
            }
        out[key] = section
    return out


def experiment_models(name: str) -> list[str]:
    """The model classes (dotted paths) the register declares for the experiment *name* (its key
    or its display name, e.g. ``tcspc`` or ``TCSPC``): what a dataset of it can be fitted with."""
    declared = json.loads(_FILE.read_text(encoding="utf-8")).get("experiments") or {}
    for key, entry in declared.items():
        if name in (key, entry.get("name")):
            return list(entry.get("models") or ())
    return []


def readers_for(kind: str) -> list[tuple[str, str]]:
    """``(experiment name, reader name)`` of every reader the register says takes workspace data
    of *kind* (``photons``: the TTTR readers -- TCSPC, PCH, image correlation; PDA histograms
    come from the ``pda_histogram`` plugin)."""
    declared = json.loads(_FILE.read_text(encoding="utf-8")).get("experiments") or {}
    return [
        (entry.get("name", key), str((r.get("params") or {}).get("name", "")))
        for key, entry in declared.items()
        if not entry.get("hidden")
        for r in entry.get("readers") or ()
        if kind in (r.get("reads") or ())
    ]


def clear_cache() -> None:
    global _TYPES
    _TYPES = None


def pto_profile(path: str | pathlib.Path) -> str:
    """The profile a ``.pto`` container names in its root tag ``chisurf.profile`` ('' if none or unreadable)."""
    try:
        import tttrlib
    except ImportError:
        return ""
    handle = tttrlib.PtoFile()
    try:
        if not handle.open(str(path)):
            return ""
        return next((t.text for t in handle.tags_for(0) if t.name == "chisurf.profile"), "")
    except Exception:  # noqa: BLE001 - an unreadable container is simply not of a profiled type
        return ""
    finally:
        try:
            handle.close()
        except Exception:  # noqa: BLE001
            pass


def data_type(path: str | pathlib.Path, types: list[DataType] | None = None) -> DataType | None:
    """The type of the file at *path*, or ``None`` when no registered type matches it."""
    types = data_types() if types is None else types
    name = pathlib.Path(path).name.lower()
    if name.endswith(".pto"):
        profiled = [t for t in types if t.pto_profile]
        if profiled and pathlib.Path(path).is_file():
            profile = pto_profile(path)
            if profile:
                found = [t for t in profiled if t.pto_profile == profile]
                if found:
                    # the profile decides; among types sharing it, the longest matching suffix
                    return max(
                        found,
                        key=lambda t: max(
                            (len(s) for s in t.suffixes if name.endswith(s)), default=0
                        ),
                    )
    best, length = None, 0
    for t in types:
        for s in t.suffixes:
            if name.endswith(s) and len(s) > length:
                best, length = t, len(s)
    return best


def default_tool(path: str | pathlib.Path) -> str:
    """The plugin id a double click opens *path* in ('' when its type names none)."""
    found = data_type(path)
    return found.opens_with if found is not None else ""
