"""Watch a reference measurement while it runs: measure until its quality is good, stop it when
the sample is wrong.

A routine reference step (``gui/calibration_steps.json``) carries an ``until`` block::

    "until": {"every_s": 2, "min_s": 10, "max_s": 300,
              "done":  [{"metric": "irf_peak_counts", "min": 10000, "label": "Peak counts"}, ...],
              "warn":  [{"metric": "fcs_n", "yellow": {"max": 12}, "red": {"max": 20},
                         "after_s": 6, "message": "Too concentrated ... dilute {dilute}x ..."}, ...],
              "timeout_message": "..."}

A ``warn`` rule is a light -- green, yellow, red -- with what to do; it never stops the run
(the user decides, and there will always be a burst or two). ``when``: conditions
(``{"metric", "min"|"max"}``) that must all hold for the rule to apply -- "too concentrated" only
where the light is dye (a molecule's brightness and a signal above the buffer), never on an
empty coverslip, whose flat light has no correlation and reads as countless molecules. The run
is done when every ``done`` criterion holds, ``min_s`` passed and no light is red; ``max_s``
without that is a timeout (its message, and the red lights'). Nothing here drives hardware.

The dye's metrics are its colour's (``colour``: ``G`` the green dye, ``R`` the red one): that
colour's detectors, and its correlation -- the cross-correlation of its two detectors
(parallel x perpendicular), free of afterpulsing.

Metrics
-------
``elapsed_s``          seconds measured
``rate_khz``           the total count rate (kHz) -- of the colour's detectors with ``colour``
``bursts``             bursts the live analysis found (its burst search: a constant bright light
                       such as water's scatter passes it all the time -- use ``burst_ms``)
``burst_ms``           milliseconds of the last second whose photons stand above the steady rate
                       by more than counting noise allows (> mean + 6 sqrt(mean) + 3): a dye
                       molecule crossing the focus; scatter and dark counts, however bright, have
                       none
``irf_peak_counts``    the lowest IRF peak above its dark-count offset, over every used detector
                       and PIE window (:func:`..live_steps.irf_shapes`)
``irf_missing``        used detectors with no IRF in any window
``irf_side_peak``      the largest side peak over the IRFs (fraction of their peak)
``irf_shape_dev``      the largest shape difference from the reference IRF (0 same, 1 disjoint)
``decay_peak_counts``  the highest peak over those channels (a dye's decay: enough for its lifetime)
``irf_fwhm_ns``        the IRFs' mean FWHM (ns)
``irf_fwhm_spread``    the largest relative change of an IRF's FWHM over the last three looks
``signal_khz``         the total rate above the buffer's (the Buffer reference, when measured)
``fcs_n``              molecules in the focus, 1 / G(0) of the donor's correlation corrected for
                       the background's share, (signal / total)^2 (a
                       polarisation pair's cross-correlation where there is one: no afterpulsing)
``fcs_tau_d_ms``       its diffusion time (ms)
``fcs_tau_d_spread``   the diffusion time's relative spread over the last five looks
``cpm_khz``            brightness per molecule (kHz): signal / N; dye is a few to tens of kHz, light
                       that does not fluctuate (reflection, buffer, dark counts) is ~0
``dilute``             how many times to dilute to reach N = ``target_n`` (5)
``power_uw``           the excitation power the reference ran at (calibrated; set by the caller)
``cpm_per_uw``         brightness per uW of it: what compares across days (brightness scales
                       with power -- linearly below saturation)
``g_factor``           the colour's polarisation pair: parallel / perpendicular photons -- the
                       G factor for a fast-rotating dye (r = 0; Rh110, Alexa 647 in water)

A step's ``show`` names the metrics the popup lists live (:meth:`ReferenceWatch.shown`).
"""

from __future__ import annotations

from typing import Any

import numpy as np

TARGET_N = 5.0


def _spread(values: list[float], n: int) -> float | None:
    tail = [v for v in values[-n:] if v is not None and np.isfinite(v)]
    if len(tail) < n:
        return None
    mean = float(np.mean(tail))
    return float(np.std(tail) / mean) if mean > 0 else None


def burst_bins(trace: dict | None, sigmas: float = 6.0) -> float | None:
    """Bins of the live trace (1 ms) with significantly more photons than the window's steady
    rate: bursts relative to the light's own level, not an absolute count."""
    streams = (trace or {}).get("streams") or []
    if not streams:
        return None
    total = np.sum([np.abs(np.asarray(s.get("counts", ()), float)) for s in streams], axis=0)
    if total.size < 10:
        return None
    level = float(np.median(total))
    return float(np.count_nonzero(total > level + sigmas * np.sqrt(level) + 3.0))


def colour_pair(setup: dict | None, colour: str) -> tuple[int, int] | None:
    """A polarisation-resolved setup's [parallel, perpendicular] inputs of *colour*."""
    from ..setups import unwrap

    setup = unwrap(setup or {})
    if not setup.get("polarization_resolved"):
        return None
    chs = colour_channels(setup, colour)
    return (chs[0], chs[1]) if len(chs) == 2 else None


def colour_channels(setup: dict | None, colour: str) -> list[int]:
    """The inputs of the setup's detectors of *colour* (``G|G`` -> ``G``)."""
    from ..setups import unwrap

    out = []
    for name, det in (unwrap(setup or {}).get("detectors") or {}).items():
        if (str(name).split("|", 1)[0] or str(name)) == colour:
            out += [int(c) for c in (det or {}).get("chs") or []]
    return out


def colour_correlation_key(correlations: dict, colour: str = "G") -> str | None:
    """The key of a colour's correlation: the cross-correlation of its two detectors
    (polarisation pair: no afterpulsing) if the setup has one, else its autocorrelation, else
    all photons'."""
    for key in correlations:
        parts = [p.strip() for p in str(key).split("×")]
        if (
            len(parts) == 2
            and parts[0] != parts[1]
            and all(p.startswith(colour) and len(p) > len(colour) for p in parts)
        ):
            return key
    return colour if colour in correlations else ("all" if "all" in correlations else None)


def donor_correlation(correlations: dict, colour: str = "G") -> dict:
    """A colour's correlation (:func:`colour_correlation_key`)."""
    key = colour_correlation_key(correlations, colour)
    return correlations.get(key) or {} if key is not None else {}


class ReferenceWatch:
    """The running reference's look: its metrics, its progress, and whether it is done or must
    stop."""

    def __init__(
        self,
        step: dict,
        micro_res_ns: float,
        colour: str | None = None,
        *,
        setup: dict | None = None,
        reference: dict | None = None,
        background_khz: float = 0.0,
    ) -> None:
        self.background_khz = float(background_khz or 0.0)
        #: the excitation power the reference started at (uW; None: not calibrated)
        self.power_uw: float | None = None
        #: the dye's colour: the step's own (green, red dye), else the given one (the donor)
        self.scoped = bool(step.get("colour"))
        colour = step.get("colour") or colour or "G"
        #: the light per warn rule (green, yellow, red) and its text
        self.lights: list[tuple[str, str, str]] = []
        self.step = step
        self.setup = setup or {}
        self.reference = reference
        #: the IRFs of the last look (label -> shape), for the popup's table
        self.irfs: dict = {}
        self.irf_missing: list[str] = []
        self.until = dict(step.get("until") or {})
        self.micro_res_ns = float(micro_res_ns)
        self.colour = colour
        self.metrics: dict[str, Any] = {}
        self._history: dict[str, list] = {"fcs_tau_d_ms": []}
        self._fwhm_history: list[dict] = []
        self._last_look = -1e9  # measurement time (s) of the last look
        self.progress = 0.0
        self.state = "running"  # running | done | abort | timeout
        self.message = ""

    # -- metrics ------------------------------------------------------------------------------
    def measure(self, snap: dict, decays: dict, elapsed_s: float) -> dict:
        m: dict[str, Any] = {
            "elapsed_s": float(elapsed_s),
            "bursts": float(snap.get("bursts") or 0),
        }
        m["burst_ms"] = burst_bins(snap.get("live_trace"))
        hists = {int(c): np.asarray(h, float) for c, h in (decays or {}).items()}
        mine = colour_channels(self.setup, self.colour) if self.scoped else []
        lit = [h for c, h in hists.items() if h.sum() > 0 and (not mine or c in mine)]
        total = float(sum(h.sum() for h in lit))
        if lit:  # the detectors that see the sample: not an unused input's dark counts
            top = max(h.sum() for h in lit)
            lit = [h for h in lit if h.sum() >= 0.05 * top]
        m["rate_khz"] = total / elapsed_s / 1e3 if elapsed_s > 0 else 0.0
        if lit:
            m["decay_peak_counts"] = float(max(h.max() for h in lit))
        pair = colour_pair(self.setup, self.colour)
        if pair is not None:
            par, perp = (float(hists.get(c, np.zeros(1)).sum()) for c in pair)
            m["g_factor"] = par / perp if perp > 0 else None
        if self.until.get("irf", False):
            from .live_steps import irf_shapes

            run = {"channel_decays": hists, "micro_res_ns": self.micro_res_ns, "setup": self.setup}
            self.irfs, self.irf_missing = irf_shapes(run, self.reference)
            m["irf_missing"] = float(len(self.irf_missing))
            if self.irfs:
                rows = list(self.irfs.values())
                m["irf_peak_counts"] = float(min(r["peak_counts"] for r in rows))
                m["irf_fwhm_ns"] = float(np.mean([r["fwhm_ns"] for r in rows]))
                m["irf_side_peak"] = float(max(r["side_peak"] for r in rows))
                devs = [r["shape_dev"] for r in rows if r["shape_dev"] is not None]
                m["irf_shape_dev"] = float(max(devs)) if devs else None
        corr = donor_correlation(snap.get("correlations") or {}, self.colour)
        tau = np.asarray(corr.get("tau_s", ()), float)
        g = np.asarray(corr.get("g", ()), float)
        total = m["rate_khz"]
        signal = max(0.0, total - self.background_khz)
        m["signal_khz"] = signal
        if tau.size >= 5 and elapsed_s >= 2.0:
            from ..fcs import _amplitude, _estimate_diffusion_time_s

            amp = _amplitude(tau, g)
            share = (signal / total) ** 2 if total > 0 else 0.0
            m["fcs_n"] = share / amp if amp > 0 and share > 0 else None
            # no correlation (flat light) or no signal: nothing that is a molecule
            m["cpm_khz"] = signal / m["fcs_n"] if m["fcs_n"] else 0.0
            tau_d = _estimate_diffusion_time_s(tau, g)
            m["fcs_tau_d_ms"] = tau_d * 1e3 if tau_d else None
            if m["fcs_n"]:
                m["dilute"] = max(2, int(round(m["fcs_n"] / TARGET_N)))
        if self.power_uw:
            m["power_uw"] = float(self.power_uw)
            if m.get("cpm_khz"):
                m["cpm_per_uw"] = m["cpm_khz"] / float(self.power_uw)
        return m

    def look(self, snap: dict, decays: dict, elapsed_s: float) -> bool:
        """Update from the running session (at most every ``every_s``); True when the run must
        stop (done, abort or timeout)."""
        # looks are spaced in measured time, not wall time: a stalled or replayed stream adds
        # no copies of the same value (they would make a spread look stable)
        if self.state != "running" or elapsed_s - self._last_look < float(
            self.until.get("every_s", 2.0)
        ):
            return False
        self._last_look = elapsed_s
        m = self.measure(snap, decays, elapsed_s)
        for key, hist in self._history.items():
            hist.append(m.get(key))
        self._fwhm_history.append({k: r["fwhm_ns"] for k, r in self.irfs.items()})
        m["irf_fwhm_spread"] = self._fwhm_spread(3)
        m["fcs_tau_d_spread"] = _spread(self._history["fcs_tau_d_ms"], 5)
        self.metrics = m
        self.lights = [self._light(rule, m, elapsed_s) for rule in self.until.get("warn") or []]
        red = [text for level, _, text in self.lights if level == "red"]
        fractions = [
            self._fraction(rule, m.get(rule["metric"])) for rule in self.until.get("done") or []
        ]
        min_s = float(self.until.get("min_s", 0.0))
        fractions.append(min(1.0, elapsed_s / min_s) if min_s > 0 else 1.0)
        # the bar: the criteria's mean (it moves as each one improves); done: every one met
        self.progress = float(np.mean(fractions)) if min(fractions) < 1.0 else 1.0
        if red:  # a red light holds it short of done, whatever else is met
            self.progress = min(self.progress, 0.99)
        if self.progress >= 1.0:
            self.state = "done"
            return True
        max_s = float(self.until.get("max_s", 0.0))
        if max_s and elapsed_s >= max_s:
            missing = [
                r.get("label", r["metric"])
                for r, f in zip(self.until.get("done") or [], fractions)
                if f < 1.0
            ]
            self.state = "timeout"
            self.message = " ".join(
                red
                + [
                    self._text(
                        self.until.get("timeout_message", "Quality not reached: {missing}"),
                        {**m, "missing": ", ".join(missing) or "red lights"},
                    )
                ]
            )
            return True
        return False

    def _light(self, rule: dict, m: dict, elapsed_s: float) -> tuple[str, str, str]:
        """(green|yellow|red, the rule's label, what to do -- empty when green)."""
        value = m.get(rule["metric"])
        level = "green"
        if elapsed_s >= float(rule.get("after_s", 0.0)) and all(
            self._holds(c, m.get(c["metric"])) for c in rule.get("when") or []
        ):
            if self._violated(rule.get("red") or {}, value):
                level = "red"
            elif self._violated(rule.get("yellow") or {}, value):
                level = "yellow"
        return (
            level,
            rule.get("label", rule["metric"]),
            (self._text(rule.get("message", ""), m) if level != "green" else ""),
        )

    def expire(self) -> None:
        """The run ended (its time limit) before the quality was reached: a timeout."""
        if self.state != "running":
            return
        red = [text for level, _, text in self.lights if level == "red"]
        missing = [
            r.get("label", r["metric"])
            for r in self.until.get("done") or []
            if self._fraction(r, self.metrics.get(r["metric"])) < 1.0
        ]
        self.state = "timeout"
        self.message = " ".join(
            red
            + [
                self._text(
                    self.until.get("timeout_message", "Quality not reached: {missing}"),
                    {**self.metrics, "missing": ", ".join(missing) or "red lights"},
                )
            ]
        )

    def _fwhm_spread(self, n: int) -> float | None:
        """The largest relative spread of one IRF's FWHM over the last *n* looks."""
        tail = self._fwhm_history[-n:]
        if len(tail) < n or not tail[-1]:
            return None
        spreads = []
        for key in tail[-1]:
            values = [v for v in (look.get(key) for look in tail) if v is not None]
            if len(values) < len(tail):
                return None
            mean = float(np.mean(values))
            spreads.append(float(np.std(values) / mean) if mean > 0 else 1.0)
        return max(spreads)

    #: a metric's label and format for :meth:`shown`
    SHOWN = {
        "power_uw": ("Power", "{:.3g} µW"),
        "cpm_per_uw": ("per µW", "{:.3g} kHz"),
        "g_factor": ("G factor", "{:.3f}"),
        "fcs_n": ("Molecules in focus", "{:.2g}"),
        "fcs_tau_d_ms": ("Diffusion time", "{:.3g} ms"),
        "cpm_khz": ("Brightness", "{:.3g} kHz/molecule"),
        "signal_khz": ("Signal", "{:.3g} kHz"),
        "rate_khz": ("Count rate", "{:.3g} kHz"),
        "irf_fwhm_ns": ("IRF width", "{:.3f} ns"),
        "burst_ms": ("Burst ms / s", "{:.0f}"),
    }

    def shown(self) -> list[tuple[str, str]]:
        """The step's ``show`` metrics as (label, value) for the popup, live."""
        out = []
        for key in self.step.get("show") or []:
            label, fmt = self.SHOWN.get(key, (key, "{:.3g}"))
            value = self.metrics.get(key)
            out.append((label, "—" if value is None else fmt.format(value)))
        return out

    def lines(self) -> list[tuple[str, bool]]:
        """What the user reads while it runs: each quality criterion, met or not."""
        out = []
        for rule in self.until.get("done") or []:
            value = self.metrics.get(rule["metric"])
            scale, unit = (100.0, " %") if rule.get("percent") else (1.0, "")
            shown = (
                "—"
                if value is None
                else f"{value:,.0f}"
                if value >= 1000 and not unit
                else f"{value * scale:.3g}{unit}"
            )
            goal = (
                f"≥ {rule['min'] * scale:g}{unit}"
                if "min" in rule
                else f"≤ {rule['max'] * scale:g}{unit}"
            )
            out.append(
                (
                    f"{rule.get('label', rule['metric'])}: {shown} ({goal})",
                    self._fraction(rule, value) >= 1.0,
                )
            )
        return out

    # -- rules --------------------------------------------------------------------------------
    @staticmethod
    def _violated(rule: dict, value) -> bool:
        if value is None or not rule:
            return False
        return ("max" in rule and value > float(rule["max"])) or (
            "min" in rule and value < float(rule["min"])
        )

    @staticmethod
    def _holds(cond: dict, value) -> bool:
        if value is None:
            return False
        return ("min" not in cond or value >= float(cond["min"])) and (
            "max" not in cond or value <= float(cond["max"])
        )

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
        values = {
            k: (f"{v:.3g}" if isinstance(v, float) else v) for k, v in m.items() if v is not None
        }
        try:
            return str(template).format(**values)
        except (KeyError, IndexError, ValueError):
            return str(template)


__all__ = [
    "ReferenceWatch",
    "TARGET_N",
    "burst_bins",
    "colour_channels",
    "colour_correlation_key",
    "colour_pair",
    "donor_correlation",
]
