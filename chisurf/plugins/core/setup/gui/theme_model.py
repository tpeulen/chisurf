"""The Settings ▸ Theme page's model: the themes there are, the one in use, and what the user changes.

A choice is :func:`chisurf.core.settings.theme.choose`: the running window takes it at once and
``gui.style_sheet`` keeps it for the next start. A change to every theme is
:func:`chisurf.core.settings.theme.change_options`, kept in ``gui.theme_options``. No drawing here; the form
is ``theme.view.json``.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from emtk import style
from emtk import theme as emtk_theme
from emtk.i18n import tr

from chisurf.core.settings import theme as stored_theme

#: The colours offered by name for the accent and the tint; any other is ``own``.
COLOURS = {
    "blue": "#3f7fd6",
    "teal": "#1f9c98",
    "green": "#3d9b5c",
    "orange": "#dd7a2b",
    "red": "#cf4b4b",
    "violet": "#8562cc",
}
#: The value of the corners' field that stands for "as the theme".
THEME_CORNERS = -1.0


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
        #: ``accent`` and ``tint`` while their colour is picked freely, also one of :data:`COLOURS`.
        self._free: set[str] = set()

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

    # -- changes to every theme --------------------------------------------------------- #
    def _change(self, **changes: Any) -> None:
        """Give every theme *changes* from now on, and keep them for the next start."""
        if not self.persist:
            emtk_theme.set_adjustments(emtk_theme.Adjustments(**{**self._options(), **changes}))
            self.status = tr("Applied.")
            return
        self.status = (
            tr("Applied and saved.")
            if stored_theme.change_options(**changes)
            else tr("Applied; the settings file could not be written.")
        )

    @staticmethod
    def _options() -> dict:
        """What is changed now, as emtk has it."""
        changes = emtk_theme.adjustments()
        return {name: getattr(changes, name) for name in stored_theme.OPTIONS}

    @property
    def compact(self) -> bool:
        """Whether rows stand close together."""
        return bool(self._options()["compact"])

    @compact.setter
    def compact(self, value: bool) -> None:
        self._change(compact=bool(value))

    @property
    def corners(self) -> float:
        """The radius of fields and buttons in pixels; :data:`THEME_CORNERS` as the theme has it."""
        value = self._options()["corners"]
        return THEME_CORNERS if value is None else float(value)

    @corners.setter
    def corners(self, value: float) -> None:
        self._change(corners=None if float(value) < 0.0 else float(value))

    def colour_choices(self) -> list:
        """``(value, label)`` pairs of the accent and of the tint."""
        return [
            ("theme", tr("As the theme")),
            ("blue", tr("Blue")),
            ("teal", tr("Teal")),
            ("green", tr("Green")),
            ("orange", tr("Orange")),
            ("red", tr("Red")),
            ("violet", tr("Violet")),
            ("own", tr("Own colour")),
        ]

    def _colour(self, name: str) -> str:
        """The changed colour *name* as ``"#rrggbb"``, or what the theme has in its place."""
        value = self._options()[name]
        if value is None:
            value = (
                style.button_role("primary", style.WINDOW_BG).fill
                if name == "accent"
                else style.WINDOW_BG
            )
        return "#{:02x}{:02x}{:02x}".format(*value[:3])

    def _colour_choice(self, name: str) -> str:
        """Which of :meth:`colour_choices` the colour *name* is."""
        if self._options()[name] is None:
            return "theme"
        if name in self._free:
            return "own"
        colour = self._colour(name)
        return next((key for key, value in COLOURS.items() if value == colour), "own")

    def _choose_colour(self, name: str, choice: str) -> None:
        self._free.discard(name)
        colour = COLOURS.get(choice)
        if choice == "own":
            self._free.add(name)
            # the greys of a theme are no colour to start from
            unset = name == "tint" and self._options()[name] is None
            colour = COLOURS["blue"] if unset else self._colour(name)
        self._change(**{name: colour})

    @property
    def accent_choice(self) -> str:
        """The accent: ``theme``, a name of :data:`COLOURS` or ``own``."""
        return self._colour_choice("accent")

    @accent_choice.setter
    def accent_choice(self, value: str) -> None:
        self._choose_colour("accent", str(value))

    @property
    def accent(self) -> str:
        """The colour the accent takes its hue from, ``"#rrggbb"``."""
        return self._colour("accent")

    @accent.setter
    def accent(self, value: str) -> None:
        self._change(accent=str(value))

    @property
    def tint_choice(self) -> str:
        """The colour the greys lean to: ``theme``, a name of :data:`COLOURS` or ``own``."""
        return self._colour_choice("tint")

    @tint_choice.setter
    def tint_choice(self, value: str) -> None:
        self._choose_colour("tint", str(value))

    @property
    def tint(self) -> str:
        """The colour the greys take their hue from, ``"#rrggbb"``."""
        return self._colour("tint")

    @tint.setter
    def tint(self, value: str) -> None:
        self._change(tint=str(value))

    def switch_choices(self) -> list:
        """``(value, label)`` pairs of what a theme has or has not."""
        return [("theme", tr("As the theme")), ("on", tr("On")), ("off", tr("Off"))]

    def _switch(self, name: str) -> str:
        return {None: "theme", True: "on", False: "off"}[self._options()[name]]

    def _set_switch(self, name: str, value: str) -> None:
        self._change(**{name: {"theme": None, "on": True, "off": False}[str(value)]})

    @property
    def outlines(self) -> str:
        """Lines round fields, tables and tool bars: ``theme``, ``on`` or ``off``."""
        return self._switch("outlines")

    @outlines.setter
    def outlines(self, value: str) -> None:
        self._set_switch("outlines", value)

    @property
    def table_lines(self) -> str:
        """Lines between the columns of a table: ``theme``, ``on`` or ``off``."""
        return self._switch("table_lines")

    @table_lines.setter
    def table_lines(self, value: str) -> None:
        self._set_switch("table_lines", value)

    @property
    def shadows(self) -> str:
        """Shadows of windows and menus: ``theme``, ``on`` or ``off``."""
        return self._switch("shadows")

    @shadows.setter
    def shadows(self, value: str) -> None:
        self._set_switch("shadows", value)

    @property
    def changed(self) -> bool:
        """Whether anything is changed about the themes."""
        return self._options() != stored_theme.OPTIONS

    def remove_changes(self) -> None:
        """Every theme as it was made, applied and saved."""
        self._free.clear()
        self._change(**stored_theme.OPTIONS)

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
        """The shipped theme again, without a change to it, applied and saved."""
        self.remove_changes()
        self.choose(stored_theme.DEFAULT)

    def open_fonts(self) -> None:
        """Ask the Settings window for its *Fonts* page."""
        self.destination = "fonts"

    def edit_style_sheets(self) -> None:
        """Ask the Settings window for its *Styles* page."""
        self.destination = "style"


__all__ = ["COLOURS", "THEME_CORNERS", "ThemeEntry", "ThemeSettingsModel"]
