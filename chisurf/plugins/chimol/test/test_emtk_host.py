"""Tests for the ChiMOL emtk host adapter.

Imported by absolute path: chimol's conftest loads this suite's modules
outside the chisurf package, so relative imports cannot resolve here.
"""

from __future__ import annotations

import pytest
from emtk.testing import RecordingPainter

from chisurf.plugins.chimol.app import ChimolHostApp, make_app


@pytest.fixture
def app():
    app = make_app()
    app.draw(RecordingPainter(), 0, 0, 900, 620)
    if app._chimol_error:
        pytest.skip(f"chimol unavailable: {app._chimol_error}")
    return app


def test_native_embeds_chimol_offscreen_renderer(app):
    assert app._chimol is not None
    assert app._frame is not None
    assert app._frame.ndim == 3 and app._frame.shape[2] == 4


def test_native_renders_frame_into_surface(app):
    painter = RecordingPainter()
    app.draw(painter, 0, 0, 900, 620)
    # The adapter blits the chimol frame through im.image (recorded as an
    # operation, not text); the surface itself draws without error.
    assert any(call[0] in ("image", "fill_rect", "text") for call in painter.calls)


def test_native_input_forwarding(app):
    renderer = app._chimol.renderer
    # The forwarded handlers exist and accept the emtk event shapes.
    app.pointer_press(100, 100, 0)
    app.pointer_move(110, 105, 1)
    app.pointer_release(110, 105, 0)
    app.wheel(100, 100, 1)
    app.key(0, "r")
    assert callable(renderer.on_pointer_press)


def test_native_close_shuts_chimol_down(app):
    app.close()
    assert app._chimol is None


def test_native_resize_rerenders_at_the_window_size(app):
    """Growing the hosted window re-renders chimol at the new size.

    The failing sequence this replays: the window opens (900x620), the user
    drags its edge wider. `renderer.on_resize` alone resized nothing -- its
    offscreen canvas kept answering 900x620 and every later frame was the
    old picture stretched by the blit, so orbiting drew a squashed molecule.
    The canvas must grow (`set_logical_size`) for the renderer's viewport to
    mean anything.
    """
    canvas = app._chimol.renderer._canvas
    app.draw(RecordingPainter(), 0, 0, 1400, 900)  # measures the strip
    app.draw(RecordingPainter(), 0, 0, 1400, 900)
    strip = round(app.status_height)
    logical = canvas.get_logical_size()
    assert (int(logical[0]), int(logical[1])) == (1400, 900 - strip)
    assert app._frame.shape == (900 - strip, 1400, 4)
    assert app.item_rects["viewport"] == (0, 0, 1400, 900 - strip), "the viewer has the whole width"
    # and back down again, the direction the 760 px clamp exercises
    app.draw(RecordingPainter(), 0, 0, 700, 500)
    logical = canvas.get_logical_size()
    assert (int(logical[0]), int(logical[1])) == (760, 500 - strip)


def test_hosted_frame_uses_the_host_pixel_ratio(app):
    painter = RecordingPainter()
    painter.scale = 2.0
    app.draw(painter, 0, 0, 900, 620)  # measures the strip
    app.draw(painter, 0, 0, 900, 620)
    strip = round(app.status_height)
    assert app._chimol.renderer._canvas.get_pixel_ratio() == 2.0
    assert app._frame.shape == (2 * (620 - strip), 2 * 900, 4)
    assert app._to_frame(450, (620 - strip) / 2) == (
        450,
        (620 - strip) / 2,
    )


def test_playback_advances_without_input(app):
    """A playing movie advances while the host draws, no pointer events.

    chimol's clock runs inside its frame draw (`Playback.pump`), so an
    embedded host only advances the movie if the host keeps asking for
    frames. `animating()` is the emtk contract `ControlHost.paintEvent` uses
    to do exactly that; it never reflected chimol's playing state, so the
    movie moved only while the pointer kept producing events.
    """
    viewer = app._chimol.viewer
    viewer.set_total_frames(100)
    try:
        viewer.playback.play(1)  # 1 ms: every draw is due
        assert app.animating(), "a playing movie must read as animating"
        positions = [viewer.get_frame_position()]
        for _ in range(10):
            app.draw(RecordingPainter(), 0, 0, 1200, 800)
            positions.append(viewer.get_frame_position())
        assert positions[-1] > positions[0], f"never advanced: {positions}"
        # and the host goes back to sleep when the movie pauses
        viewer.playback.pause()
        assert not app.animating()
    finally:
        viewer.playback.pause()


def test_native_mplay_from_a_command_wakes_the_host(app):
    """`mplay` typed at the console (or the ▶ button) starts the movie.

    Replays the reported failure: the play command runs no input event, and
    chimol's own wake (`update()` -> `request_draw`) knocks on the
    rendercanvas loop, which is not running inside this embed -- so nothing
    ever drew, the animating() chain never started, and the movie sat at
    frame 0 until the user wiggled the mouse. The host now subscribes to
    `command.executed` and asks for a frame; that frame's animating() check
    takes over.
    """
    viewer = app._chimol.viewer
    viewer.set_total_frames(100)
    try:
        app._chimol.cmd.do("mplay")
        assert app.wants_frame, "a command that starts a movie must wake the host"
        assert app.animating()
    finally:
        viewer.playback.pause()


def test_the_factory_starts_chimol_in_a_fresh_process_without_a_display():
    """A viewer is built, or the window keeps the error of loading it."""
    import os
    import subprocess
    import sys

    code = (
        "from chisurf.plugins.chimol.app import make_app;"
        "app = make_app();"
        "app._ensure_chimol();"
        "print('OK' if app._chimol is not None or app._chimol_error else 'FAIL')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=120,
        # no display; the settings folder of the test run stays, or it writes to the user's own
        env={k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")},
    )
    # A clean headless machine may lack wgpu/rendercanvas; both a built viewer
    # and a recorded load error are acceptable, an abort is not.
    assert proc.returncode == 0 and "OK" in proc.stdout, proc.stdout + proc.stderr[-2000:]


def test_first_draw_starts_chimol_off_the_ui_thread(monkeypatch):
    """The first frame starts chimol on a worker thread and says so; it does not wait for the viewer.

    Starting chimol (wgpu adapter, render pipelines, first frame) costs over a second; drawn on the UI thread
    that was the plugin's first frame. Input during the start is dropped, never blocks.
    """
    import threading

    gate = threading.Event()
    app = make_app()
    real = app._start

    def slow_start(surface=None):
        gate.wait(30)
        return real(surface)

    monkeypatch.setattr(app, "_start", slow_start)
    painter = RecordingPainter()
    app.draw(painter, 0, 0, 900, 620)
    try:
        assert app.starting and app.animating()
        assert app._chimol_app is None
        assert any("Starting ChiMOL" in s for s in painter.strings)
        app.pointer_press(100, 100, 0)  # dropped, not a join
        assert app.starting
    finally:
        gate.set()
    if app._chimol_error:  # joins the start
        pytest.skip(f"chimol unavailable: {app._chimol_error}")
    assert app._chimol is not None and app._frame is not None
    assert not app.starting
    app.close()


def test_load_example_button_opens_a_structure_and_satisfies_the_tour(app):
    """The guide's first awaited step points at the host's own Load example button, which loads 148l."""
    assert app.tour.steps[1]["target"] == {"name": "load_example"}
    before = app._object_count()
    assert app.load_example()
    assert app._object_count() == before + 1


def test_a_pointer_in_a_narrow_window_reaches_chimol_at_the_frame_position(app):
    """Below 760 px the frame is rendered at the clamped size and scaled into the window.

    Forwarding the host's coordinates unchanged put a click at the right edge of a 600 px window at
    x = 600 of a 760 px frame: the atom picked and the rotation centre were both off by the scale.
    """
    app.draw(RecordingPainter(), 0, 0, 600, 440)
    app.draw(RecordingPainter(), 0, 0, 600, 440)
    assert app._surface == (760, 420)
    vx, vy, vw, vh = app.item_rects["viewport"]
    seen = []
    renderer = app._chimol.renderer
    renderer.on_pointer_press = lambda x, y, *a, **k: seen.append((round(x), round(y)))
    app.pointer_press(vx + vw - 1, vy + vh / 2, 1)
    assert seen and seen[0][0] == pytest.approx(760 * (vw - 1) / vw, abs=1.5)
    assert seen[0][1] == pytest.approx(210, abs=1.5)


def test_in_the_browser_the_viewer_opens_in_a_tab_of_its_own(monkeypatch):
    """The page packs chimol's web host only: the window said "No module named chimol.hosts.native"."""
    import sys
    import webbrowser

    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    monkeypatch.setattr(sys, "platform", "emscripten")
    app = make_app()
    painter = RecordingPainter()
    app.draw(painter, 0, 0, 900, 620)
    assert not app.starting and app._chimol_app is None and not app._error
    text = " ".join(str(call) for call in painter.calls)
    assert "Open ChiMOL" in text and "unavailable" not in text
    app.open_own_tab()
    assert opened == ["?app=chimol"]


def test_an_agent_drives_the_viewer_on_the_windows_thread(app, monkeypatch, tmp_path):
    """The viewer is drawn offscreen in ChiSurf's window: its own loop never runs, and a call waited."""
    import threading

    from chimol.agent.bridge import BridgeClient

    monkeypatch.setenv("CHIMOL_SETTINGS_DIR", str(tmp_path))
    app._ensure_chimol()
    ran_on = []
    app._chimol.cmd.do("agent on")
    app._chimol.viewer.bus.subscribe(
        "command.executed", lambda *a, **k: ran_on.append(threading.get_ident()), owner="test"
    )
    answer = {}

    def ask():
        client = BridgeClient.find()
        answer.update(client.call("run", {"script": "/6 * 7; get_names"}))
        client.close()

    asker = threading.Thread(target=ask, daemon=True)
    asker.start()
    for _ in range(200):
        app._run_agent_calls()
        asker.join(0.05)
        if not asker.is_alive():
            break
    assert answer["values"][0]["value"] == 42
    assert ran_on and set(ran_on) == {threading.get_ident()}
    app.close()
    assert BridgeClient.find() is None, "still listening after the window closed"
