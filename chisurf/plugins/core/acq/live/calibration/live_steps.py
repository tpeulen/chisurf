"""The analyses a Calibration-mode step runs on its measurement, registered by name.

A step is data (``gui/calibration_steps.json``: sample, instruction, duration, which analysis
and its parameters); the analysis is code, here, keyed by the name a step names. Each takes
what a finished run left -- every routing channel's micro-time histogram over the whole run,
the run's length, the micro-time resolution and the setup -- and returns the step's results
(values, per channel where it applies) and a one-line summary. Nothing here drives hardware.

Analyses
--------
``irf``            the instrument response per channel: its FWHM (ns) and the histogram
``background``     the count rate per channel (Hz): buffer or dark counts
``dnl``            uncorrelated light (no sync correlation; a lamp, room light): the
                   differential non-linearity per channel, as a correction table (each bin's
                   count over the channel's mean -- a TCSPC card's LUT, e.g. Becker & Hickl's)
                   and its worst deviation (%)
``g_factor``       a fast-rotating reference (r = 0, Rhodamine 110 in water): G = I_VV / I_VH
                   per polarisation pair (parallel, perpendicular as the setup orders them)
``tail_lifetime``  a reference dye's lifetime per channel: a log-linear fit of the decay tail
                   (``params``: ``tail_start_ns``, ``tail_stop_ns`` after the peak)
``crosstalk``      donor only: alpha = (donor photons in the acceptor channel) / (in the donor
                   channel), prompt window
``direct_excitation`` acceptor only: delta = acceptor photons prompt / delayed
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

from . import measurements

#: name -> analysis(run, params) -> (results, summary)
ANALYSES: dict[str, Callable[[dict, dict], tuple[dict, str]]] = {}


def analysis(name: str):
    def register(fn):
        ANALYSES[name] = fn
        return fn

    return register


def _channels(run: dict) -> dict[int, np.ndarray]:
    return {int(c): np.asarray(h, dtype=float) for c, h in (run.get("channel_decays") or {}).items()}


def _names(run: dict) -> dict[int, str]:
    from ..setups import channel_names

    return channel_names(run.get("setup"))


def _label(run: dict, ch: int) -> str:
    name = _names(run).get(ch)
    return f"{name} ({ch + 1})" if name else f"input {ch + 1}"


def _window(run: dict, name: str) -> tuple[int, int] | None:
    from ..setups import unwrap

    w = (unwrap(run.get("setup") or {}).get("windows") or {}).get(name)
    return (int(w[0]), int(w[1])) if w else None


def _detector_channels(run: dict, role: str) -> list[int]:
    from ..setups import unwrap

    setup = unwrap(run.get("setup") or {})
    name = run.get(role) or ""
    det = (setup.get("detectors") or {}).get(name) or {}
    return [int(c) for c in det.get("chs") or []]


def _counts(run: dict, chs, window) -> float:
    hists = _channels(run)
    total = 0.0
    for c in chs:
        h = hists.get(int(c))
        if h is None:
            continue
        lo, hi = window if window else (0, h.size)
        total += float(h[lo:hi].sum())
    return total


@analysis("irf")
def irf(run: dict, params: dict) -> tuple[dict, str]:
    res = float(run.get("micro_res_ns") or 0.0)
    out, parts = {}, []
    for ch, h in sorted(_channels(run).items()):
        if h.sum() <= 0:
            continue
        fwhm, why = measurements.irf_fwhm_ns(h, res)
        out[_label(run, ch)] = {"fwhm_ns": fwhm, "detail": why, "histogram": h.tolist()}
        parts.append(f"{_label(run, ch)} {fwhm:.3f} ns" if fwhm else f"{_label(run, ch)} -")
    return out, "IRF FWHM: " + ", ".join(parts) if parts else "no photons"


@analysis("background")
def background(run: dict, params: dict) -> tuple[dict, str]:
    t = float(run.get("elapsed_s") or 0.0)
    if t <= 0:
        return {}, "no acquisition time"
    out = {_label(run, ch): {"rate_hz": float(h.sum()) / t} for ch, h in sorted(_channels(run).items())}
    return out, "Background: " + ", ".join(f"{k} {v['rate_hz']:.0f} Hz" for k, v in out.items())


@analysis("dnl")
def dnl(run: dict, params: dict) -> tuple[dict, str]:
    min_counts = float(params.get("min_counts_per_bin", 100))
    out, parts = {}, []
    for ch, h in sorted(_channels(run).items()):
        used = h[h > 0]
        if used.size == 0:
            continue
        first, last = int(np.argmax(h > 0)), int(h.size - np.argmax(h[::-1] > 0))
        core = h[first:last]
        mean = float(core.mean())
        if mean < min_counts:
            out[_label(run, ch)] = {"lut": None,
                                    "detail": f"{mean:.0f} counts per bin; measure until {min_counts:g}"}
            parts.append(f"{_label(run, ch)} too few counts")
            continue
        lut = np.ones_like(h)
        lut[first:last] = core / mean
        worst = float(np.max(np.abs(lut[first:last] - 1.0)) * 100.0)
        out[_label(run, ch)] = {"lut": lut.tolist(), "range": [first, last],
                                "max_deviation_pct": worst, "mean_counts_per_bin": mean}
        parts.append(f"{_label(run, ch)} ±{worst:.1f} %")
    return out, "DNL: " + ", ".join(parts) if parts else "no photons"


@analysis("g_factor")
def g_factor(run: dict, params: dict) -> tuple[dict, str]:
    from ..setups import unwrap

    setup = unwrap(run.get("setup") or {})
    r = float(params.get("r_assumed", 0.0))
    out, parts = {}, []
    if not setup.get("polarization_resolved"):
        return {}, ""   # nothing to say beside the other analyses of the step
    for name, det in (setup.get("detectors") or {}).items():
        chs = [int(c) for c in (det or {}).get("chs") or []]
        if len(chs) != 2:
            continue
        par, perp = _counts(run, [chs[0]], None), _counts(run, [chs[1]], None)
        g, why = measurements.g_factor(i_par=par, i_perp=perp, r_assumed=r)
        colour = str(name).split("|", 1)[0]
        out[colour] = {"g": g, "detail": why, "i_par": par, "i_perp": perp}
        parts.append(f"G({colour}) {g:.3f}" if g else f"G({colour}) -")
    return out, ", ".join(parts) or "no polarisation pairs"


@analysis("tail_lifetime")
def tail_lifetime(run: dict, params: dict) -> tuple[dict, str]:
    res = float(run.get("micro_res_ns") or 0.0)
    after, span = float(params.get("tail_start_ns", 1.0)), float(params.get("tail_span_ns", 8.0))
    out, parts = {}, []
    only = set(_detector_channels(run, params["detector"])) if params.get("detector") else None
    for ch, h in sorted(_channels(run).items()):
        if h.sum() <= 0 or res <= 0 or (only is not None and ch not in only):
            continue
        peak = int(np.argmax(h)) * res
        tau, why = measurements.tail_lifetime_ns(h, res, start_ns=peak + after,
                                                 stop_ns=peak + after + span)
        out[_label(run, ch)] = {"tau_ns": tau, "detail": why}
        parts.append(f"{_label(run, ch)} {tau:.2f} ns" if tau else f"{_label(run, ch)} -")
    return out, "Lifetime: " + ", ".join(parts) if parts else "no photons"


@analysis("crosstalk")
def crosstalk(run: dict, params: dict) -> tuple[dict, str]:
    prompt = _window(run, str(params.get("window", "prompt")))
    dd = _counts(run, _detector_channels(run, "donor"), prompt)
    da = _counts(run, _detector_channels(run, "acceptor"), prompt)
    if dd <= 0:
        return {}, "no donor photons in the prompt window"
    alpha = da / dd
    return {"alpha": alpha, "dd": dd, "da": da}, f"Crosstalk alpha {alpha:.3f}"


@analysis("direct_excitation")
def direct_excitation(run: dict, params: dict) -> tuple[dict, str]:
    chs = _detector_channels(run, "acceptor")
    prompt, delayed = _window(run, "prompt"), _window(run, "delayed")
    if prompt is None or delayed is None:
        return {}, "needs prompt and delayed windows (PIE)"
    ap, aa = _counts(run, chs, prompt), _counts(run, chs, delayed)
    if aa <= 0:
        return {}, "no acceptor photons in the delayed window"
    delta = ap / aa
    return {"delta": delta, "prompt": ap, "delayed": aa}, f"Direct excitation delta {delta:.3f}"


def check_spec(results: dict, spec: dict | None) -> list[str]:
    """The spec's violations: ``{"analysis/channel.key": [min, max]}``, ``*`` for any channel;
    a value the analysis did not give (None) is not checked."""
    failures = []
    for path, bounds in (spec or {}).items():
        name, _, rest = str(path).partition("/")
        channel, _, key = rest.rpartition(".")
        block = results.get(name) or {}
        items = block.items() if channel == "*" else [(channel, block.get(channel))]
        lo, hi = float(bounds[0]), float(bounds[1])
        for label, values in items:
            value = (values or {}).get(key) if isinstance(values, dict) else None
            if value is None:
                continue
            if not lo <= float(value) <= hi:
                failures.append(f"{name} {label}: {key} {float(value):.3g} outside {lo:g}–{hi:g}")
    return failures


def run_analyses(names, run: dict, params: dict | None = None) -> tuple[dict, str]:
    """Several analyses on one measurement: ``{name: results}`` and the summaries joined
    (with one name, ``params`` are that analysis'; with several, ``params[name]``)."""
    names = [names] if isinstance(names, str) else list(names)
    params = dict(params or {})
    out, summaries = {}, []
    for name in names:
        own = params.get(name, {}) if len(names) > 1 else params
        res, summary = run_analysis(name, run, own)
        out[name] = res
        summaries.append(summary)
    return out, "; ".join(x for x in summaries if x) or "no result"


def run_analysis(name: str, run: dict, params: dict | None = None) -> tuple[dict, str]:
    """Run the analysis *name* on a finished run; an unknown name or a failure is a summary."""
    fn = ANALYSES.get(str(name))
    if fn is None:
        return {}, f"unknown analysis '{name}'"
    try:
        return fn(run, dict(params or {}))
    except Exception as exc:  # noqa: BLE001 - a step that cannot analyse says why
        return {}, f"analysis failed: {exc}"


__all__ = ["ANALYSES", "analysis", "check_spec", "run_analyses", "run_analysis"]
