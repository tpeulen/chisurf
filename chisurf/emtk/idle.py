"""Tools that draw while they work and sleep while they do not.

An app that sets ``continuous=True`` asks its host for the next frame at once, always: one such tool
open in the shell kept the whole window redrawing (30-90 ms a frame, a CPU core for good) while the
user did nothing. The tools did it for one reason: their render function collects the results of a
worker thread. :class:`RestsWhenIdle` keeps that and stops the rest: every frame while a job runs,
a look every :data:`REST_SECONDS` otherwise.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from emtk.app import ImApp as _App
else:
    _App = object  # a mixin: the app class follows it

#: Seconds between two frames of a tool at rest.
REST_SECONDS = 0.5
#: Where a tool keeps the object that runs its job, and what that object calls "at work".
_OWNERS = ("job", "load_job", "pre_job", "model", "controller", "tool", "toolbar", "review", "page")
_FLAGS = ("running", "busy")


def at_work(app: Any, depth: int = 2) -> bool:
    """Whether *app* or one of the objects it runs jobs with says it is running or busy.

    Parameters
    ----------
    app : object
        The app, or while recursing a job, model or controller of it.
    depth : int
        How many attributes deep to look (``app.tool.job.running`` is 2).
    """
    for flag in _FLAGS:
        value = getattr(app, flag, False)
        if value is True or (callable(value) and value() is True):
            return True
    if depth <= 0:
        return False
    return any(
        at_work(owner, depth - 1)
        for owner in (getattr(app, name, None) for name in _OWNERS)
        if owner is not None
    )


class RestsWhenIdle(_App):
    """Mixin, before :class:`emtk.app.ImApp`: frames while a job runs, else a look now and then."""

    def animating(self) -> bool:
        """Every frame while a job runs (its progress and its result), or when the GUI asks."""
        return at_work(self) or super().animating()

    def next_frame_in(self) -> float | None:
        """At rest one frame per :data:`REST_SECONDS`, for what arrives without a job flag."""
        due = super().next_frame_in()
        return REST_SECONDS if due is None else min(due, REST_SECONDS)
