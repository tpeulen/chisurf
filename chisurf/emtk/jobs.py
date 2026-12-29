"""Snapshot workers: numerical work never mutates the displayed model."""

from __future__ import annotations

import copy
import queue
import threading
import weakref

from chisurf.emtk import job_gate


def _listen(listener, active: bool) -> None:
    """Tell *listener* of every form edit from now on, or no longer."""
    try:
        from emtk.view_form import listen_to_edits
    except ImportError:  # an emtk without the hook: nothing to replay
        return
    listen_to_edits(listener, active)


class _Dropped(BaseException):
    """Ends the thread of a job that was stopped, at its next progress message."""


class SnapshotJob:
    """Run a method of a copy of *model* on a thread and merge the copy back when it is done.

    What the user types into the model's forms while the job runs is kept: the edits are
    recorded (:func:`emtk.view_form.listen_to_edits`) and written again after the merge, so a
    finished job never puts a field back to the value it had when the job started.

    Parameters
    ----------
    model
        The displayed model; the job works on a copy.
    stoppable : iterable of str
        The methods :meth:`stop` may end: the copy is dropped, the window is free at once, and the
        thread ends at its next progress message. They compute only, or announce each file before
        they write its result (the file at work is then still written). A method that writes one
        big file or changes a store is not one of them.
    """

    def __init__(self, model, stoppable=()):
        self.model = model
        self.stoppable = frozenset(stoppable)
        #: The method that runs (or ran last).
        self.method = ""
        self._gone = threading.Event()
        self.busy = False
        self.error = ""
        self.progress = ""
        self.messages = queue.SimpleQueue()
        self.thread = None
        #: ``(attr, value)`` of the form edits made to the model while the job runs, in order.
        self.edits: list[tuple[str, object]] = []
        #: What :meth:`poll` calls once the running job has ended well (:meth:`then`).
        self._after: list = []
        # The form module keeps its listeners for the life of the program. A window closed while
        # its job runs is never polled again, so nothing takes the listener back: it must not
        # keep the job, and with it the model, the window and their images.
        me = weakref.ref(self)

        def heard(model, attr, value) -> None:
            job = me()
            if job is not None:
                job._record_edit(model, attr, value)

        self._heard = heard
        weakref.finalize(self, _listen, heard, False)

    @property
    def can_stop(self) -> bool:
        """Whether the running job can be stopped (:meth:`stop`)."""
        return self.busy and self.method in self.stoppable

    def stop(self) -> bool:
        """Drop the running computation; the model keeps the state it had. False when it cannot."""
        if not self.can_stop:
            return False
        self._gone.set()
        self.messages = queue.SimpleQueue()  # the thread keeps the old one: nobody reads it
        self.messages.put(("done", None, None, []))
        return True

    def then(self, action) -> None:
        """Call *action* when the running job has ended without an error; now if none runs.

        For work of several jobs (load the example, then measure it) started by one click: waiting
        for the first job in the click's handler froze the window. Actions queue: one that starts
        the next job puts the actions after it behind that job. An error or a stop drops them.
        """
        if self.busy:
            self._after.append(action)
        else:
            action()

    def _record_edit(self, model, attr, value) -> None:
        if model is self.model and self.busy:
            self.edits.append((attr, value))

    def _listen(self, active: bool) -> None:
        _listen(self._heard, active)

    def _replay_edits(self) -> None:
        """Write the edits made during the job again, over the merged copy (newest last)."""
        edits, self.edits = self.edits, []
        for attr, value in edits:
            try:
                setattr(self.model, attr, value)
            except Exception:  # noqa: BLE001 - a value the merged state no longer takes
                continue

    def start(self, method, *args, **kwargs):
        if self.busy:
            return False
        snapshot = copy.copy(self.model)
        # File/selection/settings collections are mutable and belong to the job.
        for name in (
            "files",
            "picked",
            "detected_beads",
            "results",
            "run_rows",
            "curves",
            "selected_files",
            "_files",
        ):
            # A method of that name (the run picker's ``run_rows()``) is a source,
            # not a collection the job owns.
            if hasattr(snapshot, name) and not callable(getattr(snapshot, name)):
                setattr(
                    snapshot,
                    name,
                    [copy.copy(value) for value in getattr(snapshot, name)]
                    if name == "results"
                    else list(getattr(snapshot, name)),
                )
        for name in ("settings", "regions", "setup", "brush", "decay", "meta", "setup_settings"):
            if hasattr(snapshot, name):
                setattr(snapshot, name, copy.deepcopy(getattr(snapshot, name)))
        for name in ("clsm_images", "representations", "representation_sources", "_mosaic_cache"):
            if hasattr(snapshot, name):
                setattr(snapshot, name, dict(getattr(snapshot, name)))
        if getattr(snapshot, "selection_mask", None) is not None:
            snapshot.selection_mask = snapshot.selection_mask.copy()
        events = []
        self.method = method
        gone = self._gone = threading.Event()
        messages = self.messages

        def progress(event):
            if gone.is_set():
                raise _Dropped
            events.append(event)
            messages.put(
                (
                    "progress",
                    getattr(snapshot, "status_text", getattr(snapshot, "results_text", "")),
                )
            )

        snapshot._observers = [progress]
        self.edits = []
        self._listen(True)
        self.busy = True
        self.error = ""
        self.progress = method.replace("_", " ").capitalize() + "…"

        # A test that arms the gate keeps the job open (``busy``) until it releases it or
        # the snapshot's own Stop flag is set; in production this is free.
        ticket = job_gate.admit()

        def cancelled() -> bool:
            event = getattr(snapshot, "cancel_event", None)
            return gone.is_set() or bool(event is not None and event.is_set())

        def run():
            try:
                with job_gate.hold(ticket, cancelled) as go:
                    if go:
                        getattr(snapshot, method)(*args, **kwargs)
                if go:
                    messages.put(("done", snapshot, None, list(events)))
                else:  # stopped while held: nothing was computed, the model keeps its state
                    messages.put(("done", None, None, list(events)))
            except _Dropped:
                pass
            except Exception as exc:
                messages.put(("done", None, str(exc), list(events)))

        self.thread = threading.Thread(target=run, daemon=True)
        try:
            self.thread.start()
        except RuntimeError:
            # No threads on this host (the web page): compute inline; the
            # done message is already on the queue for poll().
            from chisurf.emtk.background_build import _FinishedThread

            run()
            self.thread = _FinishedThread()
        return True

    def poll(self):
        changed = False
        while not self.messages.empty():
            item = self.messages.get()
            if item[0] == "progress":
                self.progress = str(item[1])
            else:
                _, snapshot, error, events = item
                self.busy = False
                self._listen(False)
                # A model whose copy locks it against edits (``__copy__`` arms a guard) is told
                # the job ended -- done, failed, or stopped while held before it computed --
                # since only the first of those merges a snapshot that could reset the guard.
                release = getattr(self.model, "release_snapshot", None)
                if callable(release):
                    release()
                self.progress = ""
                self.error = error or ""
                if snapshot is not None:
                    for key, value in vars(snapshot).items():
                        if key != "_observers":
                            setattr(self.model, key, value)
                    self._replay_edits()
                    notify = getattr(self.model, "notify", None)
                    if notify is not None:  # a model with observers
                        for event in dict.fromkeys([*events, "updated"]):
                            notify(event)
                    changed = True
                else:
                    self.edits = []
                after, self._after = self._after, []
                for action in after if snapshot is not None else ():
                    self.then(action)
        return changed
