"""A windowed ChiSurf opens no console windows on Windows (:mod:`chisurf._child_consoles`)."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

from chisurf import _child_consoles
from chisurf._child_consoles import DETACHED, NEW_CONSOLE, NO_WINDOW


class Popen:
    """Remembers how it was started."""

    def __init__(self, args, creationflags=0):
        self.args, self.creationflags = args, creationflags


def test_a_process_with_a_console_shares_it():
    class Untouched(Popen):
        pass

    assert not _child_consoles.install(Untouched, has_console=True)
    assert Untouched(["git"]).creationflags == 0


def test_a_child_gets_no_window_unless_it_is_to_have_a_console():
    class Changed(Popen):
        pass

    assert _child_consoles.install(Changed, has_console=False)
    assert Changed(["git"]).creationflags == NO_WINDOW
    assert Changed(["git"], creationflags=0x200).creationflags == NO_WINDOW | 0x200
    for flag in (NEW_CONSOLE, DETACHED):
        assert Changed(["cmd"], creationflags=flag).creationflags == flag


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows opens a console for a child")
@pytest.mark.parametrize("changed", [False, True])
def test_a_console_program_started_by_pythonw_shows_no_window(tmp_path, changed):
    """Without the change the child has a visible window, with it none: pythonw starts python and asks."""
    pythonw = pathlib.Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        pytest.skip("this Python has no pythonw.exe")
    child = (
        "import ctypes; w = ctypes.windll.kernel32.GetConsoleWindow(); "
        "print('window' if w and ctypes.windll.user32.IsWindowVisible(w) else 'none')"
    )
    answer = tmp_path / "answer.txt"
    parent = (
        f"import subprocess, sys; sys.path.insert(0, {str(pathlib.Path(_child_consoles.__file__).parent)!r})\n"
        f"import _child_consoles; {changed} and _child_consoles.install()\n"
        f"out = subprocess.run([{sys.executable!r}, '-c', {child!r}], capture_output=True, text=True)\n"
        f"open({str(answer)!r}, 'w').write(out.stdout.strip() + out.stderr)\n"
    )
    subprocess.run([str(pythonw), "-c", parent], check=True, timeout=60, creationflags=DETACHED)
    assert answer.read_text() == ("none" if changed else "window")
