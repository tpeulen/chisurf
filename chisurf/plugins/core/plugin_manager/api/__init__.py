"""The logic of the plugin manager without its window: rows, settings, install, icons."""

from chisurf.plugins.core.plugin_manager.api.icons import AIIconRateLimitError
from chisurf.plugins.core.plugin_manager.api.records import (
    PluginRow,
    collect_rows,
    health_of,
)
from chisurf.plugins.core.plugin_manager.api.settings_io import (
    PluginSettings,
)

__all__ = [
    "AIIconRateLimitError",
    "PluginRow",
    "PluginSettings",
    "collect_rows",
    "health_of",
]
