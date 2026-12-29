"""The curves' colours: one colour per curve name, the same in every plot.

A curve is named the same wherever it is drawn -- a detector ``G``, an input ``GVV``, a PIE
channel ``GR`` in the running trace, the decays, the top bar's counts; an FCS curve by its
correlation (``G×R``) -- so a colour set once applies everywhere that name is drawn. The
colours are a named palette (the FCS curves' and the channels' own), offered by name in the
Settings' tables, each cell filled with its colour (Count rates; Correlation). A curve with no
colour set keeps the one its plot gives it.
"""

from __future__ import annotations

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost

#: name -> "#rrggbb": the FCS palette, then the channels' (detector, perpendicular, the
#: directly excited acceptor's magenta)
NAMED = {
    "blue": "#4c9be8",
    "green": "#3fbf5a",
    "red": "#e8564c",
    "amber": "#f2b134",
    "violet": "#a66de0",
    "teal": "#2ec4c4",
    "pink": "#e86fb0",
    "olive": "#9bbf3f",
    "orange": "#e88a3c",
    "slate": "#8a9bb0",
    "khaki": "#c9c94c",
    "indigo": "#6d7de0",
    "jade": "#3fbf9b",
    "silver": "#d0d0d0",
    "light green": "#4dd959",
    "dark green": "#1a8033",
    "light red": "#f24d40",
    "dark red": "#99261f",
    "magenta": "#bf40bf",
    "yellow": "#f2cc33",
    "white": "#f0f0f0",
}


def hex_rgba(colour: str) -> tuple[float, float, float, float]:
    c = colour.lstrip("#")
    r, g, b = (int(c[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return r, g, b, 1.0


def colour_choices() -> list[dict]:
    """The palette as a table cell's choices: every name."""
    return [{"value": n, "label": tr(n)} for n in NAMED]


def colour_backgrounds() -> dict[str, str]:
    """A table column's ``background`` map: each colour name filled with its colour."""
    return dict(NAMED)


class CurveColoursMixin(RecordHost):
    """The Record model's curve colours (mixed into it)."""

    #: curve name -> palette name (only the colours set by the user)
    curve_colours: dict | None = None

    def default_colour_name(self, name: str) -> str | None:
        """The palette colour a curve has when none is set: a count rate's (by its detection,
        :meth:`rate_default_colour`), else an FCS curve's (by its place among the setup's
        correlations, :meth:`correlation_default_colour`); None for another curve."""
        for hook in ("rate_default_colour", "correlation_default_colour"):
            fn = getattr(self, hook, None)
            found = fn(str(name)) if callable(fn) else None
            if found in NAMED:
                return found
        return None

    def colour_name(self, name: str) -> str | None:
        """The palette colour *name* is drawn in: the one set for it, else its default."""
        chosen = (self.curve_colours or {}).get(str(name))
        return chosen if chosen in NAMED else self.default_colour_name(name)

    def curve_colour(self, name: str, default):
        """*name*'s colour as RGBA: the one set for it, else its default from the palette,
        else *default* (an RGBA tuple or a ``#rrggbb`` string) for a curve the tables do not
        list."""
        chosen = self.colour_name(name)
        if chosen in NAMED:
            return hex_rgba(NAMED[chosen])
        return hex_rgba(default) if isinstance(default, str) else default

    def chosen_colour(self, name: str, default):
        """The colour the user set for *name* (or for its short name: ``G`` for ``G (1)``), else
        *default*: a decay without one stays in its detector's colour, although a correlation of
        the same name has a place, and with it a colour, in the FCS palette."""
        colours = self.curve_colours or {}
        for key in (str(name), str(name).split(" (", 1)[0]):
            if colours.get(key) in NAMED:
                return hex_rgba(NAMED[colours[key]])
        return default

    def set_curve_colour(self, name: str, colour: str) -> None:
        """Set *name*'s colour (a palette name); its default (or ``""``) clears the setting."""
        colours = dict(self.curve_colours or {})
        if colour in NAMED and colour != self.default_colour_name(name):
            colours[str(name)] = colour
        else:
            colours.pop(str(name), None)
        self.curve_colours = colours


__all__ = ["CurveColoursMixin", "NAMED", "colour_backgrounds", "colour_choices", "hex_rgba"]
