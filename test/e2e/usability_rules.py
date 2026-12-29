"""Rules a tool window keeps for the person in front of it, read off one drawn frame.

The sweeps ask whether every control can be pressed. These rules ask whether a person finds the next
step: they need no knowledge of the tool, only the drawn texts and the recorded controls
(:func:`test.e2e.compute_sweep.control_recorder`). Units are checked in the specs themselves
(``test/test_view_spec_labels.py``). ``STRICT`` rules fail the sweep, the others are
listed in the result (``usability``) for a person to look at.

==================  ==============================================================================
``stop at rest``    a Stop or Cancel that can be pressed while nothing runs (a Cancel beside Save, OK
                    or their like leaves a form and is no Stop)
``path``            a whole folder path where the name says it (the path belongs in the tooltip)
``exception``       the name of a Python exception in a message
``empty example``   after Load example the window still says how to get data ("No image yet: pick one,
                    or load the example.", "The workspace has no photons yet")
``no next step``    a tool that opens with nothing to press but Help
``hidden step``     the button that computes is reached by scrolling only
``header``          Help, Guide or Load example away from the top of the tool
``twice``           two buttons with the same caption for the whole tool (Help, Guide, Load example)
``stretched``       a button drawn several times wider than its caption
``silent``          a button after which the window looks as before although nothing ran: it could
                    not act, and neither a greyed state nor a message says so (found by the sweep,
                    which presses it)
``no stop``         a job of more than five seconds that neither the tool nor the shell's busy card
                    can end (found by the sweep, which starts it)
==================  ==============================================================================
"""

from __future__ import annotations

import re

#: Rules that fail the sweep; the rest is recorded.
STRICT = frozenset({"stop at rest", "exception", "empty example"})

#: Buttons whose second press rightly changes nothing: the result or the view is already there.
REPEATABLE = re.compile(
    r"(reset|refresh|reload|redraw|recalc|auto|fit view|update|rescan|load example|restart)", re.I
)

BUTTONS = frozenset({"button", "small_button"})
HEADER = ("Help", "Guide", "Load example")
#: Height of the strip at the top of a tool its header lives in, a workflow hub's title included.
HEADER_HEIGHT = 110.0
#: Width of a character of the interface font, about.
CHARACTER = 7.5

_STOP = re.compile(r"^\W*(stop|abort|cancel)\b", re.I)
#: The other way out of a form: beside it, Cancel stops nothing.
_ACCEPT = re.compile(r"^(save|ok|apply|switch|use|accept|create|add|close|sign in|log ?in)\b", re.I)
_PATH = re.compile(r"((?<![\w.~])/(?:home|Users|tmp|var|private|mnt|data)/\S+|\b[A-Z]:\\\S+)")
_EXCEPTION = re.compile(r"\b[A-Z][A-Za-z]*(?:Error|Exception|Warning)\b:?")
_COMPUTE = re.compile(
    r"^\W*(\d+\.\s*)?(run|compute|calculate|analy[sz]e|fit|simulate|estimate|correlate|process|"
    r"measure|detect|generate|convert|build)\b",
    re.I,
)


#: A tool without data tells how to get some: "No image yet: pick one, or load the example."
_WANTS_EXAMPLE = re.compile(
    r"^(?:(?:No|Nothing|Not run|Pick|Choose|Drop|Press)\b.*\bload (?:the )?example\b"
    r"|(?-i:The workspace has no\b))",  # a wrapped line may end before "yet"
    re.I,
)


def is_stop(row: dict) -> bool:
    """Whether a recorded control ends a job: Stop, Abort or Cancel."""
    return bool(_STOP.search(str(row.get("label"))))


def caption(row: dict) -> str:
    """The caption of a control without its id, its picture and its spaces."""
    text = str(row.get("label") or "").split("##", 1)[0]
    return re.sub(r"^[^\w(]+", "", text).strip()


def _inside(rect, x: float, y: float) -> bool:
    return rect[0] <= x <= rect[0] + rect[2] and rect[1] <= y <= rect[1] + rect[3]


def visible_part(row: dict, size) -> tuple | None:
    """The part of the control the window shows, or None."""
    x, y, w, h = row["rect"]
    left, top, right, bottom = x, y, x + w, y + h
    clip = row.get("clip_rect")
    if clip:
        left, top = max(left, clip[0]), max(top, clip[1])
        right, bottom = min(right, clip[0] + clip[2]), min(bottom, clip[1] + clip[3])
    right, bottom = min(right, size[0]), min(bottom, size[1])
    left, top = max(left, 0.0), max(top, 0.0)
    if right - left < 0.5 * w or bottom - top < 0.5 * h:
        return None
    return left, top, right - left, bottom - top


def _leaves_a_form(row: dict, buttons) -> bool:
    """Whether *row* is the Cancel of a form: a Save, OK or their like stands in the same line."""
    if not caption(row).lower().startswith("cancel"):
        return False
    return any(
        part and _ACCEPT.search(caption(other)) and abs(other["rect"][1] - row["rect"][1]) < 4.0
        for other, part in buttons
    )


def usability_findings(texts, rows, size, *, state: str = "", at_rest: bool = True):
    """``(rule, what)`` pairs of one frame.

    Parameters
    ----------
    texts : iterable
        The painter's texts, ``(x, y, w, h, align, text, ...)``.
    rows : list[dict]
        The recorded controls: ``kind``, ``label``, ``tooltip``, ``rect``, ``clip_rect``, ``enabled``.
    size : tuple
        Width and height of the window.
    state : str
        ``"opened"`` for a tool nothing was done to yet: the only state that needs a first step.
    at_rest : bool
        Whether nothing is running.
    """
    found: list[tuple[str, str]] = []
    rows = [row for row in rows if row.get("rect")]
    shown = [(row, visible_part(row, size)) for row in rows]
    buttons = [(row, part) for row, part in shown if row.get("kind") in BUTTONS]
    fields = [
        row["rect"] for row in rows if str(row.get("kind")).startswith(("input_", "drag_", "combo"))
    ]

    if at_rest:
        found += [
            ("stop at rest", caption(row))
            for row, part in buttons
            if part
            and row.get("enabled", True)
            and _STOP.search(str(row.get("label")))
            and not _leaves_a_form(row, buttons)
        ]

    for entry in texts:
        text = str(entry[5]).strip()
        if any(_inside(rect, entry[0] + 1.0, entry[1] + 2.0) for rect in fields):
            continue  # the value of a field, typed or chosen
        for hit in _PATH.findall(text):
            found.append(("path", hit))
        for hit in _EXCEPTION.findall(text):
            found.append(("exception", f"{hit} in: {text[:120]}"))
        if state == "example" and _WANTS_EXAMPLE.search(text):
            found.append(("empty example", text[:120]))

    if state == "opened":
        usable = [
            row
            for row, part in shown
            if part
            and row.get("enabled", True)
            and caption(row) not in ("Help", "Guide", "?", "")
            and row.get("kind") not in ("begin_tab_item", "menu_item")
        ]
        if not usable:
            found.append(("no next step", "nothing to press but Help"))
        reachable = {caption(row) for row, part in buttons if part}
        for row, part in buttons:
            name = caption(row)
            if part is None and name not in reachable and _COMPUTE.search(name):
                found.append(("hidden step", name))

    head: dict[str, list] = {}
    for row, part in buttons:
        if part and caption(row) in HEADER:
            places = head.setdefault(caption(row), [])
            if part not in places:  # one button recorded by two wrapped calls is one button
                places.append(part)
    for name, parts in head.items():
        if min(part[1] for part in parts) > HEADER_HEIGHT:
            found.append(("header", f"{name} at y = {min(part[1] for part in parts):.0f}"))
        if len(parts) > 1:
            found.append(("twice", f"{name} x {len(parts)}"))

    for row, part in buttons:
        name = caption(row)
        if part and name and row["rect"][2] > max(260.0, 4.0 * CHARACTER * (len(name) + 3)):
            found.append(("stretched", f"{name}: {row['rect'][2]:.0f} px"))
    return list(dict.fromkeys(found))


def header_captions(rows, size) -> list[str]:
    """The captions of the buttons in the strip at the top of the tool, in reading order."""
    parts = [
        (part[1] // 12, part[0], caption(row))
        for row in rows
        if row.get("kind") in BUTTONS and row.get("rect")
        for part in [visible_part(row, size)]
        if part and part[1] <= HEADER_HEIGHT and caption(row)
    ]
    return [name for _, _, name in sorted(parts)]
