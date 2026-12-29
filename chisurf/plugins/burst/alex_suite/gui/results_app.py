"""The ALEX Suite's Simple-mode results step: the whole analysis on arrival, every choice shown.

:func:`..api.auto.run_auto` runs in a thread when the files arrive; the form (``results.view.json``)
lists what each step measured and chose, the plots show the accurate E–S map of the bursts (the
ones the cleanup kept in colour) of the cleaned FRET population.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.app import ImApp
from emtk.docking import DockManager, Region, Split
from emtk.i18n import tr
from emtk.view_form import FormState, draw_form

from chisurf.core.support.messages import plain_message
from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import action_button, plot_hint

HERE = Path(__file__).resolve().parent
KEPT = (31, 119, 180, 150)
REMOVED = (150, 150, 150, 60)
DATA = (31, 119, 180, 200)
LINES = ((255, 127, 14, 255), (44, 160, 44, 255), (214, 39, 40, 255))
MAX_POINTS = 8000


class ResultsModel:
    """The files, the automatic run in a thread, and what it produced."""

    def __init__(self) -> None:
        self.files: list[Path] = []
        self.forster_radius = 52.0
        self.status_text = "Drop µs-ALEX files on 1. Files: the analysis then runs by itself."
        self.result = None
        self.error = ""
        self._thread: threading.Thread | None = None
        self._done: Any = None  # the AutoResult, or the exception that ended the run
        self._live: Any = None
        self._step = ""  # what the running analysis last said it does
        #: Called with the finished :class:`..api.auto.AutoResult` (the hub adopts it).
        self.on_done = None

    @property
    def files_text(self) -> str:
        return ", ".join(p.name for p in self.files)

    @property
    def report_text(self) -> str:
        live = self.result or self._live
        if live is None:
            return ""
        return "\n\n".join(f"**{step}** — {text}" for step, text in live.choices)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def enabled(self, name: str) -> bool:
        return not (name == "run" and (self.running or not self.files))

    def set_files(self, files) -> bool:
        """Take the files; start the analysis when they are new. Whether it started."""
        files = [Path(p) for p in files or ()]
        if not files or files == self.files:
            return False
        self.files = files
        self.result = None
        return self.run()

    def run(self) -> bool:
        if self.running or not self.files:
            return False
        from ..api.auto import AutoResult, run_auto

        live = self._live = AutoResult()
        files, r0 = list(self.files), float(self.forster_radius)
        self.error, self._done = "", None

        self._step = ""

        def say(text: str) -> None:
            self.status_text = self._step = text

        def work() -> None:
            try:
                self._done = run_auto(files, forster_radius=r0, progress=say, result=live)
            except Exception as exc:  # noqa: BLE001 - shown in the step
                self._done = exc

        self.status_text = "Starting..."
        self._thread = threading.Thread(target=work, name="alex-auto", daemon=True)
        self._thread.start()
        return True

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)
        self.poll()

    def poll(self) -> bool:
        if self._done is None or self.running:
            return False
        done, self._done = self._done, None
        if isinstance(done, Exception):
            self.error = plain_message(done)
            where = f" at {self._step.rstrip('. ')}" if self._step else ""
            before = "The steps before it are done. " if self._live and self._live.choices else ""
            self.status_text = (
                f"Stopped{where}: {self.error.rstrip('.')}. {before}Simple mode is for µs-ALEX "
                "data; Advanced has every step with its controls."
            )
            return True
        self.result = done
        self.status_text = (
            "Done: every step ran with the choices listed below. Advanced shows each step."
        )
        if callable(self.on_done):
            self.on_done(done)
        return True

    # -- plot data ----------------------------------------------------------------------------- #
    def es_points(self):
        """Accurate (E, S): of all bursts once accurate FRET is done (also when a later step
        failed), and split into the kept ones and the others once the cleanup is."""
        r = self.result or self._live
        if r is None or r.es is None:
            return None
        e, s = r.es
        if r.cleanup is None:
            parts = (("bursts", np.ones(e.size, bool)),)
        else:
            keep = r.cleanup.keep & r.cleanup.selected
            parts = (("other bursts", ~keep), ("kept", keep))
        out = {}
        for name, mask in parts:
            rows = np.flatnonzero(mask & np.isfinite(e) & np.isfinite(s))
            if rows.size > MAX_POINTS:
                rows = rows[:: int(np.ceil(rows.size / MAX_POINTS))]
            out[name] = (e[rows], s[rows])
        return out


class ResultsApp(ImApp):
    """Settings and the report on the left, the E–S map on the right."""

    def __init__(self, model: ResultsModel | None = None) -> None:
        import json

        self.model = model if model is not None else ResultsModel()
        self.spec = json.loads((HERE / "results.view.json").read_text(encoding="utf-8"))
        self.form = FormState()
        self._rects: dict[str, tuple] = {}
        self.help_window = EmTkHelpWindow(
            title="ALEX Suite results — Help", resource=HERE / "help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key),
        )
        self.docks = DockManager(Split("h", 0.4, Region("report"), Region("plots")))
        self.docks.add_window(
            "report", "Automatic analysis", self._draw_report, dock="report", closable=False
        )
        self.docks.add_window("plots", "E–S map", self._draw_plots, dock="plots", closable=False)
        super().__init__(self.render, continuous=False)

    @property
    def item_rects(self):
        return {**self.form.rects, **self._rects}

    @property
    def running(self) -> bool:
        return self.model.running

    def animating(self) -> bool:
        return self.model.running or super().animating()

    def run_step(self) -> bool:
        return self.model.run()

    def render(self) -> None:
        self.model.poll()
        vp = im.get_main_viewport()
        box = (*vp.pos, *vp.size)
        self.form.rects.clear()
        self.docks.draw(box)
        self.help_window.draw(box)

    def _draw_report(self, box: Any) -> None:
        if not getattr(self, "workflow_step", False):  # the workflow's header has the step's help
            if action_button("help"):
                self.help_window.show()
            self._rects["help"] = tuple(im.get_item_rect())
            im.separator()
        draw_form(self.spec, self.model, self.form)

    def _draw_plots(self, box: Any) -> None:
        if implot.begin_plot("E–S##auto_es", (-1.0, -1.0)):
            implot.setup_axes(tr("FRET efficiency E (accurate)"), tr("Stoichiometry S (accurate)"))
            implot.setup_axes_limits(-0.1, 1.1, -0.1, 1.1, implot.COND_ALWAYS)
            implot.setup_legend()
            points = self.model.es_points()
            if not points:
                plot_hint(tr("The E–S map appears when accurate FRET is done."))
            else:
                for name, (e, s) in points.items():
                    colour = REMOVED if name == "other bursts" else KEPT
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 2.0, colour, 0.0, colour)
                    implot.plot_scatter(name, e, s)
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                "The bursts on the accurate E–S map: in colour the FRET population the cleanup "
                "kept (0.3 ≤ S ≤ 0.75, no photophysics or multi-molecule outliers, inside the "
                "SVA static region)."
            )
        )
        self._rects["es_plot"] = tuple(im.get_item_rect())

    def export_settings(self) -> dict:
        return {"forster_radius": self.model.forster_radius}

    def restore_settings(self, state: dict) -> None:
        if "forster_radius" in (state or {}):
            self.model.forster_radius = float(state["forster_radius"])

    def close(self) -> None:
        """Nothing to release: the worker is a daemon thread."""
