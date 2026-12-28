"""Launch ChiSurf and retain startup failures in the diagnostic log."""

from __future__ import annotations

import logging
from collections.abc import Callable


def _run_with_crash_log(launch: Callable[[], int]) -> int:
    """Run *launch* with a native crash log open, logging and re-raising any failure.

    A start that fails -- in the emtk shell, its splash included -- leaves one record: the traceback in the diagnostic
    log (``logging.exception``), a ``crash_<time>.log`` in the settings folder for faults in
    native code, and the original exception re-raised, so the terminal shows it too.

    Parameters
    ----------
    launch : callable
        Opens the window and returns its exit code when it closes.

    Returns
    -------
    int
        The exit code *launch* returned.
    """
    try:
        import faulthandler
        from datetime import datetime

        from chisurf.core.settings.path_utils import get_path

        # Keep the file open while native code runs: the signal handler cannot
        # allocate a file when reporting a crash. get_path honors scratch settings.
        crash_log = get_path("settings") / f"crash_{datetime.now():%Y%m%d_%H%M%S}.log"
        with crash_log.open("w", encoding="utf-8") as crash_file:
            # enable already registers fatal signals; registering them twice fails.
            faulthandler.enable(file=crash_file, all_threads=True)
            _register_stack_dump(faulthandler, crash_file)
            frame_handler = _record_frame_errors(crash_file)
            try:
                return int(launch() or 0)
            finally:
                _forget_frame_errors(frame_handler)
                # Never leave the signal handler referencing a closed file.
                try:
                    _unregister_stack_dump(faulthandler)
                    faulthandler.disable()
                except Exception:
                    logging.exception("Failed to disable ChiSurf crash reporting")
    except Exception:
        logging.exception("ChiSurf encountered an error during startup")
        raise


def _register_stack_dump(faulthandler, crash_file) -> None:
    """``kill -USR1 <pid>`` writes every thread's Python stack into *crash_file*, ChiSurf running on.

    A window that waits for something no thread will finish (a lost wake-up, a job nobody
    collects) shows nothing in a native sample but idle threads; the Python stacks say which
    tool and which line. Reading them from outside needs root on macOS (py-spy), the signal
    does not. Not on Windows, which has no SIGUSR1.
    """
    import signal

    usr1 = getattr(signal, "SIGUSR1", None)
    if usr1 is None:
        return
    try:
        faulthandler.register(usr1, file=crash_file, all_threads=True, chain=False)
    except (AttributeError, RuntimeError, ValueError):  # not the main thread, or no register()
        logging.exception("Could not register the SIGUSR1 stack dump")


def _unregister_stack_dump(faulthandler) -> None:
    """Drop the SIGUSR1 handler before *crash_file* closes."""
    import signal

    usr1 = getattr(signal, "SIGUSR1", None)
    if usr1 is not None and hasattr(faulthandler, "unregister"):
        faulthandler.unregister(usr1)


def _record_frame_errors(crash_file):
    """Copy every distinct emtk frame error into *crash_file*; return the handler (or None).

    emtk draws an error panel and logs the traceback when a frame raises (the event loop
    would otherwise swallow it and present an empty surface); this puts the same
    traceback in the crash log the user is asked for.
    """
    try:
        from emtk.frame_errors import add_frame_error_handler
    except ImportError:
        return None

    def handler(record) -> None:
        crash_file.write(f"emtk frame error\n{record.text}\n")
        crash_file.flush()

    add_frame_error_handler(handler)
    return handler


def _forget_frame_errors(handler) -> None:
    """Undo :func:`_record_frame_errors`."""
    if handler is None:
        return
    from emtk.frame_errors import remove_frame_error_handler

    remove_frame_error_handler(handler)


def _require_emtk() -> None:
    """Refuse to start against an emtk older than ChiSurf needs, saying which and why."""
    import sys

    from chisurf.emtk.requirement import EmtkTooOld, check_emtk

    try:
        check_emtk()
    except EmtkTooOld as error:
        logging.error("%s", error)
        print(f"ChiSurf cannot start.\n{error}", file=sys.stderr)
        raise SystemExit(2) from None


#: Imported on a worker while the main thread starts the window system (:func:`_start_window_system`):
#: what the launch imports before the splash can draw.
SPLASH_IMPORTS = (
    "chisurf.core.settings.path_utils",
    "chisurf.emtk.main_app",
    "chisurf.emtk.splash",
)


def _start_window_system(args: list[str]) -> None:
    """Start glfw while a worker imports what the splash needs and makes the GPU device.

    glfw's start (``glfw.init``: on macOS the Cocoa application, ~0.25 s) and its first event
    poll (~0.15 s) are C that releases the GIL, and they must run on the main thread; the
    imports before the splash are Python (~0.3 s). One after the other they were most of the
    second before the splash appeared. Only an interactive glfw launch does this; anything
    that fails here is left to the launch, which does it again and reports it.
    """
    import os
    import threading

    headless = "--screenshot" in args or any(
        arg == "offscreen" or arg.endswith("=offscreen") for arg in args
    )
    if headless or os.environ.get("EMTK_CANVAS", "").strip() not in ("", "glfw"):
        return
    try:
        from emtk.native import canvas_module

        if canvas_module().__name__.rsplit(".", 1)[-1] != "glfw":
            return
        import glfw
    except Exception:  # noqa: BLE001 - the launch finds out
        return

    def preload() -> None:
        import importlib

        for name in SPLASH_IMPORTS:
            try:
                importlib.import_module(name)
            except Exception:  # noqa: BLE001 - imported again by the launch, which reports it
                return
        try:
            # The GPU device every window draws with (wgpu's import, the adapter and the device,
            # ~0.25 s, mostly in the driver): the splash finds it made.
            from emtk.wgpu_host import default_device

            default_device()
        except Exception:  # noqa: BLE001 - the splash asks again and reports it
            pass

    worker = threading.Thread(target=preload, name="chisurf-splash-imports", daemon=True)
    worker.start()
    try:
        if glfw.init():
            glfw.poll_events()
    except Exception:  # noqa: BLE001 - the splash's own glfw start reports it
        pass
    worker.join()


USAGE = """usage: python -m chisurf [--size WxH] [--screenshot PATH [--backend offscreen]]

Open the ChiSurf window (the emtk shell).

options:
  -h, --help         show this message and exit
  --size WxH         the main window's size in pixels
  --app ID           show only this tool in the window, e.g. --app acq (Acquisition)
  --screenshot PATH  render one frame of the window offscreen to PATH and exit
  --backend offscreen
                     draw offscreen (implied by --screenshot)
  --self-test        check this installation without a window: packages, examples, two fits
"""


def main() -> None:
    """Run the application, logging and re-raising any startup failure.

    The emtk main surface (``chisurf.emtk.main_app``) is the ChiSurf window; it does not import
    Qt. ``--emtk-shell`` is still accepted and selects it; ``-h`` / ``--help`` prints
    :data:`USAGE` without opening a window.
    """
    import os
    import sys

    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(USAGE, end="")
        raise SystemExit(0)
    if "--self-test" in args:
        from chisurf.startup import self_test

        raise SystemExit(self_test.run())
    if os.environ.get("CHISURF_SMOKE_TEST"):
        from chisurf.emtk import smoke

        if smoke.requested():
            smoke.limit()
    _require_emtk()
    _start_window_system(args)
    argv = [arg for arg in args if arg != "--emtk-shell"]

    def launch_emtk() -> int:
        from chisurf.emtk.main_app import main as emtk_shell

        return emtk_shell(argv)

    raise SystemExit(_run_with_crash_log(launch_emtk))


if __name__ == "__main__":
    main()
