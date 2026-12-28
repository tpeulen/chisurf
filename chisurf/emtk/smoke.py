"""``CHISURF_SMOKE_TEST=1 python -m chisurf``: open the window, let it run, close it, say whether that worked.

The build pipeline starts every installer it made this way. The window opens as for a user (splash,
session, first frames), stays for ``CHISURF_SMOKE_DELAY_MS`` (5000) and closes without a question.
A start counts when the window drew, no frame raised and the session came up. Then the file
``CHISURF_SMOKE_SENTINEL`` names is written (macOS' ``open`` does not pass an exit code on) and the
process ends with 0; otherwise the reasons go to stderr and it ends with 1. A process that stands
still, before its window opens or after it closed, ends with the stack of every thread on stderr.
"""

from __future__ import annotations

import faulthandler
import os
import pathlib
import sys
from typing import Any, Callable

DELAY_MS = 5000
#: Below the 180 s after which the pipeline ends the process itself, and nothing is said.
LIMIT_S = 150.0
#: How long the window may take to close (seconds).
CLOSE_S = 10.0
#: How long the process may take to end once its start was judged (seconds).
END_S = 25.0


def requested() -> bool:
    """Whether this start is only a check (``CHISURF_SMOKE_TEST``)."""
    return os.environ.get("CHISURF_SMOKE_TEST", "").strip().lower() not in ("", "0", "false")


def limit(seconds: float = LIMIT_S) -> None:
    """End the process in *seconds*, with every thread's stack on stderr (none in a windowed Python)."""
    if sys.stderr is not None:
        faulthandler.dump_traceback_later(seconds, exit=True)


class SmokeCheck:
    """Watches *shell* from the moment its window opened, and closes it.

    Parameters
    ----------
    shell : EmtkShellApp
    later : callable
        ``later(seconds, callback)``: the event loop's timer.
    """

    def __init__(self, shell: Any, later: Callable[[float, Callable[[], None]], Any]) -> None:
        from emtk.frame_errors import add_frame_error_handler

        self.shell = shell
        self.later = later
        self.frame_errors: list[str] = []
        #: Why the start does not count; ``None`` until :meth:`finish`.
        self.problems: list[str] | None = None
        add_frame_error_handler(self._frame_error)
        try:
            delay = float(os.environ.get("CHISURF_SMOKE_DELAY_MS", "") or DELAY_MS)
        except ValueError:
            delay = DELAY_MS
        later(delay / 1000.0, self.finish)

    def _frame_error(self, record: Any) -> None:
        self.frame_errors.append(record.text)

    def finish(self) -> None:
        """Judge the start, leave the sentinel, close the window."""
        from emtk.frame_errors import remove_frame_error_handler

        limit(END_S)
        remove_frame_error_handler(self._frame_error)
        problems = list(self.frame_errors)
        if not self.shell.frames_drawn:
            problems.append("the main window drew nothing")
        if self.shell.data.session is None:
            problems.append(f"no session: {self.shell.data.session_status()}")
        self.problems = problems
        for problem in problems:
            print(f"ChiSurf's start failed: {problem}", file=sys.stderr, flush=True)
        sentinel = os.environ.get("CHISURF_SMOKE_SENTINEL")
        if sentinel and not problems:
            path = pathlib.Path(sentinel)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("ok\n", encoding="utf-8")
        self.shell.request_close()
        self.later(CLOSE_S, self._still_open)

    def _still_open(self) -> None:
        """End the process: a window closes in a frame, so one that draws nothing stays."""
        print("ChiSurf's window did not close", file=sys.stderr, flush=True)
        os._exit(1)

    @property
    def exit_code(self) -> int:
        """0 for a start that counts; a window closed before :meth:`finish` is none."""
        return 0 if self.problems == [] else 1


__all__ = ["DELAY_MS", "LIMIT_S", "SmokeCheck", "limit", "requested"]
