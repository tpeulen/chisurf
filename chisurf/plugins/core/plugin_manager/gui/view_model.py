"""What the plugin manager shows and the edits it makes: rows, selection, settings."""

from __future__ import annotations

import pathlib
from typing import Any

from chisurf.plugins.core.plugin_manager.api.records import PluginRow, collect_rows
from chisurf.plugins.core.plugin_manager.api.settings_io import PluginSettings

#: Per-plugin window-state override, as (label, value). ``None`` clears the
#: override and lets the manifest and the global mode decide.
SELECTED_STATEFULNESS = (
    ("Plugin default", None),
    ("Remember", True),
    ("Do not remember", False),
)

#: Global window-state modes, as (label, settings value).
STATEFULNESS_MODES = (
    ("Plugin default", "plugin_default"),
    ("Remember for all", "enabled"),
    ("Remember for none", "disabled"),
)


class PluginManagerViewModel:
    """State and behaviour of the plugin manager panel."""

    def __init__(self, settings_block: dict[str, Any] | None = None) -> None:

        if settings_block is None:
            try:
                import chisurf as cs

                settings_block = cs.core.settings.cs_settings.setdefault("plugins", {})
            except Exception:
                settings_block = {}
        self._settings_block = settings_block
        self.settings = PluginSettings(settings_block)

        self._rows: list[PluginRow] = []
        self._selected_id: str = ""
        self._status: str = ""
        self.reload()

    # -- discovery -------------------------------------------------------

    def reload(self, *, rescan: bool = False) -> None:
        """Rebuild the plugin rows.

        Parameters
        ----------
        rescan : bool, optional
            Drop the discovery cache and walk the tree again. The default reuses
            the cache.

        """
        import chisurf.plugins as plugins

        if rescan:
            plugins.invalidate_plugin_cache()
        try:
            records = list(plugins.iter_plugins())
        except Exception as exc:  # pragma: no cover - discovery is defensive already
            records = []
            self._status = f"Plugin discovery failed: {exc}"
        self._rows = collect_rows(
            records,
            disabled=self.settings.disabled,
            statefulness=self.settings.statefulness,
        )
        if self._selected_id and not any(r.plugin_id == self._selected_id for r in self._rows):
            self._selected_id = ""

    @property
    def rows(self) -> list[PluginRow]:
        """Every discovered plugin."""
        return list(self._rows)

    def visible_rows(self) -> list[PluginRow]:
        """Rows after the show/hide-disabled filter; the table sorts and searches them."""
        if self.show_disabled:
            return list(self._rows)
        return [row for row in self._rows if not row.disabled]

    @property
    def show_disabled(self) -> bool:
        """Whether switched-off plugins are listed; kept in the settings working copy."""
        return not self.settings.hide_disabled

    @show_disabled.setter
    def show_disabled(self, show: bool) -> None:
        self._status = ""
        self.settings.set_hide_disabled(not bool(show))

    def plugin_rows(self) -> list[dict[str, Any]]:
        """The table source: one flat record per visible plugin."""
        return [row.as_record() for row in self.visible_rows()]

    # -- selection -------------------------------------------------------

    def select_row(self, record: Any) -> None:
        """Called by the table when the selection moves."""
        if isinstance(record, dict):
            self._selected_id = str(record.get("id") or "")
        elif isinstance(record, int) and 0 <= record < len(self.visible_rows()):
            self._selected_id = self.visible_rows()[record].plugin_id
        else:
            self._selected_id = ""

    @property
    def selected(self) -> PluginRow | None:
        """The selected plugin, or ``None``."""
        for row in self._rows:
            if row.plugin_id == self._selected_id:
                return row
        return None

    def _row(self, plugin_id: str) -> PluginRow | None:
        for row in self._rows:
            if row.plugin_id == plugin_id:
                return row
        return None

    # -- what depends on what ---------------------------------------------

    def dependency_rows(self) -> list[dict[str, Any]]:
        """The selected plugin's dependency edges, as table records."""
        row = self.selected
        if row is None:
            return []
        out: list[dict[str, Any]] = []
        for dep, spec in sorted(row.requires.items()):
            out.append(self._edge(dep, spec, "requires"))
        for dep, spec in sorted(row.optional_requires.items()):
            out.append(self._edge(dep, spec, "optional"))
        for dep in row.required_by:
            out.append(self._edge(dep, "", "required by"))
        for dep in row.optional_for:
            out.append(self._edge(dep, "", "optional for"))
        return out

    def _edge(self, plugin_id: str, specifier: str, relation: str) -> dict[str, Any]:
        """One dependency row, annotated with the target's real state."""
        other = self._row(plugin_id)
        return {
            "plugin": plugin_id,
            "relation": relation,
            "bound": specifier if specifier and specifier != "*" else "any",
            "installed": "—" if other is None else (other.version or "yes"),
            "status": "missing" if other is None else other.status_text(),
        }

    def status_text(self) -> str:
        """The status line under the table."""
        if self._status:
            return self._status
        total = len(self._rows)
        disabled = sum(1 for r in self._rows if r.disabled)
        problems = [r for r in self._rows if r.health in ("broken", "deprecated")]
        parts = [f"{total} plugins", f"{disabled} disabled"]
        if problems:
            parts.append(f"{len(problems)} needing attention")
        if self.settings.dirty:
            parts.append("unsaved changes")
        return " · ".join(parts)

    def set_status(self, text: str) -> None:
        """Show *text* in the status line until the next reload."""
        self._status = text

    # -- edits -----------------------------------------------------------

    @property
    def selected_disabled(self) -> bool:
        """Whether the selected plugin is switched off."""
        row = self.selected
        return bool(row and row.disabled)

    @selected_disabled.setter
    def selected_disabled(self, value: bool) -> None:
        self.set_disabled(bool(value))

    def set_disabled(self, disabled: bool) -> list[str]:
        """Switch the selected plugin off or on.

        Returns
        -------
        list of str
            Enabled plugins that hard-require this one and would break. The
            caller warns with these; the change is applied either way, because
            refusing outright would make a broken graph unfixable.

        """
        row = self.selected
        if row is None:
            return []
        self._status = ""  # an old message must not hide "unsaved changes"
        self.settings.set_disabled(row.plugin_id, disabled)
        blocking = row.blocking_dependants(self.settings.disabled) if disabled else []
        self.reload()
        return blocking

    def statefulness_mode_labels(self) -> list[str]:
        """Labels for the global window-state mode choice."""
        return [label for label, _ in STATEFULNESS_MODES]

    @property
    def statefulness_mode(self) -> str:
        """The global window-state mode, as its label."""
        current = str(self.settings.statefulness.get("mode", "plugin_default")).lower()
        for label, value in STATEFULNESS_MODES:
            if value == current:
                return label
        return STATEFULNESS_MODES[0][0]

    @statefulness_mode.setter
    def statefulness_mode(self, label: str) -> None:
        self._status = ""
        for text, value in STATEFULNESS_MODES:
            if text == label:
                self.settings.set_statefulness_mode(value)
                break
        self.reload()

    def set_statefulness_override(self, value: bool | None) -> None:
        """Force window-state persistence for the selected plugin."""
        row = self.selected
        if row is None:
            return
        self._status = ""
        self.settings.set_statefulness_override(row.plugin_id, value)
        self.reload()

    def selected_statefulness_labels(self) -> list[str]:
        """Options for the selected plugin's window-state override."""
        return [label for label, _ in SELECTED_STATEFULNESS]

    @property
    def selected_statefulness(self) -> str:
        """The selected plugin's window-state override, as a label."""
        row = self.selected
        if row is None:
            return SELECTED_STATEFULNESS[0][0]
        overrides = self.settings.statefulness.get("per_plugin") or {}
        if row.plugin_id not in overrides:
            return SELECTED_STATEFULNESS[0][0]
        return SELECTED_STATEFULNESS[1 if overrides[row.plugin_id] else 2][0]

    @selected_statefulness.setter
    def selected_statefulness(self, label: str) -> None:
        for text, value in SELECTED_STATEFULNESS:
            if text == label:
                self.set_statefulness_override(value)
                return

    def rename_selected(self, new_name: str) -> str:
        """Rename the selected plugin's menu entry: the ``display_name`` of its manifest.

        The menu path is preserved: renaming ``Tools:Alpha`` to ``Beta`` yields
        ``Tools:Beta``.

        Returns
        -------
        str
            An error message, or ``""`` on success.

        """
        import json

        row = self.selected
        if row is None:
            return "No plugin selected."
        new_name = new_name.strip()
        if not new_name:
            return "The name cannot be empty."
        if ":" in new_name:
            return "Use the leaf name only; the menu path is kept."

        manifest_path = pathlib.Path(row.package_dir) / "manifest.json"
        if not manifest_path.is_file():
            return f"The manifest.json of this plugin is gone: {manifest_path}"
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return f"manifest.json is not readable: {exc}"

        segments = [p for p in str(data.get("display_name") or "").split(":") if p]
        segments = segments[:-1] + [new_name] if segments else [new_name]
        data["display_name"] = ":".join(segments)
        try:
            manifest_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            return f"Could not write manifest.json: {exc}"

        self.reload(rescan=True)
        self.set_status(f"Renamed to {data['display_name']!r}.")
        return ""

    def move_selected(self, delta: int) -> None:
        """Move the selected plugin up (-1) or down (+1) in menu order."""
        row = self.selected
        if row is None:
            return
        keys = [r.plugin_id for r in self.visible_rows()]
        self._status = ""
        self.settings.move(row.plugin_id, keys, delta)
        self.reload()

    # -- persistence -----------------------------------------------------

    @property
    def dirty(self) -> bool:
        """Whether there are unsaved changes."""
        return self.settings.dirty

    def save(self) -> bool:
        """Write the settings to the user's settings file; returns whether it worked."""
        self.settings.apply(self._settings_block)
        from chisurf.core.settings.settings_utils import update_settings_section

        written = update_settings_section("plugins", dict(self._settings_block))
        if written:
            self.set_status("Settings saved. Menu changes appear after a restart.")
        else:
            self.set_status("Could not write the settings file -- see the log for why.")
        return bool(written)

    def revert(self) -> None:
        """Discard unsaved changes."""
        self.settings.revert()
        self.reload()
        self.set_status("Unsaved changes discarded.")
