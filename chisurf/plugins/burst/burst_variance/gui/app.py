"""The burst variance window, drawn with emtk: the declared form beside the plots.

Nothing here names an analysis. The analyses, their settings, tabs, plots and maps come from
``chisurf/core/fluorescence/burst/variance_analyses.yaml``; the form's frame (run, Run button,
summary) is ``view.json``, whose ``"generated": "analyses"`` tabs are filled from the declaration.
The computation is :func:`chisurf.core.fluorescence.burst.variance.analyse_run`, run off the GUI
thread by :class:`~chisurf.plugins.burst.run_step.RunStepModel`.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.i18n import tr

from chisurf.core.fluorescence.burst import variance
from chisurf.plugins.burst.run_step import RunStepApp, RunStepModel, receive_run
from chisurf.plugins.emtk_layout import plot_hint

PLUGIN = Path(__file__).resolve().parents[1]

BLUE = (31, 119, 180, 170)
RED = (214, 39, 40, 255)
ORANGE = (255, 127, 14, 255)
#: Colours of the series of a per-detector analysis, and of a map's class combinations.
SERIES = (
    (44, 160, 44, 190),
    (255, 127, 14, 190),
    (148, 103, 189, 190),
    (140, 86, 75, 190),
    (31, 119, 180, 190),
)
#: Points drawn at most per series; more bursts are drawn as a density.
MAX_POINTS = 6000

#: How a setting is shown: label, kind, spin limits, tooltip (generic: by setting, not analysis).
CONTROLS: dict[str, dict[str, Any]] = {
    "photons": {
        "label": "Slice by photons",
        "kind": "toggle",
        "description": "On: slices of a fixed number of photons of the two streams (the trailing "
        "partial slice is dropped). Off: windows of a fixed time.",
    },
    "photons_per_slice": {
        "label": "Photons per slice",
        "kind": "int",
        "minimum": 2,
        "maximum": 500,
        "description": "Photons of the two streams per slice.",
    },
    "window_ms": {
        "label": "Window length",
        "kind": "float",
        "minimum": 0.0,
        "maximum": 100.0,
        "decimals": 3,
        "step": 0.05,
        "suffix": " ms",
        "description": "Time windows: their length (µs-ALEX: rounded up to whole alternation "
        "periods where the analysis counts periods; 0: two periods, PIE 0.2 ms).",
    },
    "min_photons": {
        "label": "Min photons per slice",
        "kind": "int",
        "minimum": 1,
        "maximum": 1000,
        "description": "Slices with fewer photons do not count; a burst needs two counted slices "
        "(class -1 otherwise).",
    },
    "fold_alternation": {
        "label": "Fold ALEX alternation",
        "kind": "toggle",
        "description": "µs-ALEX: time windows on the folded clock (the laser alternation "
        "overlaid). No effect on PIE data.",
    },
    "quantile": {
        "label": "Static bound",
        "kind": "float",
        "minimum": 0.5,
        "maximum": 0.9999,
        "decimals": 4,
        "step": 0.005,
        "description": "A burst is dynamic (class 0) when its SD is above this quantile of static "
        "simulations with its own slice photon numbers and ratio.",
    },
    "population_lo": {
        "label": "Dispersion from",
        "kind": "float",
        "minimum": -0.5,
        "maximum": 1.5,
        "decimals": 2,
        "step": 0.05,
        "description": "Lower edge of the population the shared dispersion phi0 is measured on.",
    },
    "population_hi": {
        "label": "to",
        "kind": "float",
        "minimum": -0.5,
        "maximum": 1.5,
        "decimals": 2,
        "step": 0.05,
        "description": "Upper edge of the dispersion population.",
    },
}


def _attr(name: str, key: str) -> str:
    return f"{name}__{key.replace('|', '_').replace(' ', '_')}"


class VarianceModel(RunStepModel):
    """The declared analyses' settings (one attribute per analysis and setting), the run, and the
    plot data of the result (``{analysis: {detector: AnalysisResult}}``)."""

    COMPUTED = ("notes",)

    def __init__(self) -> None:
        super().__init__()
        #: Mix the run's stored background into every static bound.
        self.use_background = True
        self.summary_text = ""
        self.tab = 0
        #: Whether :meth:`compute` stores the results beside the bursts.
        self.store = True
        self.notes: list[str] = []
        settings = ["use_background"]
        for name in variance.ANALYSES:
            declared = variance._settings(name, None)
            values = {
                "run": True,
                "photons": declared.get("mode", "photons") == "photons",
                "photons_per_slice": int(declared.get("photons_per_slice", 5)),
                "window_ms": float(declared.get("window_ms") or 0.0),
                "min_photons": int(declared.get("min_photons", 1)),
                "quantile": float(declared["quantile"]),
            }
            if declared.get("clock", "macro") != "macro":
                values["fold_alternation"] = bool(declared.get("fold_alternation", True))
            if "population" in declared:
                values["population_lo"], values["population_hi"] = (
                    float(v) for v in declared["population"]
                )
            for det in declared.get("detectors") or []:
                values[f"detector {det}"] = True
            for key, value in values.items():
                setattr(self, _attr(name, key), value)
                settings.append(_attr(name, key))
        self.SETTINGS = tuple(settings)

    # -- settings ------------------------------------------------------------------------------ #
    def value(self, name: str, key: str):
        return getattr(self, _attr(name, key))

    def overrides(self, name: str) -> dict:
        """The :func:`variance.analyse` overrides of analysis *name* from the form."""
        declared = variance._settings(name, None)
        out: dict[str, Any] = {
            "mode": "photons" if self.value(name, "photons") else "time",
            "photons_per_slice": int(self.value(name, "photons_per_slice")),
            "window_ms": float(self.value(name, "window_ms")) or None,
            "min_photons": int(self.value(name, "min_photons")),
            "quantile": float(self.value(name, "quantile")),
        }
        if hasattr(self, _attr(name, "fold_alternation")):
            out["fold_alternation"] = bool(self.value(name, "fold_alternation"))
        if hasattr(self, _attr(name, "population_lo")):
            out["population"] = [
                float(self.value(name, "population_lo")),
                float(self.value(name, "population_hi")),
            ]
        if declared.get("detectors"):
            out["detectors"] = [
                d for d in declared["detectors"] if self.value(name, f"detector {d}")
            ]
        return out

    def analyses(self) -> dict:
        """``{name: overrides}`` of the ticked analyses."""
        return {name: self.overrides(name) for name in variance.ANALYSES if self.value(name, "run")}

    def recipe_settings(self) -> dict:
        """What a workflow recipe keeps to run the same analyses on more samples
        (:func:`variance.analyse_run` keywords)."""
        return {
            "analyses": copy.deepcopy(self.analyses()),
            "use_background": bool(self.use_background),
        }

    def options(self, name: str = "sva") -> dict:
        """The overrides of one analysis (the burst cleanup computes what it needs as this step would)."""
        return self.overrides(name)

    def enabled(self, name: str) -> bool:
        if "__" in name:
            analysis_name, key = name.split("__", 1)
            if analysis_name in variance.ANALYSES:
                if key != "run" and not self.value(analysis_name, "run"):
                    return False
                if key == "photons_per_slice":
                    return bool(self.value(analysis_name, "photons"))
                if key == "window_ms":
                    return not self.value(analysis_name, "photons")
        return super().enabled(name)

    def ready_text(self) -> str:
        return (
            "Press Run variance analysis (or Next): "
            + ", ".join(variance.analysis(n).get("label", n) for n in variance.ANALYSES)
            + "."
        )

    def missing(self, name: str) -> bool:
        """Whether the detector setup of the picked run cannot give analysis *name* its photons."""
        return bool(self.run_path) and variance.runnable(name, self.setup or {}) is not None

    def can_run(self) -> str | None:
        """A run, and a setup at least one of the ticked analyses can work with."""
        if not self.run_path:
            return self.IDLE
        names = self.analyses()
        if not names:
            return "Tick at least one analysis (Run BVA, Run SVA or Run AVA)."
        reasons = [variance.runnable(n, self.setup or {}) for n in names]
        if any(r is None for r in reasons):
            return None
        return "\n".join(
            ["The detector setup allows none of the ticked analyses."]
            + [f"{variance.analysis(n).get('label', n)} {r}" for n, r in zip(names, reasons)]
        )

    # -- the computation ----------------------------------------------------------------------- #
    def compute(self):
        results, notes = variance.analyse_run(
            self.run_path,
            self.setup or None,
            self.analyses(),
            store_results=self.store,
            use_background=self.use_background,
        )
        self.notes = notes
        stored = [f"<run>/{variance.analysis(n).get('run', n)}" for n in results]
        where = f" Stored beside the bursts ({', '.join(stored)})." if self.store and stored else ""
        return results, "Variance analysis done." + where  # the notes are in the summary

    def on_result(self, result) -> None:
        parts = []
        for name, per_det in result.items():
            for det, r in per_det.items():
                s = r.summary()
                label = variance.analysis(name).get("label", name) + (f" {det}" if det else "")
                part = (
                    f"{label}: {s['dynamic']} of {s['tested']} tested bursts dynamic "
                    f"({100 * (s['dynamic_fraction'] if s['tested'] else 0.0):.1f} %)"
                )
                if abs(r.dispersion - 1.0) > 1e-12:
                    part += f", φ₀ = {r.dispersion:.2f}"
                untested = s["bursts"] - s["tested"]
                if untested:
                    part += f"; {untested} of {s['bursts']} bursts untested (fewer than two slices)"
                    if untested > s["tested"] and r.parameters.get("mode") == "time":
                        part += ", a shorter Window length tests more"
                parts.append(part + ".")
        self.summary_text = " ".join(parts + list(self.notes))

    def on_run_changed(self) -> None:
        self.summary_text = ""
        self.notes = []

    # -- plot data ----------------------------------------------------------------------------- #
    def points(self, name: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{series: (x, SD)}`` of analysis *name*: static bursts per detector, dynamic ones together."""
        per_det = (self.result or {}).get(name) or {}
        x_source = variance.analysis(name).get("axis", {}).get("x", "pooled")
        out, dyn_x, dyn_y = {}, [], []
        for det, r in per_det.items():
            x = r.source(x_source)
            static = _thin(np.flatnonzero(r.classes == 1))
            out[f"{det} static" if det else "static"] = (x[static], r.sd[static])
            dynamic = _thin(np.flatnonzero(r.classes == 0))
            dyn_x.append(x[dynamic])
            dyn_y.append(r.sd[dynamic])
        if dyn_x:
            out["dynamic"] = (np.concatenate(dyn_x), np.concatenate(dyn_y))
        return out

    def all_points(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        """x and SD of every tested burst of every detector of *name* (the density of a large run)."""
        per_det = (self.result or {}).get(name) or {}
        x_source = variance.analysis(name).get("axis", {}).get("x", "pooled")
        xs = [r.source(x_source)[r.tested] for r in per_det.values()]
        ys = [r.sd[r.tested] for r in per_det.values()]
        return (np.concatenate(xs), np.concatenate(ys)) if xs else (np.zeros(0), np.zeros(0))

    def curves(self, name: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """The mean shot-noise scatter of a static ratio (``axis.line: shot_noise``), and the same
        times the dispersion where the analysis measures one."""
        spec = variance.analysis(name)
        per_det = (self.result or {}).get(name) or {}
        if spec.get("axis", {}).get("line") != "shot_noise" or not per_det:
            return {}
        r = next(iter(per_det.values()))
        if self.value(name, "photons"):
            n = float(self.value(name, "photons_per_slice"))
        else:
            pool = r.mean_slice_photons[r.selected & r.tested]
            if not np.isfinite(pool).any():
                return {}
            n = float(np.nanmedian(pool))
        p = np.linspace(0.0, 1.0, 201)
        out = {f"shot noise (mean), n = {n:.0f}": (p, variance.shot_noise_sd(p, n))}
        if abs(r.dispersion - 1.0) > 1e-12:
            out[f"√φ₀ × shot noise, φ₀ = {r.dispersion:.2f}"] = (
                p,
                variance.shot_noise_sd(p, n, r.dispersion),
            )
        return out

    def map_points(self, key: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """``{label: (SD x, SD y)}`` of a declared map: the bursts both analyses tested, by classes."""
        spec = variance.MAPS[key]
        res = self.result or {}
        if spec["x"] not in res or spec["y"] not in res:
            return {}
        rx = next(iter(res[spec["x"]].values()))
        ry = next(iter(res[spec["y"]].values()))
        n = min(rx.sd.size, ry.sd.size)
        ok = np.isfinite(rx.sd[:n]) & np.isfinite(ry.sd[:n])
        out = {}
        for combo, label in spec.get("classes", {}).items():
            cx, cy = (float(v) for v in combo.split(","))
            m = np.flatnonzero(ok & (rx.classes[:n] == cx) & (ry.classes[:n] == cy))
            out[label] = (rx.sd[:n][_thin(m)], ry.sd[:n][_thin(m)])
        return out


def _thin(rows: np.ndarray) -> np.ndarray:
    return rows[:: int(np.ceil(rows.size / MAX_POINTS))] if rows.size > MAX_POINTS else rows


def _density(x: np.ndarray, y: np.ndarray, xr, yr, bins=(60, 50)):
    """Bursts binned on the plot plane for a heatmap (log-scaled, row zero at the top)."""
    ok = np.isfinite(x) & np.isfinite(y)
    counts, _, _ = np.histogram2d(y[ok], x[ok], bins=(bins[1], bins[0]), range=(yr, xr))
    return np.log1p(np.flipud(counts)).astype(np.float64).ravel(), bins[1], bins[0]


def _tabs_spec() -> list[dict]:
    """One settings tab per declared analysis (generic controls, :data:`CONTROLS`)."""
    tabs = []
    for name, spec in variance.ANALYSES.items():
        label = spec.get("label", name)
        sections: list[dict] = [
            {
                "type": "toggle",
                "attr": _attr(name, "run"),
                "label": f"Run {name.upper()}",
                "description": f"Compute {label} and store its columns beside the bursts.",
            }
        ]
        declared = variance._settings(name, None)
        dets = declared.get("detectors") or []
        if dets:
            sections.append(
                {
                    "type": "panel",
                    "n_col": len(dets),
                    "sections": [
                        {
                            "type": "toggle",
                            "attr": _attr(name, f"detector {d}"),
                            "label": d,
                            "description": f"Run {label} for the {d} detector.",
                        }
                        for d in dets
                    ],
                }
            )
        keys = ["photons", "photons_per_slice", "window_ms", "min_photons"]
        if declared.get("clock", "macro") != "macro":
            keys.append("fold_alternation")
        keys.append("quantile")
        for key in keys:
            control = CONTROLS[key]
            if control["kind"] == "toggle":
                sections.append(
                    {
                        "type": "toggle",
                        "attr": _attr(name, key),
                        "label": control["label"],
                        "description": control["description"],
                    }
                )
            else:
                sections.append(
                    {"type": "value", "attr": _attr(name, key), "style": "spin", **control}
                )
        if "population" in declared:
            sections.append(
                {
                    "type": "panel",
                    "n_col": 2,
                    "sections": [
                        {"type": "value", "attr": _attr(name, k), "style": "spin", **CONTROLS[k]}
                        for k in ("population_lo", "population_hi")
                    ],
                }
            )
        tabs.append(
            {
                "type": "tab",
                "title": label,
                "description": f"{label}: needs {spec.get('needs', 'its detectors')}.",
                "sections": sections,
            }
        )
    return tabs


def _fill(spec: dict) -> dict:
    """*spec* with its ``"generated": "analyses"`` tabs filled from the declaration."""
    spec = copy.deepcopy(spec)
    for section in spec.get("sections", []):
        if section.get("generated") == "analyses":
            section.pop("generated")
            section["sections"] = _tabs_spec()
    return spec


class VarianceApp(RunStepApp):
    """The declared burst variance analyses of one burst run, in one tool."""

    PLUGIN = PLUGIN
    TITLE = "Burst variance analysis"
    PLOTS_TITLE = "Variance plots"
    model: VarianceModel

    def __init__(self, model: VarianceModel | None = None) -> None:
        super().__init__(model if model is not None else VarianceModel())
        self.spec = _fill(self.spec)
        #: The plot tabs: one per analysis, then the maps.
        self.plot_tabs = [("analysis", n) for n in variance.ANALYSES] + [
            ("map", k) for k in variance.MAPS
        ]

    def draw_plots(self, box: Any) -> None:
        model = self.model
        if im.begin_tab_bar("variance_plot_tabs"):
            for i, (kind, key) in enumerate(self.plot_tabs):
                label = (
                    variance.analysis(key).get("label", key)
                    if kind == "analysis"
                    else variance.MAPS[key].get("label", key)
                )
                if im.begin_tab_item(tr(label)):
                    if model.tab != i:
                        model.tab = i
                        self.tour.notify_used(f"tab_{i}")
                    im.end_tab_item()
                im.set_item_tooltip(tr(f"Plot of {label}."))
                self.remember(f"tab_{i}")
            im.end_tab_bar()
        _w, avail_h = im.get_content_region_avail()[:2]
        height = max(160.0, avail_h - 4.0)
        kind, key = self.plot_tabs[min(model.tab, len(self.plot_tabs) - 1)]
        (self._analysis_plot if kind == "analysis" else self._map_plot)(key, height)

    def _scatter(self, points: dict) -> None:
        for i, (name, (x, y)) in enumerate(points.items()):
            if not x.size:
                continue
            colour = (
                RED
                if name == "dynamic"
                else (BLUE if name == "static" else SERIES[i % len(SERIES)])
            )
            implot.set_next_marker_style(
                implot.MARKER_CIRCLE, 3.0 if name == "dynamic" else 2.5, colour, 0.0, colour
            )
            implot.plot_scatter(tr(name), x, y)

    def _analysis_plot(self, name: str, height: float) -> None:
        model = self.model
        spec = variance.analysis(name)
        axis = spec.get("axis", {})
        if implot.begin_plot(f"{spec.get('label', name)}##variance_{name}", (-1.0, height)):
            implot.setup_axes(
                tr(axis.get("x_label", axis.get("x", "x"))), tr(axis.get("y_label", "SD"))
            )
            xr, yr = tuple(axis.get("x_range", (0.0, 1.0))), tuple(axis.get("y_range", (0.0, 0.5)))
            implot.setup_axes_limits(xr[0], xr[1], yr[0], yr[1], implot.COND_ALWAYS)
            implot.setup_legend()
            points = model.points(name)
            if not points:
                plot_hint(
                    tr("Needs {what}.").format(what=tr(spec.get("needs", "its detectors")))
                    if model.missing(name)
                    else tr("Pick a burst run, then press Run variance analysis.")
                )
            x_all, y_all = model.all_points(name)
            if x_all.size > MAX_POINTS:
                grid, rows, cols = _density(x_all, y_all, xr, yr)
                implot.plot_heatmap(
                    tr("bursts (density)"),
                    grid,
                    rows,
                    cols,
                    0.0,
                    0.0,
                    None,
                    (xr[0], yr[0]),
                    (xr[1], yr[1]),
                )
                points = {k: v for k, v in points.items() if k == "dynamic"}
            self._scatter(points)
            # inside the plot: after end_plot() the last item is the legend
            self.remember(f"{name}_plot", (*implot.get_plot_pos(), *implot.get_plot_size()))
            for (label, (x, y)), colour, dash in zip(
                model.curves(name).items(), (ORANGE, RED), (None, (6.0, 4.0))
            ):
                implot.set_next_line_style(colour, 2.0, dash=dash)
                implot.plot_line(label, x, y)
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                f"Per burst: the scatter of the slice statistic of {spec.get('label', name)} against "
                f"{axis.get('x_label', 'its value')}. Red: above the burst's own static bound (the "
                "quantile of static simulations with its slice photon numbers): the statistic changed "
                "inside the burst. The orange line, where drawn, is the mean scatter of a static molecule."
            )
        )

    def _map_plot(self, key: str, height: float) -> None:
        spec = variance.MAPS[key]
        x_axis = variance.analysis(spec["x"]).get("axis", {})
        y_axis = variance.analysis(spec["y"]).get("axis", {})
        if implot.begin_plot(f"{spec.get('label', key)}##variance_map_{key}", (-1.0, height)):
            implot.setup_axes(
                tr(x_axis.get("y_label", spec["x"])), tr(y_axis.get("y_label", spec["y"]))
            )
            implot.setup_axes_limits(
                *x_axis.get("y_range", (0.0, 0.5)),
                *y_axis.get("y_range", (0.0, 0.5)),
                implot.COND_ALWAYS,
            )
            implot.setup_legend()
            points = self.model.map_points(key)
            if not points:
                plot_hint(
                    tr("Needs both {x} and {y}.").format(x=spec["x"].upper(), y=spec["y"].upper())
                )
            for i, (label, (x, y)) in enumerate(points.items()):
                if x.size:
                    colour = BLUE if i == 0 else SERIES[i % len(SERIES)]
                    implot.set_next_marker_style(implot.MARKER_CIRCLE, 3.0, colour, 0.0, colour)
                    implot.plot_scatter(tr(label), x, y)
            # inside the plot: after end_plot() the last item is the legend
            self.remember(f"map_{key}_plot", (*implot.get_plot_pos(), *implot.get_plot_size()))
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                f"Per burst tested by both: the SD of {spec['y'].upper()} against the SD of "
                f"{spec['x'].upper()}, coloured by the two classes."
            )
        )


def create_app(**_kwargs) -> VarianceApp:
    """Factory named by ``entrypoints.emtk``."""
    from chisurf.emtk.i18n import install

    install()
    return VarianceApp()


make_app = create_app

__all__ = ["VarianceApp", "VarianceModel", "create_app", "make_app", "receive_run"]
