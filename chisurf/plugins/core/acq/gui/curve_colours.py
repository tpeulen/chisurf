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

#: name -> "#rrggbb": the FCS palette, then the channels' (detector, perpendicular, the
#: directly excited acceptor's magenta)
NAMED = {
    "blue": "#4c9be8", "green": "#3fbf5a", "red": "#e8564c", "amber": "#f2b134",
    "violet": "#a66de0", "teal": "#2ec4c4", "pink": "#e86fb0", "olive": "#9bbf3f",
    "orange": "#e88a3c", "slate": "#8a9bb0", "khaki": "#c9c94c", "indigo": "#6d7de0",
    "jade": "#3fbf9b", "silver": "#d0d0d0",
    "light green": "#4dd959", "dark green": "#1a8033", "light red": "#f24d40",
    "dark red": "#99261f", "magenta": "#bf40bf", "yellow": "#f2cc33", "white": "#f0f0f0",
}


def hex_rgba(colour: str) -> tuple[float, float, float, float]:
    c = colour.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (1.0,)


def colour_choices() -> list[dict]:
    """The palette as a table cell's choices: ``""`` (the plot's own) and every name."""
    return [{"value": "", "label": tr("(the plot's)")}] + [{"value": n, "label": tr(n)}
                                                          for n in NAMED]


def colour_backgrounds() -> dict[str, str]:
    """A table column's ``background`` map: each colour name filled with its colour."""
    return dict(NAMED)


class CurveColoursMixin:
    """The Record model's curve colours (mixed into it)."""

    #: curve name -> palette name (only the colours set by the user)
    curve_colours: dict | None = None

    def curve_colour(self, name: str, default):
        """*name*'s colour as RGBA: the one set for it, else *default* (an RGBA tuple or a
        ``#rrggbb`` string)."""
        chosen = (self.curve_colours or {}).get(str(name))
        if chosen in NAMED:
            return hex_rgba(NAMED[chosen])
        return hex_rgba(default) if isinstance(default, str) else default

    def set_curve_colour(self, name: str, colour: str) -> None:
        """Set *name*'s colour (a palette name); ``""`` gives it back to its plot."""
        colours = dict(self.curve_colours or {})
        if colour in NAMED:
            colours[str(name)] = colour
        else:
            colours.pop(str(name), None)
        self.curve_colours = colours


__all__ = ["CurveColoursMixin", "NAMED", "colour_backgrounds", "colour_choices", "hex_rgba"]
