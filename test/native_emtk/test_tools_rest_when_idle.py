"""A tool at rest asks for no frames; at work it asks for every one.

The click sweep checks each tool (phase ``rest``); here is the rule itself, and that no tool goes back
to ``continuous=True``, which keeps the whole shell redrawing while the user does nothing.
"""

from __future__ import annotations

import re
import types
from pathlib import Path

from emtk.app import ImApp

from chisurf.emtk.idle import REST_SECONDS, RestsWhenIdle, at_work

PLUGINS = Path(__file__).resolve().parents[2] / "chisurf" / "plugins"


class Tool(RestsWhenIdle, ImApp):
    """A tool with a worker."""

    def __init__(self):
        super().__init__(lambda: None)
        self.job = types.SimpleNamespace(busy=False)


def test_a_tool_draws_while_its_job_runs_and_looks_now_and_then_at_rest():
    tool = Tool()
    assert not tool.animating() and tool.next_frame_in() == REST_SECONDS
    tool.job.busy = True
    assert tool.animating()


def test_the_job_is_found_where_the_tools_keep_it():
    running = types.SimpleNamespace(running=True)
    for app in (
        running,
        types.SimpleNamespace(controller=running),
        types.SimpleNamespace(tool=types.SimpleNamespace(job=running)),
        types.SimpleNamespace(model=types.SimpleNamespace(busy=lambda: True)),
    ):
        assert at_work(app)
    assert not at_work(types.SimpleNamespace(model=types.SimpleNamespace(busy="no")))


def test_no_tool_asks_for_frames_for_good():
    pattern = re.compile(r"continuous\s*=\s*True")
    found = [
        str(path.relative_to(PLUGINS))
        for path in PLUGINS.rglob("*.py")
        if "games" not in path.parts and not {"test", "tests"} & set(path.parts)
        if pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert not found, f"use chisurf.emtk.idle.RestsWhenIdle instead: {found}"
