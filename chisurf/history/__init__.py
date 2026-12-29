"""The operation history of the running program.

``chisurf.history`` is both this package and the name under which ``chisurf`` shows the
history of the process. The history object therefore lives here, and the package passes every
name it does not define itself (``record``, ``list_events``, ``subscribe``, ...) on to it.
"""

from __future__ import annotations

import sys

from chisurf.history.core import OperationHistory

__all__ = ["OperationHistory", "get_history"]

_history_singleton: OperationHistory | None = None


def get_history() -> OperationHistory:
    """Resolve an installed runtime owner, otherwise the default singleton."""
    runtime = sys.modules.get("chisurf")
    owned = vars(runtime).get("history") if runtime is not None else None
    if isinstance(owned, OperationHistory):
        return owned
    global _history_singleton
    if _history_singleton is None:
        _history_singleton = OperationHistory()
    return _history_singleton


def __getattr__(name: str):
    obj = get_history()
    if hasattr(obj, name):
        return getattr(obj, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
