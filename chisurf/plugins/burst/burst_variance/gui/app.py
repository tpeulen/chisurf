"""The burst variance window, drawn with emtk: the declared form (``view.json``) beside three plots.

* **FRET variance (BVA)** -- per burst the SD of the slice proximity ratio against its mean, as a
  2-D histogram, with the mean shot-noise line ``sqrt(E(1-E)/n)``; the dynamic bursts (above
  their own static bound) are counted in the summary.
* **Stoichiometry variance (SVA)** -- per burst the SD of the window stoichiometry against S,
  with the shot-noise curve and its scaling by the population's dispersion phi0; red: dynamic.
* **Combined map** -- ``SD(Sapp)`` against ``SD(Proximity Ratio)``, coloured by the two classes:
  bursts dynamic in S only (bleaching, blinking, two molecules) separate from bursts dynamic in
  E only (conformational dynamics).

The computation is :func:`chisurf.plugins.burst.burst_variance.core.compute_variance`, run off the
GUI thread by :class:`~chisurf.plugins.burst.run_step.RunStepModel`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.i18n import tr

from chisurf.plugins.burst.run_step import RunStepApp, RunStepModel, receive_run

PLUGIN = Path(__file__).resolve().parents[1]

BLUE = (31, 119, 180, 170)
RED = (214, 39, 40, 220)
GREEN = (44, 160, 44, 220)
PURPLE = (148, 103, 189, 220)
GRAY = (150, 150, 150, 90)
ORANGE = (255, 127, 14, 255)
#: Points drawn at most per series.
MAX_POINTS = 6000
TABS = ("FRET variance (BVA)", "Stoichiometry variance (SVA)", "Anisotropy variance (AVA)",
        "Combined map")
TAB_TIPS = (
    "Burst variance analysis: the scatter of the proximity ratio inside each burst.",
    "Stoichiometry variance analysis: the scatter of S inside each burst.",
    "Anisotropy variance analysis: the scatter of the donor, FRET-sensitised and acceptor "
    "anisotropy inside each burst.",
    "SD(Sapp) against SD(Proximity Ratio): photophysics apart from FRET dynamics.",
)
#: AVA plot colours per detector (green, FRET-sensitised, red).
AVA_COLOURS = {"G|G": (44, 160, 44, 170), "R|G": (255, 127, 14, 170), "R|R": (214, 39, 40, 170)}


def _density(x: np.ndarray, y: np.ndarray, xr: tuple[float, float], yr: tuple[float, float],
             bins: tuple[int, int] = (60, 50)):
    """Bursts binned on the plot plane for a heatmap: ``(grid, rows, cols)`` with row zero at the
    top, log-scaled (a few dense cells would otherwise leave every other burst near black)."""
    ok = np.isfinite(x) & np.isfinite(y)
    counts, _, _ = np.histogram2d(y[ok], x[ok], bins=(bins[1], bins[0]), range=(yr, xr))
    return np.log1p(np.flipud(counts)).astype(np.float64).ravel(), bins[1], bins[0]


def _thin(rows: np.ndarray) -> np.ndarray:
    return rows[:: int(np.ceil(rows.size / MAX_POINTS))] if rows.size > MAX_POINTS else rows


class VarianceModel(RunStepModel):
    """Settings of both analyses, the run, and the plot data of the result."""

    SETTINGS = (
        "do_bva", "by_photons", "photons_per_slice", "bva_window_ms", "bva_quantile",
        "do_sva", "periods", "sva_window_ms", "fold_alternation", "n_min", "s_lo", "s_hi",
        "sva_quantile", "do_ava", "ava_photons_per_slice", "ava_quantile", "ava_green",
        "ava_fret", "ava_red", "use_background",
    )

    def __init__(self) -> None:
        super().__init__()
        from chisurf.plugins.burst.burst_variance.core import AVA_DEFAULTS, BVA_DEFAULTS, SVA_DEFAULTS

        self.do_bva = True
        self.by_photons = bool(BVA_DEFAULTS["by_photons"])
        self.photons_per_slice = int(BVA_DEFAULTS["photons_per_slice"])
        self.bva_window_ms = float(BVA_DEFAULTS["window_ms"])
        self.bva_quantile = float(BVA_DEFAULTS["quantile"])
        self.do_sva = True
        self.periods = int(SVA_DEFAULTS["periods"])
        self.sva_window_ms = float(SVA_DEFAULTS["window_ms"])
        self.fold_alternation = bool(SVA_DEFAULTS["fold_alternation"])
        self.n_min = int(SVA_DEFAULTS["n_min"])
        self.s_lo, self.s_hi = (float(v) for v in SVA_DEFAULTS["s_range"])
        self.sva_quantile = float(SVA_DEFAULTS["quantile"])
        self.do_ava = True
        self.ava_photons_per_slice = int(AVA_DEFAULTS["photons_per_slice"])
        self.ava_quantile = float(AVA_DEFAULTS["quantile"])
        self.ava_green = self.ava_fret = self.ava_red = True
        #: Mix the run's stored background into every static bound.
        self.use_background = True
        self.summary_text = ""
        self.tab = 0
        #: Whether :meth:`compute` stores the results beside the bursts.
        self.store = True

    def ready_text(self) -> str:
        return "Press Run variance analysis (or Next): BVA and SVA of every burst."

    def can_run(self) -> str | None:
        """A run, and a setup at least one of the ticked analyses can work with."""
        from chisurf.plugins.burst.burst_variance.core import runnable

        if not self.run_path:
            return self.IDLE
        if not runnable(self.setup or {}, do_bva=self.do_bva, do_sva=self.do_sva,
                        do_ava=self.do_ava, ava_detectors=self.ava_options()["detectors"]):
            return ("The detector setup allows none of the analyses ticked: BVA needs a donor and "
                    "an acceptor detector (G|G, R|G), SVA also R|R, AVA a detector with parallel "
                    "and perpendicular channels.")
        return None

    def enabled(self, name: str) -> bool:
        if name in ("photons_per_slice",):
            return self.do_bva and self.by_photons
        if name in ("bva_window_ms",):
            return self.do_bva and not self.by_photons
        if name in ("by_photons", "bva_quantile"):
            return self.do_bva
        if name in ("periods", "sva_window_ms", "fold_alternation", "n_min", "s_lo", "s_hi",
                    "sva_quantile"):
            return self.do_sva
        if name in ("ava_photons_per_slice", "ava_quantile", "ava_green", "ava_fret", "ava_red"):
            return self.do_ava
        return super().enabled(name)

    def bva_options(self) -> dict:
        return {
            "photons_per_slice": int(self.photons_per_slice),
            "window_ms": float(self.bva_window_ms),
            "by_photons": bool(self.by_photons),
            "quantile": float(self.bva_quantile),
            "fold_alternation": bool(self.fold_alternation),
        }

    def sva_options(self) -> dict:
        """The :func:`compute_sva` keywords of the settings."""
        return {
            "periods": int(self.periods),
            "window_ms": float(self.sva_window_ms) if self.sva_window_ms and self.sva_window_ms > 0 else None,
            "n_min": int(self.n_min),
            "s_range": (float(self.s_lo), float(self.s_hi)),
            "quantile": float(self.sva_quantile),
            "fold_alternation": bool(self.fold_alternation),
        }

    options = sva_options  # the hubs' SVA hand-off reads ``options()``

    def ava_options(self) -> dict:
        """The :func:`ava_of_run` keywords of the settings."""
        detectors = [d for d, on in (("G|G", self.ava_green), ("R|G", self.ava_fret),
                                     ("R|R", self.ava_red)) if on]
        return {"photons_per_slice": int(self.ava_photons_per_slice),
                "quantile": float(self.ava_quantile), "detectors": detectors}

    def recipe_settings(self) -> dict:
        """What a workflow recipe keeps to run the same analysis on more samples
        (:func:`chisurf.plugins.burst.burst_variance.core.compute_variance` keywords)."""
        sva = dict(self.sva_options())
        sva["s_range"] = list(sva["s_range"])
        return {"do_bva": bool(self.do_bva), "do_sva": bool(self.do_sva),
                "do_ava": bool(self.do_ava), "use_background": bool(self.use_background),
                "bva": dict(self.bva_options()), "sva": sva, "ava": dict(self.ava_options())}

    def compute(self):
        from chisurf.plugins.burst.burst_variance.core import compute_variance

        result = compute_variance(
            self.run_path, self.setup or None, bva=self.bva_options(), sva=self.sva_options(),
            ava=self.ava_options(), do_bva=self.do_bva, do_sva=self.do_sva, do_ava=self.do_ava,
            use_background=self.use_background, store=self.store,
        )
        stored = [f"<run>/{name}" for name, done in (("bva", result.bva is not None),
                                                     ("sva", result.sva is not None),
                                                     ("ava", bool(result.ava))) if done]
        where = f" Stored beside the bursts ({', '.join(stored)})." if self.store and stored else ""
        return result, "Variance analysis done." + where  # the notes are in the summary

    def on_result(self, result) -> None:
        s = result.summary()
        parts = []
        if "bva" in s:
            b = s["bva"]
            parts.append(f"BVA: {b['dynamic']} of {b['tested']} tested bursts dynamic "
                         f"({100 * b['dynamic_fraction']:.1f} %) at the {100 * self.bva_quantile:g} % bound.")
        if "sva" in s:
            v = s["sva"]
            parts.append(f"SVA: {v['dynamic']} of {v['tested']} tested bursts dynamic "
                         f"({100 * v['dynamic_fraction']:.1f} %), φ₀ = {v['phi0']:.2f}.")
        for det, a in ((k[4:], v) for k, v in s.items() if k.startswith("ava ")):
            if a["tested"]:
                parts.append(f"AVA {det}: {a['dynamic']} of {a['tested']} dynamic "
                             f"({100 * a['dynamic_fraction']:.1f} %).")
        self.summary_text = " ".join(parts + list(result.notes))

    def on_run_changed(self) -> None:
        self.summary_text = ""

    # -- plot data ----------------------------------------------------------------------------- #
    def bva_points(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (mean PR, SD)}`` of the static and the dynamic tested bursts."""
        from chisurf.core.fluorescence.burst import variance

        r = self.result
        cols = r.bva_columns() if r is not None else {}
        if not cols:
            return {}
        mean, sd, cls = cols[variance.BVA_MEAN], cols[variance.BVA_SD], cols[variance.BVA_CLASS]
        return {name: (mean[_thin(np.flatnonzero(cls == c))], sd[_thin(np.flatnonzero(cls == c))])
                for name, c in (("static", 1.0), ("dynamic", 0.0))}

    def bva_all(self) -> tuple[np.ndarray, np.ndarray]:
        """Mean and SD of every tested burst (the heatmap of a large run)."""
        from chisurf.core.fluorescence.burst import variance

        r = self.result
        cols = r.bva_columns() if r is not None else {}
        if not cols:
            return np.zeros(0), np.zeros(0)
        keep = cols[variance.BVA_CLASS] >= 0
        return cols[variance.BVA_MEAN][keep], cols[variance.BVA_SD][keep]

    def bva_line(self) -> tuple[np.ndarray, np.ndarray] | None:
        """The mean shot-noise line for the photons per slice (photon slices only)."""
        from chisurf.core.fluorescence.burst import variance

        if self.result is None or self.result.bva is None or not self.by_photons:
            return None
        e = np.linspace(0.0, 1.0, 201)
        return e, variance.shot_noise_sd(e, float(self.photons_per_slice))

    def sva_points(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (S, SD)}``: tested bursts outside the population, static, dynamic."""
        r = self.result
        v = r.sva if r is not None else None
        if v is None:
            return {}
        cls = v.sva_class
        groups = {
            "other bursts": (cls >= 0) & ~v.selected,
            "static": (cls == 1) & v.selected,
            "dynamic": (cls == 0) & v.selected,
        }
        return {k: (v.s[_thin(np.flatnonzero(m))], v.s_sd[_thin(np.flatnonzero(m))])
                for k, m in groups.items()}

    def sva_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        from chisurf.core.fluorescence.burst.sva import shot_noise_sd

        r = self.result
        v = r.sva if r is not None else None
        if v is None:
            return {}
        sel = v.selected & v.tested
        pool = v.n_window[sel] if sel.any() else v.n_window
        if not np.isfinite(pool).any():
            return {}
        n_window = float(np.nanmedian(pool))
        s = np.linspace(0.0, 1.0, 201)
        return {
            f"shot noise, <N> = {n_window:.0f}": (s, shot_noise_sd(s, n_window)),
            f"φ₀ = {v.phi0:.2f} × shot noise": (s, shot_noise_sd(s, n_window, v.phi0)),
        }

    def ava_points(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (r, SD(r))}`` per detector (static) and the dynamic bursts of all detectors."""
        r = self.result
        if r is None or not r.ava:
            return {}
        out = {}
        dyn_x, dyn_y = [], []
        for det, values in r.ava.items():
            cls = values["classes"]
            rows = _thin(np.flatnonzero(cls == 1))
            out[f"{det} static"] = (values["r"][rows], values["sd"][rows])
            rows = _thin(np.flatnonzero(cls == 0))
            dyn_x.append(values["r"][rows])
            dyn_y.append(values["sd"][rows])
        if dyn_x:
            out["dynamic"] = (np.concatenate(dyn_x), np.concatenate(dyn_y))
        return out

    def joint_points(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (SD(PR), SD(Sapp))}`` of the bursts both analyses tested, by class."""
        if self.result is None:
            return {}
        sd_e, sd_s, cls_e, cls_s = self.result.joint()
        if sd_e.size == 0:
            return {}
        groups = {
            "static": (cls_e == 1) & (cls_s == 1),
            "FRET dynamics (E only)": (cls_e == 0) & (cls_s == 1),
            "photophysics (S only)": (cls_e == 1) & (cls_s == 0),
            "both": (cls_e == 0) & (cls_s == 0),
        }
        return {k: (sd_e[_thin(np.flatnonzero(m))], sd_s[_thin(np.flatnonzero(m))])
                for k, m in groups.items()}


class VarianceApp(RunStepApp):
    """BVA and SVA of one burst run, in one tool."""

    PLUGIN = PLUGIN
    TITLE = "Burst variance analysis"
    PLOTS_TITLE = "Variance plots"

    def __init__(self, model: VarianceModel | None = None) -> None:
        super().__init__(model if model is not None else VarianceModel())

    def draw_plots(self, box: Any) -> None:
        model = self.model
        if im.begin_tab_bar("variance_plot_tabs"):
            for i, name in enumerate(TABS):
                if im.begin_tab_item(tr(name)):
                    model.tab = i
                    im.end_tab_item()
                im.set_item_tooltip(tr(TAB_TIPS[i]))
                self.remember(f"tab_{i}")
            im.end_tab_bar()
        _w, avail_h = im.get_content_region_avail()[:2]
        height = max(160.0, avail_h - 4.0)
        (self._bva_plot, self._sva_plot, self._ava_plot, self._joint_plot)[model.tab](height)

    def _scatter(self, points: dict, styles: dict) -> None:
        for name, (colour, size) in styles.items():
            if name in points and points[name][0].size:
                implot.set_next_marker_style(implot.MARKER_CIRCLE, size, colour, 0.0, colour)
                implot.plot_scatter(tr(name), *points[name])

    def _bva_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("FRET variance##variance_bva", (-1.0, height)):
            implot.setup_axes(tr("Proximity ratio (mean of the slices)"), tr("SD(Proximity Ratio)"))
            implot.setup_axes_limits(-0.02, 1.02, 0.0, 0.5, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = model.bva_points()
            if not points:
                implot.plot_dummy(tr("run the analysis to see the bursts"))
            x_all, y_all = model.bva_all()
            if x_all.size > MAX_POINTS:
                # a large run: the bursts as a density, the dynamic ones as points on top
                grid, rows, cols = _density(x_all, y_all, (-0.02, 1.02), (0.0, 0.5))
                implot.plot_heatmap(tr("bursts (density)"), grid, rows, cols, 0.0, 0.0, None,
                                    (-0.02, 0.0), (1.02, 0.5))
                self._scatter(points, {"dynamic": (RED, 3.0)})
            else:
                self._scatter(points, {"static": (BLUE, 2.5), "dynamic": (RED, 3.0)})
            line = model.bva_line()
            if line is not None:
                implot.set_next_line_style(ORANGE, 2.0)
                implot.plot_line(tr("shot noise (mean)"), *line)
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Per burst: the scatter of the slice proximity ratio against its mean. Orange: the mean "
            "scatter of a static molecule (shot noise). Red: above the burst's own static bound "
            "(the quantile of static simulations with its slice photon numbers): FRET changed "
            "inside the burst."
        ))
        self.remember("bva_plot")

    def _sva_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("Stoichiometry variance##variance_sva", (-1.0, height)):
            implot.setup_axes(tr("Stoichiometry S (raw, of the burst)"), tr("SD(Sapp)"))
            implot.setup_axes_limits(-0.02, 1.02, 0.0, 0.5, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = model.sva_points()
            if not points:
                implot.plot_dummy(tr("SVA needs the acceptor-excitation detector (R|R)"))
            self._scatter(points, {"other bursts": (GRAY, 2.0), "static": (BLUE, 2.5),
                                   "dynamic": (RED, 3.0)})
            for (name, (x, y)), colour, dash in zip(model.sva_curves().items(), (ORANGE, RED),
                                                     (None, (6.0, 4.0))):
                implot.set_next_line_style(colour, 2.0, dash=dash)
                implot.plot_line(name, x, y)
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Per burst: the scatter of the window stoichiometry against the burst's S. Orange: "
            "shot noise. Dashed: the dispersion the population shares (φ₀). Red: above the burst's "
            "own static bound: S changed inside the burst (bleaching, blinking, two molecules)."
        ))
        self.remember("sva_plot")

    def _ava_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("Anisotropy variance##variance_ava", (-1.0, height)):
            implot.setup_axes(tr("Anisotropy r (pooled, of the burst)"), tr("SD(r)"))
            implot.setup_axes_limits(-0.25, 0.65, 0.0, 0.8, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = model.ava_points()
            if not points:
                implot.plot_dummy(tr("AVA needs polarisation-resolved detectors (parallel and perpendicular)"))
            styles = {f"{det} static": (colour, 2.5) for det, colour in AVA_COLOURS.items()}
            styles["dynamic"] = (RED[:3] + (255,), 3.5)
            self._scatter(points, styles)
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Per burst and detector: the scatter of the slice anisotropy against the burst's "
            "anisotropy (green: donor G|G; orange: FRET-sensitised acceptor R|G; red: acceptor R|R). "
            "Highlighted: above the burst's own static bound: the rotational mobility or the dye's "
            "environment changed inside the burst."
        ))
        self.remember("ava_plot")

    def _joint_plot(self, height: float) -> None:
        model = self.model
        if implot.begin_plot("Combined map##variance_joint", (-1.0, height)):
            implot.setup_axes(tr("SD(Proximity Ratio)"), tr("SD(Sapp)"))
            implot.setup_axes_limits(0.0, 0.5, 0.0, 0.5, implot.COND_ALWAYS)
            implot.setup_legend(implot.LOCATION_NORTH_EAST)
            points = model.joint_points()
            if not points:
                implot.plot_dummy(tr("needs both BVA and SVA"))
            self._scatter(points, {"static": (BLUE, 2.5), "FRET dynamics (E only)": (GREEN, 3.0),
                                   "photophysics (S only)": (PURPLE, 3.0), "both": (RED, 3.0)})
            implot.end_plot()
        im.set_item_tooltip(tr(
            "Per burst tested by both: the stoichiometry scatter against the FRET scatter. Green: "
            "dynamic in E only (conformational dynamics). Purple: dynamic in S only (bleaching, "
            "blinking, a second molecule). Red: both."
        ))
        self.remember("joint_plot")


def create_app(**_kwargs) -> VarianceApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return VarianceApp()


make_app = create_app

__all__ = ["VarianceApp", "VarianceModel", "create_app", "make_app", "receive_run"]
