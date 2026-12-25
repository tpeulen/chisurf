"""The window system starts while a worker imports what the splash needs (chisurf.__main__)."""

from __future__ import annotations

import sys
import threading
import types

import pytest

import chisurf.__main__ as entry


@pytest.fixture()
def fake_glfw(monkeypatch):
    """A glfw that records which thread called it, and imports and a device that record theirs."""
    calls: list[tuple[str, str]] = []
    glfw = types.ModuleType("glfw")
    glfw.init = lambda: calls.append(("init", threading.current_thread().name)) or True
    glfw.poll_events = lambda: calls.append(("poll", threading.current_thread().name))
    monkeypatch.setitem(sys.modules, "glfw", glfw)
    backend = types.ModuleType("rendercanvas.glfw")
    import emtk.native
    import emtk.wgpu_host

    monkeypatch.setattr(emtk.native, "canvas_module", lambda *a, **k: backend)
    monkeypatch.setattr(
        emtk.wgpu_host,
        "default_device",
        lambda: calls.append(("device", threading.current_thread().name)),
    )
    import importlib

    real = importlib.import_module

    def recorded(name, *a, **k):
        if name in entry.SPLASH_IMPORTS:
            calls.append((name, threading.current_thread().name))
        return real(name, *a, **k)

    monkeypatch.setattr(importlib, "import_module", recorded)
    monkeypatch.delenv("EMTK_CANVAS", raising=False)
    return calls


def test_glfw_starts_on_the_main_thread_while_a_worker_prepares_the_splash(fake_glfw):
    entry._start_window_system([])
    main = threading.main_thread().name
    assert ("init", main) in fake_glfw and ("poll", main) in fake_glfw
    worker = {thread for what, thread in fake_glfw if what not in ("init", "poll")}
    assert worker == {"chisurf-splash-imports"}
    assert [what for what, _ in fake_glfw if what in entry.SPLASH_IMPORTS] == list(
        entry.SPLASH_IMPORTS
    )
    assert ("device", "chisurf-splash-imports") in fake_glfw


@pytest.mark.parametrize(
    "args, canvas",
    [
        (["--screenshot", "x.png"], ""),
        (["--backend", "offscreen"], ""),
        ([], "offscreen"),
    ],
)
def test_a_headless_launch_starts_no_window_system(fake_glfw, monkeypatch, args, canvas):
    monkeypatch.setenv("EMTK_CANVAS", canvas)
    entry._start_window_system(args)
    assert fake_glfw == []
