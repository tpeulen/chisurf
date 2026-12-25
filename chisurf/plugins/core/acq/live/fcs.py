"""FCS acquisition: a point measurement whose live analysis is the correlation curve.

:class:`LiveFcs` feeds every photon to tttrlib's online multi-tau correlator
(``tttrlib.StreamingCorrelator``, A/B-tested against the batch correlator) and keeps the count
rate, so the curve and its amplitude build up during the run without re-reading photons.
:func:`fcs_qc` judges the measurement with the checks that apply to FCS (count-rate stability,
molecular brightness, molecules in focus, afterpulsing and detector saturation), in the traffic
lights the smFRET quality panel uses. :class:`FcsRecordSession` records the run as a photons
dataset; there is no burst run.

The simulated FCS sample is one freely diffusing species in the green channel (:func:`fcs_realism`
keeps the instrument's imperfections -- IRF, background, afterpulsing, dead time, drift -- and
drops the smFRET sample's extra populations and photophysics, so the answer is known):
:func:`fcs_truth` gives the diffusion time and the number of molecules in the focus from the
simulator's own focus and box.
"""

from __future__ import annotations

import logging
import math
from dataclasses import replace
from typing import Any

import numpy as np
import tttrlib

from .realism import Realism
from .session import RecordSession

_log = logging.getLogger(__name__)

__all__ = ["FcsRecordSession", "LiveFcs", "fcs_qc", "fcs_realism", "fcs_truth", "population_for"]

#: The simulator's box (an ellipsoid of these semi-axes, um): the population is the expected
#: number of molecules in it (tttrlib SimEngine's open volume).
BOX_XY_UM, BOX_Z_UM = 2.0, 4.0


def fcs_realism(realism: Realism, diffusion_um2_per_s: float) -> Realism:
    """An FCS sample under *realism*'s instrument: one diffusing species, no FRET extras."""
    return replace(
        realism,
        donor_only_fraction=0.0,
        acceptor_only_fraction=0.0,
        aggregate_fraction=0.0,
        brightness_cv=0.0,
        acceptor_bleach_per_ms=0.0,
        donor_bleach_per_ms=0.0,
        acceptor_blink_per_ms=0.0,
        diffusion_um2_per_s=float(diffusion_um2_per_s),
    )


def _v_eff_um3(realism: Realism) -> float:
    w0, z0 = realism.focus_w0_um, realism.focus_z0_um
    return math.pi**1.5 * w0 * w0 * z0


def _v_box_um3() -> float:
    return 4.0 / 3.0 * math.pi * BOX_XY_UM * BOX_XY_UM * BOX_Z_UM


def population_for(n_in_focus: float, realism: Realism) -> float:
    """The simulator's population (molecules per box) that puts *n_in_focus* in the focus."""
    return float(n_in_focus) * _v_box_um3() / _v_eff_um3(realism)


def fcs_truth(realism: Realism, population: float) -> dict:
    """What an FCS fit of the simulated sample must recover.

    Returns
    -------
    dict
        ``tau_d_s`` (w0^2 / 4D), ``n`` (molecules in the 3-D Gaussian focus),
        ``d_um2_per_s``, ``w0_um``, ``z0_um``.
    """
    w0 = realism.focus_w0_um
    d = realism.diffusion_um2_per_s
    return {
        "tau_d_s": w0 * w0 / (4.0 * d),
        "n": float(population) * _v_eff_um3(realism) / _v_box_um3(),
        "d_um2_per_s": d,
        "w0_um": w0,
        "z0_um": realism.focus_z0_um,
    }


class LiveFcs:
    """The live analysis of an FCS run: the correlation curve, multi-channel correlations,
    fluorescence decays, and the count rate.

    Parameters
    ----------
    macro_clock_s : float
        Duration of one macro-time tick.
    channels : sequence of int, optional
        Routing channels correlated (all when ``None``).
    correlate : bool
        False: count only (photons, rate, the run's span) -- the FCS session takes its curves
        from the setup's :class:`LiveCorrelations`, which computes the same ones (and the
        polarisation pairs' crosses); correlating twice cost a whole core at 220 kHz on the
        instrument PC and the acquisition fell behind real time.
    """

    def __init__(
        self,
        macro_clock_s: float,
        channels=None,
        *,
        n_bins: int = 8,
        n_casc: int = 25,
        n_micro: int = 4096,
        correlate: bool = True,
    ):
        self.correlate = bool(correlate)
        self.macro_clock_s = float(macro_clock_s)
        self.channels = None if channels is None else np.asarray(list(channels), np.int64)
        self._n_bins, self._n_casc = int(n_bins), int(n_casc)
        self.n_micro = int(n_micro)
        self.clear()

    def clear(self) -> None:
        self.correlator = tttrlib.StreamingCorrelator(self._n_bins, self._n_casc, 1.0)
        self._correlators: dict[str, tttrlib.StreamingCorrelator] = (
            {
                "all": self.correlator,
                "ch0": tttrlib.StreamingCorrelator(self._n_bins, self._n_casc, 1.0),
                "ch1": tttrlib.StreamingCorrelator(self._n_bins, self._n_casc, 1.0),
                "cross_01": tttrlib.StreamingCorrelator(self._n_bins, self._n_casc, 1.0),
            }
            if self.correlate
            else {}
        )
        self.photons = 0
        self.channel_photons: dict[str, int] = {"all": 0, "ch0": 0, "ch1": 0}
        self.decays: dict[str, np.ndarray] = {}
        self._first: int | None = None
        self._last: int | None = None

    def push_np(self, macro, micro=None, channel=None) -> None:
        macro = np.asarray(macro, dtype=np.uint64)
        if macro.size == 0:
            return

        mask: np.ndarray | slice
        if self.channels is not None and channel is not None:
            mask = np.isin(np.asarray(channel, np.int64), self.channels)
            macro_sel = macro[mask]
        else:
            macro_sel = macro
            mask = slice(None)

        if macro_sel.size > 0:
            if self.correlate:
                self._correlators["all"].push_np(macro_sel)
            self.photons += int(macro_sel.size)
            self.channel_photons["all"] += int(macro_sel.size)
            if self._first is None:
                self._first = int(macro_sel[0])
            self._last = int(macro_sel[-1])

        # Push channel-specific and cross correlations if channel is provided
        if channel is not None and self.correlate:
            ch_arr = np.asarray(channel, dtype=np.int32)
            sel0 = ch_arr == 0
            sel1 = ch_arr == 1
            if np.any(sel0):
                m0 = macro[sel0]
                self._correlators["ch0"].push_np(m0)
                self.channel_photons["ch0"] = self.channel_photons.get("ch0", 0) + int(m0.size)
            if np.any(sel1):
                m1 = macro[sel1]
                self._correlators["ch1"].push_np(m1)
                self.channel_photons["ch1"] = self.channel_photons.get("ch1", 0) + int(m1.size)
            if np.any(sel0 | sel1):
                # Cross correlation: channel 0 and channel 1
                sel_both = sel0 | sel1
                m_both = macro[sel_both]
                c_both = ch_arr[sel_both]
                self._correlators["cross_01"].push_np(m_both, channels=c_both)

        # Accumulate micro-time decays per channel for fluorescence decay display
        if micro is not None and channel is not None:
            mic_arr = np.asarray(micro, dtype=np.int64)
            ch_arr = np.asarray(channel, dtype=np.int32)
            for ch in np.unique(ch_arr):
                sel = ch_arr == ch
                mic = mic_arr[sel]
                valid = (mic >= 0) & (mic < self.n_micro)
                if np.any(valid):
                    counts = np.bincount(mic[valid], minlength=self.n_micro)[: self.n_micro].astype(
                        np.uint64
                    )
                    ch_key = str(int(ch))
                    if ch_key not in self.decays:
                        self.decays[ch_key] = np.zeros(self.n_micro, dtype=np.uint64)
                    self.decays[ch_key] += counts
        elif micro is not None:
            mic_arr = np.asarray(micro, dtype=np.int64)
            valid = (mic_arr >= 0) & (mic_arr < self.n_micro)
            if np.any(valid):
                counts = np.bincount(mic_arr[valid], minlength=self.n_micro)[: self.n_micro].astype(
                    np.uint64
                )
                if "0" not in self.decays:
                    self.decays["0"] = np.zeros(self.n_micro, dtype=np.uint64)
                self.decays["0"] += counts

    def flush(self) -> None:
        for c in self._correlators.values():
            c.flush()

    def with_correlations(self, snap: dict, correlations: dict) -> dict:
        """*snap* (a ``correlate=False`` snapshot) with the curves of *correlations* (the
        setup's): ``all`` as the run's curve, and N, brightness and tauD from it."""
        snap = dict(snap)
        whole = correlations.get("all") or {}
        tau = np.asarray(whole.get("tau_s", ()), float)
        g = np.asarray(whole.get("g", ()), float)
        rate = float(snap.get("count_rate_hz", 0.0))
        amp = _amplitude(tau, g) if tau.size else 0.0
        n_focus = 1.0 / amp if amp > 0 else float("nan")
        tau_d_s = _estimate_diffusion_time_s(tau, g) if tau.size else None
        snap.update(
            {
                "correlation": {"tau_s": tau, "g": g},
                "correlations": dict(correlations),
                "n_focus": float(n_focus),
                "brightness_hz": float(rate / n_focus)
                if np.isfinite(n_focus) and n_focus > 0
                else 0.0,
                "diffusion_time_s": tau_d_s,
                "tau_d_s": tau_d_s,
            }
        )
        return snap

    def table(self) -> dict:
        return {}

    def _extract_curve(self, sc: tttrlib.StreamingCorrelator) -> tuple[np.ndarray, np.ndarray]:
        tau = np.asarray(sc.get_x_axis(), dtype=float) * self.macro_clock_s
        g = np.asarray(sc.get_correlation_normalized(), dtype=float)
        n = min(tau.size, g.size)
        tau, g = tau[:n], g[:n]
        keep = (tau > 0) & np.isfinite(g)
        if self._first is not None and self._last is not None:
            # The correlation window is bounded by the acquisition itself: a lag longer
            # than the measurement has no (or a handful of) photon pairs, so its G(tau)
            # is not a valid correlation. The window grows with the running acquisition.
            keep &= tau <= (self._last - self._first) * self.macro_clock_s
        return tau[keep], g[keep] - 1.0

    def snapshot(self) -> dict[str, Any]:
        """``tau_s``, ``g`` (G(tau) - 1, normalised), count rate, the amplitude's N, decays."""
        elapsed = (
            (self._last - self._first) * self.macro_clock_s
            if self._first is not None and self._last is not None
            else 0.0
        )
        rate = self.photons / elapsed if elapsed > 0 else 0.0
        if not self.correlate:  # the curves come from the setup's correlations
            return {
                "photons": self.photons,
                "bursts": 0,
                "elapsed_s": float(elapsed),
                "background_cps": {},
                "histograms": {},
                "decays": {k: v.copy() for k, v in self.decays.items()},
                "correlation": {"tau_s": np.zeros(0), "g": np.zeros(0)},
                "correlations": {},
                "count_rate_hz": float(rate),
                "n_focus": float("nan"),
                "brightness_hz": 0.0,
                "diffusion_time_s": None,
                "tau_d_s": None,
            }
        tau, g = self._extract_curve(self.correlator)
        amp = _amplitude(tau, g)
        n_focus = 1.0 / amp if amp > 0 else float("nan")

        correlations = {}
        for key, sc in self._correlators.items():
            ctau, cg = self._extract_curve(sc)
            if key == "ch0":
                ch_rate = self.channel_photons.get("ch0", 0) / elapsed if elapsed > 0 else 0.0
            elif key == "ch1":
                ch_rate = self.channel_photons.get("ch1", 0) / elapsed if elapsed > 0 else 0.0
            elif key == "cross_01":
                r0 = self.channel_photons.get("ch0", 0) / elapsed if elapsed > 0 else 0.0
                r1 = self.channel_photons.get("ch1", 0) / elapsed if elapsed > 0 else 0.0
                ch_rate = math.sqrt(r0 * r1) if (r0 > 0 and r1 > 0) else 0.0
            else:
                ch_rate = rate
            correlations[key] = {
                "tau_s": ctau,
                "g": cg,
                "count_rate_hz": float(ch_rate),
                "photons": self.channel_photons.get(key, self.photons),
            }

        tau_d_s = _estimate_diffusion_time_s(tau, g)
        return {
            "photons": self.photons,
            "bursts": 0,
            "elapsed_s": float(elapsed),
            "background_cps": {},
            "histograms": {},
            "decays": {k: v.copy() for k, v in self.decays.items()},
            "correlation": {"tau_s": tau, "g": g},
            "correlations": correlations,
            "count_rate_hz": float(rate),
            "n_focus": float(n_focus),
            "brightness_hz": float(rate / n_focus) if np.isfinite(n_focus) and n_focus > 0 else 0.0,
            "diffusion_time_s": tau_d_s,
            "tau_d_s": tau_d_s,
        }


class LiveCorrelations:
    """The correlations a setup defines, built up live: every detector of the setup (its inputs
    together), the cross-correlation of two detectors, and -- per polarisation pair -- the cross-
    correlation of its two inputs (an autocorrelation free of the detectors' afterpulsing).

    Keys: ``all``, the detector colours (``G``, ``R``), ``G × R``, ``GVV × GVH`` ...; each value
    as :meth:`LiveFcs.snapshot` gives them (``tau_s``, ``g`` = G(tau) - 1, count rate, photons).
    """

    def __init__(
        self,
        macro_clock_s: float,
        setup: dict | None,
        *,
        n_bins: int = 8,
        n_casc: int = 25,
        combinations: str = "setup",
        max_lag_fraction: float = 0.1,
        min_lag_s: float = 0.0,
        only=None,
    ):
        from .setups import channel_names, unwrap

        self.macro_clock_s = float(macro_clock_s)
        #: the correlator's first lag: macro times are coarsened by this many ticks before they
        #: go in (cascades taken off so the longest lag stays). Below the photons' mean spacing
        #: every cascade costs a step per photon: starting at 1 us instead of a 40 ns tick makes
        #: a curve ~3x cheaper -- and below ~1 us a detector's own curve is dead time and
        #: afterpulsing anyway
        self._coarse = max(1, int(round(float(min_lag_s) / self.macro_clock_s))) if min_lag_s else 1
        self._tick_s = self.macro_clock_s * self._coarse
        n_casc = max(5, int(n_casc) - int(round(np.log2(self._coarse))))
        self._n_bins, self._n_casc = int(n_bins), int(n_casc)
        #: the longest lag shown, as a fraction of the run so far: at a lag near the run's
        #: length there are almost no photon pairs left and G(tau) turns up (a known artefact);
        #: a tenth of the run is the usual limit
        self.max_lag_fraction = float(max_lag_fraction)
        setup = unwrap(setup or {})
        names = channel_names(setup)
        dets = [
            (str(n).split("|", 1)[0] or str(n), [int(c) for c in (d or {}).get("chs") or []])
            for n, d in (setup.get("detectors") or {}).items()
        ]
        #: key -> (channels of A, channels of B or None for an autocorrelation)
        self.defs: dict[str, tuple[list[int], list[int] | None]] = {"all": ([], None)}
        for colour, chs in dets:
            if chs:
                self.defs[colour] = (chs, None)
        if len(dets) >= 2 and dets[0][1] and dets[1][1]:
            self.defs[f"{dets[0][0]} × {dets[1][0]}"] = (dets[0][1], dets[1][1])
        for colour, chs in dets:
            if len(chs) == 2:
                a, b = chs
                self.defs[f"{names.get(a, a)} × {names.get(b, b)}"] = ([a], [b])
        if combinations == "all":  # every input alone and every pair of inputs
            inputs = sorted({c for _, chs in dets for c in chs})
            label = {c: f"{names.get(c, c)} ({c + 1})" for c in inputs}
            for c in inputs:
                self.defs.setdefault(label[c], ([c], None))
            have = {
                frozenset((x[0], y[0]))
                for x, y in self.defs.values()
                if y is not None and len(x) == len(y) == 1
            }  # the polarisation pairs already
            for i, a in enumerate(inputs):
                for b in inputs[i + 1 :]:
                    if frozenset((a, b)) not in have:
                        self.defs.setdefault(f"{label[a]} × {label[b]}", ([a], [b]))
        if only:  # the user's pick (Settings: Correlation), out of every combination
            picked = {k: v for k, v in self.defs.items() if k in set(only)}
            self.defs = picked or {"all": self.defs["all"]}
        self.clear()

    def clear(self) -> None:
        self._corr = {
            k: tttrlib.StreamingCorrelator(self._n_bins, self._n_casc, 1.0) for k in self.defs
        }
        self.photons = {k: 0 for k in self.defs}
        self._first: int | None = None
        self._last: int | None = None

    def push_np(self, macro, channel, weight: float = 1.0) -> None:
        """Add a batch; *weight*: how many photons each stands for (a randomly thinned batch:
        the normalised curves are unchanged, the count rates are scaled back)."""
        macro = np.asarray(macro, dtype=np.uint64)
        if macro.size == 0:
            return
        if self._coarse > 1:
            macro = macro // np.uint64(self._coarse)
        ch = np.asarray(channel)
        if self._first is None:
            self._first = int(macro[0])
        self._last = int(macro[-1])
        # channel lookup tables, not np.isin: a table lookup per photon instead of a sort per
        # curve -- this part holds the GIL (the window's thread waits on it), tttrlib does not
        top = int(ch.max()) + 1 if ch.size else 1
        index = np.clip(ch, 0, None)
        for key, (a, b) in self.defs.items():
            if key == "all":
                sel, in_a = None, None
            else:
                in_a = self._lut(a, top)[index]
                sel = in_a | self._lut(b, top)[index] if b else in_a
                if not sel.any():
                    continue
            m = macro if sel is None else macro[sel]
            self.photons[key] += int(round(m.size * weight))
            if b is None:
                self._corr[key].push_np(m)
            else:
                assert in_a is not None  # only "all" selects nothing, and it has no second set
                self._corr[key].push_np(m, channels=np.where(in_a[sel], 0, 1).astype(np.int32))

    def _lut(self, channels, top: int) -> np.ndarray:
        """*channels* as a lookup table over routing channels 0..top-1, kept between batches."""
        key = tuple(int(c) for c in channels)
        luts = self.__dict__.setdefault("_luts", {})
        lut = luts.get(key)
        if lut is None or len(lut) < top:
            lut = np.zeros(max(top, max(key, default=-1) + 1, 1), bool)
            lut[[c for c in key if c >= 0]] = True
            luts[key] = lut
        return lut

    def flush(self) -> None:
        for c in self._corr.values():
            c.flush()

    def snapshot(self) -> dict[str, dict]:
        span = (
            (self._last - self._first) * self._tick_s
            if self._first is not None and self._last is not None
            else 0.0
        )
        out = {}
        for key, sc in self._corr.items():
            tau = np.asarray(sc.get_x_axis(), dtype=float) * self._tick_s
            g = np.asarray(sc.get_correlation_normalized(), dtype=float)
            n = min(tau.size, g.size)
            tau, g = tau[:n], g[:n]
            limit = span * self.max_lag_fraction if self.max_lag_fraction > 0 else span
            keep = (tau > 0) & np.isfinite(g) & (tau <= limit if span > 0 else True)
            out[key] = {
                "tau_s": tau[keep],
                "g": g[keep] - 1.0,
                "count_rate_hz": self.photons[key] / span if span > 0 else 0.0,
                "photons": self.photons[key],
            }
        return out


def _estimate_diffusion_time_s(tau, g) -> float | None:
    """Estimate empirical diffusion time tau_D (s) as lag where G(tau)-1 decays to half of plateau."""
    tau = np.asarray(tau, dtype=float)
    g = np.asarray(g, dtype=float)
    sel = (tau >= 1e-5) & (tau <= 5e-5) & np.isfinite(g)
    amp = (
        float(np.nanmedian(g[sel]))
        if sel.any()
        else (float(np.nanmax(g[tau > 0])) if (tau > 0).any() else 0.0)
    )
    if amp <= 0:
        return None
    half = amp / 2.0
    post = (tau >= 1e-5) & np.isfinite(g)
    if not post.any():
        return None
    post_tau, post_g = tau[post], g[post]
    idx = np.where(post_g <= half)[0]
    if len(idx) > 0:
        i = idx[0]
        if i == 0:
            return float(post_tau[0])
        t0, t1 = float(post_tau[i - 1]), float(post_tau[i])
        g0, g1 = float(post_g[i - 1]), float(post_g[i])
        if g1 != g0:
            return float(t0 + (half - g0) / (g1 - g0) * (t1 - t0))
        return float(t0)
    return None


def _amplitude(tau: np.ndarray, g: np.ndarray) -> float:
    """G(0)-1 read on the plateau between 10 us and 50 us (past afterpulsing, before diffusion)."""
    sel = (tau >= 1e-5) & (tau <= 5e-5) & np.isfinite(g)
    if not sel.any():
        sel = np.isfinite(g) & (tau > 0)
        if not sel.any():
            return 0.0
        return float(np.nanmax(g[sel]))
    return float(np.nanmedian(g[sel]))


def _light(value: float, ok, warn) -> str:
    lo_ok, hi_ok = ok
    lo_w, hi_w = warn
    if lo_ok <= value <= hi_ok:
        return "green"
    if lo_w <= value <= hi_w:
        return "amber"
    return "red"


def fcs_qc(snap: dict, trace: tuple[np.ndarray, np.ndarray] | None = None) -> dict:
    """The FCS quality verdict: the checks that apply to a correlation measurement.

    Returns
    -------
    dict
        As the smFRET verdict: ``ready``, ``level`` (worst light), ``checks`` (``name``, ``level``,
        ``value``, ``detail``), ``metrics``.
    """
    elapsed = float(snap.get("elapsed_s", 0.0))
    if elapsed < 2.0 or snap.get("photons", 0) < 2000:
        return {"ready": False, "level": "grey", "checks": [], "metrics": {},
                "why": "collecting (needs 2 s and 2000 photons)"}  # fmt: skip
    checks = []
    rate = float(snap.get("count_rate_hz", 0.0))
    n_focus = float(snap.get("n_focus", float("nan")))
    bright = float(snap.get("brightness_hz", 0.0))
    if trace is not None and len(trace[1]) >= 3:
        series = np.asarray(trace[1][:-1], dtype=float)  # the last second is partial
        cv = float(np.std(series) / np.mean(series)) if np.mean(series) > 0 else 1.0
        checks.append({"name": "count-rate stability", "light": _light(cv, (0, 0.1), (0, 0.25)),
                       "value": f"{100 * cv:.0f} % CV",
                       "detail": "Drift or spikes distort the curve: check focus, evaporation, "
                                 "aggregates."})  # fmt: skip
    checks.append({"name": "molecules in focus", "light": _light(n_focus, (0.5, 50), (0.1, 200)),
                   "value": f"N ≈ {n_focus:.2g}" if np.isfinite(n_focus) else "N ?",
                   "detail": "FCS works best with 0.5-50 molecules in the focus: dilute or "
                             "concentrate the sample."})  # fmt: skip
    checks.append({"name": "brightness", "light": _light(bright, (5e3, 1e7), (1e3, 1e8)),
                   "value": f"{bright / 1e3:.1f} kHz per molecule",
                   "detail": "Dim molecules give a noisy curve: raise the laser power within "
                             "the saturation limit."})  # fmt: skip
    checks.append({"name": "detector saturation", "light": _light(rate, (0, 1e6), (0, 3e6)),
                   "value": f"{rate / 1e3:.0f} kHz",
                   "detail": "Above ~1 MHz dead time flattens the count rate: lower the power "
                             "or the concentration."})  # fmt: skip
    corr = snap.get("correlation") or {}
    tau, g = np.asarray(corr.get("tau_s", ())), np.asarray(corr.get("g", ()))
    early = (tau > 0) & (tau < 2e-6) & np.isfinite(g)
    plateau = _amplitude(tau, g)
    if early.any() and plateau > 0:
        excess = float(np.nanmedian(g[early]) / plateau - 1.0)
        checks.append({"name": "afterpulsing", "light": _light(excess, (-1, 0.2), (-1, 1.0)),
                       "value": f"{100 * excess:+.0f} % below 2 µs",
                       "detail": "Afterpulses raise the curve below a few µs: correlate two "
                                 "detectors (cross-correlation) or ignore those lags."})  # fmt: skip
    for check in checks:  # what to do, for the lights that ask for something (the panel's tooltip)
        check["action"] = check["detail"] if check["light"] in ("amber", "red") else ""
    order = {"green": 0, "amber": 1, "red": 2}
    level = max((c["light"] for c in checks), key=lambda v: order[v], default="grey")
    return {
        "ready": True,
        "level": level,
        "checks": checks,
        "metrics": {"count_rate_hz": rate, "n_focus": n_focus, "brightness_hz": bright},
    }


class FcsRecordSession(RecordSession):
    """A recording whose live analysis is :class:`LiveFcs`; it becomes a photons dataset."""

    dataset_kind = "photons"

    def __init__(
        self, source, experiment=None, *, channels=None, truth: dict | None = None, **kwargs
    ):
        self._channels = channels
        #: the simulated sample's known answer (``fcs_truth``), kept with the recording
        self.truth = dict(truth or {})
        #: test mode's integration time: the last completed interval's correlation is shown
        #: while the next one builds (:attr:`decay_window_s` > 0), as SymPhoTime's test does
        self._held: dict | None = None
        self._interval_start: int | None = None
        super().__init__(source, experiment, **kwargs)

    def _make_analyzer(self):
        # counting only: the curves are the setup's live correlations (_correlate), one set
        return LiveFcs(self.source.info.macro_clock_s, self._channels, correlate=False)

    def _push(self, batch) -> None:
        photons = batch.photons()
        self._next_interval(photons.macro)
        self.analyzer.push_np(photons.macro, photons.micro, photons.channel)
        self._count_channel_decays(photons.channel, photons.micro, photons.macro)
        self._correlate(photons.macro, photons.channel)
        if self.trace is not None:
            self.trace.push(photons.macro, photons.micro, photons.channel)
        self._count_seconds(photons.macro, self.source.info.macro_clock_s)

    def _next_interval(self, macro) -> None:
        """Test mode: at the end of each integration time keep the interval's correlation for
        the view and start the next one from nothing."""
        window = float(getattr(self, "decay_window_s", 0.0) or 0.0)
        if window <= 0 or not len(macro):
            self._held, self._interval_start = None, None
            return
        first, last = int(macro[0]), int(macro[-1])
        if self._interval_start is None:
            self._interval_start = first
        elif (last - self._interval_start) * self.source.info.macro_clock_s >= window:
            self.analyzer.flush()
            self._held = self.analyzer.snapshot()
            self.analyzer.clear()
            self._interval_start = first

    def analysis_snapshot(self) -> dict:
        if self._held is not None and float(getattr(self, "decay_window_s", 0.0) or 0.0):
            return self.analyzer.with_correlations(dict(self._held), self._correlation_snapshot())
        return self.analyzer.with_correlations(
            self.analyzer.snapshot(), self._correlation_snapshot()
        )

    def table(self) -> dict:
        return {}

    def _update_qc(self, table: dict | None = None) -> None:
        with self._lock:
            snap = self.analyzer.with_correlations(
                self.analyzer.snapshot(), self._correlation_snapshot()
            )
            trace = self.trace_1s()
        try:
            qc = fcs_qc(snap, trace)
        except Exception as exc:  # noqa: BLE001 - no verdict is shown as such, the run goes on
            _log.exception("FCS quality check failed")
            qc = {"ready": False, "level": "grey", "checks": [], "metrics": {}, "why": str(exc)}
        with self._lock:
            self.qc = qc

    def register(self):
        """The recording into the workspace (a photons dataset, no burst run); the sample's truth
        and the verdict are kept with it."""
        self._dataset_done.wait()  # built in the background at stop
        if self._dataset is not None:
            meta = getattr(self._dataset, "meta_data", None)
            if isinstance(meta, dict):
                if self.truth:
                    meta["simulated_truth"] = dict(self.truth)
                if self.result is not None and self.result.qc:
                    from .session import quality_record

                    meta["acquisition_quality"] = quality_record(self.result.qc)
        return super().register()
