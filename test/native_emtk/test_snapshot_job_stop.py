"""The Stop of a computing job: the window is free at once and shows what it showed before."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

from chisurf.emtk.busy_overlay import busy_state
from chisurf.emtk.jobs import SnapshotJob


class Model:
    """A calculation in two stages, held open by the test."""

    def __init__(self):
        self.result = "before"
        self.status_text = ""
        self.stages = []  # shared by the copy: what the thread really did
        self.go_on = threading.Event()
        self._observers = []

    def notify(self, event="changed"):
        """Tell the observers, as every model does."""
        for observer in list(self._observers):
            observer(event)

    def compute(self):
        """Two stages with a progress message between them."""
        self.stages.append("one")
        self.go_on.wait(10)
        self.status_text = "stage two"
        self.notify("progress")
        self.stages.append("two")
        self.result = "after"

    def export(self):
        """Stands for a job that writes a file."""
        self.go_on.wait(10)


def _wait_for(condition):
    end = time.monotonic() + 10
    while not condition() and time.monotonic() < end:
        time.sleep(0.001)
    assert condition()


def test_stop_frees_the_window_and_keeps_the_previous_result():
    model = Model()
    job = SnapshotJob(model, stoppable=("compute",))
    assert not job.stop()  # nothing runs
    job.start("compute")
    _wait_for(lambda: model.stages == ["one"])
    thread = job.thread
    assert job.can_stop and job.stop()
    job.poll()
    assert not job.busy and job.error == "" and model.result == "before"
    model.go_on.set()  # the thread meets its next progress message and ends there
    thread.join(10)
    assert not thread.is_alive() and model.stages == ["one"]
    job.poll()
    assert model.result == "before"
    job.start("compute")  # the next run is not affected by the stopped one
    _wait_for(lambda: not job.thread.is_alive())
    job.poll()
    assert model.result == "after"


def test_the_busy_card_offers_stop_for_what_can_be_stopped():
    model = Model()
    job = SnapshotJob(model, stoppable=("compute",))
    app = SimpleNamespace(job=job, model=model)
    job.start("compute")
    assert busy_state(app).stop == job.stop
    model.go_on.set()
    _wait_for(lambda: not job.thread.is_alive())
    job.poll()
    model.go_on.clear()
    job.start("export")  # writes a file: it runs to its end
    assert not job.can_stop and not job.stop()
    assert busy_state(app).stop is None
    model.go_on.set()
