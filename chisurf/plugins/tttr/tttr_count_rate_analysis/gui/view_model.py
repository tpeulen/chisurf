"""Qt-free view-model backing the Count Rate Analysis tool.

:class:`CountRateViewModel` holds the dropped TTTR file list and the per-channel
count-rate results, and computes count rates through :mod:`tttrlib`. The channel
definition comes from the (Qt) ``DetectorWizardPage`` via an injected
``channels_provider`` callable, keeping this model free of Qt so it is unit-
testable headlessly. The native app (``gui.app``) draws it.

Mirrors :class:`chisurf.plugins.tttr.ptu_alex_creator.gui.view_model.AlexViewModel`.
"""

from __future__ import annotations

import logging
import os
import pathlib
from collections.abc import Callable
from typing import Any

import numpy as np
import tttrlib

from chisurf.plugins.core.formats.photon_views import photons_only

logger = logging.getLogger(__name__)

_VIEW_JSON = pathlib.Path(__file__).parent / "count_rate.view.json"


class CountRateViewModel:
    """State + logic for the Count Rate Analysis tool (no Qt)."""

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored ``count_rate.view.json``."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def __init__(self) -> None:
        self.files: list[str] = []
        self.loader: Callable | None = None
        self.macro_resolution_override: float | None = None
        #: Callable returning the DetectorWizardPage channels map (set by the GUI).
        self.channels_provider: Callable[[], dict] | None = None
        #: The detector setup the channels come from; when set, :meth:`compute` holds its PIE
        #: windows and gates against every file (the shared excitation-window pre-flight).
        self.setup: dict | None = None
        #: The pre-flight of each computed file (``None``: nothing to say), and its lines.
        self.window_checks: dict[str, object] = {}
        self.warnings: list[str] = []

        # Results (populated by :meth:`compute`).
        self._per_file: dict[str, dict[str, float]] = {}
        self._per_file_photons: dict[str, dict[str, int]] = {}
        self._meas_times: dict[str, float] = {}
        self._channel_order: list[str] = []

        self._observers: list[Callable[[str], None]] = []

    # ── observer hook ──────────────────────────────────────────────────
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb* to be called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                logger.debug("count-rate observer failed", exc_info=True)

    def update(self) -> None:
        """AutoForm hook: the ``path_list`` section wrote ``files`` — refresh views."""
        self.notify("files")

    # ── file list ──────────────────────────────────────────────────────
    def add_files(self, paths: list[str]) -> None:
        """Add unique TTTR files, sorted lexically by basename."""
        added = False
        for p in paths:
            if p and p not in self.files:
                self.files.append(p)
                added = True
        if added:
            self.files.sort(key=lambda p: os.path.basename(p).lower())
            self.notify("files")

    def clear(self) -> None:
        """Drop all files and results."""
        self.files = []
        self._per_file = {}
        self._per_file_photons = {}
        self._meas_times = {}
        self._channel_order = []
        self.window_checks = {}
        self.warnings = []
        self.notify("files")

    # ── compute ────────────────────────────────────────────────────────
    def can_compute(self) -> str | None:
        """Return ``None`` when a computation can run, else a reason string."""
        if not self.files:
            return "Please load TTTR files first."
        channels = self._channels()
        if not channels:
            return "Please define channels in the detector wizard."
        return None

    def _channels(self) -> dict:
        try:
            return self.channels_provider() if callable(self.channels_provider) else {}
        except Exception:
            logger.warning("count-rate: channels_provider failed", exc_info=True)
            return {}

    def compute(self, cancel_cb=None, progress_cb=None) -> None:
        """Compute per-file, per-channel count rates for every loaded file."""
        reason = self.can_compute()
        if reason is not None:
            raise ValueError(reason)
        from ..counting import count_photons

        channels = self._channels()

        per_file: dict[str, dict[str, float]] = {}
        per_file_photons: dict[str, dict[str, int]] = {}
        meas_times: dict[str, float] = {}
        window_checks: dict[str, Any] = {}
        warnings: list[str] = []

        for index, path in enumerate(self.files):
            if callable(cancel_cb) and cancel_cb():
                raise RuntimeError("Count-rate analysis stopped between files.")
            if callable(progress_cb):
                progress_cb(index, len(self.files))
            tttr = photons_only((self.loader or tttrlib.TTTR)(path))
            if self.setup is not None:
                from chisurf.core.fluorescence.excitation import windows_message

                from ..counting import window_check

                window_checks[path] = window_check(tttr, self.setup)
                line = windows_message(window_checks[path])
                if line:
                    warnings.append(f"{os.path.basename(path)}: {line}")
            mtr = (
                self.macro_resolution_override
                if self.macro_resolution_override is not None
                else tttr.header.macro_time_resolution
            )
            meas_time = float(tttr.macro_times[-1] * mtr) if len(tttr.macro_times) else 0.0
            meas_times[path] = meas_time

            rates: dict[str, float] = {}
            nphot: dict[str, int] = {}
            file_channels = channels
            if self.setup is not None and tttrlib.setup_micro_time_resolution(self.setup):
                from tttrlib import setup_channel_map

                from chisurf.core.fluorescence.excitation import setup_in_data

                file_channels = setup_channel_map(
                    setup_in_data(self.setup, tttr),
                    ungated_means_all=True,
                    per_detector_without_windows=True,
                )
            for cname, infos in file_channels.items():
                crs: list[float] = []
                nps: list[int] = []
                for info in infos:
                    n = count_photons(
                        np.asarray(tttr.get_tttr_by_channel(info["detector_chs"]).micro_times), info
                    )
                    nps.append(n)
                    if meas_time > 0:
                        crs.append(n / meas_time)
                rates[cname] = float(np.mean(crs)) if crs else 0.0
                nphot[cname] = int(sum(nps))
            per_file[path] = rates
            per_file_photons[path] = nphot

        self._per_file = per_file
        self._per_file_photons = per_file_photons
        self._meas_times = meas_times
        self._channel_order = list(channels.keys())
        self.window_checks = window_checks
        self.warnings = warnings
        self.notify("computed")

    # ── AutoForm accessors ─────────────────────────────────────────────
    def results_rows(self) -> list[dict]:
        """Per-channel summary rows (mean/std kHz, total photons, total time)."""
        if not self._per_file:
            return []
        rows = []
        total_time = float(np.sum(list(self._meas_times.values())))
        for ch in self._channel_order:
            rates = [fr.get(ch, 0.0) for fr in self._per_file.values()]
            photons = [fp.get(ch, 0) for fp in self._per_file_photons.values()]
            rows.append(
                {
                    "channel": ch,
                    "mean_khz": float(np.mean(rates)) / 1000.0,
                    "std_khz": float(np.std(rates)) / 1000.0,
                    "photons": int(np.sum(photons)),
                    "time_s": total_time,
                }
            )
        return rows

    def count_rate_series(self) -> list[dict]:
        """Per-channel count-rate (kHz) vs file-index series for the plot."""
        if not self._per_file:
            return []
        colors = ["#4488ff", "#ff5555", "#55cc55", "#22cccc", "#cc55cc", "#cccc22"]
        x = np.arange(len(self.files))
        series = []
        for i, ch in enumerate(self._channel_order):
            y = [self._per_file.get(f, {}).get(ch, 0.0) / 1000.0 for f in self.files]
            series.append(
                {
                    "x": x,
                    "y": np.array(y),
                    "name": ch,
                    "color": colors[i % len(colors)],
                    "width": 2,
                    "symbol": "o",
                    "symbol_size": 7,
                }
            )
        return series

    # ── export ─────────────────────────────────────────────────────────
    def can_save(self) -> str | None:
        """Return ``None`` when results exist to save, else a reason string."""
        return None if self._per_file else "There is no data to save."

    def save_table(self, path: str) -> None:
        """Write the per-channel results table to *path* as tab-separated text."""
        rows = self.results_rows()
        if not rows:
            raise ValueError("There is no data to save.")
        headers = [
            "Channel",
            "Mean Count Rate (kHz)",
            "Std Count Rate (kHz)",
            "#Photons",
            "Measurement Time (s)",
        ]
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\t".join(headers) + "\n")
            for r in rows:
                fh.write(
                    f"{r['channel']}\t{r['mean_khz']:.2f}\t{r['std_khz']:.2f}\t"
                    f"{r['photons']:.0f}\t{r['time_s']:.3f}\n"
                )


__all__ = ["CountRateViewModel"]
