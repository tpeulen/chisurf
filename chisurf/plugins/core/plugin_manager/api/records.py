"""One row per plugin, assembled from discovery, settings and the dependency graph.

Everything comes from the discovery record: building the table imports no plugin.

A plugin's ``requires`` says what must load before it, and the *reverse* index says
who breaks if you disable it.
"""

from __future__ import annotations

import pathlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

#: Health verdicts, worst first. ``order`` sorts by these.
HEALTH_ORDER = ("broken", "deprecated", "experimental", "disabled", "ok")


@dataclass
class PluginRow:
    """Everything the manager shows about one plugin.

    Kept flat and JSON-ish because it is fed straight to a table as a record.
    """

    plugin_id: str
    name: str
    version: str
    category: str
    source: str
    module_path: str
    package_dir: str
    description: str
    #: ``{plugin_id: specifier}`` -- must load first.
    requires: dict[str, str] = field(default_factory=dict)
    #: ``{plugin_id: specifier}`` -- reached after boot.
    optional_requires: dict[str, str] = field(default_factory=dict)
    #: Plugin ids that declare this one in ``requires``.
    required_by: list[str] = field(default_factory=list)
    #: Plugin ids that declare this one in ``optional_requires``.
    optional_for: list[str] = field(default_factory=list)
    disabled: bool = False
    menu_hidden: bool = False
    cli_only: bool = False
    library: bool = False
    demo: bool = False
    experimental: bool = False
    deprecated: bool = False
    statefulness: str = "plugin default"
    #: One of :data:`HEALTH_ORDER`.
    health: str = "ok"
    #: Why the health is not ``ok`` -- shown in the details pane.
    health_note: str = ""

    def as_record(self) -> dict[str, Any]:
        """The row as a flat table record.

        Dependency maps become comma-joined id lists, because a table cell shows
        text and the specifier is almost always ``*``; the details pane shows the
        bounds.
        """
        return {
            "name": self.name,
            "id": self.plugin_id,
            "version": self.version,
            "category": self.category,
            "status": self.status_text(),
            "requires": ", ".join(sorted(self.requires)),
            "required_by": ", ".join(sorted(self.required_by)),
            "optional": ", ".join(sorted(self.optional_requires)),
            "source": self.source,
            "state": self.statefulness,
        }

    def status_text(self) -> str:
        """A single word for the status column."""
        if self.disabled:
            return "disabled"
        if self.health != "ok":
            return self.health
        if self.library:
            return "library"
        if self.cli_only:
            return "cli only"
        return "enabled"

    def blocking_dependants(self, disabled: Iterable[str]) -> list[str]:
        """Enabled plugins that hard-require this one.

        Disabling this plugin breaks exactly these. Returned so the manager can
        say so *before* the checkbox is ticked rather than after a restart.
        """
        off = set(disabled)
        return sorted(p for p in self.required_by if p not in off)


def _category_of(display_name: str) -> str:
    """The top-level menu segment of a ``A:B:C`` display name."""
    parts = [p.strip() for p in str(display_name or "").split(":") if p.strip()]
    return parts[0] if len(parts) > 1 else ""


def _clean_name(display_name: str) -> str:
    """The leaf of a ``A:B:C`` display name."""
    text = str(display_name or "")
    return text.split(":")[-1].strip() or text


def health_of(record: dict[str, Any], disabled: bool) -> tuple[str, str]:
    """Classify one plugin's health.

    Parameters
    ----------
    record : dict
        A discovery record from :func:`chisurf.plugins.iter_plugins`.
    disabled : bool
        Whether the user has switched this plugin off.

    Returns
    -------
    tuple of (str, str)
        The verdict (one of :data:`HEALTH_ORDER`) and a sentence explaining it,
        empty when healthy.

    """
    if record.get("deprecated"):
        return "deprecated", str(record.get("deprecation_message") or "This tool is deprecated.")
    if record.get("experimental"):
        return "experimental", str(
            record.get("experimental_message") or "This tool is experimental and not yet validated."
        )
    if disabled:
        return "disabled", "Switched off in the plugin manager."
    return "ok", ""


def collect_rows(
    records: Iterable[dict[str, Any]],
    *,
    disabled: Iterable[str] = (),
    statefulness: dict[str, Any] | None = None,
) -> list[PluginRow]:
    """Build one :class:`PluginRow` per discovery record.

    Parameters
    ----------
    records : iterable of dict
        Discovery records from :func:`chisurf.plugins.iter_plugins`.
    disabled : iterable of str
        The ``plugins.disabled_plugins`` list: plugin ids.
    statefulness : dict, optional
        The ``plugins.statefulness`` settings block.

    Returns
    -------
    list of PluginRow
        In discovery order (which is dependency order).

    """
    disabled_set = {str(x) for x in disabled}
    rows: list[PluginRow] = []

    for record in records:
        plugin_id = str(record.get("manifest_id") or "")
        display = str(record.get("plugin_name") or plugin_id)
        name = _clean_name(display)
        is_disabled = plugin_id in disabled_set
        verdict, note = health_of(record, is_disabled)

        rows.append(
            PluginRow(
                plugin_id=plugin_id or name,
                name=name,
                version=str(record.get("manifest_version") or ""),
                category=_category_of(display),
                source=str(record.get("source") or ""),
                module_path=str(record.get("module_path") or ""),
                package_dir=str(record.get("package_dir") or ""),
                description=str(record.get("description") or ""),
                requires=dict(record.get("requires") or {}),
                optional_requires=dict(record.get("optional_requires") or {}),
                disabled=is_disabled,
                menu_hidden=bool(record.get("menu_hidden")),
                cli_only=bool(record.get("cli_only")),
                library=bool(record.get("library")),
                demo=bool(record.get("demo")),
                experimental=bool(record.get("experimental")),
                deprecated=bool(record.get("deprecated")),
                statefulness=_statefulness_summary(plugin_id, statefulness),
                health=verdict,
                health_note=note,
            )
        )

    _fill_reverse_dependencies(rows)
    return rows


def _fill_reverse_dependencies(rows: list[PluginRow]) -> None:
    """Populate ``required_by`` / ``optional_for`` from the forward maps."""
    by_id = {row.plugin_id: row for row in rows}
    for row in rows:
        for target in row.requires:
            other = by_id.get(target)
            if other is not None:
                other.required_by.append(row.plugin_id)
        for target in row.optional_requires:
            other = by_id.get(target)
            if other is not None:
                other.optional_for.append(row.plugin_id)
    for row in rows:
        row.required_by.sort()
        row.optional_for.sort()


def _statefulness_summary(plugin_id: str, settings: dict[str, Any] | None) -> str:
    """How window state is handled for one plugin: its override, then the mode, then the manifest."""
    settings = settings or {}
    overrides = settings.get("per_plugin") or {}
    if plugin_id in overrides:
        return "stateful" if overrides[plugin_id] else "stateless"
    mode = str(settings.get("mode", "plugin_default")).lower()
    return {"enabled": "stateful (all)", "disabled": "stateless (all)"}.get(mode, "plugin default")
