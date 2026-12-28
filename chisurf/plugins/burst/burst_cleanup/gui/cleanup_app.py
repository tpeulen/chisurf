"""The Burst cleanup step, drawn with emtk: the declared form beside one histogram per cut.

Each histogram is the cut quantity inside the S selection with its Tukey upper fence; the bursts
right of the fence are removed. The computation is
:func:`chisurf.core.fluorescence.burst.cleanup.compute_cleanup` (Qt-free); the keep mask and the
thresholds are stored beside the bursts (``<run>/cleanup``), where the PDA step reads them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from emtk import im, implot
from emtk.i18n import tr

from chisurf.plugins.burst.run_step import RunStepApp, RunStepModel, receive_run
from chisurf.plugins.emtk_layout import plot_hint

PLUGIN = Path(__file__).resolve().parents[1]
BLUE = (31, 119, 180, 200)
RED = (214, 39, 40, 255)

#: Toggle attribute of each declared cut ``source``.
CUT_TOGGLES = {
    "tgx_trr": "cut_tgx_trr",
    "alex_2cde": "cut_alex_2cde",
    "photons": "cut_photons",
    "duration": "cut_duration",
}


class CleanupModel(RunStepModel):
    """Cleanup settings, the run, the stored mask and the histograms."""

    NEEDS_DETECTORS = ("G|G", "R|G", "R|R")
    SETTINGS = (
        "s_lo",
        "s_hi",
        "cut_tgx_trr",
        "cut_alex_2cde",
        "cut_photons",
        "cut_duration",
        "cut_sva",
        "fence_k",
    )

    def __init__(self) -> None:
        super().__init__()
        self.s_lo, self.s_hi = 0.3, 0.75
        self.cut_tgx_trr = self.cut_alex_2cde = self.cut_photons = self.cut_duration = True
        self.cut_sva = True
        self.fence_k = 1.5
        self.summary_text = ""
        #: ``compute_sva`` keywords when SVA has to be computed here (the SVA step's settings).
        self.sva_options: dict = {}

    def ready_text(self) -> str:
        return "Press Clean up (or Next): the fences are set inside the S selection."

    def on_run_changed(self) -> None:
        self.summary_text = ""

    def compute(self):
        from chisurf.core.fluorescence.burst import cleanup

        cuts = [source for source, attr in CUT_TOGGLES.items() if getattr(self, attr)]
        result = cleanup.compute_cleanup(
            self.run_path,
            self.setup or None,
            s_range=(float(self.s_lo), float(self.s_hi)),
            cuts=cuts,
            use_sva=bool(self.cut_sva),
            k=float(self.fence_k),
            sva_options=self.sva_options,
        )
        cleanup.write_cleanup(self.run_path, result)
        s = result.summary()
        return result, (
            f"Cleanup stored beside the bursts (<run>/cleanup): {s['kept']} of {s['selected']} "
            "selected bursts kept."
        )

    def on_result(self, result) -> None:
        s = result.summary()
        lines = [
            f"Kept {s['kept']} of {s['selected']} bursts of {self.s_lo:g} ≤ S ≤ {self.s_hi:g} "
            f"({100 * s['kept_of_selected']:.1f} %)."
        ]
        for name, value in s["thresholds"].items():
            removed = s["removed_by"].get(name, 0)
            rule = (
                f"outside the {100 * value:g} % static region"
                if name == "SVA"
                else f"> {value:.4g}"
            )
            lines.append(f"  {name}: {rule}, removes {removed}")
        self.summary_text = "\n".join(lines)

    def histograms(self) -> list[dict]:
        """One per cut quantity: selection values, the fence, whether it is cut, log scale."""
        from chisurf.core.fluorescence.burst.cleanup import CUTS

        r = self.result
        if r is None:
            return []
        out = []
        for entry in CUTS:
            if entry["source"] not in CUT_TOGGLES:
                continue
            v = np.asarray(r.values.get(entry["source"], []), dtype=float)
            if v.size != r.selected.size:
                continue
            v = v[r.selected & np.isfinite(v)]
            log = entry.get("scale") == "log"
            if log:
                v = v[v > 0]
            out.append(
                {
                    "name": entry["column"],
                    "values": np.log10(v) if log else v,
                    "fence": r.thresholds.get(entry["column"]),
                    "log": log,
                    "cut": entry["column"] in r.thresholds,
                }
            )
        return out


class CleanupApp(RunStepApp):
    """The Burst cleanup of one burst run."""

    PLUGIN = PLUGIN
    SPEC = "cleanup.view.json"
    HELP = "help.md"
    GUIDE = "guide.json"
    TITLE = "Burst cleanup"
    PLOTS_TITLE = "Cut quantities inside the S selection"
    model: CleanupModel

    def __init__(self, model: CleanupModel | None = None) -> None:
        super().__init__(model if model is not None else CleanupModel())

    def draw_plots(self, box: Any) -> None:
        hists = self.model.histograms()
        avail_w, avail_h = im.get_content_region_avail()[:2]
        if not hists:
            if implot.begin_plot("Cut quantities##cleanup", (-1.0, -1.0)):
                implot.setup_axes(tr("value"), tr("Bursts"))
                plot_hint(tr("Press Clean up to see the cuts."))
                implot.end_plot()
            self.remember("fences")
            return
        w = max(120.0, (avail_w - 8.0) / 2.0)
        h = max(100.0, (avail_h - 8.0) / 2.0)
        top = None
        for i, hist in enumerate(hists[:4]):
            if i % 2:
                im.same_line()
            self._histogram(hist, w, h)
            rect = im.get_item_rect()
            if top is None:
                top = rect
        if top is not None:
            self._rects["fences"] = tuple(top)

    def _histogram(self, hist: dict, w: float, h: float) -> None:
        values = hist["values"]
        if implot.begin_plot(
            f"{hist['name']}##fence_{hist['name']}", (w, h), implot.FLAGS_NO_LEGEND
        ):
            label = f"log10 {hist['name']}" if hist["log"] else hist["name"]
            implot.setup_axes(tr(label), tr("Bursts"))
            if values.size:
                hi = np.percentile(values, 99.5)
                fence = hist["fence"]
                shown_fence = np.log10(fence) if (hist["log"] and fence) else fence
                if shown_fence is not None and np.isfinite(shown_fence):
                    hi = max(hi, shown_fence * 1.1 if shown_fence > 0 else hi)
                lo = float(min(values.min(), 0.0)) if not hist["log"] else float(values.min())
                counts, edges = np.histogram(values, bins=60, range=(lo, float(hi)))
                centres = 0.5 * (edges[:-1] + edges[1:])
                implot.setup_axes_limits(
                    lo, float(hi), 0.0, float(counts.max()) * 1.1 + 1, implot.COND_ALWAYS
                )
                implot.set_next_fill_style(BLUE)
                implot.plot_bars(
                    "selection", centres, counts.astype(float), bar_size=float(edges[1] - edges[0])
                )
                if hist["cut"] and shown_fence is not None and np.isfinite(shown_fence):
                    implot.set_next_line_style(RED, 2.0)
                    implot.plot_line(
                        "fence",
                        np.array([shown_fence, shown_fence]),
                        np.array([0.0, float(counts.max()) * 1.1 + 1]),
                    )
            implot.end_plot()
        im.set_item_tooltip(
            tr(
                "The quantity's histogram inside the S selection. The red line is the Tukey upper fence "
                "Q3 + k IQR: the bursts right of it are removed."
            )
        )


def create_app(**_kwargs) -> CleanupApp:
    """The cleanup window (the hub's Burst cleanup step)."""
    from chisurf.emtk.i18n import install

    install()
    return CleanupApp()


__all__ = ["CleanupApp", "CleanupModel", "create_app", "receive_run"]
