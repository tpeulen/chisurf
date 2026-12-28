"""No console window for the programs a windowed ChiSurf starts on Windows.

The installed ChiSurf runs with ``pythonw.exe``, which has no console. Windows then opens one, with a
window, for every console program it starts, also when its output is read through a pipe: a black
window flashed for git at the start and, with an NVIDIA card, for ``nvidia-smi`` at every reading of
the usage in the corner of the main window.

:func:`install` gives such a child a console without a window, wherever in ChiSurf or in a package it
uses the child is started. A child that is asked to have a console of its own still gets it.
"""

from __future__ import annotations

import functools
import subprocess
import sys
from typing import Any

#: Values of ``subprocess``, which has the names only on Windows
NO_WINDOW, NEW_CONSOLE, DETACHED = 0x08000000, 0x00000010, 0x00000008


def _has_console() -> bool:
    """Whether this process was started from a console."""
    if sys.platform != "win32":
        return True
    import ctypes

    return bool(ctypes.windll.kernel32.GetConsoleWindow())


def install(popen: Any = subprocess.Popen, has_console: bool | None = None) -> bool:
    """Start the console programs of *popen* without a window; whether there was anything to do.

    Parameters
    ----------
    popen : type
        :class:`subprocess.Popen`, or a stand-in of a test.
    has_console : bool, optional
        Whether this process has a console, which its children then share. Asked for by default.
    """
    if _has_console() if has_console is None else has_console:
        return False
    start = popen.__init__

    @functools.wraps(start)
    def without_window(self: Any, *args: Any, **kwargs: Any) -> None:
        flags = kwargs.get("creationflags", 0)
        if not flags & (NEW_CONSOLE | DETACHED):
            kwargs["creationflags"] = flags | NO_WINDOW
        start(self, *args, **kwargs)

    popen.__init__ = without_window
    return True
