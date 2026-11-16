"""The burst-wise PDA step, drawn with emtk: the declared form beside the proximity-ratio plot.

The plot is the proximity-ratio histogram of the PDA windows of the selected (and cleaned)
bursts, with the model of every fitted number of states. The computation is
:func:`chisurf.plugins.burst.burst_pda.core.run_pda`; the data and the fits are saved as a ChiSurf
session (``<container>_pda.cs.pto``) that ChiSurf reopens for further fitting.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.i18n import tr

from chisurf.plugins.burst.run_step import RunStepApp, RunStepModel, receive_run

PLUGIN = Path(__file__).resolve().parents[1]
DATA = (31, 119, 180, 200)
LINES = ((255, 127, 14, 255), (44, 160, 44, 255), (214, 39, 40, 255), (148, 103, 189, 255))


class PdaModel(RunStepModel):
    """PDA settings, the run, and the fitted states."""

    NEEDS_DETECTORS = ("G|G", "R|G")
    SETTINGS = ("s_lo", "s_hi", "use_cleanup", "window_ms", "fold_alternation", "min_photons",
                "max_photons", "states", "r0")

    def __init__(self) -> None:
        super().__init__()
        self.s_lo, self.s_hi = 0.3, 0.75
        self.use_cleanup = True
        self.window_ms = 1.0
        self.fold_alternation = True
        self.min_photons = 10
        self.max_photons = 120
        self.states = "1,2,3"
        self.r0 = 0.0
        self.summary_text = ""

    def ready_text(self) -> str:
        return "Press Fit PDA (or Next); the run needs a stored accurate-FRET calibration."

    def on_run_changed(self) -> None:
        self.summary_text = ""

    def state_counts(self) -> list[int]:
        """The numbers of states to fit (from the comma-separated field)."""
        out = []
        for part in str(self.states).replace(";", ",").split(","):
            part = part.strip()
            if part.isdigit() and 0 < int(part) <= 6:
                out.append(int(part))
        return out or [1]

    def compute(self):
        from ..core import run_pda

        result = run_pda(
            self.run_path,
            self.setup or None,
            s_range=(float(self.s_lo), float(self.s_hi)),
            window_ms=float(self.window_ms),
            min_photons=int(self.min_photons),
            max_photons=int(self.max_photons),
            states=self.state_counts(),
            r0=float(self.r0) or None,
            use_cleanup=bool(self.use_cleanup),
            fold_alternation=bool(self.fold_alternation),
        )
        return result, f"PDA saved as {Path(result.session).name} (ChiSurf reopens it)."

    def on_result(self, result) -> None:
        sel = result.selection
        lines = [
            f"{sel['bursts_selected']} of {sel['bursts_in_run']} bursts ({sel['stoichiometry_source']}); "
            f"{sel['windows']} windows of {self.window_ms:g} ms.",
        ]
        for fit in result.summaries:
            states = "; ".join(
                f"R {s['R']:.1f} Å, σ {s['sigma']:.1f}, x {s['x']:.2f}" for s in fit["states"]
            )
            lines.append(f"{fit['n_states']} state(s): χ²r {fit['chi2r']:.2f}, "
                         f"x(D-only) {fit['x_donor_only']:.2f} — {states}")
        lines.append(f"Session: {result.session}")
        self.summary_text = "\n".join(lines)

    def curves(self) -> tuple[tuple[np.ndarray, np.ndarray] | None, list[tuple[str, np.ndarray, np.ndarray]]]:
        """The data's proximity-ratio histogram and one model histogram per fit."""
        from ..core import proximity_histogram

        r = self.result
        if r is None:
            return None, []
        s1s2 = np.asarray(r.data.pda["s1s2"], dtype=float)
        data = proximity_histogram(s1s2)
        models = []
        for summary, fit in zip(r.summaries, r.fits):
            y = np.asarray(fit.model.y, dtype=float).reshape(s1s2.shape)
            x, counts = proximity_histogram(y)
            models.append((f"{summary['n_states']} state(s), χ²r {summary['chi2r']:.2f}", x, counts))
        return data, models


class PdaApp(RunStepApp):
    """Burst-wise PDA of one burst run."""

    PLUGIN = PLUGIN
    SPEC = "pda.view.json"
    HELP = "help.md"
    GUIDE = "guide.json"
    TITLE = "Burst-wise PDA"
    PLOTS_TITLE = "Proximity ratio of the PDA windows"

    def __init__(self, model: PdaModel | None = None) -> None:
        super().__init__(model if model is not None else PdaModel())

    def draw_plots(self, box: Any) -> None:
        data, models = self.model.curves()
        if implot.begin_plot("Proximity ratio##pda", (-1.0, -1.0)):
            implot.setup_axes(tr("Proximity ratio R / (G + R), donor excitation"), tr("Windows"))
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            if data is None:
                implot.plot_dummy(tr("fit PDA to see the windows"))
            else:
                x, counts = data
                implot.setup_axis_limits(implot.AXIS_X1, 0.0, 1.0, implot.COND_ALWAYS)
                implot.set_next_fill_style(DATA)
                implot.plot_bars("data", x, counts, bar_size=float(x[1] - x[0]) * 0.9)
                for (name, mx, my), colour in zip(models, LINES):
                    implot.set_next_line_style(colour, 2.0)
                    implot.plot_line(name, mx, my)
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Blue: the proximity ratio of every PDA window of the selected bursts. Lines: the PDA "
            "model of each number of Gaussian distance states, with shot noise, background and the "
            "accurate-FRET corrections. The reduced chi-square is over the full S1S2 matrix."
        ))
        self.remember("pda_plot")


def create_app(**_kwargs) -> PdaApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return PdaApp()


make_app = create_app

__all__ = ["PdaApp", "PdaModel", "create_app", "make_app", "receive_run"]
