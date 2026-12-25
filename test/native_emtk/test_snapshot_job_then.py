"""Work of several jobs started by one click runs job after job, never in the click's handler."""

from __future__ import annotations

import time
from pathlib import Path

from chisurf.emtk.jobs import SnapshotJob

PLUGINS = Path(__file__).resolve().parents[2] / "chisurf" / "plugins"


class Model:
    """Two steps that record their order."""

    def __init__(self):
        self.steps = []

    def load(self):
        self.steps = [*self.steps, "load"]

    def measure(self):
        self.steps = [*self.steps, "measure"]

    def fail(self):
        raise ValueError("no")

    def notify(self, event):
        """Observers are not part of this test."""


def drain(job):
    """Poll as the frames do until nothing runs."""
    end = time.monotonic() + 10
    while job.busy and time.monotonic() < end:
        job.poll()
        time.sleep(0.001)
    assert not job.busy


def test_the_second_job_starts_when_the_first_has_ended():
    model = Model()
    job = SnapshotJob(model)
    job.start("load")
    job.then(lambda: job.start("measure"))
    job.then(lambda: model.steps.append("done"))
    assert model.steps == []  # nothing ran in the caller
    drain(job)
    assert model.steps == ["load", "measure", "done"]
    job.then(lambda: model.steps.append("idle"))
    assert model.steps[-1] == "idle"  # nothing to wait for


def test_a_failed_job_drops_what_was_to_follow():
    model = Model()
    job = SnapshotJob(model)
    job.start("fail")
    job.then(lambda: job.start("measure"))
    drain(job)
    assert job.error == "no" and model.steps == []
    job.start("load")
    drain(job)
    assert model.steps == ["load"]


def test_no_example_waits_for_its_worker():
    """A demo that sleeps until its job is done freezes the window of the tool that loads it."""
    waiting = [
        str(path.relative_to(PLUGINS))
        for path in PLUGINS.rglob("demo.py")
        if "sleep(" in path.read_text(encoding="utf-8")
    ]
    assert not waiting, f"use SnapshotJob.then: {waiting}"
