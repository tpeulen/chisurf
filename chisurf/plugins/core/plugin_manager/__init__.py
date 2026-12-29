"""Plugin Manager: enable, disable, install and remove ChiSurf plugins.

The window is the native emtk app in :mod:`.gui.app`; importing this package needs no Qt binding.
"""

from __future__ import annotations

from chisurf.plugins.core.plugin_manager.api.icons import AIIconRateLimitError
from chisurf.plugins.core.plugin_manager.api.records import read_module_docstring

__all__ = ["AIIconRateLimitError", "read_module_docstring"]
