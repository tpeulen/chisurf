"""The live correlator's settings and the correlation functions a run keeps.

The Settings' Correlation page (``record.view.json`` panel on the ``correlation_settings`` dock)
sets what the live correlator computes -- the setup's curves (every detector, the detectors'
cross, each polarisation pair's cross) or every combination of inputs (each input alone, every
pair), how far its lags reach (a fraction of the run: near the run's length there are hardly any
photon pairs and G(tau) turns up) and its resolution (cascades x lags per cascade). An
integrated run (not Instrument setup) keeps its correlation functions beside the recording,
``<recording>.correlations.json`` -- a usable correlation at the end of an acquisition, also when
the photons go into the project's ``.cs.pto``.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost

FORMAT = "chisurf-correlations/1"

#: the curves' colours, in the plot and as the legend table's swatches (c0, c1 ...)
PALETTE = (
    "#4c9be8",
    "#3fbf5a",
    "#e8564c",
    "#f2b134",
    "#a66de0",
    "#2ec4c4",
    "#e86fb0",
    "#9bbf3f",
    "#e88a3c",
    "#8a9bb0",
    "#c9c94c",
    "#6d7de0",
    "#3fbf9b",
    "#d0d0d0",
)


def swatch_key(index: int) -> str:
    """A shown curve's swatch cell: invisible text (spaces, one more per curve) that the
    legend table's background map colours with the curve's colour."""
    return " " * (index % len(PALETTE) + 1)


def hex_rgba(colour: str) -> tuple[float, float, float, float]:
    c = colour.lstrip("#")
    r, g, b = (int(c[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return r, g, b, 1.0


def curve_metrics(corr: dict) -> dict:
    """A correlation's live numbers: count rate (kHz), molecules in focus N = 1 / G(0)
    (the plateau between 10 and 50 us), counts per molecule (kHz) and the diffusion time."""
    from chisurf.plugins.core.acq.live.fcs import _amplitude, _estimate_diffusion_time_s

    tau = np.asarray(corr.get("tau_s", ()), float)
    g = np.asarray(corr.get("g", ()), float)
    rate = float(corr.get("count_rate_hz", 0.0)) / 1e3
    amp = _amplitude(tau, g) if tau.size else 0.0
    n = 1.0 / amp if amp > 0 else float("nan")
    tau_d = _estimate_diffusion_time_s(tau, g) if tau.size else None
    return {
        "rate_khz": rate,
        "n": n,
        "cpm_khz": rate / n if n == n and n > 0 else float("nan"),
        "tau_d_ms": tau_d * 1e3 if tau_d else float("nan"),
    }


class CorrelationSettingsMixin(RecordHost):
    """The Record model's correlator settings (mixed into it)."""

    corr_combinations = "setup"
    #: the correlations the user picked to compute (Settings: Correlation); None: the preset
    corr_selected: list | None = None
    #: the curves shown (legend table clicks); None: the default set
    corr_shown: set | None = None
    #: the curve the fit and the numbers line are about (the last one switched on)
    corr_focus: str = ""
    corr_max_lag_fraction = 0.1
    corr_n_casc = 25
    corr_n_bins = 8
    corr_save = True
    #: 5 us: the correlator keeps up at 6 MHz on the instrument PC (45 % of a core for the
    #: setup's 4 curves; 1 us took 71 %) and diffusion (0.1-1 ms) is fully covered
    corr_min_lag_s = 5e-6
    #: the generation of the correlator's defaults an autosave was made with (2: 5 us)
    corr_defaults = 2

    def corr_combination_options(self) -> list:
        return [
            ("setup", tr("The setup's: detectors, their cross, polarisation pairs")),
            ("all", tr("Every combination: each input alone and every pair of inputs")),
        ]

    def corr_min_lag_options(self) -> list:
        return [
            (0.0, tr("Native (the macro tick)")),
            (2e-7, "200 ns"),
            (1e-6, "1 µs"),
            (5e-6, tr("5 µs (default)")),
            (1e-5, "10 µs"),
        ]

    def _setup_for_correlations(self) -> dict | None:
        session = getattr(self, "session", None)
        try:
            return session.experiment.setup if session is not None else self.setup_editor_setup()
        except Exception:  # noqa: BLE001 - no setup: the all-photons curve only
            return None

    def corr_choice_rows(self) -> list[dict]:
        """Every correlation the setup allows, and whether it is computed: the Correlation
        page's table (a click switches one)."""
        from chisurf.plugins.core.acq.live.fcs import LiveCorrelations

        setup = self._setup_for_correlations()
        every = list(LiveCorrelations(1e-8, setup, combinations="all").defs)
        chosen = set(
            self.corr_selected
            if self.corr_selected is not None
            else LiveCorrelations(1e-8, setup, combinations=self.corr_combinations).defs
        )
        return [
            {
                "id": k,
                "curve": k if k != "all" else tr("All (combined)"),
                "computed": k in chosen,
                "colour": self.colour_name(k) or "",
                "selected": k in chosen,
            }
            for k in every
        ]

    def _every_correlation(self) -> list[str]:
        """Every correlation the setup allows, in order (cached per setup): an FCS curve's
        default colour is the palette's at its place here, whichever are computed."""
        from chisurf.plugins.core.acq.live.fcs import LiveCorrelations

        setup = self._setup_for_correlations()
        key = json.dumps(setup, sort_keys=True, default=str)
        cache = self.__dict__.get("_corr_every")
        if cache is None or cache[0] != key:
            cache = self.__dict__["_corr_every"] = (
                key,
                list(LiveCorrelations(1e-8, setup, combinations="all").defs),
            )
        return cache[1]

    def correlation_default_colour(self, key: str) -> str | None:
        from chisurf.plugins.core.acq.gui.curve_colours import NAMED

        every = self._every_correlation()
        if key not in every:
            return None
        return list(NAMED)[every.index(key) % len(PALETTE)]

    def edit_corr_cell(self, record, key, value) -> None:
        """A cell of the Correlation page's table: computed or not, the curve's colour."""
        name = (record or {}).get("id")
        if not name:
            return
        if key == "computed":
            if bool(value) != bool((record or {}).get("selected")):
                self.toggle_correlation_choice({"id": name})
        elif key == "colour" and hasattr(self, "set_curve_colour"):
            self.set_curve_colour(name, str(value or ""))

    def correlation_colour(self, key: str, index: int):
        """An FCS curve's colour (RGBA): the one set for it (Settings: Correlation), else its
        default (the palette's at its place among the setup's correlations)."""
        return self.curve_colour(key, PALETTE[index % len(PALETTE)])

    def correlation_swatch(self, key: str, index: int) -> str:
        """The legend's swatch cell for a shown curve: invisible text the table's background
        map fills with the curve's colour (one key per palette colour, after :func:`swatch_key`'s)."""
        from chisurf.plugins.core.acq.gui.curve_colours import NAMED

        name = self.colour_name(key)
        if name in NAMED:
            return " " * (len(PALETTE) + list(NAMED).index(name) + 1)
        return swatch_key(index)

    def toggle_correlation_choice(self, row) -> None:
        key = (row or {}).get("id") if isinstance(row, dict) else None
        if not key:
            return
        chosen = [r["id"] for r in self.corr_choice_rows() if r["selected"]]
        if key in chosen:
            if len(chosen) > 1:
                chosen.remove(key)
        else:
            chosen.append(key)
        self.corr_selected = chosen

    def corr_preset_changed(self, _value=None) -> None:
        """A preset (the setup's, every combination) replaces the pick."""
        self.corr_selected = None

    def correlation_settings(self) -> dict:
        return {
            "combinations": "all" if self.corr_selected else str(self.corr_combinations),
            "only": list(self.corr_selected) if self.corr_selected else None,
            "min_lag_s": float(self.corr_min_lag_s),
            "max_lag_fraction": float(self.corr_max_lag_fraction),
            "n_casc": int(self.corr_n_casc),
            "n_bins": int(self.corr_n_bins),
        }

    # -- the FCS dock's legend table ------------------------------------------------------------
    def _corr_keys(self) -> list[str]:
        return list(((getattr(self, "snapshot", None) or {}).get("correlations") or {}).keys())

    def shown_correlations(self) -> list[str]:
        """The curves on the plot: the user's picks, else the polarisation pairs' crosses
        (free of afterpulsing) or, without them, all photons'."""
        keys = self._corr_keys()
        if self.corr_shown is not None:
            return [k for k in keys if k in self.corr_shown]
        pairs = [
            k
            for k in keys
            if "×" in k and k.count("(") == 0 and len({p.strip()[:1] for p in k.split("×")}) == 1
        ]
        return pairs or (["all"] if "all" in keys else keys[:1])

    def focus_correlation(self) -> str:
        shown = self.shown_correlations()
        return self.corr_focus if self.corr_focus in shown else (shown[0] if shown else "")

    def correlation_rows(self) -> list[dict]:
        """One row per computed curve: its swatch, shown or not, count rate, N, CPM, tauD."""
        snap = getattr(self, "snapshot", None) or {}
        curves = snap.get("correlations") or {}
        shown = set(self.shown_correlations())
        focus = self.focus_correlation()
        rows = []
        for k, (key, corr) in enumerate(curves.items()):
            m = curve_metrics(corr)
            rows.append(
                {
                    "id": key,
                    "mark": self.correlation_swatch(key, k) if key in shown else "-",
                    "curve": key if key != "all" else tr("All (combined)"),
                    "rate": m["rate_khz"],
                    "n": m["n"],
                    "cpm": m["cpm_khz"],
                    "tau_d": m["tau_d_ms"],
                    "selected": key == focus,
                }
            )
        return rows

    def toggle_correlation(self, row) -> None:
        """A click on a legend row: show it (and fit it) or hide it."""
        key = (row or {}).get("id") if isinstance(row, dict) else None
        if not key:
            return
        shown = set(self.shown_correlations())
        if key in shown and len(shown) > 1:
            shown.discard(key)
        else:
            shown.add(key)
            self.corr_focus = key
        self.corr_shown = shown

    def save_correlations(self, session) -> Path | None:
        """Write the run's correlation functions beside its recording (an integrated run with
        a file; Instrument setup keeps nothing). None when nothing was written."""
        path = getattr(self, "saved_path", None)
        corr = getattr(session, "_correlations", None)
        if not self.corr_save or path is None or corr is None:
            return None
        finish = getattr(session, "finish_correlations", None)
        if callable(finish):
            finish()  # every queued batch correlated first
        try:
            corr.flush()
            curves = corr.snapshot()
        except Exception:  # noqa: BLE001 - no curves: nothing to keep
            return None
        out = Path(str(path)).with_suffix(".correlations.json")
        doc = {
            "format": FORMAT,
            "recording": Path(str(path)).name,
            "macro_clock_s": float(corr.macro_clock_s),
            "settings": self.correlation_settings(),
            "g_is": "G(tau) - 1, normalised",
            "correlations": {
                k: {
                    "tau_s": np.asarray(v.get("tau_s", ()), float).tolist(),
                    "g": np.asarray(v.get("g", ()), float).tolist(),
                    "count_rate_hz": float(v.get("count_rate_hz", 0.0)),
                    "photons": int(v.get("photons", 0)),
                }
                for k, v in curves.items()
            },
        }
        try:
            out.write_text(json.dumps(doc), encoding="utf-8")
        except OSError:
            return None
        self.correlations_path = out
        return out


__all__ = [
    "CorrelationSettingsMixin",
    "FORMAT",
    "PALETTE",
    "curve_metrics",
    "hex_rgba",
    "swatch_key",
]
