"""Validated configuration documents and native settings routes."""

from __future__ import annotations

import importlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

PLUGIN_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Panel:
    """One destination of the hub.

    ``plugin`` names the plugin whose manifest declares the accepted emtk app; ``entry`` overrides it with an
    explicit ``module:factory`` (the Packages tab is a second app of the updater plugin, the Acquisition panel
    lives in this plugin). ``filename`` is only used by the one destination that edits a settings file.
    """

    key: str
    label: str
    plugin: str | None
    filename: str
    description: str
    entry: str | None = None
    #: The list's pictogram where the plugin's own would be missing or shared with another row.
    icon: str = ""
    #: The plugin folder this panel is for, when the panel is not that plugin's own app: without the
    #: plugin (the browser version leaves some out) the panel is left out too.
    needs: str = ""


PANELS = [
    Panel(
        "boarding",
        "Getting Started",
        "core/boarding",
        "settings_chisurf.yaml",
        "Review settings, detectors and FCS definitions before loading data.",
    ),
    Panel(
        "chisurf",
        "ChiSurf Settings",
        None,
        "settings_chisurf.yaml",
        "Edit application settings and retain their YAML value types.",
        icon="🛠️",
    ),
    Panel(
        "theme",
        "Theme",
        None,
        "settings_chisurf.yaml",
        "Colours, spacing, corners and face of every window; a preview of each theme.",
        entry="chisurf.plugins.core.setup.gui.theme_app:make_app",
        icon="🌗",
    ),
    Panel(
        "fonts",
        "Fonts",
        None,
        "settings_chisurf.yaml",
        "Interface, editor and documentation fonts; magnification of the window.",
        entry="chisurf.plugins.core.setup.gui.fonts_app:make_app",
        icon="🔤",
    ),
    Panel(
        "fret_rda",
        "FRET distance axis",
        None,
        "settings_chisurf.yaml",
        "Distance grid used by FRET models.",
        entry="chisurf.plugins.core.setup.gui.rda_app:make_app",
        icon="📏",
    ),
    Panel(
        "acq",
        "Acquisition",
        None,
        "settings_chisurf.yaml",
        "Acquisition settings and simulator/device configuration.",
        needs="core/acq",
        entry="chisurf.plugins.core.setup.gui.acq_app:make_app",
        icon="🎚️",
    ),
    Panel(
        "style",
        "Styles",
        "core/style_manager",
        "settings_chisurf.yaml",
        "Colors, themes, and EMTK style sheet configuration.",
    ),
    Panel(
        "plots",
        "Plots",
        "core/plot_settings",
        "settings_chisurf.yaml",
        "How fit plots look: colours, fit range, axes and grid, with a live preview.",
    ),
    Panel(
        "models",
        "Models",
        "core/model_manager",
        "settings_chisurf.yaml",
        "Model registration and enablement preferences.",
    ),
    Panel(
        "users",
        "User Editor",
        "core/user_editor",
        "settings_chisurf.yaml",
        "MMFDB user configuration and active-user preferences.",
    ),
    Panel(
        "ai",
        "AI Settings",
        "ai_settings",
        "settings_chisurf.yaml",
        "Configure AI providers, models and editor integration.",
        icon="🤖",
    ),
    Panel(
        "zenodo",
        "Zenodo",
        "core/zenodo_deposit",
        "settings_chisurf.yaml",
        "The Zenodo upload token (zenodo.org and the sandbox), kept in the system keychain.",
        entry="chisurf.plugins.core.zenodo_deposit.gui.token_app:make_app",
        icon="🔑",
    ),
    Panel(
        "plugins",
        "Plugins",
        "core/plugin_manager",
        "settings_chisurf.yaml",
        "Discover, enable, configure and inspect native plugins.",
    ),
    Panel(
        "updates",
        "Updates",
        "core/updater",
        "settings_chisurf.yaml",
        "Update preferences and updater configuration.",
        entry="chisurf.plugins.core.setup.gui.hosted:make_updates",
    ),
    Panel(
        "packages",
        "Packages",
        "core/updater",
        "settings_chisurf.yaml",
        "Package-manager preferences and environment configuration.",
        entry="chisurf.plugins.core.updater.gui.package_app:make_package_app",
        icon="📚",
    ),
    Panel(
        "channels",
        "Channel Definition",
        "core/setup_channel_definition",
        "detector_setups.json",
        "Detector channels, PIE windows, calibration, LUT and optical setup.",
    ),
    Panel(
        "fcs",
        "FCS Definitions",
        "fcs/fcs_channel_preset",
        "fcs_channel_setups.json",
        "FCS channel-pair definitions and correlation settings.",
    ),
    Panel(
        "lut",
        "TTTR LUT Tools",
        "tttr/tttr_lut_tools",
        "detector_setups.json",
        "TAC linearization lookup-table settings.",
        entry="chisurf.plugins.core.setup.gui.hosted:make_lut_tools",
    ),
    Panel(
        "check",
        "Plugin Check",
        "core/plugin_check",
        "settings_chisurf.yaml",
        "Check plugin contracts, dependencies and native runtime.",
    ),
]


#: The one destination that edits a settings file itself (the settings editor, not another plugin).
FILE_EDITOR = "chisurf"
DEFAULT_PANEL = "boarding"


def discover_plugin_panels() -> list[Panel]:
    """Discover settings panels registered dynamically by plugins.

    Plugins can declare a settings panel in their ``manifest.json``:

    .. code-block:: json

        "settings_panel": {
            "key": "ai",
            "label": "AI Settings",
            "description": "Configure AI providers, models and editor integration.",
            "icon": "🤖",
            "order": 50,
            "filename": "settings_chisurf.yaml",
            "entry": "chisurf.plugins.ai_settings.gui.app:make_ai_settings_app"
        }

    Returns
    -------
    list of Panel
        Panels declared in discovered plugin manifests.
    """
    discovered: list[tuple[int, Panel]] = []
    seen_keys: set[str] = set()

    try:
        from chisurf.emtk.plugins import manifests

        all_manifests = manifests()
    except Exception:
        all_manifests = {}

    for plugin_id, manifest in all_manifests.items():
        panel_cfg = manifest.get("settings_panel")
        if not panel_cfg or not isinstance(panel_cfg, dict):
            continue
        key = panel_cfg.get("key") or plugin_id.replace("/", "_")
        if key in seen_keys:
            continue
        seen_keys.add(key)
        label = panel_cfg.get("label") or manifest.get("display_name") or key
        description = panel_cfg.get("description") or manifest.get("description") or ""
        icon = panel_cfg.get("icon") or manifest.get("icon") or ""
        order = int(panel_cfg.get("order", 100))
        filename = panel_cfg.get("filename", "settings_chisurf.yaml")
        entry = panel_cfg.get("entry") or manifest.get("entrypoints", {}).get("emtk")
        discovered.append(
            (
                order,
                Panel(
                    key=key,
                    label=label,
                    plugin=plugin_id,
                    filename=filename,
                    description=description,
                    entry=entry,
                    icon=icon,
                ),
            )
        )

    discovered.sort(key=lambda item: item[0])
    return [p for _, p in discovered]


def built_in_panels() -> list[Panel]:
    """:data:`PANELS` without those whose plugin this ChiSurf does not offer."""
    return [
        panel
        for panel in PANELS
        if not (panel.needs or panel.plugin)
        or (PLUGIN_ROOT / str(panel.needs or panel.plugin) / "manifest.json").is_file()
    ]


def all_panels(include_plugins: bool = True) -> list[Panel]:
    """Return all settings panels: built-ins plus dynamically discovered plugin panels."""
    if not include_plugins:
        return built_in_panels()
    plugin_panels = discover_plugin_panels()
    if not plugin_panels:
        return built_in_panels()
    plugin_by_key = {p.key: p for p in plugin_panels}
    merged: list[Panel] = []
    for p in built_in_panels():
        if p.key in plugin_by_key:
            merged.append(plugin_by_key.pop(p.key))
        else:
            merged.append(p)
    merged.extend(plugin_by_key.values())
    return merged


def resolve_factory(panel):
    """The ``make_app`` of a destination: its explicit ``entry``, else the plugin manifest's ``entrypoints.emtk``."""
    if panel.entry:
        module, name = panel.entry.split(":", 1)
        return getattr(importlib.import_module(module), name)
    if not panel.plugin:
        return None
    path = PLUGIN_ROOT / panel.plugin / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data.get("entrypoints", {}).get("emtk")
    if not entry:
        return None
    module, name = entry.split(":", 1)
    return getattr(importlib.import_module(module), name)


def visible_panels(panels, query):
    """The destinations whose name contains *query* (case-insensitive)."""
    query = (query or "").strip().casefold()
    return [p for p in panels if not query or query in p.label.casefold()]


def step_target(panels, current, delta):
    """The key one step *delta* (-1 or +1) from *current* in the full list, or ``None`` at an end."""
    keys = [p.key for p in panels]
    if current not in keys:
        return None
    index = keys.index(current) + delta
    return keys[index] if 0 <= index < len(keys) else None


class SettingsDocument:
    """A YAML/JSON document with validated atomic saves.

    With ``merge_defaults`` the main settings file is shown as the application loads it (packaged defaults under the
    user's values) and a save writes only what differs from the defaults.
    """

    def __init__(self, path, merge_defaults=False):
        self.path = Path(path)
        self.merge_defaults = merge_defaults
        self.text = ""
        self.saved_text = ""
        self.reload()

    @property
    def merged(self):
        return self.merge_defaults and self.path.name == "settings_chisurf.yaml"

    @property
    def dirty(self):
        return self.text != self.saved_text

    def reload(self):
        if self.merged:
            from chisurf.core.settings.settings_utils import get_chisurf_settings

            self.text = yaml.safe_dump(
                get_chisurf_settings(self.path, use_source_folder=False), sort_keys=False
            )
        else:
            self.text = self.path.read_text(encoding="utf-8") if self.path.exists() else "{}\n"
        self.saved_text = self.text

    def _overrides(self, value):
        """*value* without what equals the packaged defaults (the user's file records only their choices)."""
        import chisurf.core.settings as package
        from chisurf.core.settings.settings_utils import prune_defaults

        packaged = Path(package.__file__).parent / "settings_chisurf.yaml"
        if not packaged.is_file():
            return value
        defaults = yaml.safe_load(packaged.read_text(encoding="utf-8")) or {}
        pruned = prune_defaults(value, defaults)
        return pruned if isinstance(pruned, dict) else value

    def parse(self):
        if self.path.suffix.lower() == ".json":
            value = json.loads(self.text)
        else:
            value = yaml.safe_load(self.text)
        if not isinstance(value, (dict, list)):
            raise ValueError("Configuration must contain a mapping or list.")
        return value

    def save(self, path=None):
        # Validate before replacing any file. Keep exactly the edited text,
        # including comments and strings containing pipes.
        target = Path(path) if path is not None else self.path
        old = self.path
        self.path = target
        try:
            value = self.parse()
        except Exception:
            self.path = old
            raise
        text = self.text
        if self.merged and isinstance(value, dict):
            text = yaml.safe_dump(self._overrides(value), sort_keys=False)
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix="." + target.name + ".", dir=target.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(text)
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        self.saved_text = self.text
        return value
