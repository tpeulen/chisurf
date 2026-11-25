"""Watch a reference measurement while it runs: measure until its quality is good, stop it when
the sample is wrong.

A routine reference step (``gui/calibration_steps.json``) carries an ``until`` block::

    "until": {"every_s": 2, "min_s": 10, "max_s": 300,
              "done":  [{"metric": "irf_peak_counts", "min": 10000, "label": "Peak counts"}, ...],
              "abort": [{"metric": "fcs_n", "max": 20, "after_s": 6,
                         "message": "Too concentrated ... dilute about {dilute}x ..."}, ...],
              "timeout_message": "..."}

An abort rule may carry ``also`` (another ``{"metric", "min"|"max"}``): it stops only when both are
violated. The run goes on until every ``done`` criterion holds (and ``min_s`` has passed), and stops at
once when an ``abort`` criterion is violated -- the sample, not the instrument, is wrong: the user
reads what to do (dilute, fresh buffer, refocus) and measures again. ``max_s`` without the quality
is a failure too. The metrics come from the running session's snapshot and its per-channel decays;
nothing here drives hardware.

Metrics
-------
``elapsed_s``          seconds measured
``rate_khz``           the detectors' total count rate (kHz)
``irf_peak_counts``    the lowest peak (counts in the top bin) over the channels that see the
                       sample (at least 5 % of the brightest one's photons)
``decay_peak_counts``  the highest peak over those channels (a dye's decay: enough for its lifetime)
``irf_fwhm_ns``        the channels' mean FWHM (ns)
``irf_fwhm_spread``    the FWHM's relative change over the last three looks (stable: small)
``fcs_n``              molecules in the focus, 1 / G(0) of the donor's correlation (a
                       polarisation pair's cross-correlation where there is one: no afterpulsing)
``fcs_tau_d_ms``       its diffusion time (ms)
``fcs_tau_d_spread``   the diffusion time's relative spread over the last five looks
``dilute``             how many times to dilute to reach N = ``target_n`` (5)
"""

from __future__ import annotations

from typing import Any

import numpy as np

from . import measurements

TARGET_N = 5.0


def _spread(values: list[float], n: int) -> float | None:
    tail = [v for v in values[-n:] if v is not None and np.isfinite(v)]
    if len(tail) < n:
        return None
    mean = float(np.mean(tail))
    return float(np.std(tail) / mean) if mean > 0 else None


def donor_correlation(correlations: dict, colour: str = "G") -> dict:
    """The donor's correlation: its polarisation pair's cross-correlation if the setup has one,
    else the donor detector's autocorrelation, else all photons'."""
    for key, value in correlations.items():
        parts = [p.strip() for p in str(key).split("×")]
        if (len(parts) == 2 and parts[0] != parts[1]
                and all(p.startswith(colour) and len(p) > len(colour) for p in parts)):
            return value
    return correlations.get(colour) or correlations.get("all") or {}


class ReferenceWatch:
    """The running reference's look: its metrics, its progress, and whether it is done or must
    stop."""

    def __init__(self, step: dict, micro_res_ns: float, colour: str = "G") -> None:
        self.step = step
        self.until = dict(step.get("until") or {})
        self.micro_res_ns = float(micro_res_ns)
        self.colour = colour
        self.metrics: dict[str, Any] = {}
        self._history: dict[str, list] = {"irf_fwhm_ns": [], "fcs_tau_d_ms": []}
        self._last_look = -1e9   # measurement time (s) of the last look
        self.progress = 0.0
        self.state = "running"   # running | done | abort | timeout
        self.message = ""

    # -- metrics ------------------------------------------------------------------------------
    def measure(self, snap: dict, decays: dict, elapsed_s: float) -> dict:
        m: dict[str, Any] = {"elapsed_s": float(elapsed_s)}
        hists = {int(c): np.asarray(h, float) for c, h in (decays or {}).items()}
        lit = [h for h in hists.values() if h.sum() > 0]
        total = float(sum(h.sum() for h in lit))
        if lit:   # the detectors that see the sample: not an unused input's dark counts
            top = max(h.sum() for h in lit)
            lit = [h for h in lit if h.sum() >= 0.05 * top]
        m["rate_khz"] = total / elapsed_s / 1e3 if elapsed_s > 0 else 0.0
        if lit:
            m["irf_peak_counts"] = float(min(h.max() for h in lit))
            m["decay_peak_counts"] = float(max(h.max() for h in lit))
            widths = [measurements.irf_fwhm_ns(h, self.micro_res_ns)[0] for h in lit]
            widths = [w for w in widths if w]
            m["irf_fwhm_ns"] = float(np.mean(widths)) if widths else None
        corr = donor_correlation(snap.get("correlations") or {}, self.colour)
        tau = np.asarray(corr.get("tau_s", ()), float)
        g = np.asarray(corr.get("g", ()), float)
        if tau.size >= 5 and elapsed_s >= 2.0:
            from ..fcs import _amplitude, _estimate_diffusion_time_s

            amp = _amplitude(tau, g)
            m["fcs_n"] = 1.0 / amp if amp > 0 else None
            tau_d = _estimate_diffusion_time_s(tau, g)
            m["fcs_tau_d_ms"] = tau_d * 1e3 if tau_d else None
            if m["fcs_n"]:
                m["dilute"] = max(2, int(round(m["fcs_n"] / TARGET_N)))
        return m

    def look(self, snap: dict, decays: dict, elapsed_s: float) -> bool:
        """Update from the running session (at most every ``every_s``); True when the run must
        stop (done, abort or timeout)."""
        # looks are spaced in measured time, not wall time: a stalled or replayed stream adds
        # no copies of the same value (they would make a spread look stable)
        if self.state != "running" or elapsed_s - self._last_look < float(self.until.get("every_s", 2.0)):
            return False
        self._last_look = elapsed_s
        m = self.measure(snap, decays, elapsed_s)
        for key, hist in self._history.items():
            hist.append(m.get(key))
        m["irf_fwhm_spread"] = _spread(self._history["irf_fwhm_ns"], 3)
        m["fcs_tau_d_spread"] = _spread(self._history["fcs_tau_d_ms"], 5)
        self.metrics = m
        for rule in self.until.get("abort") or []:
            if elapsed_s < float(rule.get("after_s", 0.0)):
                continue
            also = rule.get("also")   # a second condition that must hold too
            if self._violated(rule, m.get(rule["metric"])) and (
                    also is None or self._violated(also, m.get(also["metric"]))):
                self.state, self.message = "abort", self._text(rule.get("message", ""), m)
                return True
        fractions = [self._fraction(rule, m.get(rule["metric"])) for rule in self.until.get("done") or []]
        min_s = float(self.until.get("min_s", 0.0))
        fractions.append(min(1.0, elapsed_s / min_s) if min_s > 0 else 1.0)
        # the bar: the criteria's mean (it moves as each one improves); done: every one met
        self.progress = float(np.mean(fractions)) if min(fractions) < 1.0 else 1.0
        if self.progress >= 1.0:
            self.state = "done"
            return True
        max_s = float(self.until.get("max_s", 0.0))
        if max_s and elapsed_s >= max_s:
            missing = [r.get("label", r["metric"]) for r, f in
                       zip(self.until.get("done") or [], fractions) if f < 1.0]
            self.state = "timeout"
            self.message = self._text(self.until.get("timeout_message", "Quality not reached: {missing}"),
                                      {**m, "missing": ", ".join(missing)})
            return True
        return False

    def lines(self) -> list[tuple[str, bool]]:
        """What the user reads while it runs: each quality criterion, met or not."""
        out = []
        for rule in self.until.get("done") or []:
            value = self.metrics.get(rule["metric"])
            scale, unit = (100.0, " %") if rule.get("percent") else (1.0, "")
            shown = ("—" if value is None else f"{value:,.0f}" if value >= 1000 and not unit
                     else f"{value * scale:.3g}{unit}")
            goal = (f"≥ {rule['min'] * scale:g}{unit}" if "min" in rule
                    else f"≤ {rule['max'] * scale:g}{unit}")
            out.append((f"{rule.get('label', rule['metric'])}: {shown} ({goal})",
                        self._fraction(rule, value) >= 1.0))
        return out

    # -- rules --------------------------------------------------------------------------------
    @staticmethod
    def _violated(rule: dict, value) -> bool:
        if value is None:
            return False
        return ("max" in rule and value > float(rule["max"])) or ("min" in rule and value < float(rule["min"]))

    @staticmethod
    def _fraction(rule: dict, value) -> float:
        if value is None:
            return 0.0
        if "min" in rule:
            return float(min(1.0, max(0.0, value / float(rule["min"])))) if rule["min"] else 1.0
        limit = float(rule["max"])
        return 1.0 if value <= limit else float(max(0.0, min(0.99, limit / value)))

    @staticmethod
    def _text(template: str, m: dict) -> str:
        values = {k: (f"{v:.3g}" if isinstance(v, float) else v) for k, v in m.items() if v is not None}
        try:
            return str(template).format(**values)
        except (KeyError, IndexError, ValueError):
            return str(template)


__all__ = ["ReferenceWatch", "TARGET_N", "donor_correlation"]
