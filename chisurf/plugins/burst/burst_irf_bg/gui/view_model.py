"""Toolkit-free view-model backing the Burst IRF & Background tool.

:class:`IrfBackgroundViewModel` holds the dropped TTTR file list, the burst-search
and baseline parameters, and the per-detector IRF/background results computed from
the **non-burst** photons via
:func:`chisurf.core.fluorescence.burst.extract_irf_background` (display) and
:func:`chisurf.core.fluorescence.burst.extract_mle_irf_background` (the vv_vh-
stacked patterns the burst MLE consumes, their IRF shaped by the IRF Estimation tool's
``irf_from_prompt``; the IRF plotted is that one). Non-burst photons of several files are
pooled per detector. The channel definition comes from the detector editor via an injected
``channels_provider`` callable, keeping this model free of any GUI toolkit and headlessly
testable. The emtk app (``gui.app``) owns the drawing.

Mirrors :class:`chisurf.plugins.tttr.tttr_count_rate_analysis.gui.view_model.CountRateViewModel`.
"""

from __future__ import annotations

import logging
import os
import pathlib
from collections.abc import Callable

import numpy as np
import tttrlib

logger = logging.getLogger(__name__)

_VIEW_JSON = pathlib.Path(__file__).parent / "irf_bg.view.json"

# Distinct colours for the per-detector IRF traces.
_COLORS = ["#2ca02c", "#d62728", "#1f77b4", "#9467bd", "#ff7f0e", "#17becf"]


class IrfBackgroundViewModel:
    """State + logic for the Burst IRF & Background tool (no GUI toolkit)."""

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored ``irf_bg.view.json``."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(_VIEW_JSON)

    def __init__(self) -> None:
        self.files: list[str] = []
        #: Callable returning the DetectorWizardPage detectors map (set by the GUI).
        self.channels_provider: Callable[[], dict] | None = None
        #: Per file, what the strict background selection kept (``compute``).
        self.selection: dict[str, dict] = {}

        # Parameters (bound to AutoForm ``value`` sections).
        self.min_photons: int = 60
        self.photon_window: int = 10
        self.time_window_ms: float = 1.0
        self.baseline_quantile: float = 0.2
        self.micro_time_binning: int = 1

        # Results (populated by :meth:`compute`).
        self._display: dict[str, dict] = {}
        self._mle: dict[str, dict[str, np.ndarray]] = {}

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
                logger.debug("irf-bg observer failed", exc_info=True)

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
        self._display = {}
        self._mle = {}
        self.notify("files")

    # ── compute ────────────────────────────────────────────────────────
    def can_compute(self) -> str | None:
        """Return ``None`` when a computation can run, else a reason string."""
        if not self.files:
            return "Please load TTTR files first."
        if not self._channels():
            return "Please define detectors in the channel-definition tab."
        return None

    def _channels(self) -> dict:
        try:
            return self.channels_provider() if callable(self.channels_provider) else {}
        except Exception:
            logger.warning("irf-bg: channels_provider failed", exc_info=True)
            return {}

    def compute(self, cancel_check=None) -> None:
        """Extract pooled per-detector IRF/background from every loaded file."""
        reason = self.can_compute()
        if reason is not None:
            raise ValueError(reason)

        from tttrlib import micro_time_mask

        from chisurf.core.fluorescence.burst import (
            extract_irf_background,
            extract_mle_irf_background,
            non_burst_mask,
            strict_background_mask,
        )
        from chisurf.core.fluorescence.channels import channel_mask

        channels = self._channels()
        time_window_s = float(self.time_window_ms) / 1000.0
        q = float(np.clip(self.baseline_quantile, 0.0, 1.0))

        display: dict[str, dict] = {}
        mle: dict[str, dict[str, np.ndarray]] = {}
        #: per file, what the strict background selection kept (seconds, fraction, rate, warning)
        self.selection = {}
        for path in self.files:
            if callable(cancel_check):
                cancel_check()
            provider = getattr(self, "tttr_provider", None)
            if callable(provider):
                tttr = provider(path)
            else:
                from chisurf.plugins.core.formats.staging import open_tttr

                tttr = open_tttr(path)
            keep = non_burst_mask(
                tttr,
                min_photons=int(self.min_photons),
                photon_window=int(self.photon_window),
                time_window=time_window_s,
            )
            # the background photons: not the inverse of the burst selection (sub-threshold
            # molecules, the bursts' flanks) but the strict selection of the burst background
            # estimator; the inverse only when it kept too little time
            chs = sorted({int(c) for d in channels.values() for c in d.get("chs", [])})
            strict = strict_background_mask(tttr, ~keep, channels=chs or None)
            self.selection[str(path)] = {
                "seconds": strict.seconds,
                "fraction": strict.fraction,
                "rate_khz": strict.rate_khz,
                "warning": strict.warning,
            }
            if not strict.warning:
                keep = strict.mask
            per = extract_irf_background(tttr, channels, mask=keep, baseline_quantile=q)
            if not strict.warning:
                # the rate: the kept photons in each gate over the kept time (rate-corrected),
                # not an inter-photon tail across the dropped stretches
                rout, micro = np.asarray(tttr.routing_channel), np.asarray(tttr.micro_times)
                for name, det in per.items():
                    info = channels[name]
                    n_kept = int(
                        np.sum(
                            keep
                            & channel_mask(rout, np.asarray(info.get("chs", []), dtype=int))
                            & micro_time_mask(micro, info.get("micro_time_ranges"))
                        )
                    )
                    det.background_khz = (
                        n_kept / max(strict.seconds, 1e-12) * strict.rate_scale / 1e3
                    )
            perm = extract_mle_irf_background(
                tttr,
                channels,
                micro_time_binning=int(self.micro_time_binning),
                mask=keep,
                baseline_quantile=q,
            )
            for name, det in per.items():
                slot = display.setdefault(
                    name,
                    {
                        "irf_raw": np.zeros_like(det.irf_raw),
                        "time_ns": det.time_ns,
                        "bg_sum": 0.0,
                        "bg_n": 0,
                        "n_bg": 0,
                        "n_burst": 0,
                    },
                )
                slot["irf_raw"] = slot["irf_raw"] + det.irf_raw
                if np.isfinite(det.background_khz):  # a file without an estimate does not count
                    slot["bg_sum"] += det.background_khz
                    slot["bg_n"] += 1
                slot["n_bg"] += det.n_background_photons
                slot["n_burst"] += det.n_burst_photons
            for name, pat in perm.items():
                mslot = mle.setdefault(
                    name,
                    {"irf": np.zeros_like(pat["irf"]), "bg": np.zeros_like(pat["bg"])},
                )
                mslot["irf"] = mslot["irf"] + pat["irf"]
                mslot["bg"] = mslot["bg"] + pat["bg"]

        # The IRF shown is the one sent to the MLE: the IRF Estimation tool's extraction from the
        # pooled non-burst prompt (VV + VH), on the binned axis; the prompt is its peak.
        binning = max(1, int(self.micro_time_binning))
        for name, slot in display.items():
            pattern = mle.get(name)
            if pattern is not None and np.sum(pattern["irf"]) > 0:
                half = pattern["irf"].size // 2
                irf = pattern["irf"][:half] + pattern["irf"][half:]
                irf = irf / irf.sum()
                step = (
                    float(slot["time_ns"][1] - slot["time_ns"][0])
                    if slot["time_ns"].size > 1
                    else 1.0
                )
                slot["time_ns"] = np.arange(half) * step * binning
                slot["irf"] = irf
                slot["prompt_ns"] = float(slot["time_ns"][int(np.argmax(irf))])
            else:
                slot["irf"] = np.zeros_like(slot["irf_raw"])
                slot["prompt_ns"] = 0.0
            slot["background_khz"] = slot["bg_sum"] / slot["bg_n"] if slot["bg_n"] else float("nan")

        if callable(cancel_check):
            cancel_check()
        self._display = display
        self._mle = mle
        self.notify("computed")

    # ── MLE handoff ────────────────────────────────────────────────────
    def mle_patterns(self) -> dict[str, dict[str, np.ndarray]]:
        """Return the vv_vh-stacked ``{detector: {"irf", "bg"}}`` patterns for the MLE."""
        return self._mle

    def has_results(self) -> bool:
        """Whether a computation has produced results."""
        return bool(self._display)

    # ── AutoForm accessors ─────────────────────────────────────────────
    def results_rows(self) -> list[dict]:
        """Per-detector summary rows (background kHz, prompt, photon counts)."""
        rows = []
        for name, slot in self._display.items():
            rows.append(
                {
                    "detector": name,
                    "background_khz": float(slot.get("background_khz", float("nan"))),
                    "prompt_ns": float(slot.get("prompt_ns", 0.0)),
                    "n_bg": int(slot.get("n_bg", 0)),
                    "n_burst": int(slot.get("n_burst", 0)),
                }
            )
        return rows

    def irf_series(self) -> list[dict]:
        """Per-detector normalised-IRF vs micro-time (ns) series for the plot."""
        series = []
        for i, (name, slot) in enumerate(self._display.items()):
            irf = np.asarray(slot.get("irf", []), dtype=float)
            if irf.sum() <= 0:
                continue
            series.append(
                {
                    "x": np.asarray(slot["time_ns"], dtype=float),
                    "y": irf,
                    "name": name,
                    "color": _COLORS[i % len(_COLORS)],
                    "width": 2,
                }
            )
        return series


__all__ = ["IrfBackgroundViewModel"]
