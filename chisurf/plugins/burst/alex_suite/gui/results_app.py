"""The ALEX Suite's Simple-mode results step: the whole analysis on arrival, every choice shown.

:func:`..api.auto.run_auto` runs in a thread when the files arrive; the form (``results.view.json``)
lists what each step measured and chose, the plots show the accurate E–S map of the bursts (the
ones the cleanup kept in colour) and the PDA of the cleaned FRET population with its fits.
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

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import action_button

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
        self._done = None
        self._live = None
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

        def say(text: str) -> None:
            self.status_text = text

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
            self.error = f"{type(done).__name__}: {done}"
            self.status_text = (f"Stopped: {self.error}. Simple mode is for µs-ALEX data; Advanced "
                                "has every step with its controls.")
            return True
        self.result = done
        self.status_text = "Done: every step ran with the choices listed below. Advanced shows each step."
        if callable(self.on_done):
            self.on_done(done)
        return True

    # -- plot data ----------------------------------------------------------------------------- #
    def es_points(self):
        """Accurate (E, S) of the bursts the cleanup kept, and of the others."""
        r = self.result
        if r is None or r.cleanup is None:
            return None
        from chisurf.core.experiments.pda2c.burstwise import accurate_calibration

        stored = accurate_calibration(r.run)
        if "E" not in stored or "S" not in stored:
            return None
        e, s = np.asarray(stored["E"], float), np.asarray(stored["S"], float)
        keep = r.cleanup.keep & r.cleanup.selected
        out = {}
        for name, mask in (("other bursts", ~keep), ("kept for PDA", keep)):
            rows = np.flatnonzero(mask & np.isfinite(e) & np.isfinite(s))
            if rows.size > MAX_POINTS:
                rows = rows[:: int(np.ceil(rows.size / MAX_POINTS))]
            out[name] = (e[rows], s[rows])
        return out

    def pda_curves(self):
        r = self.result
        if r is None or r.pda is None:
            return None, []
        from chisurf.plugins.burst.burst_pda.core import proximity_histogram

        s1s2 = np.asarray(r.pda.data.pda["s1s2"], float)
        models = []
        for summary, fit in zip(r.pda.summaries, r.pda.fits):
            x, y = proximity_histogram(np.asarray(fit.model.y, float).reshape(s1s2.shape))
            models.append((f"{summary['n_states']} state(s), χ²r {summary['chi2r']:.2f}", x, y))
        return proximity_histogram(s1s2), models


class ResultsApp(ImApp):
    """Settings and the report on the left, the E–S map and the PDA on the right."""

    def __init__(self, model: ResultsModel | None = None) -> None:
        import json

        self.model = model if model is not None else ResultsModel()
        self.spec = json.loads((HERE / "results.view.json").read_text(encoding="utf-8"))
        self.form = FormState()
        self._rects: dict[str, tuple] = {}
        self.help_window = EmTkHelpWindow(title="ALEX Suite results — Help", resource=HERE / "help.md",
                                          owner=self)
        self.tour = EmTkGuidedTour(steps=HERE / "guide.json", owner=self, wait_for_controls=True,
                                   get_target_rect=lambda key: self.item_rects.get(key))
        self.docks = DockManager(Split("h", 0.4, Region("report"), Region("plots")))
        self.docks.add_window("report", "Automatic analysis", self._draw_report, dock="report",
                              closable=False)
        self.docks.add_window("plots", "E–S map and PDA", self._draw_plots, dock="plots",
                              closable=False)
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
        if action_button("help"):
            self.help_window.show()
        self._rects["help"] = tuple(im.get_item_rect())
        im.separator()
        draw_form(self.spec, self.model, self.form)

    def _draw_plots(self, box: Any) -> None:
        _w, h = im.get_content_region_avail()[:2]
        top = max(120.0, 0.5 * (h - 6.0))
        if implot.begin_plot("E–S##auto_es", (-1.0, top)):
            implot.setup_axes(tr("FRET efficiency E (accurate)"), tr("Stoichiometry S (accurate)"))
            implot.setup_axes_limits(-0.1, 1.1, -0.1, 1.1, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = self.model.es_points()
            if not points:
                implot.plot_dummy(tr("the E–S map appears when accurate FRET is done"))
            else:
                for name, colour in (("other bursts", REMOVED), ("kept for PDA", KEPT)):
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 2.0, colour, 0.0, colour)
                    implot.plot_scatter(name, *points[name])
            implot.end_plot()
        im.set_item_tooltip(tr("The bursts on the accurate E–S map: in colour the FRET population the cleanup "
                               "kept (0.3 ≤ S ≤ 0.75, no photophysics or multi-molecule outliers, inside the "
                               "SVA static region), which PDA fits."))
        self._rects["es_plot"] = tuple(im.get_item_rect())
        data, models = self.model.pda_curves()
        if implot.begin_plot("PDA##auto_pda", (-1.0, -1.0)):
            implot.setup_axes(tr("Proximity ratio R / (G + R)"), tr("Windows"))
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            if data is None:
                implot.plot_dummy(tr("the PDA appears when the fits are done"))
            else:
                x, counts = data
                implot.setup_axis_limits(implot.AXIS_X1, 0.0, 1.0, implot.COND_ALWAYS)
                implot.set_next_fill_style(DATA)
                implot.plot_bars("data", x, counts, bar_size=float(x[1] - x[0]) * 0.9)
                for (name, mx, my), colour in zip(models, LINES):
                    implot.set_next_line_style(colour, 2.0)
                    implot.plot_line(name, mx, my)
            implot.end_plot()
        im.set_item_tooltip(tr("PDA of the kept bursts: 1 ms windows, 1, 2 and 3 Gaussian distance states with "
                               "the accurate-FRET corrections fixed. The data and fits are saved as a ChiSurf "
                               "session beside the measurement."))
        self._rects["pda_plot"] = tuple(im.get_item_rect())

    def export_settings(self) -> dict:
        return {"forster_radius": self.model.forster_radius}

    def restore_settings(self, state: dict) -> None:
        if "forster_radius" in (state or {}):
            self.model.forster_radius = float(state["forster_radius"])

    def close(self) -> None:
        """Nothing to release: the worker is a daemon thread."""
