"""The SVA window, drawn with emtk: the declared form (``view.json``) beside two plots.

* **S variance** -- per burst the standard deviation of the window stoichiometry against the
  burst's S, BVA-style: the shot-noise curve ``sqrt(S(1-S)/<N>)`` for the population's mean window
  photon number, and the same curve scaled by the population's dispersion ``phi0``. Bursts above
  the scaled curve change their stoichiometry inside the burst; the flagged ones are red.
* **p-values** -- the histogram of the quasi-binomial p-values of the population: flat for bursts
  of one molecule with constant S, with an excess near 0 for the ones that are not.

The computation is :func:`chisurf.core.fluorescence.burst.sva.compute_sva` (Qt-free), run off the
GUI thread by :class:`~chisurf.plugins.burst.run_step.RunStepModel`; the result is stored beside
the bursts (``<run>/sva``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.i18n import tr

from chisurf.plugins.burst.run_step import RunStepApp, RunStepModel, receive_run

PLUGIN = Path(__file__).resolve().parents[1]

BLUE = (31, 119, 180, 160)
RED = (214, 39, 40, 255)
GRAY = (150, 150, 150, 70)
ORANGE = (255, 127, 14, 255)
#: Points drawn at most per series (a 40 000-burst run reads the same, and draws in time).
MAX_POINTS = 6000


class SvaModel(RunStepModel):
    """SVA settings, the run, and the result's plot data."""

    NEEDS_DETECTORS = ("G|G", "R|G", "R|R")
    SETTINGS = ("periods", "window_ms", "fold_alternation", "n_min", "s_lo", "s_hi", "quantile", "alpha")

    def __init__(self) -> None:
        super().__init__()
        self.periods = 2
        self.window_ms = 1.0
        self.fold_alternation = True
        self.n_min = 5
        self.s_lo = -0.2
        self.s_hi = 1.2
        self.quantile = 0.95
        self.alpha = 0.01
        self.summary_text = ""
        #: Whether :meth:`compute` stores the result beside the bursts.
        self.store = True

    def ready_text(self) -> str:
        return "Press Run SVA (or Next): every burst is cut into windows and tested."

    def options(self) -> dict:
        """The :func:`compute_sva` keywords of the settings."""
        return {
            "periods": int(self.periods),
            "window_ms": float(self.window_ms) if self.window_ms and self.window_ms > 0 else None,
            "n_min": int(self.n_min),
            "s_range": (float(self.s_lo), float(self.s_hi)),
            "quantile": float(self.quantile),
            "fold_alternation": bool(self.fold_alternation),
        }

    def compute(self):
        from chisurf.core.fluorescence.burst import sva

        result = sva.compute_sva(self.run_path, self.setup or None, **self.options())
        where = ""
        if self.store:
            sva.write_sva(self.run_path, result)
            where = " Stored beside the bursts (<run>/sva)."
        s = result.summary(self.alpha)
        return result, (
            f"SVA done: {s['flagged']} of {s['tested']} tested bursts of the population outside the static region."
            + where
        )

    def on_result(self, result) -> None:
        s = result.summary(self.alpha)
        self.summary_text = (
            f"Population {self.s_lo:g} ≤ S ≤ {self.s_hi:g}: {s['selected']} bursts, "
            f"{s['tested']} tested, {s['flagged']} dynamic (SVA Class 0: outside the "
            f"{100 * s['quantile']:g} % static region, {100 * s['flagged_fraction']:.1f} %); "
            f"{s['below_alpha']} with p < {self.alpha:g}. "
            f"Dispersion φ₀ = {s['phi0']:.2f}; window {s['window_ms']:.3g} ms."
        )

    def on_run_changed(self) -> None:
        self.summary_text = ""

    # -- plot data ----------------------------------------------------------------------------- #
    def points(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (S, SD)}``: tested bursts outside the population, inside it, and flagged."""
        r = self.result
        if r is None:
            return {}
        ok = r.tested & np.isfinite(r.s_sd)
        flagged = ok & r.selected & r.outside
        groups = {
            "other bursts": ok & ~r.selected,
            "population": ok & r.selected & ~flagged,
            "dynamic (SVA Class 0)": flagged,
        }
        out = {}
        for name, mask in groups.items():
            rows = np.flatnonzero(mask)
            if rows.size > MAX_POINTS:
                rows = rows[:: int(np.ceil(rows.size / MAX_POINTS))]
            out[name] = (r.s[rows], r.s_sd[rows])
        return out

    def curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """The shot-noise curve for the population's mean window photon number, and phi0 times it."""
        from chisurf.core.fluorescence.burst.sva import shot_noise_sd

        r = self.result
        if r is None:
            return {}
        sel = r.selected & r.tested
        n_window = float(np.nanmedian(r.n_window[sel])) if sel.any() else float(np.nanmedian(r.n_window))
        s = np.linspace(0.0, 1.0, 201)
        return {
            f"shot noise, <N> = {n_window:.0f}": (s, shot_noise_sd(s, n_window)),
            f"φ₀ = {r.phi0:.2f} × shot noise": (s, shot_noise_sd(s, n_window, r.phi0)),
        }

    def p_histogram(self, bins: int = 20) -> tuple[np.ndarray, np.ndarray, float]:
        """Bin centres, counts of the population's p-values, and the flat expectation per bin."""
        r = self.result
        if r is None:
            return np.zeros(0), np.zeros(0), 0.0
        p = r.p[r.selected & r.tested]
        counts, edges = np.histogram(p, bins=bins, range=(0.0, 1.0))
        return 0.5 * (edges[:-1] + edges[1:]), counts.astype(float), p.size / bins


class SvaApp(RunStepApp):
    """Stoichiometry variance analysis of one burst run."""

    PLUGIN = PLUGIN
    TITLE = "Stoichiometry variance analysis"
    PLOTS_TITLE = "S variance and p-values"

    def __init__(self, model: SvaModel | None = None) -> None:
        super().__init__(model if model is not None else SvaModel())

    def draw_plots(self, box: Any) -> None:
        _w, avail_h = im.get_content_region_avail()[:2]
        top = max(120.0, 0.62 * (avail_h - 6.0))
        self._variance_plot(top)
        self._p_plot(max(90.0, avail_h - top - 6.0))

    def _variance_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("S variance##sva", (-1.0, height)):
            implot.setup_axes(tr("Stoichiometry S (raw, of the burst)"), tr("SD of the window S"))
            implot.setup_axes_limits(-0.02, 1.02, 0.0, 0.5, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = model.points()
            if not points:
                implot.plot_dummy(tr("run SVA to see the bursts"))
            for name, colour, size in (("other bursts", GRAY, 2.0), ("population", BLUE, 2.5),
                                       ("dynamic (SVA Class 0)", RED, 3.0)):
                if name in points and points[name][0].size:
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, size, colour, 0.0, colour)
                    implot.plot_scatter(name, *points[name])
            for (name, (x, y)), colour, dash in zip(model.curves().items(), (ORANGE, RED),
                                                     (None, (6.0, 4.0))):
                implot.set_next_line_style(colour, 2.0, dash=dash)
                implot.plot_line(name, x, y)
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Per burst: the scatter of the window stoichiometry against the burst's S. On the orange "
            "curve: shot noise only. On the dashed one: the dispersion every burst of the population "
            "shares (φ₀). Red: above the burst's own static bound (simulated with its window photon "
            "numbers): the stoichiometry changed inside the burst."
        ))
        self.remember("sva_plot")

    def _p_plot(self, height: float) -> None:
        x, counts, flat = self.model.p_histogram()
        if implot.begin_plot("p-values##sva_p", (-1.0, height)):
            implot.setup_axes(tr("SVA p (quasi-binomial)"), tr("Bursts"))
            implot.setup_axis_limits(implot.AXIS_X1, 0.0, 1.0, implot.COND_ALWAYS)
            if counts.size:
                implot.setup_axis_limits(implot.AXIS_Y1, 0.0, float(max(counts.max(), flat)) * 1.1,
                                         implot.COND_ALWAYS)
                implot.set_next_fill_style(BLUE)
                implot.plot_bars("population", x, counts, bar_size=0.045)
                implot.set_next_line_style(ORANGE, 2.0, dash=(6.0, 4.0))
                implot.plot_line("flat (constant S)", np.array([0.0, 1.0]), np.array([flat, flat]))
            else:
                implot.plot_dummy(tr("the p-value histogram appears after the run"))
            implot.end_plot()
        im.set_item_tooltip(tr(
            "The p-values of the population: flat when every burst is one molecule of constant S; "
            "the excess at small p is the bursts SVA flags."
        ))
        self.remember("p_plot")


def create_app(**_kwargs) -> SvaApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return SvaApp()


make_app = create_app

__all__ = ["SvaApp", "SvaModel", "create_app", "make_app", "receive_run"]
