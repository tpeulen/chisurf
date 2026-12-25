"""Live lifetime and anisotropy histograms of a PIE run: proximity ratio and anisotropy against
the bursts' mean arrival time.

The run's burst analyzer (:mod:`.analyzer`) is built per detector: it cannot split a
polarisation-resolved detector into its parallel and perpendicular inputs, and tttrlib's
streaming analyzer takes its detectors once, before any photon. This is a second, small
``tttrlib.StreamingBurstAnalyzer`` on the same photons with the same burst search, laid out per
input, that adds per burst:

* ``<t> G (ns)`` -- the mean micro time of the donor's photons in the prompt window (and
  ``<t> R (ns)``, the acceptor's in the delayed window): the lifetime the burst shows, shifted
  by where the window starts; no IRF is needed. With a calibrated PhotonMLE the burst table
  carries fitted lifetimes too.
* ``r G`` / ``r R`` -- the steady-state anisotropy of a polarisation-resolved detector
  (``[parallel, perpendicular]`` per detector, as ChiSurf's channel definition orders a pair),
  with the setup's G factor and l1/l2.

and the 2-D histograms the Histogram dock offers beside the run's own: ``Proximity Ratio vs
<t> G (ns)``, ``r G vs <t> G (ns)``, ``r R vs <t> R (ns)``.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .setups import BURST_BLOCK_S, SLIDING_WINDOW, BurstParameters, unwrap

#: the span of the lifetime axis after a window's start (ns)
TAU_SPAN_NS = 12.0


def _pol(det: dict, setup: dict, key: str, default: float) -> float:
    return float((det or {}).get(key, setup.get(key, default)))


def lifetime_analyzer(
    setup: dict | None,
    preset: str,
    burst: BurstParameters,
    *,
    macro_clock_s: float,
    micro_res_s: float,
    donor: str,
    acceptor: str,
    prompt: str = "prompt",
    delay: str = "delayed",
):
    """The per-input analyzer for a PIE setup, or ``None`` when there is nothing to add
    (no windows, no donor in the prompt window, no micro-time resolution, no tttrlib)."""
    setup = unwrap(setup or {})
    detectors = setup.get("detectors") or {}
    windows = setup.get("windows") or {}
    if (
        preset not in ("pie",)
        or prompt not in windows
        or donor not in detectors
        or not micro_res_s > 0
    ):
        return None
    try:
        import tttrlib
    except Exception:  # noqa: BLE001 - no tttrlib: no lifetime histograms
        return None
    a = tttrlib.StreamingBurstAnalyzer(float(macro_clock_s), float(micro_res_s))
    colour = {donor: "G", acceptor: "R"}
    pairs: dict[str, tuple[str, str]] = {}
    for name, det in detectors.items():
        chs = [int(c) for c in (det or {}).get("chs") or []]
        if not chs:
            continue
        tag = colour.get(name, str(name).split("|", 1)[0])
        a.add_detector(tag, chs, [])
        if setup.get("polarization_resolved") and len(chs) == 2:
            a.add_detector(f"{tag}VV", [chs[0]], [])
            a.add_detector(f"{tag}VH", [chs[1]], [])
            pairs[tag] = (f"{tag}VV", f"{tag}VH")
    for wname, (lo, hi) in windows.items():
        a.add_window(str(wname), int(lo), int(hi))
    a.set_search(int(burst.min_photons), int(burst.window_photons), float(burst.window_time_s))
    if burst.algorithm != SLIDING_WINDOW:  # the same bursts as the run's analyzer
        a.set_block_search(burst.algorithm, burst.search_parameters(), *BURST_BLOCK_S)
    res_ns = float(micro_res_s) * 1e9
    hists: list[tuple] = []

    def tau_axis(window: str) -> tuple[float, float]:
        lo = float(windows[window][0]) * res_ns
        width = (float(windows[window][1]) - float(windows[window][0])) * res_ns
        return lo, lo + min(TAU_SPAN_NS, max(width, 1.0))

    a.add_mean_microtime("<t> G (ns)", f"{prompt} G")
    g_lo, g_hi = tau_axis(prompt)
    if acceptor in detectors:
        a.add_ratio("Proximity Ratio", [f"{prompt} R"], [f"{prompt} G", f"{prompt} R"], False)
        hists.append(("Proximity Ratio", 50, -0.1, 1.1, "<t> G (ns)", 50, g_lo, g_hi))
        if delay in windows:
            a.add_mean_microtime("<t> R (ns)", f"{delay} R")
    for tag, window in (("G", prompt), ("R", delay)):
        if tag in pairs and window in windows:
            par, perp = pairs[tag]
            det = detectors.get(donor if tag == "G" else acceptor) or {}
            a.add_anisotropy(
                f"r {tag}",
                f"{window} {par}",
                f"{window} {perp}",
                _pol(det, setup, "g_factor", 1.0),
                _pol(det, setup, "l1", 0.0),
                _pol(det, setup, "l2", 0.0),
                False,
            )
            if tag == "G" or acceptor in detectors and delay in windows:
                lo, hi = tau_axis(window)
                hists.append((f"r {tag}", 40, -0.2, 0.6, f"<t> {tag} (ns)", 50, lo, hi))
    for h in hists:
        a.add_histogram(
            h[0], int(h[1]), float(h[2]), float(h[3]), h[4], int(h[5]), float(h[6]), float(h[7])
        )
    return a if hists else None


class LiveLifetimes:
    """The second analyzer's state for a session: pushed beside the run's analyzer, its
    histograms added to the snapshot's."""

    def __init__(self, analyzer) -> None:
        self.analyzer = analyzer

    @classmethod
    def for_session(cls, experiment, info) -> LiveLifetimes | None:
        try:
            a = lifetime_analyzer(
                experiment.setup,
                experiment.preset,
                experiment.burst,
                macro_clock_s=info.macro_clock_s,
                micro_res_s=info.micro_res_s,
                donor=experiment.donor,
                acceptor=experiment.acceptor,
                prompt=experiment.prompt,
                delay=experiment.delay,
            )
        except Exception:  # noqa: BLE001 - a setup it cannot read adds no histograms
            return None
        return cls(a) if a is not None else None

    def push(self, macro, micro, channel) -> None:
        self.analyzer.push_np(macro, micro, np.asarray(channel).astype(np.int32))

    def histograms(self) -> dict[str, Any]:
        return dict(self.analyzer.histograms())


__all__ = ["LiveLifetimes", "TAU_SPAN_NS", "lifetime_analyzer"]
