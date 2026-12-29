"""The window's theme: ``gui.style_sheet`` in ``settings_chisurf.yaml``, else ``gui.theme`` (``dark``).

The look itself is emtk's (:mod:`emtk.theme`: colours, distances, rounding and face, for
windows, docks, tabs, tables, fields, menus, plots and the workspace). This module only keeps
which one the user chose: :func:`apply_stored` hands it to emtk at startup, :func:`choose`
switches the running window and writes the choice, so the next start opens in it too.
What the user changes about every theme -- compact or roomy, corners, accent, tint, outlines,
table lines, shadows -- is ``gui.theme_options`` (:func:`options`, :func:`change_options`).
Qt-free: the emtk shell's Settings menu calls these.
"""

from __future__ import annotations

import logging

_log = logging.getLogger(__name__)

#: Key of the choice under ``gui``.
KEY = "theme"
#: The theme a missing or unknown setting falls back to.
DEFAULT = "dark"
#: Key of what the user changes about every theme, under ``gui``.
OPTIONS_KEY = "theme_options"
#: The changes there are, each with the value that changes nothing (:class:`emtk.theme.Adjustments`).
OPTIONS = {
    "compact": True,
    "corners": None,
    "accent": None,
    "tint": None,
    "outlines": None,
    "table_lines": None,
    "shadows": None,
}


def stored() -> str:
    """The stored theme name (``gui.theme``), or :data:`DEFAULT` when unset or unknown."""
    try:
        from chisurf.core.settings import cs_settings

        name = str((cs_settings.get("gui") or {}).get(KEY) or DEFAULT).strip().lower()
    except Exception:  # noqa: BLE001 - unreadable settings: the default look
        return DEFAULT
    from emtk.theme import THEMES

    return name if name in THEMES else DEFAULT


def options() -> dict:
    """What the user changes about every theme: a value for each name of :data:`OPTIONS`.

    A stored value that cannot be used counts as none, and the log says which.
    """
    from emtk.theme import Adjustments

    from chisurf.core.settings import cs_settings

    given = (cs_settings.get("gui") or {}).get(OPTIONS_KEY)
    found = dict(OPTIONS)
    for name, value in (given if isinstance(given, dict) else {}).items():
        if name not in OPTIONS or value is None:
            continue
        try:
            if name not in ("corners", "accent", "tint") and not isinstance(value, bool):
                raise ValueError(f"{value!r} is neither true nor false")
            Adjustments(**{name: value})
        except (TypeError, ValueError) as error:
            _log.warning("gui.%s.%s is left out: %s", OPTIONS_KEY, name, error)
            continue
        found[name] = value
    return found


def apply_options() -> None:
    """Give emtk what the user changes about every theme; the running window takes it at once."""
    from emtk import theme

    theme.set_adjustments(theme.Adjustments(**options()))


def change_options(**changes) -> bool:
    """Change entries of :func:`options` in the running window and keep them for the next start.

    Parameters
    ----------
    **changes
        Names of :data:`OPTIONS`; the value there takes a change back.

    Returns
    -------
    bool
        True when the settings file was written.

    Raises
    ------
    KeyError, ValueError
        For a name that is not an option, or a value it cannot have.
    """
    from emtk import theme

    from chisurf.core.settings.settings_utils import set_gui_setting

    unknown = set(changes) - set(OPTIONS)
    if unknown:
        raise KeyError(f"{sorted(unknown)} are not among {sorted(OPTIONS)}")
    wanted = {**options(), **changes}
    theme.set_adjustments(theme.Adjustments(**wanted))
    return set_gui_setting(OPTIONS_KEY, wanted)


def _source(name: str):
    """What *name*, a theme or a style sheet with or without ``.css``, stands for.

    A sheet in the user's folder goes first, then a theme of emtk, then a sheet of emtk.

    Returns
    -------
    tuple
        ``(stem, path)`` of a sheet, ``(stem, None)`` of a theme.
    """
    import pathlib

    from emtk import styles as emtk_styles
    from emtk import theme

    from chisurf.core.settings import get_path

    stem = name.removesuffix(".css")
    sheet = get_path("settings") / "styles" / f"{stem}.css"
    if pathlib.PurePath(stem).name == stem and sheet.is_file():
        return stem, sheet
    if stem in theme.THEMES:
        return stem, None
    shipped = emtk_styles.get_stylesheet_path(stem)
    if shipped is None:
        raise KeyError(
            f"{name!r} is not a theme or style sheet ({', '.join(sorted(theme.THEMES))})"
        )
    return stem, shipped


def _apply(name: str, styles=()) -> str:
    """Give emtk the look *name* (:func:`_source`); returns the name without ``.css``."""
    from emtk import theme

    stem, sheet = _source(name)
    if sheet is not None:
        return theme.apply_stylesheet(sheet, name=stem, styles=styles)
    theme.apply_theme(stem, styles=styles)
    return stem


def read(name: str):
    """The :class:`emtk.theme.Theme` that :func:`choose` would apply for *name*, without applying it.

    It is the plain one: what the user changes about every theme (:func:`options`) lies over it when
    it is drawn.
    """
    from emtk import theme
    from emtk.stylesheet import read_stylesheet

    stem, sheet = _source(name)
    return theme.THEMES[stem] if sheet is None else read_stylesheet(sheet, name=stem)


def label(name: str) -> str:
    """The name a menu or a settings page shows for theme or style sheet *name*."""
    from emtk.i18n import tr

    stem = name.removesuffix(".css")
    shipped = {
        "dark": tr("Dark"),
        "light": tr("Light"),
        "dark_blue": tr("Dark Blue"),
        "dark_green": tr("Dark Green"),
        "dark_orange": tr("Dark Orange"),
        "dark_violet": tr("Dark Violet"),
        "classic_dark": tr("Classic Dark"),
        "classic_light": tr("Classic Light"),
    }
    return shipped.get(stem) or stem.replace("_", " ").title()


def apply_stored(styles=()) -> str:
    """Apply the stored theme or style sheet to emtk (and to *styles* that already exist); returns its name."""
    from emtk import theme

    try:
        apply_options()
    except Exception:  # noqa: BLE001 - neither must a change to it
        _log.warning("Could not apply gui.%s", OPTIONS_KEY, exc_info=True)
    try:
        from chisurf.core.settings import cs_settings

        sheet = str((cs_settings.get("gui") or {}).get("style_sheet") or "").strip()
    except Exception:  # noqa: BLE001 - unreadable settings: the default look
        sheet = ""
    for name in (sheet, stored()):
        if not name:
            continue
        try:
            return _apply(name, styles)
        except Exception:  # noqa: BLE001 - a theme must never stop the window from starting
            _log.warning("Could not apply the style %r", name, exc_info=True)
    theme.apply_theme(DEFAULT, styles=styles)
    return DEFAULT


def stored_style() -> str:
    """The stored style sheet file name, or the stored theme's."""
    try:
        from chisurf.core.settings import cs_settings

        name = str((cs_settings.get("gui") or {}).get("style_sheet") or "").strip()
        if name:
            return name
    except Exception:
        pass
    return f"{stored()}.css"


#: ``(directory stamps, names, when checked)`` of the last :func:`available_styles` listing.
_STYLES_CACHE: tuple | None = None
#: Seconds the listing is trusted before the folders' modification times are looked at again.
STYLES_RECHECK_S = 2.0


def _style_dirs() -> list:
    """The folders style sheets are listed from: emtk's and the user's."""
    import pathlib

    from chisurf.core.settings import get_path

    dirs = []
    try:
        from emtk import styles as emtk_styles

        dirs.append(pathlib.Path(emtk_styles.__file__).parent)
    except Exception:  # noqa: BLE001 - listed without emtk's
        pass
    try:
        dirs.append(get_path("settings") / "styles")
    except Exception:  # noqa: BLE001 - no settings folder: none of the user's
        pass
    return dirs


def available_styles() -> list[str]:
    """Return all available stylesheet names (.css).

    The shell builds its menus every frame and each asks for this list: it is listed again only
    when one of the style folders changed (their modification times, looked at every
    :data:`STYLES_RECHECK_S`), never per frame -- the globs cost 4-12 ms a frame.
    """
    global _STYLES_CACHE
    import time

    cached = _STYLES_CACHE
    now = time.monotonic()
    if cached is not None and now - cached[2] < STYLES_RECHECK_S:
        return list(cached[1])
    found: list[tuple[str, int | None]] = []
    for folder in _style_dirs():
        try:
            found.append((str(folder), folder.stat().st_mtime_ns))
        except OSError:
            found.append((str(folder), None))
    stamps = tuple(found)
    if cached is not None and cached[0] == stamps:
        _STYLES_CACHE = (stamps, cached[1], now)
        return list(cached[1])
    styles = _list_styles()
    _STYLES_CACHE = (stamps, tuple(styles), now)
    return styles


#: The order of the shipped looks in a menu; what else there is follows by name.
_FIRST = ("dark", "light", "dark_blue", "dark_green", "dark_orange", "dark_violet")
_LAST = ("classic_dark", "classic_light")


def _list_styles() -> list[str]:
    """The style sheet names, listed from the folders (:func:`available_styles` keeps them)."""
    found = {sheet.stem for folder in _style_dirs() for sheet in folder.glob("*.css")}
    others = sorted(found.difference(_FIRST, _LAST))
    return [f"{stem}.css" for stem in (*_FIRST, *others, *_LAST)]


def choose(name: str, styles=()) -> bool:
    """Switch the running window to theme or style sheet *name* and keep it for the next start.

    Parameters
    ----------
    name : str
        A theme name (``"dark"``, ``"classic_light"``) or style sheet file name (``"dark_blue.css"``).
    styles : iterable of emtk.im_core.Style
        Styles the caller keeps (an app with a style of its own) that should switch too.

    Returns
    -------
    bool
        True when the choice was written to the user's settings file.

    Raises
    ------
    KeyError
        For a name that is neither a theme nor a style sheet.
    """
    from emtk import theme

    from chisurf.core.settings.settings_utils import update_settings_section

    sheet_name = f"{_apply(name, styles)}.css"
    base_theme = "light" if theme.is_light() else "dark"
    try:
        import chisurf.core.settings as settings

        settings.cs_settings.setdefault("gui", {})[KEY] = base_theme
        settings.cs_settings.setdefault("gui", {})["style_sheet"] = sheet_name
        if hasattr(settings, "gui") and isinstance(settings.gui, dict):
            settings.gui[KEY] = base_theme
            settings.gui["style_sheet"] = sheet_name
    except Exception:
        pass

    return update_settings_section("gui", {KEY: base_theme, "style_sheet": sheet_name})


__all__ = [
    "DEFAULT",
    "KEY",
    "OPTIONS",
    "OPTIONS_KEY",
    "apply_options",
    "apply_stored",
    "available_styles",
    "change_options",
    "choose",
    "label",
    "options",
    "read",
    "stored",
    "stored_style",
]
