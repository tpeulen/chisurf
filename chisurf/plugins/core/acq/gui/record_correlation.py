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

FORMAT = "chisurf-correlations/1"


class CorrelationSettingsMixin:
    """The Record model's correlator settings (mixed into it)."""

    corr_combinations = "setup"
    corr_max_lag_fraction = 0.1
    corr_n_casc = 25
    corr_n_bins = 8
    corr_save = True
    corr_min_lag_s = 1e-6

    def corr_combination_options(self) -> list:
        return [("setup", tr("The setup's: detectors, their cross, polarisation pairs")),
                ("all", tr("Every combination: each input alone and every pair of inputs"))]

    def corr_min_lag_options(self) -> list:
        return [(0.0, tr("Native (the macro tick)")), (2e-7, "200 ns"), (1e-6, "1 µs"), (1e-5, "10 µs")]

    def correlation_settings(self) -> dict:
        return {"combinations": str(self.corr_combinations),
                "min_lag_s": float(self.corr_min_lag_s),
                "max_lag_fraction": float(self.corr_max_lag_fraction),
                "n_casc": int(self.corr_n_casc), "n_bins": int(self.corr_n_bins)}

    def save_correlations(self, session) -> Path | None:
        """Write the run's correlation functions beside its recording (an integrated run with
        a file; Instrument setup keeps nothing). None when nothing was written."""
        path = getattr(self, "saved_path", None)
        corr = getattr(session, "_correlations", None)
        if not self.corr_save or path is None or corr is None:
            return None
        finish = getattr(session, "finish_correlations", None)
        if callable(finish):
            finish()   # every queued batch correlated first
        try:
            corr.flush()
            curves = corr.snapshot()
        except Exception:  # noqa: BLE001 - no curves: nothing to keep
            return None
        out = Path(str(path)).with_suffix(".correlations.json")
        doc = {"format": FORMAT, "recording": Path(str(path)).name,
               "macro_clock_s": float(corr.macro_clock_s), "settings": self.correlation_settings(),
               "g_is": "G(tau) - 1, normalised",
               "correlations": {k: {"tau_s": np.asarray(v.get("tau_s", ()), float).tolist(),
                                    "g": np.asarray(v.get("g", ()), float).tolist(),
                                    "count_rate_hz": float(v.get("count_rate_hz", 0.0)),
                                    "photons": int(v.get("photons", 0))}
                                for k, v in curves.items()}}
        try:
            out.write_text(json.dumps(doc), encoding="utf-8")
        except OSError:
            return None
        self.correlations_path = out
        return out


__all__ = ["CorrelationSettingsMixin", "FORMAT"]
