"""The Settings ▸ Theme page's model: the themes there are, the one in use, and choosing another.

A choice is :func:`chisurf.core.settings.theme.choose`: the running window takes it at once and
``gui.style_sheet`` keeps it for the next start. Qt-free; the form is ``theme.view.json``.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from emtk import theme as emtk_theme
from emtk.i18n import tr

from chisurf.core.settings import theme as stored_theme


class ThemeEntry(NamedTuple):
    """One card of the page."""

    #: Theme or style sheet name without ``.css``.
    name: str
    #: What the card is called.
    label: str
    #: The :class:`emtk.theme.Theme` its sample is drawn in.
    look: Any
    #: Whether it comes from a style sheet the user made or changed.
    own: bool


class ThemeSettingsModel:
    """Backing model of ``theme.view.json``.

    Parameters
    ----------
    persist : bool
        Write every change to the settings file (off in tests that must not touch it).
    """

    def __init__(self, persist: bool = True) -> None:
        self.persist = bool(persist)
        #: One line saying what the last change did.
        self.status = tr("Changes apply at once and are kept for the next start.")
        #: Key of the settings page the user asked for, until the hub has opened it.
        self.destination = ""
        self._entries: list[ThemeEntry] = []
        self._stamps: tuple | None = None

    # -- the themes ------------------------------------------------------------------- #
    def entries(self) -> list[ThemeEntry]:
        """Every theme and style sheet, the shipped ones first; read again only when a file changed."""
        stamps = tuple((name, self._stamp(name)) for name in stored_theme.available_styles())
        if stamps != self._stamps:
            self._stamps = stamps
            self._entries = [
                entry for name, _stamp in stamps if (entry := self._read(name)) is not None
            ]
        return self._entries

    @staticmethod
    def _stamp(name: str) -> int | None:
        """When the user's sheet *name* was last written (``None``: there is none)."""
        from chisurf.core.settings import get_path

        try:
            return (get_path("settings") / "styles" / name).stat().st_mtime_ns
        except OSError:
            return None

    @staticmethod
    def _read(name: str) -> ThemeEntry | None:
        """The card of style *name*; none for a sheet that cannot be read."""
        from emtk.styles import get_stylesheet_path

        from chisurf.core.settings import get_path

        stem = name.removesuffix(".css")
        own = get_path("settings") / "styles" / name
        shipped = get_stylesheet_path(stem)
        try:
            changed = own.is_file() and (
                shipped is None or own.read_bytes() != shipped.read_bytes()
            )
            look = stored_theme.read(name)
        except (OSError, UnicodeError, KeyError, ValueError):
            return None
        return ThemeEntry(stem, stored_theme.label(name), look, changed)

    @property
    def current(self) -> str:
        """The name of the theme the window is drawn in."""
        return emtk_theme.current_theme()

    def choose(self, name: str) -> None:
        """Draw the window in theme *name* from now on, and keep it for the next start."""
        label = stored_theme.label(name)
        if not self.persist:
            stored_theme._apply(name)
            self.status = tr("{theme}: applied.").format(theme=label)
            return
        self.status = (
            tr("{theme}: applied and saved.")
            if stored_theme.choose(name)
            else tr("{theme}: applied; the settings file could not be written.")
        ).format(theme=label)

    # -- dialogs ---------------------------------------------------------------------- #
    @property
    def modal_blur(self) -> bool:
        """Whether what is behind an open dialog is blurred."""
        from emtk.backdrop import modal_blur

        return modal_blur()

    @modal_blur.setter
    def modal_blur(self, value: bool) -> None:
        from emtk.backdrop import set_modal_blur

        set_modal_blur(bool(value))
        if self.persist:
            from chisurf.core.settings.settings_utils import set_modal_blur as save

            self.status = (
                tr("Applied and saved.")
                if save(bool(value))
                else tr("Applied; the settings file could not be written.")
            )

    # -- actions ---------------------------------------------------------------------- #
    def reset_defaults(self) -> None:
        """The shipped theme again, applied and saved."""
        self.choose(stored_theme.DEFAULT)

    def edit_style_sheets(self) -> None:
        """Ask the Settings window for its *Styles* page."""
        self.destination = "style"


__all__ = ["ThemeEntry", "ThemeSettingsModel"]
