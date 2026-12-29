"""The emtk shell's status strip (W9 S5).

Five states -- idle, a log message, a startup stage, an operation with a known size and ✕, a busy
operation -- are each driven through the shell's own sources (a log record, the session's startup
stage callback, the progress-host contract, a call on the data docks' worker), and the strip must
draw what was fed in: the text, the bar at its value and maximum, ✕ when the work can be
cancelled. ✕ is pressed the way a user presses it, through :class:`emtk.testing.Driver`.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

import pytest
from emtk.testing import Driver

from chisurf.emtk.main_app import EmtkShellApp

SHOTS = Path(os.environ.get("CHISURF_NATIVE_SCREENSHOTS", "/private/tmp/chisurf-native-gpu"))
#: What each state is fed.
MESSAGE = "The IRF file has no header; the bin width is guessed."
STAGE = {"id": "emtk_experiments", "label": "Loading plugins", "progress": 28}
TASK = ("Fitting fit 1…", 100, 40)
BUSY = "Reading the fits…"

#: ``(kind, text, value, maximum)`` of the controls each state must draw, from what it is fed.
EXPECTED = {
    "idle": [("label", "Ready", None, None)],
    "message": [("message", MESSAGE, None, None)],
    "task": [
        ("label", TASK[0], None, None),
        ("progress", "", TASK[2], TASK[1]),
        ("button", "✕", None, None),
    ],
    "busy": [("label", BUSY, None, None), ("progress", "", 0, 0)],
}


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """Recent projects in ``tmp_path``; English."""
    import chisurf
    from chisurf.core.project import recent

    monkeypatch.setattr(recent, "recent_projects_file", lambda: tmp_path / "recent_projects.json")
    monkeypatch.setattr(chisurf, "working_path", tmp_path, raising=False)
    from chisurf.emtk.i18n import install, set_locale

    install("en")
    yield
    set_locale("en")


def _shell(session_factory=None) -> EmtkShellApp:
    return EmtkShellApp(
        loader=lambda plugin_id: None,
        session_factory=session_factory,
        console_history=False,
        console_session_file=False,
    )


@pytest.fixture
def shell(isolated):
    app = _shell()
    yield app
    app.close()


def _key(control: dict) -> tuple:
    return (control["kind"], control["text"], control.get("value"), control.get("maximum"))


def _assert_shows(state: str, strip) -> None:
    drawn = [_key(c) for c in strip.drawn]
    if state == "startup":  # the stage is the operation's text beside its bar
        assert any(STAGE["label"] in c[1] for c in drawn), drawn
    else:
        missing = [c for c in EXPECTED[state] if c not in drawn]
        assert not missing, f"{state}: the strip drew {drawn}, not {missing}"
    # Every control the strip reports was drawn where a user can see it.
    kinds = {c["kind"] for c in strip.drawn}
    rects = strip.item_rects
    assert "status.message" in rects
    if "progress" in kinds:
        assert {"status.task", "status.bar"} <= set(rects), rects
    if "button" in kinds:
        assert "status.cancel" in rects


def _along_the_bottom(shell, driver) -> None:
    x, y, w, h = shell.item_rects["status.message"]
    assert y > driver.size[1] - 30, "the strip is the window's bottom line"


def test_idle_shows_ready(shell):
    driver = Driver(shell, size=(1440, 900))
    driver.frame(2)
    _assert_shows("idle", shell.status_strip)
    _along_the_bottom(shell, driver)
    driver.screenshot(SHOTS / "emtk_status_idle.png")


def test_a_warning_logged_anywhere_is_the_message(shell):
    driver = Driver(shell, size=(1440, 900))
    driver.frame()
    logging.getLogger("chisurf.capture").warning(MESSAGE)
    driver.frame(2)
    _assert_shows("message", shell.status_strip)
    driver.screenshot(SHOTS / "emtk_status_message.png")


def test_a_warning_stays_readable_when_routine_lines_follow():
    from emtk import style

    from chisurf.emtk import status_strip

    strip = status_strip.StatusStrip()
    strip.show_record("The scan of tau1 failed: the model is empty", warning=True)
    strip.show_record("Reading the plugins", warning=False)
    assert strip.message.startswith("The scan of tau1") and strip.warning
    strip._held_until = 0.0  # its seconds are over
    strip.show_record("Reading the plugins", warning=False)
    assert strip.message == "Reading the plugins" and not strip.warning
    strip.show_record("Second warning", warning=True)
    strip.show_message("Fit 1 closed")  # the answer to what the user did comes at once
    assert strip.message == "Fit 1 closed" and not strip.warning
    assert style.TEXT_WARNING


def test_routine_lines_of_a_library_and_whole_paths_stay_in_the_log():
    from chisurf.emtk import status_strip

    strip = status_strip.StatusStrip()
    handler = status_strip._StripLogHandler(strip)

    def log(name, level, text):
        handler.handle(logging.LogRecord(name, level, "", 0, text, (), None))

    log("mmfdb.store", logging.INFO, "Migrated the seeded database at /a/b/m.sqlite from schema 51")
    assert strip.message == "", "nobody but a programmer reads that line"
    log("chisurf.fio", logging.INFO, "Wrote /data/day1/run/decay.csv")
    assert strip.message == "Wrote decay.csv"
    log("mmfdb.store", logging.WARNING, "The database is read-only")
    assert strip.message == "The database is read-only" and strip.warning


def test_an_operation_shows_text_bar_and_cancel_and_the_cancel_reaches_the_work(shell):
    driver = Driver(shell, size=(1440, 900))
    driver.frame()
    cancelled: list[bool] = []
    task = shell.begin_task(TASK[0], TASK[1], cancel=lambda: cancelled.append(True))
    task.setValue(TASK[2])
    driver.frame(2)
    _assert_shows("task", shell.status_strip)
    driver.screenshot(SHOTS / "emtk_status_task.png")
    driver.click("status.cancel")
    assert cancelled == [True] and task.wasCanceled()
    task.close()
    driver.frame()
    assert shell.status_strip.task is None
    assert "status.bar" not in shell.status_strip.item_rects


def test_a_call_on_the_data_worker_is_a_busy_operation(shell):
    from chisurf.emtk.fit_docks import _Job

    driver = Driver(shell, size=(1440, 900))
    driver.frame()
    shell.data.job = _Job(BUSY)
    driver.frame(2)
    _assert_shows("busy", shell.status_strip)
    assert shell.animating(), "a busy bar slides, so frames keep coming"
    driver.screenshot(SHOTS / "emtk_status_busy.png")
    shell.data.job = None
    driver.frame()
    assert shell.status_strip.task is None


def test_the_sessions_startup_stage_is_on_the_strip(isolated):
    release = threading.Event()
    reached = threading.Event()

    def factory(wake=None, on_stage=None):
        on_stage(dict(STAGE))
        reached.set()
        release.wait(30)
        raise RuntimeError("no session in this test")

    shell = _shell(factory)
    try:
        assert reached.wait(10)
        driver = Driver(shell, size=(1440, 900))
        driver.frame(2)
        _assert_shows("startup", shell.status_strip)
        task = shell.status_strip.task
        assert task is not None and task.value() == STAGE["progress"]
        driver.screenshot(SHOTS / "emtk_status_startup.png")
    finally:
        release.set()
        shell.close()


def test_a_sampling_job_shows_its_percentage_and_cancel_asks_the_server(shell):
    asked: list[str] = []

    class Api:
        def cancel_sampling(self, job_id):
            asked.append(job_id)
            return {"ok": True}

    class Events:
        def drain(self):
            return None

    class Session:
        api = Api()
        events = Events()
        drain = events.drain

    driver = Driver(shell, size=(1440, 900))
    driver.frame()
    data = shell.data
    data.session = Session()
    data.sampling_job = "job-1"
    data.sampling_progress = 55
    data._sampling_polled = float("inf")  # no poll of the fake server
    data._dirty = set()
    try:
        driver.frame(2)
        controls = shell.status_strip.drawn
        assert ("progress", "", 55, 100) in [_key(c) for c in controls], controls
        driver.click("status.cancel")
        assert asked == ["job-1"]
    finally:
        data.sampling_job = ""
        data.session = None


def test_a_running_fit_is_stopped_from_the_strip(shell):
    """The server is inside the fit: ✕ reaches the fit itself, not the server's queue."""
    stopped = threading.Event()

    class Fit:
        stop = staticmethod(stopped.set)

    class Session:
        class api:  # noqa: N801
            @staticmethod
            def run_fit(fit_uid, local_first=None):
                assert stopped.wait(20)
                return {"ok": True, "cancelled": True}

        class events:  # noqa: N801
            @staticmethod
            def drain():
                return None

        drain = staticmethod(events.drain)

        @staticmethod
        def presentation_fit(uid):
            return Fit() if uid == "fit-1" else None

    driver = Driver(shell, size=(1440, 900))
    driver.frame()
    data = shell.data
    data.session, data.current_uid = Session(), "fit-1"
    data._sync = lambda: data._dirty.clear()  # no lists to read from this session
    data._dirty = set()
    try:
        assert data.run_fit()
        driver.frame(2)
        driver.click("status.cancel")
        assert stopped.is_set()
        for _ in range(200):
            driver.frame()
            if data.job is None:
                break
            threading.Event().wait(0.02)
        assert data.job is None and data.status.startswith("Fit stopped")
    finally:
        stopped.set()
        data.session = None
