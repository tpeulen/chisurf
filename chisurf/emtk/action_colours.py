"""One colour per kind of action, in every ChiSurf tool.

A button's colour says what it does, the same everywhere: **green** starts something that
runs (Start, Run, Measure, Record, Fit, Compute, Convert, Detect, Simulate, Track), **amber**
holds it (Pause), **red** ends or destroys (Stop, Abort, Delete, Remove, Clear, Discard).
The rest stay neutral, and the declared blue "main action" (``primary``) keeps its blue only
where it is not one of those verbs.

The rule reads the label's first word, so it reaches the buttons a ``view.json`` declares and
the ones code draws alike, and every future tool. A caller's explicit ``success``, ``warning``,
``danger`` or ``default`` is kept: it said what it meant. Installed once, when
:mod:`chisurf.emtk` is imported (:func:`emtk.style.set_role_policy`).
"""

from __future__ import annotations

import re
from functools import lru_cache

#: the verb a label starts with -> the role it is drawn with
VERBS: dict[str, tuple[str, ...]] = {
    "success": (
        "start",
        "run",
        "measure",
        "record",
        "acquire",
        "fit",
        "compute",
        "calculate",
        "simulate",
        "sample",
        "optimise",
        "optimize",
        "analyse",
        "analyze",
        "calibrate",
        "clean",
        "correlate",
        "process",
        "resume",
        "convert",
        "detect",
        "estimate",
        "generate",
        "map",
        "predict",
        "prepare",
        "track",
    ),
    "warning": ("pause",),
    "danger": ("stop", "abort", "delete", "remove", "clear", "discard"),
}
#: labels that start with one of the verbs but are not that action (a view's "Fit view" zooms)
NOT_ACTIONS = (
    "fit view",
    "fit to view",
    "fit to window",
    "fit all",
    "fit axes",
    "fit range",
    "generate…",  # opens a dialog
)

_ROLE_OF = {verb: role for role, verbs in VERBS.items() for verb in verbs}
_WORD = re.compile(r"[A-Za-z]+")


@lru_cache(maxsize=4096)
def _verb_role(label: str) -> str | None:
    text = label.split("##", 1)[0].strip().lower()
    words = _WORD.findall(text)
    if not words or any(text.lstrip(" ▶⏹■⏸⏺Ⅱ✂🗑️📈🎯🧪↺➕➖-+").startswith(p) for p in NOT_ACTIONS):
        return None
    return _ROLE_OF.get(words[0])


def policy(label: str, role: str | None) -> str | None:
    """The role a button labelled *label* is drawn with (see the module docstring)."""
    if role not in (None, "", "primary", "accent"):
        return role
    return _verb_role(str(label)) or role


def install() -> None:
    """Make :func:`policy` the role rule of every emtk button (idempotent; no emtk, no-op)."""
    try:
        from emtk import style
    except Exception:  # noqa: BLE001 - a headless use without emtk
        return
    setter = getattr(style, "set_role_policy", None)
    if setter is not None:  # an emtk older than 0.1.52 draws the declared roles
        setter(policy)


__all__ = ["NOT_ACTIONS", "VERBS", "install", "policy"]
