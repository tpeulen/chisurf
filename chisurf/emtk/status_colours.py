"""The colour of a status text -- good, a warning, an error, a hint -- from the window's theme.

A tool that says "in spec" in green or "stopped" in red names the status here and gets the
colour the theme in effect has for it (:mod:`emtk.theme`), readable on its window::

    from chisurf.emtk.status_colours import STATUS

    im.text_colored(STATUS["warn"], message)

Look it up while drawing, never into a module constant: the user may change the theme.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

#: status -> the colour of :mod:`emtk.style` it is written in
_NAMES = {
    **dict.fromkeys(("ok", "good", "green", "success"), "TEXT_TIP"),
    **dict.fromkeys(("warn", "warning", "amber", "yellow"), "TEXT_WARNING"),
    **dict.fromkeys(("bad", "error", "fail", "red"), "TEXT_DANGER"),
    **dict.fromkeys(("running", "note", "blue"), "TEXT_NOTE"),
    **dict.fromkeys(("info", "grey", "none"), "DIM"),
}


class _Status(Mapping):
    """``{status: colour}``, read from the theme at every look-up."""

    def __getitem__(self, status: str) -> tuple:
        from emtk import style

        return getattr(style, _NAMES[status])

    def __iter__(self) -> Iterator[str]:
        return iter(_NAMES)

    def __len__(self) -> int:
        return len(_NAMES)


#: The colours, by status or by the name of a signal light (``green``, ``amber``, ``red``, ``grey``).
STATUS: Mapping[str, tuple] = _Status()
