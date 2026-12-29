"""ChiMOL inside a region of an emtk window: the molecular viewer as a reusable view.

:class:`ChimolView` embeds chimol's offscreen renderer (its own chrome included: object list, mouse panel, command
prompt) where an emtk layout puts it, and hands it the pointer, wheel and keys that land on it. A card draws it like any
widget, ``view.draw()``, and talks to ``view.viewer`` with the same calls the Qt windows make on their embedded viewer
(``add_structure``, ``add_surface_overlay``, ``add_sphere``, ``add_measurement``, ``atomSelectionChanged``).

The whole-window host :mod:`chisurf.plugins.chimol.app` is the same embedding for a window that is nothing but the viewer.

Input is read from the emtk context each frame (the card's host forwards nothing): a press on the picture starts a drag
that chimol keeps until the release, wherever it ends; the wheel over the picture is chimol's; keys go to chimol while it
has the focus (the last press landed on it) and no emtk field has the keyboard. Nothing reaches chimol through a window
drawn over the view (a dialog, the guide's card).
"""

from __future__ import annotations

import logging
import sys
from typing import Any, Callable

import numpy as np
from emtk import im
from emtk.events import (
    ALT_MODIFIER,
    CONTROL_MODIFIER,
    LEFT_BUTTON,
    META_MODIFIER,
    MIDDLE_BUTTON,
    RIGHT_BUTTON,
    SHIFT_MODIFIER,
)
from emtk.i18n import tr
from emtk.im_core import get_current_context

from chisurf.emtk.background_build import BackgroundBuild

logger = logging.getLogger(__name__)

#: emtk's mouse index (``io.mouse_down[i]``) to the button code chimol's handlers take.
_BUTTONS = (LEFT_BUTTON, RIGHT_BUTTON, MIDDLE_BUTTON)


def device_scale(painter: Any) -> float:
    """Device pixels per point of *painter*, also inside another painter (2 on a Retina screen), at least 1."""
    for _depth in range(8):
        own = getattr(painter, "__dict__", {})
        for name in ("_scale", "scale"):
            value = own.get(name)
            if isinstance(value, (int, float)) and value > 0:
                return max(1.0, float(value))
        painter = own.get("_real") or own.get("painter") or own.get("p")
    return 1.0


def set_pixel_ratio(renderer: Any, ratio: float) -> bool:
    """Have chimol's offscreen canvas draw *ratio* device pixels per point; whether that changed it."""
    canvas = getattr(renderer, "_canvas", None)
    get_ratio = getattr(canvas, "get_pixel_ratio", None)
    set_ratio = getattr(canvas, "set_pixel_ratio", None)
    if not callable(get_ratio) or not callable(set_ratio):
        return False
    if abs(float(get_ratio()) - ratio) <= 1e-6:
        return False
    set_ratio(ratio)
    return True


class ChimolView:
    """An embedded ChiMOL viewer, created on first draw.

    Parameters
    ----------
    min_size : tuple of int, optional
        The smallest size chimol renders at; a smaller region shows the frame scaled down. chimol keeps its chrome at
        full size in a narrow region (its menu bar and toolbar wrap, its mouse block and, when tiny, its object list
        fold), so this is only the floor below which even that does not fit; it used to be 760x420, which scaled
        the menus of every embedded view narrower than that down until they could not be read.
    viewer_options : dict, optional
        Keyword options for chimol's Viewer, as a Qt host would construct it with.
    skip_idle_frames : bool, optional
        Re-use the last picture while chimol has not asked for a repaint (no camera move, no scene change) and the
        size is unchanged. A still view then costs an emtk frame nothing; leave it off for a scene that animates or
        lands background results without asking for a repaint.
    """

    def __init__(
        self,
        min_size: tuple[int, int] = (300, 260),
        viewer_options: dict | None = None,
        skip_idle_frames: bool = False,
    ) -> None:
        self.min_size = min_size
        self.skip_idle_frames = skip_idle_frames
        self._painted_update = None
        #: Passed to chimol's Viewer when it starts (``scale_factor=1.0`` for Angstrom coordinates, ...).
        self.viewer_options = dict(viewer_options or {})
        self.app: Any = None
        #: Why chimol could not start (no WebGPU adapter, ...); empty while it works. A page cannot
        #: read a drawn frame back into a window, so there is no such view in the browser version.
        self.error = (
            tr("The 3-D view is not part of the browser version: use the installed ChiSurf.")
            if sys.platform == "emscripten"
            else ""
        )
        self.frame: np.ndarray | None = None
        #: Where the picture was drawn in the last frame, ``(x, y, w, h)``.
        self.rect: tuple[float, float, float, float] | None = None
        self._render_size = min_size
        self._dragging = False
        self._focused = False
        #: ``claim(x, y) -> bool``, asked on a left press over the picture before chimol sees it: True keeps the
        #: press (and its release) from chimol, for a host that hit-tests overlays of its own (a sphere it placed).
        self.claim_click: Callable[[float, float], bool] | None = None
        self._claimed = False
        #: Starting chimol (wgpu adapter, render pipelines, its first frame) costs over a second; :meth:`draw` starts
        #: it on a worker thread and shows "Starting" in its place until it lands. :meth:`ensure` joins that start.
        self._starter = BackgroundBuild()

    # ── lifecycle ─────────────────────────────────────────────────────────

    def _make(self, warm: bool = False):
        """Construct chimol (with *warm*, also render one frame, which compiles its pipelines). Thread-agnostic."""
        # ChimolApp builds chimol's viewer, which is never a toolkit widget.
        from chimol.hosts.native.app import ChimolApp

        app = ChimolApp(size=self.min_size, backend="offscreen", **self.viewer_options)
        if warm:
            app.renderer.draw_frame()
        return app

    def _adopt(self, wait: bool = False) -> None:
        done = self._starter.collect(wait=wait)
        if not done:
            return
        app, exc = done["chimol"]
        if exc is not None:
            self.error = f"{type(exc).__name__}: {exc}"
            logger.warning("chimol view unavailable: %s", self.error)
        else:
            self.app = app

    def start(self, wake: Callable[[], None] | None = None) -> None:
        """Start chimol on a worker thread (no-op once started); *wake* is called when it has started."""
        if self.app is None and not self.error and not self._starter.busy:
            self._starter.wake = wake
            self._starter.start(
                {"chimol": lambda: self._make(warm=True)}, name="chisurf-chimol-view"
            )

    @property
    def starting(self) -> bool:
        """Whether chimol is being started in the background."""
        return self._starter.busy

    def ready(self) -> bool:
        """Whether chimol runs now, never waiting for a start under way (for the frame path)."""
        self._adopt()
        return self.app is not None

    def ensure(self) -> bool:
        """Start chimol once (joins a background start); ``False`` (with :attr:`error`) when it cannot run here."""
        self._adopt(wait=True)
        if self.app is not None or self.error:
            return self.app is not None
        try:
            self.app = self._make()
        except Exception as exc:  # noqa: BLE001 - shown in place of the view
            self.error = f"{type(exc).__name__}: {exc}"
            logger.warning("chimol view unavailable: %s", self.error)
            return False
        return True

    @property
    def viewer(self) -> Any:
        """chimol's :class:`~chimol.core.viewer.Viewer`, or ``None`` when it is not running."""
        return self.app.viewer if self.ensure() else None

    def sync_panel(self) -> None:
        """Refresh chimol's object list after objects were added or removed through the viewer API (chimol's own
        commands do this themselves)."""
        if self.app is not None:
            try:
                self.app.sync_panel()
            except Exception:  # noqa: BLE001 - the panel is chrome; the scene is drawn regardless
                logger.debug("chimol object list did not refresh", exc_info=True)

    def close(self) -> None:
        self._adopt(wait=True)
        if self.app is not None:
            try:
                self.app.close()
            except Exception:  # noqa: BLE001 - closing must not raise
                logger.debug("chimol view close failed", exc_info=True)
        self.app = None

    # ── one frame ─────────────────────────────────────────────────────────

    def draw(self, size: tuple[float, float] = (-1.0, -1.0), enabled: bool = True) -> bool:
        """Draw the viewer at the cursor, *size* as ``im.image`` takes it (``-1`` = the room left).

        Returns ``False`` when chimol is unavailable (the caller shows :attr:`error` and its fallback).
        *enabled* ``False`` draws the picture but gives chimol no input (a modal question is open).
        The first call starts chimol in the background (:meth:`start`) and draws "Starting ChiMOL…" in its place
        until it runs; keep frames coming while :attr:`starting`.
        """
        avail_w, avail_h = im.get_content_region_avail()
        w = avail_w if size[0] <= 0 else float(size[0])
        h = avail_h if size[1] <= 0 else float(size[1])
        w, h = max(w, 1.0), max(h, 1.0)
        if not self.ready():
            if self.error:
                return False
            self.start()
            x, y = im.get_cursor_screen_pos()
            im.text_disabled(tr("Starting ChiMOL…"))
            im.set_cursor_screen_pos((x, y))
            im.dummy(w, h)
            self.rect = tuple(im.get_item_rect())
            return True
        # Below the minimum, render larger by one factor on both axes, so the scaled-down picture keeps its aspect.
        k = max(1.0, self.min_size[0] / w, self.min_size[1] / h)
        # In device pixels: a picture in points is blurred on a Retina screen.
        ratio = max(1.0, device_scale(get_current_context().p) / k)
        self._resize(int(round(w * k)), int(round(h * k)), ratio)
        renderer = self.app.renderer
        update = getattr(renderer, "update_count", None)
        if not (
            self.skip_idle_frames and self.frame is not None and update == self._painted_update
        ):
            frame = renderer.draw_frame()
            if frame is not None:
                self.frame = frame
            # The count from before the draw: a repaint the draw itself asks for (progressive refinement, a
            # texture upload) then differs and gets its own frame.
            self._painted_update = update
        if self.frame is None:
            im.dummy(w, h)
        else:
            im.image(self.frame, size=(w, h))
        self.rect = tuple(im.get_item_rect())
        if enabled:
            self._input()
        return True

    def _resize(self, w: int, h: int, ratio: float = 1.0) -> None:
        """Render at ``w x h`` points, *ratio* device pixels each: the offscreen canvas first (it reports no size it
        was not given), then the renderer."""
        renderer = self.app.renderer
        denser = set_pixel_ratio(renderer, ratio)
        if (w, h) == self._render_size and self.frame is not None and not denser:
            return
        set_logical = getattr(getattr(renderer, "_canvas", None), "set_logical_size", None)
        if callable(set_logical):
            try:
                set_logical(w, h)
            except Exception:  # noqa: BLE001 - a fixed-size canvas blits as before
                logger.debug("chimol canvas did not resize", exc_info=True)
        renderer.on_resize(w, h, ratio)
        self._render_size = (w, h)
        self._painted_update = None

    def screen_points(self, coords) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Where points in Angstrom are on screen (emtk coordinates) in the last frame: ``(x, y, visible)``."""
        empty = (np.zeros(0), np.zeros(0), np.zeros(0, dtype=bool))
        viewer = self.app.viewer if self.ready() else None  # per frame: never waits for a start
        if viewer is None or self.rect is None or not hasattr(viewer, "world_to_screen"):
            return empty
        fx, fy, visible = viewer.world_to_screen(coords)
        rx, ry, rw, rh = self.rect
        fw, fh = self._render_size
        return (
            rx + np.asarray(fx) * rw / max(fw, 1),
            ry + np.asarray(fy) * rh / max(fh, 1),
            np.asarray(visible),
        )

    # ── input ─────────────────────────────────────────────────────────────

    def _to_frame(self, x: float, y: float) -> tuple[float, float]:
        if self.rect is None:
            return x, y
        rx, ry, rw, rh = self.rect
        fw, fh = self._render_size
        return (x - rx) * fw / max(rw, 1.0), (y - ry) * fh / max(rh, 1.0)

    def over(self, x: float, y: float) -> bool:
        """Whether a pointer at (x, y) is on the picture and not under another window."""
        if self.rect is None:
            return False
        rx, ry, rw, rh = self.rect
        if not (rx <= x < rx + rw and ry <= y < ry + rh):
            return False
        ctx = get_current_context()
        cx, cy, cw, ch = ctx.clip_rect
        if not (cx <= x < cx + cw and cy <= y < cy + ch):
            return False
        return ctx.hovered_window in (None, ctx.current_window)

    def _modifiers(self, io) -> int:
        return (
            (SHIFT_MODIFIER if io.key_shift else 0)
            | (CONTROL_MODIFIER if io.key_ctrl else 0)
            | (ALT_MODIFIER if getattr(io, "key_alt", False) else 0)
            | (META_MODIFIER if getattr(io, "key_super", False) else 0)
        )

    def _input(self) -> None:
        ctx = get_current_context()
        io = ctx.io
        renderer = self.app.renderer
        mx, my = io.mouse_pos
        over = self.over(mx, my)
        fx, fy = self._to_frame(mx, my)
        mods = self._modifiers(io)
        pressed = False
        if (
            io.mouse_clicked[0]
            and over
            and self.claim_click is not None
            and self.claim_click(mx, my)
        ):
            self._claimed = True
            self._focused = True
            return
        if self._claimed:
            self._claimed = any(io.mouse_down)
            return
        for i, code in enumerate(_BUTTONS):
            if io.mouse_clicked[i]:
                if over:
                    renderer.on_pointer_press(
                        fx, fy, code, mods, double=bool(io.mouse_double_clicked[i])
                    )
                    self._dragging = pressed = True
                    self._focused = True
                else:
                    self._focused = False
        if not pressed and (over or self._dragging) and io.mouse_pos != io.mouse_pos_prev:
            buttons = sum(code for i, code in enumerate(_BUTTONS) if io.mouse_down[i])
            renderer.on_pointer_move(fx, fy, buttons, mods)
        for i, code in enumerate(_BUTTONS):
            if io.mouse_released[i] and self._dragging:
                renderer.on_pointer_move(fx, fy, 0, mods)
                renderer.on_pointer_release(fx, fy, code, mods)
                self._dragging = any(io.mouse_down)
        if over and io.mouse_wheel:
            renderer.on_wheel(
                fx, fy, int(round(io.mouse_wheel)) or (1 if io.mouse_wheel > 0 else -1), mods
            )
            io.mouse_wheel = 0.0
        if self._focused and not io.want_capture_keyboard:
            for key, text, kmods in list(io.key_events):
                renderer.on_key_press(key, text, kmods)


__all__ = ["ChimolView"]
