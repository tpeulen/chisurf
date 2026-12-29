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

Pictures have :data:`SCALE` pixels per point of the window, as on a sharp screen. Sizes and places in a
script are the window's: :func:`crop` cuts a box given in them out of a written picture, :func:`picture`
draws an app that has no driver of its own, and :func:`offscreen_host` is a GPU window of that sharpness.
"""

from __future__ import annotations

import functools
import os
import pathlib
import tempfile

os.environ.setdefault("CHISURF_SETTINGS_DIR", tempfile.mkdtemp(prefix="chisurf_shots_"))

#: Pixels of a picture per point of the window (``CHISURF_SHOT_SCALE``).
SCALE = int(os.environ.get("CHISURF_SHOT_SCALE", "2"))


def picture(app, path, size=(1200, 800), frames: int = 4, away: bool = True) -> pathlib.Path:
    """Draw *app* in a window of *size* and write it to *path*.

    The pointer is moved out of the window (no tooltip, no highlighted row) unless *away* is false,
    as for an open menu that would close.
    """
    from emtk.testing import Driver

    driver = Driver(app, size)
    driver.frame(1)
    if away:
        driver.hover((-20.0, -20.0))
    driver.frame(frames)
    driver.screenshot(path)
    return pathlib.Path(path)


def crop(source, box, target=None) -> pathlib.Path:
    """Cut *box* ``(x0, y0, x1, y1)``, in points of the window, out of the picture *source*.

    *source* is a file (written again when no *target* is named) or the bytes of ``screenshot()``.
    """
    import io

    from PIL import Image

    image = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source).convert("RGB")
    x0, y0, x1, y1 = (int(round(float(v) * SCALE)) for v in box)
    target = pathlib.Path(source if target is None else target)
    image.crop((max(x0, 0), max(y0, 0), min(x1, image.width), min(y1, image.height))).save(target)
    return target


def offscreen_host(app, size):
    """An ``emtk.native.NativeHost`` without a window, its frames with :data:`SCALE` pixels per point."""
    from emtk.native import NativeHost
    from rendercanvas.offscreen import OffscreenRenderCanvas

    return NativeHost(app, canvas=OffscreenRenderCanvas(size=tuple(size), pixel_ratio=float(SCALE)))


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
            host = tuple(style.HOST_BG)
            if tuple(kwargs.get("background", host)) == host:
                kwargs["background"] = tuple(getattr(style, _ground))
        first(self, *args, **kwargs)
        if type(self).__init__ is start:  # a class with an __init__ of its own is not ready yet
            adopt_interface_font(self)

    painter.__init__ = start


#: The theme colour behind a picture; see :func:`in_a_dock`.
_ground = "HOST_BG"


def in_a_dock(yes: bool = True) -> None:
    """Draw the following pictures of a tool without docks of its own as the program shows it: in a dock.

    The background of the window is the dark gap between docks; a tool that ChiSurf opens stands on the
    lighter panel, where its fields can be told from the ground.
    """
    global _ground
    _ground = "WINDOW_BG" if yes else "HOST_BG"


def _read_back_like_a_window() -> None:
    """Pictures read back from the GPU (``RealisticDriver``) are cleared to the window's background."""
    from emtk import style, wgpu_host

    grab = wgpu_host.WgpuRenderer.grab

    @functools.wraps(grab)
    def grab_window(self, vertices, width, height, background=()):
        if background == ():  # not named: a window's, not the fixed colour of emtk's tests
            background = tuple(getattr(style, _ground))
        return grab(self, vertices, width, height, background)

    wgpu_host.WgpuRenderer.grab = grab_window


def _sharp_pictures() -> None:
    """Every driver writes its pictures with :data:`SCALE` pixels per point unless a script says otherwise."""
    from emtk import testing, testing_realistic

    write = testing.Driver.screenshot
    start = testing_realistic.RealisticDriver.__init__

    @functools.wraps(write)
    def screenshot(self, path=None, scale=None):
        return write(self, path, scale=SCALE if scale is None else scale)

    @functools.wraps(start)
    def realistic(self, *args, scale=None, **kwargs) -> None:
        start(self, *args, scale=float(SCALE) if scale is None else scale, **kwargs)

    testing.Driver.screenshot = screenshot
    testing_realistic.RealisticDriver.__init__ = realistic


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
    _sharp_pictures()


_once()
