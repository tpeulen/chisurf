"""Alignment: the count rates as fast as the hardware gives them, for turning screws.

A maintainer aligns the setup by turning a screw and watching the count rate: which way is up.
That needs the rate *now*, its mean (the noise averaged out), a pinned mean to beat, and no
lag -- a slow or stuttering display makes alignment guesswork. The alignment view (Maintenance
and Instrument setup modes) draws only itself, 30 times a second; the connected device's rate
counters are read every 50 ms while it is open (no acquisition needed; during a run the
stream's rates).

* one big row per detector: the current rate, its running mean (last ``MEAN_S``), the pinned
  mean and how far above or below it the mean is (green above, red below)
* the rates over the last ``HISTORY_S`` as a trace, lin or log y (one button, ``L``)
* ``Space``: pin the means (the rate to beat); ``C``: clear; ``S``: sound -- a tone whose pitch
  follows the selected detector's rate (log scale, 100 Hz .. 2 MHz), so the screw can be turned
  without looking; ``Esc``: close
"""

from __future__ import annotations

import math
import sys
import threading
import time
from collections import deque

import numpy as np
from emtk import im
from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost

#: the running mean's span (s)
MEAN_S = 1.0
#: how far back the trace goes (s)
HISTORY_S = 30.0
#: the device's rate counters while the view is open (s)
POLL_S = 0.05
#: the view's frame interval (s): 30 per second
FRAME_S = 1.0 / 30.0

_GREEN, _RED, _GREY = (0.30, 0.85, 0.40, 1.0), (0.95, 0.35, 0.30, 1.0), (0.6, 0.6, 0.6, 1.0)


class AlignmentSound:
    """A tone whose pitch follows a count rate (Windows: ``winsound``; elsewhere silent)."""

    LOW_HZ, HIGH_HZ = 100.0, 2e6

    def __init__(self) -> None:
        self.rate_hz = 0.0
        self._on = threading.Event()
        self._thread: threading.Thread | None = None
        try:
            import winsound  # noqa: F401

            self.available = True
        except ImportError:
            self.available = False

    @property
    def on(self) -> bool:
        return self._on.is_set()

    def pitch(self, rate_hz: float) -> int:
        """The tone (Hz) for a rate: 220 Hz at 100 Hz counts to 1760 Hz at 2 MHz, logarithmic."""
        if rate_hz <= 0:
            return 0
        x = (math.log10(max(rate_hz, self.LOW_HZ)) - math.log10(self.LOW_HZ)) / (
            math.log10(self.HIGH_HZ) - math.log10(self.LOW_HZ)
        )
        return int(220.0 * 2 ** (3.0 * min(1.0, max(0.0, x))))

    def toggle(self) -> None:
        if self.on:
            self._on.clear()
            return
        if not self.available:
            return
        self._on.set()
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, daemon=True, name="alignment-sound")
            self._thread.start()

    def stop(self) -> None:
        self._on.clear()

    def _run(self) -> None:
        if sys.platform != "win32":  # never started there: ``available`` is False
            return
        import winsound

        while self._on.is_set():
            f = self.pitch(self.rate_hz)
            if f >= 37:  # winsound's lowest
                winsound.Beep(f, 90)
            time.sleep(0.03)


class AlignmentMixin(RecordHost):
    """The Record model's alignment state (mixed into it)."""

    alignment_open = False
    alignment_log = True
    alignment_sound_channel = ""

    def _alignment_state(self) -> dict:
        st = self.__dict__.get("_align")
        if st is None:
            st = self.__dict__["_align"] = {
                "history": {},
                "pinned": {},
                "last": None,
                "sound": AlignmentSound(),
            }
        return st

    def open_alignment(self) -> None:
        self.alignment_open = True
        self._rates_at = 0.0  # the device's counters at once

    def close_alignment(self) -> None:
        self.alignment_open = False
        self._alignment_state()["sound"].stop()

    def rates_interval_s(self) -> float:
        """How often the idle device's rate counters are read: fast while aligning."""
        return POLL_S if self.alignment_open else 1.0

    def alignment_rates(self) -> list[tuple[str, float]]:
        """The rates now: sync and every used detector (Hz), from the device's counters, or
        during a simulated run from the stream."""
        rows = self.strip_rates()
        if rows:
            return rows
        out = []
        for r in self.count_rate_rows() or []:
            v = r.get("value")
            if isinstance(v, (int, float)):
                out.append(
                    (
                        str(r.get("channel", "")),
                        float(v) * {"MHz": 1e6, "kHz": 1e3, "Hz": 1.0}.get(str(r.get("unit")), 1.0),
                    )
                )
        return out

    def alignment_sample(self) -> None:
        """Take the rates now into the history (a new reading only: the same numbers twice are
        the counters not yet updated)."""
        st = self._alignment_state()
        rates = self.alignment_rates()
        key = tuple(round(v, 3) for _, v in rates)
        if not rates or key == st["last"]:
            return
        st["last"] = key
        now = time.monotonic()
        for name, value in rates:
            h = st["history"].setdefault(name, deque())
            h.append((now, float(value)))
            while h and now - h[0][0] > HISTORY_S:
                h.popleft()
        chosen = self.alignment_sound_channel or (rates[1][0] if len(rates) > 1 else rates[0][0])
        st["sound"].rate_hz = dict(rates).get(chosen, 0.0)

    def alignment_mean(self, name: str, span_s: float = MEAN_S) -> float | None:
        h = self._alignment_state()["history"].get(name)
        if not h:
            return None
        now = h[-1][0]
        vals = [v for t, v in h if now - t <= span_s]
        return float(np.mean(vals)) if vals else None

    def pin_alignment_means(self) -> None:
        """Space: the means now become the rates to beat."""
        st = self._alignment_state()
        st["pinned"] = {n: m for n in st["history"] if (m := self.alignment_mean(n)) is not None}

    def clear_alignment_pins(self) -> None:
        self._alignment_state()["pinned"] = {}


def _rate(hz: float | None) -> str:
    if hz is None:
        return "—"
    if hz >= 1e6:
        return f"{hz / 1e6:.3f} MHz"
    if hz >= 1e3:
        return f"{hz / 1e3:.2f} kHz"
    return f"{hz:.0f} Hz"


def handle_alignment_keys(model) -> None:
    """Space pin, C clear, L lin/log, S sound, Esc close (not while a text field has focus)."""
    from emtk import Key

    ctx = im.get_current_context()
    if getattr(ctx.io, "want_text_input", False):
        return
    key = ctx.io.key
    if key == Key.SPACE:
        model.pin_alignment_means()
    elif key == ord("c"):
        model.clear_alignment_pins()
    elif key == ord("l"):
        model.alignment_log = not model.alignment_log
    elif key == ord("s"):
        model._alignment_state()["sound"].toggle()
    elif key == Key.ESCAPE:
        model.close_alignment()


def draw_alignment(app, model, box) -> None:
    """The whole window: the toolbar, a big row per detector, the trace."""
    from emtk import implot

    model.alignment_sample()
    handle_alignment_keys(model)
    st = model._alignment_state()
    x, y, w, h = box
    im.set_next_window_pos((x, y))
    im.set_next_window_size((w, h))
    flags = im.WindowFlags.NO_DECORATION | im.WindowFlags.NO_MOVE | im.WindowFlags.NO_SAVED_SETTINGS
    if not im.begin("##alignment", None, flags):
        im.end()
        return
    rects = app.form.rects
    if im.button(f"📌 {tr('Pin mean')}  [Space]##align_pin", role="primary"):
        model.pin_alignment_means()
    rects["align_pin"] = im.get_item_rect()
    im.set_item_tooltip(tr("The running means now become the rates to beat (Space)."))
    im.same_line()
    clear = im.button(tr("Clear") + "  [C]##align_clear")
    im.set_item_tooltip(tr("Forget the rates to beat (C)."))
    if clear:
        model.clear_alignment_pins()
    im.same_line()
    if im.button((tr("Log") if model.alignment_log else tr("Lin")) + "  [L]##align_log"):
        model.alignment_log = not model.alignment_log
    rects["align_log"] = im.get_item_rect()
    im.set_item_tooltip(tr("The trace's y axis: logarithmic or linear (L)."))
    im.same_line()
    sound = st["sound"]
    label = ("🔊 " + tr("Sound on") if sound.on else "🔈 " + tr("Sound off")) + "  [S]"
    if not sound.available:
        im.begin_disabled()
    if im.button(label + "##align_sound", role="success" if sound.on else None):
        sound.toggle()
    if not sound.available:
        im.end_disabled()
    im.set_item_tooltip(
        tr(
            "A tone whose pitch follows the selected detector's rate -- higher is "
            "more light; align without looking (S). Click a detector to choose."
        )
        if sound.available
        else tr("No sound on this computer.")
    )
    im.same_line()
    close = im.button(tr("Close") + "  [Esc]##align_close")
    rects["align_close"] = im.get_item_rect()
    im.set_item_tooltip(tr("Leave the alignment view (Esc)."))
    if close:
        model.close_alignment()

    rates = model.alignment_rates()
    pinned = st["pinned"]
    chosen = model.alignment_sound_channel or (
        rates[1][0] if len(rates) > 1 else (rates[0][0] if rates else "")
    )
    big = 2.0
    for name, now in rates:
        mean = model.alignment_mean(name)
        pin = pinned.get(name)
        im.push_font_scale(big)
        marker = "♪ " if name == chosen else "  "
        picked = im.selectable(
            f"{marker}{name}##align_row_{name}", name == chosen, size=(200.0 * big / 2, 0)
        )
        im.set_item_tooltip(tr("Click: the sound follows this channel (marked ♪)."))
        if picked:
            model.alignment_sound_channel = name
        im.same_line(spacing=12.0)
        im.text(f"{_rate(now):>12}")
        im.same_line(spacing=24.0)
        im.text_disabled(tr("mean") + f" {_rate(mean):>12}")
        if pin and mean is not None:
            d = (mean / pin - 1.0) * 100.0
            im.same_line(spacing=24.0)
            im.text_colored(_GREEN if d >= 0 else _RED, f"{d:+6.1f} %")
            im.same_line(spacing=12.0)
            im.text_disabled(tr("of") + f" {_rate(pin)}")
        im.pop_font_scale()
    rects["align_rows"] = im.get_item_rect()

    avail = im.get_content_region_avail()
    if implot.begin_plot(
        "##align_trace", (avail[0], max(120.0, avail[1] - 4.0)), implot.FLAGS_NO_TITLE
    ):
        implot.setup_axes(tr("seconds ago"), tr("count rate (Hz)"))
        if model.alignment_log:
            implot.setup_axis_scale(implot.AXIS_Y1, implot.SCALE_LOG10)
        implot.setup_axis_limits(implot.AXIS_X1, -HISTORY_S, 0.0, implot.COND_ALWAYS)
        t_now = time.monotonic()
        for name, hist in st["history"].items():
            if name.lower().startswith("sync") or not hist:
                continue
            t = np.fromiter((tt - t_now for tt, _ in hist), float, len(hist))
            v = np.fromiter((vv for _, vv in hist), float, len(hist))
            if model.alignment_log:
                v = np.maximum(v, 1.0)
            implot.plot_line(name, t, v)
            if name in pinned:
                implot.plot_inf_lines(
                    f"{name} pinned##pin_{name}",
                    [pinned[name]],
                    flags=implot.INF_LINES_FLAGS_HORIZONTAL,
                )
        implot.end_plot()
    im.end()


__all__ = ["AlignmentMixin", "AlignmentSound", "FRAME_S", "draw_alignment", "handle_alignment_keys"]
