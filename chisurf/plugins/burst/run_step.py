"""The shape the per-run burst tools share: one burst run in, a computation off the GUI thread, a
result stored beside the bursts, a settings form (``view.json``) beside the plots.

SVA, the burst cleanup and burst-wise PDA are each one Qt-free computation over a container run
(``m.pto/<run>``). :class:`RunStepModel` holds the run, the detector setup and the status, and runs
:meth:`RunStepModel.compute` in a thread; :class:`RunStepApp` draws the declared form (AutoForm
``view.json`` through :func:`emtk.view_form.draw_form`), the Input section of the workspace's
burst runs (hidden inside a pipeline, which hands the run over), Help and Guide, and leaves the
plots to the tool. Both pipelines (Burst Analysis and the ALEX Suite) host the same apps:
``run_step()`` is what Next runs, ``running`` what it waits for.
"""

from __future__ import annotations

import copy
import json
import logging
import threading
from pathlib import Path
from typing import Any

from emtk import im
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.view_form import FormState, draw_form

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import action_button

__all__ = ["RunStepApp", "RunStepModel", "receive_run"]

_log = logging.getLogger(__name__)


class RunStepModel:
    """A burst run, its detector setup, and one computation over them run in a thread."""

    #: What the status line says before anything is loaded.
    IDLE = "Pick a burst run (a run of a measurement container)."

    def __init__(self) -> None:
        self.run_path = ""
        self.setup: dict = {}
        self.result: Any = None
        self.status_text = self.IDLE
        self.error = ""
        self._thread: threading.Thread | None = None
        #: The model as it was when :attr:`result` was computed (:meth:`compute_other`).
        self._computed_by: RunStepModel | None = None
        #: What the computation of the current run left (a dict of its own per start: one that was
        #: started for a run since replaced has nowhere to leave its result here).
        self._outcome: dict[str, Any] = {}

    # -- input --------------------------------------------------------------------------------- #
    @property
    def run_name(self) -> str:
        """The run shown in the form: ``<container>/<run>``."""
        if not self.run_path:
            return ""
        path = Path(self.run_path)
        return f"{path.parent.name}/{path.name}"

    def set_run(self, run: str | Path, setup: dict | None = None) -> bool:
        """Take a container run (and the setup it was searched with); whether it changed."""
        run = str(run or "")
        changed = run != self.run_path or (setup is not None and setup != self.setup)
        self.run_path = run
        if setup is not None:
            self.setup = dict(setup)
        elif changed and run:
            self.setup = self._stored_setup(run)
        if changed:
            # A computation still running is the previous run's: it stores beside that run, and
            # is not waited for or shown here.
            self._thread, self._outcome = None, {}
            self.result = self._computed_by = None
            self.error = ""
            self.status_text = self.ready_text() if run else self.IDLE
            self.on_run_changed()
        return changed

    @staticmethod
    def _stored_setup(run: str) -> dict:
        from chisurf.plugins.burst.workspace_io import run_setup

        return run_setup(run)

    def on_run_changed(self) -> None:
        """A new run arrived (subclasses read what it already stores)."""

    def ready_text(self) -> str:
        """The status once a run is there."""
        return "Press Run (or Next)."

    # -- the computation ----------------------------------------------------------------------- #
    def compute(self) -> tuple[Any, str]:
        """Do the work on :attr:`run_path`; return ``(result, status)``. Runs in a thread, on a
        copy of the model as it was when it started (:meth:`run`)."""
        raise NotImplementedError

    #: Attributes :meth:`compute` sets beside what it returns (taken over from the copy it ran on).
    COMPUTED: tuple[str, ...] = ()

    #: Detectors of the setup the computation needs (``chisurf.core.fluorescence.detector_names``).
    NEEDS_DETECTORS: tuple[str, ...] = ()

    def can_run(self) -> str | None:
        """Why the computation cannot start (``None``: it can)."""
        if not self.run_path:
            return self.IDLE
        if self.NEEDS_DETECTORS:
            detectors = (self.setup or {}).get("detectors") or {}
            missing = [d for d in self.NEEDS_DETECTORS if d not in detectors]
            if missing:
                return (
                    f"The detector setup has no {', '.join(missing)} detector: this step needs the "
                    "donor and acceptor under donor excitation"
                    + (
                        " and the acceptor under acceptor excitation (PIE / ALEX)."
                        if "R|R" in missing
                        else "."
                    )
                )
        return None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def run(self) -> bool:
        """Start the computation in a thread; whether it started."""
        reason = self.can_run()
        if reason is not None:
            self.status_text = reason
            return False
        if self.running:
            return False
        self.error = ""
        self.status_text = "Running..."
        outcome = self._outcome = {}
        snapshot = copy.copy(self)  # a run or a setting changed meanwhile must not reach this one

        def work() -> None:
            from chisurf.plugins.core.formats.pto import queue_writers

            try:
                with queue_writers(120.0):  # another analysis may be writing the same container
                    done = snapshot.compute()
                outcome["computed"] = {name: getattr(snapshot, name) for name in self.COMPUTED}
                outcome["by"] = snapshot
                outcome["done"] = done
            except Exception as exc:  # noqa: BLE001 - shown in the status line
                _log.exception("%s failed", type(self).__name__)
                outcome["done"] = (None, f"Failed: {type(exc).__name__}: {exc}")

        self._thread = threading.Thread(target=work, name=type(self).__name__, daemon=True)
        self._thread.start()
        return True

    def wait(self, timeout: float | None = None) -> None:
        """Block until the computation is done (headless callers and tests)."""
        if self._thread is not None:
            self._thread.join(timeout)
        self.poll()

    def poll(self) -> bool:
        """Collect a finished computation; whether one was collected."""
        if "done" not in self._outcome or self.running:
            return False
        result, status = self._outcome.pop("done")
        for name, value in self._outcome.pop("computed", {}).items():
            setattr(self, name, value)
        if result is None:
            self.error = status
        else:
            self.result = result
            self._computed_by = self._outcome.pop("by", None)
            self.on_result(result)
        self.status_text = status
        return True

    @property
    def compute_other(self):
        """``compute(run)``: the analysis of another run with the setup and the settings
        :attr:`result` was computed with, stored beside that run (``None`` without a result)."""
        computed_by = self._computed_by
        if computed_by is None:
            return None

        def compute(run: str | Path) -> None:
            from chisurf.plugins.core.formats.pto import queue_writers

            model = copy.copy(computed_by)
            model.run_path = str(run)
            with queue_writers(120.0):
                model.compute()

        return compute

    def on_result(self, result: Any) -> None:
        """A computation finished with *result* (subclasses prepare their plots)."""

    def enabled(self, name: str) -> bool:
        """AutoForm's enable hook: Run needs a run and no computation in flight."""
        if name == "run":
            return bool(self.run_path) and not self.running
        return True

    # -- settings ------------------------------------------------------------------------------ #
    #: Attributes kept with the workflow's settings.
    SETTINGS: tuple[str, ...] = ()

    def export_settings(self) -> dict:
        return {name: getattr(self, name) for name in self.SETTINGS}

    def restore_settings(self, state: dict) -> None:
        for name in self.SETTINGS:
            if name in (state or {}):
                setattr(self, name, state[name])


class RunStepApp(ImApp):
    """Settings form and Input on the left, the tool's plots on the right."""

    #: The plugin folder (``manifest.json``, ``gui/``) and the ``accepts`` entry of its Input.
    PLUGIN: Path
    HANDOFF = "bursts"
    SPEC = "view.json"
    HELP = "help.md"
    GUIDE = "guide.json"
    TITLE = "Burst tool"
    PLOTS_TITLE = "Plots"
    SPLIT = 0.34

    def __init__(self, model: RunStepModel) -> None:
        from chisurf.plugins.burst.workspace_io import NamedWorkspaceInput, input_spec

        self.model = model
        gui = Path(self.PLUGIN) / "gui"
        self.spec = json.loads((gui / self.SPEC).read_text(encoding="utf-8"))
        self.form = FormState()
        #: Inside a pipeline the run comes from the step before: no Input section.
        self.pipeline = False
        manifest = json.loads((Path(self.PLUGIN) / "manifest.json").read_text(encoding="utf-8"))
        self.input = NamedWorkspaceInput(manifest["id"], self.HANDOFF, app=self)
        self.input_spec = input_spec(Path(self.PLUGIN) / "manifest.json", self.HANDOFF)
        for section in self.input_spec.get("sections", []):
            for part in section.get("sections", []):
                if (part.get("options") or {}).get("source") == "workspace_input_rows":
                    part["options"]["height"] = 80
        self.input_form = FormState()
        self._rects: dict[str, tuple[float, float, float, float]] = {}
        self.help_window = EmTkHelpWindow(
            title=f"{self.TITLE} — Help",
            resource=gui / self.HELP,
            owner=self,
            on_start_guide=self.start_guide,
        )
        self.tour = EmTkGuidedTour(
            steps=gui / self.GUIDE,
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key),
        )
        self.form.on_used = self.tour.notify_used
        self.input_form.on_used = self.tour.notify_used
        self.input.workspace_input_on_used = self.tour.notify_used  # a run picked: Next is free
        self.docks = DockManager(Split("h", self.SPLIT, Region("settings"), Region("plots")))
        self.docks.add_window(
            "settings", self.TITLE, self.draw_settings, dock="settings", closable=False
        )
        self.docks.add_window(
            "plots", self.PLOTS_TITLE, self.draw_plots, dock="plots", closable=False
        )
        super().__init__(self.render, continuous=False)

    # -- what the hub reads -------------------------------------------------------------------- #
    @property
    def item_rects(self) -> dict[str, tuple[float, float, float, float]]:
        rects = dict(self.input_form.rects)
        rects.update(self.form.rects)
        rects.update(self._rects)
        return rects

    @property
    def running(self) -> bool:
        return self.model.running

    def animating(self) -> bool:
        return self.model.running or super().animating()

    def run_step(self) -> bool:
        """Next: run the computation (nothing to do without a run)."""
        return self.model.run()

    def start_guide(self) -> None:
        self.tour.start()

    def show_help(self) -> None:
        self.help_window.show()

    def remember(self, name: str, rect: Any = None) -> None:
        rect = im.get_item_rect() if rect is None else rect
        if rect is not None:
            self._rects[name] = tuple(rect)

    # -- the frame ----------------------------------------------------------------------------- #
    def render(self) -> None:
        self.model.poll()
        vp = im.get_main_viewport()
        box = (*vp.pos, *vp.size)
        self.form.rects.clear()
        self.docks.draw(box)
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    def draw_settings(self, box: Any) -> None:
        if action_button("help"):
            self.show_help()
        self.remember("help")
        im.same_line()
        if action_button("guide"):
            self.start_guide()
        self.remember("guide")
        im.separator()
        if not self.pipeline:
            self.input_form.rects.clear()
            draw_form(self.input_spec, self.input, self.input_form)
        draw_form(self.spec, self.model, self.form)

    def draw_plots(self, box: Any) -> None:
        """The tool's plots (subclasses)."""

    def export_settings(self) -> dict:
        return self.model.export_settings()

    def restore_settings(self, state: dict) -> None:
        self.model.restore_settings(state)

    def close(self) -> None:
        """Nothing to release: the worker is a daemon thread and no file stays open."""


def receive_run(app: Any, payload: dict) -> None:
    """Manifest ``accepts`` ``bursts``: the picked burst run becomes the tool's run."""
    from chisurf.core.plugin.workspace_input import read_address

    address = payload.get("folder") or payload.get("run") or ""
    run = str(read_address(str(address)))
    from chisurf.plugins.burst.workspace_io import run_of

    if not run_of(run):
        raise ValueError(f"{address} is not a run of a measurement container")
    model = getattr(app, "model", None)
    if model is None:
        raise RuntimeError("this tool has no model to take a burst run")
    model.set_run(run)
