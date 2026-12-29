"""Draw the pictures of the documentation as the program's window draws them.

``python -m chisurf`` applies the stored fonts and the stored theme before its first frame
(:func:`chisurf.emtk.main_app.main`), and the painters of a real window start in the face of that
theme on its background. A test of emtk does neither: it runs in the theme and with the fonts emtk starts
with, and several of its painters start in the small face baked into emtk, on a fixed ground, so that a test
measures the same everywhere. A picture drawn that way shows a window nobody has.

Importing this module puts that right for the process: fonts and theme as the program starts with
them, and the test painters (``PixelPainter``, ``RecordingPainter``, ``PilPainter``, and with them every
``Driver``) as a window's. ``emtk_shot``, ``common``, ``shell_emtk`` and ``shell_driver`` import it; a script
that uses none of them imports it itself, after it has named its settings folder.
"""

from __future__ import annotations

import functools
import os
import tempfile

os.environ.setdefault("CHISURF_SETTINGS_DIR", tempfile.mkdtemp(prefix="chisurf_shots_"))


def _start_like_the_program() -> None:
    """The stored fonts, then the stored theme, as ``chisurf.emtk.main_app.main`` applies them."""
    from chisurf.core.settings import fonts, theme

    fonts.apply_stored()
    theme.apply_stored()


def _paint_like_a_window(painter: type, background: bool) -> None:
    """Let new instances of *painter* start in the interface face, on the window's background."""
    first = painter.__init__

    @functools.wraps(first)
    def start(self, *args, **kwargs) -> None:
        from emtk import style
        from emtk.painter import adopt_interface_font

        if background and len(args) < 3:  # (width, height, background)
            kwargs.setdefault("background", tuple(style.HOST_BG))
        first(self, *args, **kwargs)
        if type(self).__init__ is start:  # a class with an __init__ of its own is not ready yet
            adopt_interface_font(self)

    painter.__init__ = start


def _read_back_like_a_window() -> None:
    """Pictures read back from the GPU (``RealisticDriver``) are cleared to the window's background."""
    from emtk import style, wgpu_host

    grab = wgpu_host.WgpuRenderer.grab

    @functools.wraps(grab)
    def grab_window(self, vertices, width, height, background=()):
        if background == ():  # not named: a window's, not the fixed colour of emtk's tests
            background = tuple(style.HOST_BG)
        return grab(self, vertices, width, height, background)

    wgpu_host.WgpuRenderer.grab = grab_window


def _once() -> None:
    from emtk import pil_painter, testing

    if getattr(testing, "_draws_like_the_program", False):
        return
    testing._draws_like_the_program = True
    _start_like_the_program()
    for painter in (testing.PixelPainter, testing._ScreenshotPainter, pil_painter.PilPainter):
        _paint_like_a_window(painter, background=painter is not testing._ScreenshotPainter)
    for painter in (testing.RecordingPainter, testing.MetricPainter):
        _paint_like_a_window(painter, background=False)
    _read_back_like_a_window()


_once()
