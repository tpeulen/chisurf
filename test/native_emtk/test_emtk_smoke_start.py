"""``CHISURF_SMOKE_TEST=1 python -m chisurf`` opens the window, closes it and says whether it started
(:mod:`chisurf.emtk.smoke`): how the build pipeline checks an installer it made."""

from __future__ import annotations

import types

import pytest
from emtk import frame_errors

from chisurf.emtk import smoke


@pytest.fixture(autouse=True)
def hermetic(monkeypatch, tmp_path):
    monkeypatch.setattr(frame_errors, "_handlers", [])
    monkeypatch.setattr(frame_errors, "_seen", {})
    monkeypatch.setenv("CHISURF_SMOKE_SENTINEL", str(tmp_path / "dist" / "smoke_ok"))
    monkeypatch.setenv("CHISURF_SMOKE_DELAY_MS", "2500")
    ends: list = []
    monkeypatch.setattr(
        smoke.faulthandler, "dump_traceback_later", lambda seconds, exit: ends.append(seconds)
    )
    return ends


def _shell(frames=3, session="session"):
    data = types.SimpleNamespace(session=session, session_status=lambda: "the server did not start")
    shell = types.SimpleNamespace(frames_drawn=frames, data=data, closed=0)
    shell.request_close = lambda: setattr(shell, "closed", shell.closed + 1)
    return shell


def _check(shell):
    timers = []
    check = smoke.SmokeCheck(shell, lambda seconds, callback: timers.append((seconds, callback)))
    ((seconds, finish),) = timers
    assert seconds == 2.5
    check.timers = timers
    return check, finish


@pytest.mark.parametrize("value, wanted", [("1", True), ("true", True), ("0", False), ("", False)])
def test_only_the_variable_makes_a_start_a_check(monkeypatch, value, wanted):
    monkeypatch.setenv("CHISURF_SMOKE_TEST", value)
    assert smoke.requested() is wanted


def test_a_clean_start_leaves_the_sentinel_and_closes(tmp_path, hermetic):
    shell = _shell()
    check, finish = _check(shell)
    assert check.exit_code == 1  # closed before it was judged: no start
    finish()
    assert check.exit_code == 0 and shell.closed == 1
    assert (tmp_path / "dist" / "smoke_ok").is_file()
    assert frame_errors._handlers == []
    # A process that stands still after its window closed says where, too.
    assert hermetic == [smoke.END_S]


def test_a_frame_error_a_blank_window_and_a_missing_session_fail_it(tmp_path, capsys):
    shell = _shell(frames=0, session=None)
    check, finish = _check(shell)
    try:
        raise ValueError("the ribbon could not draw")
    except ValueError as error:
        frame_errors.report_frame_error(error)
    finish()
    assert check.exit_code == 1 and shell.closed == 1
    assert not (tmp_path / "dist" / "smoke_ok").exists()
    said = capsys.readouterr().err
    for reason in ("the ribbon could not draw", "drew nothing", "the server did not start"):
        assert reason in said


def test_a_window_that_cannot_close_does_not_keep_the_process(monkeypatch):
    """A window closes in a frame; a covered one on macOS draws none."""
    ended = []
    monkeypatch.setattr(smoke.os, "_exit", ended.append)
    check, finish = _check(_shell(frames=0))
    finish()
    seconds, still_open = check.timers[-1]
    assert seconds == smoke.CLOSE_S and not ended
    still_open()
    assert ended == [1]
