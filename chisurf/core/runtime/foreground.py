"""Threads and pools where none can be started (the web page): their work runs in the foreground.

A browser page has one thread. ``Thread.start`` raises there, and with it every tool that computes
"in the background". :func:`install` keeps such tools usable: what they start is run on the page's
own thread, shortly after the frame that started it (so the window can still say that it works), and
the window does not answer until it is done. ``join()``, ``Future.result()``, ``wait`` and
``as_completed`` run what is still waiting, so code that starts work and waits for it works as well.

Only work that ends may run like this: a loop that waits for something would never give the page
back. A pool's tasks always end. A thread is taken when the module of its target is listed in
:data:`FOREGROUND`; every other thread raises, as before.

On a host with threads :func:`install` does nothing.
"""

from __future__ import annotations

import concurrent.futures
import functools
import logging
import sys
import threading
from collections.abc import Callable
from typing import Any

__all__ = ["FOREGROUND", "ForegroundExecutor", "ForegroundFuture", "install", "installed"]

_log = logging.getLogger(__name__)

#: Modules whose threads do one piece of work and end.
FOREGROUND = frozenset(
    {
        "chisurf.core.agent.runtime",
        "chisurf.core.fluorescence.burst.fused_pipeline",
        "chisurf.core.models.global_model.globalfit",
        "chisurf.core.models.structure.proteinmc_model",
        "chisurf.plugins.burst.alex_suite.gui.alternation_model",
        "chisurf.plugins.burst.alex_suite.gui.results_app",
        "chisurf.plugins.burst.burst_analysis.gui.data_selection_app",
        "chisurf.plugins.burst.burst_analysis.gui.native",
        "chisurf.plugins.burst.burst_analysis.more_samples",
        "chisurf.plugins.burst.burst_ebfret.backend.services",
        "chisurf.plugins.burst.burst_selection.api.selection",
        "chisurf.plugins.burst.burst_selection.gui.model",
        "chisurf.plugins.burst.burst_selection.gui.native",
        "chisurf.plugins.burst.burst_selection.gui.speculative",
        "chisurf.plugins.burst.pda_histogram.gui.app",
        "chisurf.plugins.burst.run_step",
        "chisurf.plugins.calculator.fcs_saturation_calc.gui.panel",
        "chisurf.plugins.calculator.kappa2_dist.gui.app",
        "chisurf.plugins.core.batch_analysis.gui.model",
        "chisurf.plugins.core.code_editor.gui.chat_app",
        "chisurf.plugins.core.code_editor.gui.notebook_app",
        "chisurf.plugins.core.formats.staging",
        "chisurf.plugins.core.help.gui.help_app",
        "chisurf.plugins.fcs.fcs_correlator.gui.steps",
        "chisurf.plugins.microscopy.img_calibration.gui.app",
        "chisurf.plugins.microscopy.img_coloc.gui.view_model",
        "chisurf.plugins.modelling.fret.gui.pair_selection_app",
        "chisurf.plugins.quenching_estimator.core.tasks",
        "chisurf.plugins.quenching_estimator.gui.analysis_card",
        "chisurf.plugins.quenching_estimator.gui.form_model",
        "chisurf.plugins.tttr.intensity_trace.gui.app",
        "chisurf.server.jobs",
        "ndxplorer.app.features.io",
        "ndxplorer.app.features.overlays",
    }
)

Later = Callable[[Callable[[], None]], None]

#: How work is put off until after the next frame; ``None`` while nothing is installed.
_later: Later | None = None


def installed() -> bool:
    """Whether threads and pools run their work in the foreground."""
    return _later is not None


class ForegroundFuture(concurrent.futures.Future):
    """A task that runs when its turn comes, or at once when somebody asks for its result."""

    def __init__(self, work: Callable[[], Any]) -> None:
        super().__init__()
        self._work: Callable[[], Any] | None = work

    def run_now(self) -> None:
        """Run the task unless it ran already or was cancelled."""
        work, self._work = self._work, None
        if work is None or not self.set_running_or_notify_cancel():
            return
        try:
            result = work()
        except BaseException as exc:  # noqa: BLE001 - a future hands every failure to its owner
            self.set_exception(exc)
        else:
            self.set_result(result)

    def result(self, timeout: float | None = None) -> Any:
        self.run_now()
        return super().result(timeout)

    def exception(self, timeout: float | None = None) -> BaseException | None:
        self.run_now()
        return super().exception(timeout)


def submit(fn: Callable, /, *args: Any, **kwargs: Any) -> ForegroundFuture:
    """Run ``fn(*args, **kwargs)`` after the next frame."""
    if _later is None:
        raise RuntimeError("the foreground is only used where threads cannot be started")
    future = ForegroundFuture(functools.partial(fn, *args, **kwargs))
    _later(future.run_now)
    return future


class ForegroundExecutor(concurrent.futures.Executor):
    """Stands in for a pool of processes. *initializer* prepares a worker, so it runs once."""

    def __init__(
        self,
        max_workers: int | None = None,
        mp_context: Any = None,
        initializer: Callable | None = None,
        initargs: tuple = (),
        **_options: Any,
    ) -> None:
        self._initialize = functools.partial(initializer, *initargs) if initializer else None
        self._waiting: list[ForegroundFuture] = []
        self._closed = False

    def submit(self, fn: Callable, /, *args: Any, **kwargs: Any) -> concurrent.futures.Future:
        if self._closed:
            raise RuntimeError("cannot schedule new futures after shutdown")
        initialize, self._initialize = self._initialize, None
        if initialize is not None:
            initialize()
        self._waiting = [f for f in self._waiting if not f.done()]
        future = submit(fn, *args, **kwargs)
        self._waiting.append(future)
        return future

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        self._closed = True
        waiting, self._waiting = self._waiting, []
        for future in waiting:
            if cancel_futures:
                future.cancel()
            elif wait:
                future.run_now()


def _run_waiting(futures: Any) -> list:
    futures = list(futures)
    for future in futures:
        if isinstance(future, ForegroundFuture):
            future.run_now()
    return futures


def _can_start_a_thread() -> bool:
    try:
        thread = threading.Thread(target=int, daemon=True)
        thread.start()
    except RuntimeError:
        return False
    thread.join()
    return True


def _listed(thread: threading.Thread) -> bool:
    return getattr(getattr(thread, "_target", None), "__module__", None) in FOREGROUND


def install(later: Later) -> bool:
    """Run threads and pools in the foreground from now on, unless this host can start threads.

    Parameters
    ----------
    later : callable
        ``later(work)`` calls ``work()`` after the next frame, from the page's event loop.

    Returns
    -------
    bool
        Whether the foreground is used.
    """
    global _later
    if installed():
        return True
    if _can_start_a_thread():
        return False
    _later = later
    _install_threads()
    _install_pools()
    return True


def _install_threads() -> None:
    start, join, is_alive = (
        threading.Thread.start,
        threading.Thread.join,
        threading.Thread.is_alive,
    )
    waiting: dict[int, threading.Thread] = {}
    running: set[int] = set()
    taken = "_chisurf_foreground"

    def run(thread: threading.Thread) -> None:
        if waiting.get(id(thread)) is not thread or id(thread) in running:
            return  # a join ran it already, or it waits for itself
        running.add(id(thread))
        try:
            thread.run()
        except SystemExit:
            pass
        except BaseException:  # noqa: BLE001 - as a thread does: said, never raised into the frame
            kind, value, trace = sys.exc_info()
            assert kind is not None
            threading.excepthook(threading.ExceptHookArgs((kind, value, trace, thread)))
        finally:
            running.discard(id(thread))
            waiting.pop(id(thread), None)

    @functools.wraps(start)
    def foreground_start(self: threading.Thread) -> None:
        if not _listed(self):
            start(self)
            return
        assert _later is not None
        setattr(self, taken, True)
        waiting[id(self)] = self
        _later(functools.partial(run, self))

    @functools.wraps(join)
    def foreground_join(self: threading.Thread, timeout: float | None = None) -> None:
        if getattr(self, taken, False):
            run(self)
        else:
            join(self, timeout)

    @functools.wraps(is_alive)
    def foreground_is_alive(self: threading.Thread) -> bool:
        return waiting.get(id(self)) is self or is_alive(self)

    for name, function in (
        ("start", foreground_start),
        ("join", foreground_join),
        ("is_alive", foreground_is_alive),
    ):
        setattr(threading.Thread, name, function)


def _install_pools() -> None:
    from concurrent.futures import ThreadPoolExecutor

    shutdown = ThreadPoolExecutor.shutdown
    own = "_chisurf_foreground"

    def executor(pool: ThreadPoolExecutor) -> ForegroundExecutor:
        found = getattr(pool, own, None)
        if found is None:
            found = ForegroundExecutor(
                initializer=getattr(pool, "_initializer", None),
                initargs=getattr(pool, "_initargs", ()),
            )
            setattr(pool, own, found)
        return found

    def pool_submit(self: Any, fn: Callable, /, *args: Any, **kwargs: Any) -> Any:
        return executor(self).submit(fn, *args, **kwargs)

    @functools.wraps(shutdown)
    def pool_shutdown(self: Any, wait: bool = True, *, cancel_futures: bool = False) -> None:
        executor(self).shutdown(wait=wait, cancel_futures=cancel_futures)
        shutdown(self, wait=wait, cancel_futures=cancel_futures)

    wait, as_completed = concurrent.futures.wait, concurrent.futures.as_completed

    @functools.wraps(wait)
    def foreground_wait(fs: Any, *args: Any, **kwargs: Any) -> Any:
        return wait(_run_waiting(fs), *args, **kwargs)

    @functools.wraps(as_completed)
    def foreground_as_completed(fs: Any, timeout: float | None = None) -> Any:
        for future in list(fs):  # one at a time, so the caller can show how far it is
            _run_waiting([future])
            yield future

    setattr(ThreadPoolExecutor, "submit", pool_submit)
    setattr(ThreadPoolExecutor, "shutdown", pool_shutdown)
    for name, value in (
        ("ProcessPoolExecutor", ForegroundExecutor),
        ("wait", foreground_wait),
        ("as_completed", foreground_as_completed),
    ):
        setattr(concurrent.futures, name, value)
