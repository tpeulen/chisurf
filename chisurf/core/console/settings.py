"""Settings resolution for the chinsole console.

Every key is optional. The defaults here are what the console uses when
``gui.console`` is absent from ``settings_chisurf.yaml``.

Plain data, read by the engine, its head-less tests and the emtk shell's console
(:mod:`chisurf.emtk.console`).
"""

from __future__ import annotations

import typing

__all__ = [
    "DEFAULTS",
    "console_settings",
    "console_init_source",
]


#: Console settings and their defaults. ``0`` means "derive it" for the numeric
#: sizing keys, so a user who wants the console font to follow the editor's does
#: not have to keep two numbers in sync.
DEFAULTS: dict[str, typing.Any] = {
    "theme": "auto",
    "font_family": "",
    "font_size": 0,
    "max_blocks": 5000,
    "max_output_chars": 500_000,
    "flush_interval_ms": 30,
    "completion": "popup",
    "calltips": True,
    "paging": "vsplit",
    "history_length": 5000,
    "banner": True,
    "confirm_exit": True,
    "ansi_colors": True,
    "images": True,
    "image_max_width": 0,
    "autoindent": True,
}


def console_settings() -> dict[str, typing.Any]:
    """Return the ``gui.console`` block merged over :data:`DEFAULTS`.

    Returns
    -------
    dict
        Never missing a key, so callers index rather than ``.get`` with a
        second copy of the default.
    """
    resolved = dict(DEFAULTS)
    try:
        import chisurf.core.settings

        block = chisurf.core.settings.gui.get("console") or {}
    except Exception:
        return resolved
    for key, value in block.items():
        if key in resolved:
            resolved[key] = value
    if not resolved["font_family"]:
        # No console face of its own: the editor face of Settings ▸ Fonts (``gui.fonts.code``),
        # when it names a family -- a generic such as ``monospace`` leaves the view's default.
        resolved["font_family"] = _named_code_family(chisurf.core.settings.gui.get("fonts"))
    return resolved


def _named_code_family(fonts: typing.Any) -> str:
    """The first named (non-generic) family of ``gui.fonts.code``, or ``""``."""
    code = fonts.get("code") if isinstance(fonts, dict) else None
    family = code.get("family", "") if isinstance(code, dict) else code
    generics = {"monospace", "prose", "sans-serif", "sans", "serif", "auto"}
    for part in str(family or "").split(","):
        if part.strip() and part.strip().casefold() not in generics:
            return part.strip()
    return ""


def console_init_source() -> str:
    """Return the startup snippet to run in a fresh console.

    Returns
    -------
    str
        Empty when the setting is absent or blank.

    Notes
    -----
    A snippet may use IPython spellings such as ``%config`` and
    ``get_ipython().cache_size = 0``: see :mod:`chisurf.core.console.magics_builtin`
    and ``Shell.cache_size``.
    """
    try:
        import chisurf.core.settings

        return str(chisurf.core.settings.gui.get("console_init") or "")
    except Exception:
        return ""
