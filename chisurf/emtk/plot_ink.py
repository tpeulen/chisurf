"""Colours of curves and notes that can be seen in the dark theme and in the light one.

A curve drawn in white is lost on the light theme's plot, one in black on the dark theme's. A tool
takes :func:`ink` for its neutral curve (the measured data beside coloured fits) and passes any
other fixed colour through :func:`readable`, which leaves it as it is where it can be seen.
``test/test_plot_colours.py`` finds a fixed colour that is lost in one of the themes.
"""

from __future__ import annotations

from typing import Any

from emtk import style

__all__ = ["LEAST_CONTRAST", "LEAST_FOR_TEXT", "ink", "readable", "readable_text", "rgba"]

#: The contrast (1: none, 21: black on white) under which a line counts as lost.
LEAST_CONTRAST = 1.8
#: The same for a text, whose strokes are finer.
LEAST_FOR_TEXT = 3.0


def rgba(colour: Any) -> tuple[int, int, int, int]:
    """*colour* as RGBA 0..255; a tuple of floats up to 1.0 is read as 0..1."""
    values = [float(v) for v in tuple(colour)]
    if any(isinstance(v, float) for v in tuple(colour)) and max(values) <= 1.0:
        values = [v * 255.0 for v in values]
    r, g, b = (int(round(v)) for v in values[:3])
    return (r, g, b, int(round(values[3])) if len(values) > 3 else 255)


def _light() -> bool:
    return not style.is_dark(style.WINDOW_BG)


def ink(alpha: int = 255) -> tuple[int, int, int, int]:
    """The neutral colour of the theme in effect: near white on dark, near black on light."""
    r, g, b = tuple(style.TEXT)[:3]
    return (int(r), int(g), int(b), int(alpha))


def readable(
    colour: Any, least: float = LEAST_CONTRAST, ground: Any = None
) -> tuple[int, int, int, int]:
    """*colour* where it can be seen on *ground* (the theme's plots), else the nearest that can.

    A grey, white or black that is lost becomes :func:`ink`; a hue keeps its hue and gets darker
    on the light theme (lighter on the dark one) until it has the contrast *least*.
    """
    r, g, b, a = rgba(colour)
    if ground is None:
        ground = (255, 255, 255) if _light() else tuple(style.PLOT_BG)[:3]
    if style.contrast_ratio((r, g, b), ground) >= least:
        return (r, g, b, a)
    if max(r, g, b) - min(r, g, b) <= 24:
        return ink(a)
    towards = (0, 0, 0) if _light() else (255, 255, 255)
    for step in range(1, 20):
        mixed = style.lerp_colour((r, g, b, 255), (*towards, 255), step / 20.0)
        if style.contrast_ratio(mixed, ground) >= least:
            return (mixed[0], mixed[1], mixed[2], a)
    return ink(a)


def readable_text(colour: Any) -> tuple[int, int, int, int]:
    """:func:`readable` for a text in a fixed colour, on the grey of a window."""
    return readable(colour, LEAST_FOR_TEXT, tuple(style.WINDOW_BG)[:3])
