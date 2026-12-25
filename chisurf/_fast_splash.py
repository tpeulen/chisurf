"""The splash on screen at once: a tiny standard-library process, before ChiSurf imports anything.

ChiSurf's own splash (:mod:`chisurf.emtk.splash`) needs the window system, the GPU device and
emtk -- 0.7 s before it can draw. This module is imported first by the package and, on an
interactive launch (``python -m chisurf`` or the ``chisurf`` command), starts
``python -S -I _fast_splash.py`` beside it. That process opens the first of several splash paths
(:data:`PATHS`, tried in :data:`ORDER` per platform) that works here: on macOS a borderless Cocoa
window through ``ctypes`` (~0.2 s from the launch), then Tk, which ships with Python on macOS,
Windows and Linux. A path that cannot open gives way to the next; ``CHISURF_FAST_SPLASH`` names
one to use only that, or is ``0`` for none. Each shows the same art and text in the same place, takes ``version``/``license``/``stage`` lines on its stdin, and goes
when ChiSurf's splash has drawn (:func:`close`) or ChiSurf exits (its stdin closes).

Nothing here may import anything but the standard library: it runs before ``chisurf``'s
own set-up, and as a script that must start in milliseconds. A failure anywhere means no
fast splash, never a failed launch.
"""

from __future__ import annotations

import os
import sys

#: The art's size in points and the text layout, as :mod:`chisurf.emtk.splash` draws them
#: (a test keeps the two equal).
ART_SIZE = (532, 271)
STAGE_TOP = 218.0
LEFT_COLUMN = (10.0, 175.0, 220.0)
BAR = (130.0, 211.0, 272.0, 5.0)
RIGHT_COLUMN = (240.0, 178.0, 284.0)
CONTRIBUTORS = "Thomas-Otavio Peulen, Katherina Hemmen, Jakub Kubiak"
STARTING = "Starting up…"
#: Text sizes (points, monospace) and the small text's row height, as ChiSurf's splash draws them.
SMALL_PT, STAGE_PT, ROW = 8.0, 11.5, 9.0
TEXT = (235, 235, 235)
#: The progress bar's empty track: white at this opacity (0-1).
BAR_TRACK_ALPHA = 40 / 255

#: Arguments that make a launch headless: no window, so no splash.
HEADLESS = ("--screenshot", "-h", "--help")
#: ``0`` launches without the fast splash; a path's name (``cocoa``, ``tk``) uses only that path.
ENV = "CHISURF_FAST_SPLASH"
#: How long the splash process lives at most, should nobody close it (seconds).
LIFETIME_S = 120.0
#: How long it stays after ``close``: ChiSurf's splash has drawn, give it time to be shown.
HANDOVER_S = 0.15

_process = None


# ----------------------------------------------------------------------------- the launch side
def launch_args() -> list[str] | None:
    """The arguments of a ChiSurf launch in this process, or ``None`` when it is not one."""
    orig = list(getattr(sys, "orig_argv", None) or [])
    if "-m" in orig:
        index = orig.index("-m")
        if orig[index + 1 : index + 2] == ["chisurf"]:
            return orig[index + 2 :]
        return None
    name = os.path.basename(sys.argv[0] if sys.argv else "").lower()
    if name in ("chisurf", "chisurf.exe", "chisurf-script.pyw", "chisurf-script.py"):
        return list(sys.argv[1:])
    return None


def wanted(args: list[str]) -> bool:
    """Whether a launch with *args* shows a window (and so a splash) here."""
    if os.environ.get(ENV, "").strip() == "0":
        return False
    if any(arg in HEADLESS for arg in args) or any(
        arg == "offscreen" or arg.endswith("=offscreen") for arg in args
    ):
        return False
    if os.environ.get("EMTK_CANVAS", "").strip() not in ("", "glfw"):
        return False
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        return False
    return True


def show(art: str | None = None) -> bool:
    """Start the splash process if this is an interactive ChiSurf launch; whether it started."""
    global _process
    if _process is not None:
        return True
    args = launch_args()
    if args is None or not wanted(args):
        return False
    art = art or os.path.join(os.path.dirname(os.path.abspath(__file__)), "emtk", "splash.png")
    if not os.path.isfile(art):
        return False
    try:
        import subprocess

        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        _process = subprocess.Popen(
            [sys.executable, "-S", "-I", os.path.abspath(__file__), art],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=flags,
        )
    except Exception:  # noqa: BLE001 - no fast splash; the launch goes on
        _process = None
        return False
    return True


def send(kind: str, text: str = "") -> None:
    """Tell the splash process *kind* (``version``, ``license``, ``stage``, ``close``)."""
    process = _process
    if process is None or process.stdin is None:
        return
    try:
        line = f"{kind} {text}".replace("\n", " ").strip() + "\n"
        process.stdin.write(line.encode("utf-8"))
        process.stdin.flush()
    except Exception:  # noqa: BLE001 - it went already
        pass


def close() -> None:
    """ChiSurf's own splash is up: the fast one goes (after :data:`HANDOVER_S`)."""
    global _process
    process, _process = _process, None
    if process is None:
        return
    try:
        if process.stdin is not None:
            process.stdin.write(b"close\n")
            process.stdin.close()
    except Exception:  # noqa: BLE001 - it went already
        pass


def running() -> bool:
    return _process is not None


# ------------------------------------------------------------------------- the splash process
def _lines(version: str = "", license: str = "") -> dict:
    import datetime

    return {
        "copyright": f"(c) 2014-{datetime.date.today().year} ChiSurf Team",
        "version": f"Version: {version}" if version else "",
        "license": f"Licensed under {license}" if license else "",
        "contributors_title": "Developers & Contributors:",
        "contributors": CONTRIBUTORS,
        "stage": STARTING,
    }


def _contributor_rows(text: str, characters: int = 57) -> list[str]:
    rows: list[str] = []
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        if rows and len(rows[-1]) + len(part) + 3 <= characters:
            rows[-1] = rows[-1] + ", " + part
        else:
            if rows:
                rows[-1] += ","
            rows.append(part)
    return rows


def _labels(lines: dict) -> list[tuple[str, float, float, float, float, str, bool, bool]]:
    """``(key, x, y_top, width, size, text, bold, centred)`` for every text on the art."""
    out = []
    lx, ly, lw = LEFT_COLUMN
    for index, key in enumerate(("copyright", "version", "license")):
        out.append((key, lx, ly + index * ROW, lw, SMALL_PT, lines[key], False, False))
    rx, ry, rw = RIGHT_COLUMN
    rows = [lines["contributors_title"], *_contributor_rows(lines["contributors"])]
    for index, row in enumerate(rows[:4]):
        out.append((f"contributors.{index}", rx, ry + index * ROW, rw, SMALL_PT, row, False, False))
    out.append(("stage", 10.0, STAGE_TOP, 512.0, STAGE_PT, lines["stage"], True, True))
    return out


def _reader(queue) -> None:
    """Put each stdin line on *queue*; ``None`` at its end (ChiSurf closed it or exited)."""
    try:
        for raw in sys.stdin.buffer:
            queue.put(raw.decode("utf-8", "replace").rstrip("\n"))
    except Exception:  # noqa: BLE001
        pass
    queue.put(None)


def _machine() -> str:
    """This process's CPU architecture (``os.uname``: no ``platform``, which runs ``uname -p``)."""
    return os.uname().machine if hasattr(os, "uname") else ""


class _Cocoa:
    """A borderless, transparent, floating ``NSWindow`` with the art and labels (``ctypes`` only)."""

    def __init__(self, art: str) -> None:
        import ctypes
        import ctypes.util

        self.ct = ct = ctypes
        objc = ct.cdll.LoadLibrary(ctypes.util.find_library("objc") or "/usr/lib/libobjc.dylib")
        ct.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")
        objc.objc_getClass.restype = ct.c_void_p
        objc.objc_getClass.argtypes = [ct.c_char_p]
        objc.sel_registerName.restype = ct.c_void_p
        objc.sel_registerName.argtypes = [ct.c_char_p]
        self.objc = objc
        self.send_address = ct.cast(objc.objc_msgSend, ct.c_void_p).value
        # A method returning a struct too big for registers (an NSRect) goes through
        # objc_msgSend_stret on x86_64; arm64 has only objc_msgSend.
        stret = getattr(objc, "objc_msgSend_stret", None) if ct.sizeof(ct.c_void_p) == 8 else None
        self.stret_address = (
            ct.cast(stret, ct.c_void_p).value
            if stret is not None and _machine() == "x86_64"
            else self.send_address
        )
        self._functions: dict = {}

        class Rect(ct.Structure):
            _fields_ = [
                ("x", ct.c_double),
                ("y", ct.c_double),
                ("w", ct.c_double),
                ("h", ct.c_double),
            ]

        self.Rect = Rect
        self.app = self.msg(self.cls("NSApplication"), "sharedApplication")
        self.msg(self.app, "setActivationPolicy:", 1, argtypes=(ct.c_long,))  # no Dock icon
        image = self.msg(
            self.msg(self.cls("NSImage"), "alloc"),
            "initWithContentsOfFile:",
            self.string(art),
            argtypes=(ct.c_void_p,),
        )
        width, height = ART_SIZE
        self.height = float(height)
        screen = self.msg(self.cls("NSScreen"), "mainScreen")
        area = self.msg(screen, "visibleFrame", restype=Rect)
        frame = Rect(
            round(area.x + (area.w - width) / 2),
            round(area.y + (area.h - height) / 2),
            width,
            height,
        )
        window = self.msg(
            self.msg(self.cls("NSWindow"), "alloc"),
            "initWithContentRect:styleMask:backing:defer:",
            frame,
            0,
            2,
            False,
            argtypes=(Rect, ct.c_ulong, ct.c_ulong, ct.c_bool),
        )
        self.msg(window, "setOpaque:", False, argtypes=(ct.c_bool,))
        self.msg(window, "setHasShadow:", False, argtypes=(ct.c_bool,))
        self.msg(
            window,
            "setBackgroundColor:",
            self.msg(self.cls("NSColor"), "clearColor"),
            argtypes=(ct.c_void_p,),
        )
        self.msg(window, "setLevel:", 3, argtypes=(ct.c_long,))  # floating
        self.msg(window, "setIgnoresMouseEvents:", True, argtypes=(ct.c_bool,))
        content = self.msg(window, "contentView")
        view = self.msg(
            self.msg(self.cls("NSImageView"), "alloc"),
            "initWithFrame:",
            Rect(0, 0, width, height),
            argtypes=(Rect,),
        )
        self.msg(view, "setImageScaling:", 1, argtypes=(ct.c_ulong,))  # to the view's size
        self.msg(view, "setImage:", image, argtypes=(ct.c_void_p,))
        self.msg(content, "addSubview:", view, argtypes=(ct.c_void_p,))
        bx, by, bw, bh = BAR
        track = self.msg(
            self.msg(self.cls("NSBox"), "alloc"),
            "initWithFrame:",
            Rect(bx, height - by - bh, bw, bh),
            argtypes=(Rect,),
        )
        self.msg(track, "setBoxType:", 4, argtypes=(ct.c_ulong,))  # custom: a plain fill
        self.msg(track, "setTitlePosition:", 0, argtypes=(ct.c_ulong,))  # no title
        self.msg(track, "setBorderWidth:", 0.0, argtypes=(ct.c_double,))
        self.msg(
            track,
            "setFillColor:",
            self.msg(
                self.cls("NSColor"),
                "colorWithWhite:alpha:",
                1.0,
                BAR_TRACK_ALPHA,
                argtypes=(ct.c_double, ct.c_double),
            ),
            argtypes=(ct.c_void_p,),
        )
        self.msg(content, "addSubview:", track, argtypes=(ct.c_void_p,))
        self.content, self.window = content, window
        self.fields: dict = {}
        self.colour = self.msg(
            self.cls("NSColor"),
            "colorWithSRGBRed:green:blue:alpha:",
            *(c / 255.0 for c in TEXT),
            1.0,
            argtypes=(ct.c_double,) * 4,
        )
        self.mode = self.string("kCFRunLoopDefaultMode")

    # objc plumbing
    def cls(self, name: str):
        return self.objc.objc_getClass(name.encode())

    def msg(self, receiver, selector: str, *args, restype=None, argtypes=()):
        ct = self.ct
        restype = ct.c_void_p if restype is None else restype
        key = (restype, tuple(argtypes))
        function = self._functions.get(key)
        if function is None:
            prototype = ct.CFUNCTYPE(restype, ct.c_void_p, ct.c_void_p, *argtypes)
            address = self.stret_address if restype is self.Rect else self.send_address
            function = self._functions[key] = prototype(address)
        return function(receiver, self.objc.sel_registerName(selector.encode()), *args)

    def string(self, text: str):
        return self.msg(
            self.cls("NSString"),
            "stringWithUTF8String:",
            text.encode("utf-8"),
            argtypes=(self.ct.c_char_p,),
        )

    # the splash
    def label(self, key, x, y_top, width, size, text, bold, centred) -> None:
        ct = self.ct
        field = self.fields.get(key)
        if field is None:
            tall = size * 1.4
            frame = self.Rect(x, self.height - y_top - (ROW + tall) / 2, width, tall)
            field = self.msg(
                self.msg(self.cls("NSTextField"), "alloc"),
                "initWithFrame:",
                frame,
                argtypes=(self.Rect,),
            )
            for selector in (
                "setBezeled:",
                "setDrawsBackground:",
                "setEditable:",
                "setSelectable:",
            ):
                self.msg(field, selector, False, argtypes=(ct.c_bool,))
            font = self.msg(
                self.cls("NSFont"),
                "monospacedSystemFontOfSize:weight:",
                size,
                0.1 if bold else -0.1,
                argtypes=(ct.c_double, ct.c_double),
            )
            self.msg(field, "setFont:", font, argtypes=(ct.c_void_p,))
            self.msg(field, "setTextColor:", self.colour, argtypes=(ct.c_void_p,))
            self.msg(
                field, "setAlignment:", 1 if centred else 0, argtypes=(ct.c_long,)
            )  # 1: centre
            self.msg(self.content, "addSubview:", field, argtypes=(ct.c_void_p,))
            self.fields[key] = field
        self.msg(field, "setStringValue:", self.string(text), argtypes=(ct.c_void_p,))

    def show(self) -> None:
        self.msg(self.window, "orderFrontRegardless")
        self.msg(self.window, "display")

    def pump(self, seconds: float) -> None:
        ct = self.ct
        until = self.msg(
            self.cls("NSDate"), "dateWithTimeIntervalSinceNow:", seconds, argtypes=(ct.c_double,)
        )
        while True:
            event = self.msg(
                self.app,
                "nextEventMatchingMask:untilDate:inMode:dequeue:",
                ct.c_ulonglong(0xFFFFFFFFFFFFFFFF),
                until,
                self.mode,
                True,
                argtypes=(ct.c_ulonglong, ct.c_void_p, ct.c_void_p, ct.c_bool),
            )
            if not event:
                return
            self.msg(self.app, "sendEvent:", event, argtypes=(ct.c_void_p,))

    def hide(self) -> None:
        self.msg(self.window, "orderOut:", None, argtypes=(self.ct.c_void_p,))


class _Tk:
    """The same splash in Tk (Windows, Linux): opaque where the art is transparent."""

    def __init__(self, art: str) -> None:
        import tkinter

        self.root = root = tkinter.Tk()
        root.withdraw()
        root.overrideredirect(True)
        width, height = ART_SIZE
        background = "#202020"
        root.configure(bg=background)
        self.canvas = tkinter.Canvas(
            root, width=width, height=height, bg=background, highlightthickness=0, bd=0
        )
        self.canvas.pack()
        image = tkinter.PhotoImage(file=art)
        if image.width() >= 2 * width:
            image = image.subsample(image.width() // width)
        self.image = image
        self.canvas.create_image(0, 0, image=image, anchor="nw")
        bx, by, bw, bh = BAR
        self.canvas.create_rectangle(bx, by, bx + bw, by + bh, fill="#4a4a4a", width=0)
        self.items: dict = {}
        x = (root.winfo_screenwidth() - width) // 2
        y = (root.winfo_screenheight() - height) // 2
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.wm_attributes("-topmost", True)

    def label(self, key, x, y_top, width, size, text, bold, centred) -> None:
        item = self.items.get(key)
        if item is None:
            font = ("Courier", -round(size * 1.33), "bold" if bold else "normal")
            item = self.canvas.create_text(
                x + width / 2 if centred else x,
                y_top,
                text=text,
                anchor="n" if centred else "nw",
                fill="#%02x%02x%02x" % TEXT,
                font=font,
            )
            self.items[key] = item
        else:
            self.canvas.itemconfigure(item, text=text)

    def show(self) -> None:
        self.root.deiconify()
        self.root.update()

    def pump(self, seconds: float) -> None:
        import time

        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)

    def hide(self) -> None:
        self.root.withdraw()
        self.root.update()


#: The splash paths by name. Each is a class built from the art's file name, with
#: ``label(key, x, y_top, width, size, text, bold, centred)`` (add or change a text),
#: ``show()``, ``pump(seconds)`` (handle window events that long) and ``hide()``; its
#: constructor raises when the path cannot work here (no AppKit, no Tk, no display).
PATHS: dict[str, type[_Cocoa] | type[_Tk]] = {"cocoa": _Cocoa, "tk": _Tk}

#: The paths each platform tries, fastest first: the first that opens is shown.
ORDER = {"darwin": ("cocoa", "tk"), "win32": ("tk",), "linux": ("tk",)}


def paths(platform: str | None = None, choice: str | None = None) -> tuple[str, ...]:
    """The splash paths to try, in order: :data:`ORDER`'s for *platform*, or only *choice*
    (``CHISURF_FAST_SPLASH``) when that names one."""
    choice = (os.environ.get(ENV, "") if choice is None else choice).strip().lower()
    if choice in PATHS:
        return (choice,)
    platform = sys.platform if platform is None else platform
    for prefix, names in ORDER.items():
        if platform.startswith(prefix):
            return names
    return ("tk",)


def open_window(art: str):
    """The first splash path of :func:`paths` that opens; ``None`` when none does."""
    for name in paths():
        try:
            window = PATHS[name](art)
            for label in _labels(_lines()):
                window.label(*label)
            window.show()
        except Exception:  # noqa: BLE001 - this path cannot work here: the next one
            continue
        return window
    return None


def run(art: str) -> None:
    """The splash process: show, follow stdin, go on ``close`` or its end."""
    import queue
    import threading
    import time

    window = open_window(art)
    if window is None:
        return
    values = {"version": "", "license": ""}
    messages: queue.Queue = queue.Queue()
    threading.Thread(target=_reader, args=(messages,), daemon=True).start()
    end = time.monotonic() + LIFETIME_S
    while time.monotonic() < end:
        window.pump(0.02)
        changed = False
        while True:
            try:
                line = messages.get_nowait()
            except queue.Empty:
                break
            if line is None or line == "close":
                window.pump(HANDOVER_S)
                window.hide()
                return
            kind, _, text = line.partition(" ")
            if kind in values:
                values[kind] = text
                changed = True
            elif kind == "stage":
                window.label(
                    *[lab for lab in _labels(_lines()) if lab[0] == "stage"][0][:5],
                    text,
                    True,
                    True,
                )
        if changed:
            for label in _labels(_lines(**values)):
                if label[0] in ("version", "license"):
                    window.label(*label)


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    except Exception:  # noqa: BLE001 - no splash is better than a traceback on screen
        pass
