"""The analyses a Calibration-mode step runs on its measurement, registered by name.

A step is data (``gui/calibration_steps.json``: sample, instruction, duration, which analysis
and its parameters); the analysis is code, here, keyed by the name a step names. Each takes
what a finished run left -- every routing channel's micro-time histogram over the whole run,
the run's length, the micro-time resolution and the setup -- and returns the step's results
(values, per channel where it applies) and a one-line summary. Nothing here drives hardware.

Analyses
--------
``irf``            the instrument responses: one per used detector and PIE window (a PIE run
                   has as many as lasers), each with the dark-count offset subtracted, judged by
                   its shape -- FWHM, the width at 10 % (the tail), the largest side peak, and
                   against the reference IRF its peak shift and shape difference -- and kept as
                   a histogram (:func:`irf_shapes`)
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
    return {
        int(c): np.asarray(h, dtype=float) for c, h in (run.get("channel_decays") or {}).items()
    }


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


def _width_at(h: np.ndarray, peak: int, level: float) -> float:
    """Full width (bins) where *h* crosses *level* either side of *peak*, interpolated."""
    left = peak
    while left > 0 and h[left] > level:
        left -= 1
    right = peak
    while right < h.size - 1 and h[right] > level:
        right += 1

    def cross(i_out, i_in):
        h0, h1 = h[i_out], h[i_in]
        return float(i_in) if h1 == h0 else i_out + (level - h0) / (h1 - h0) * (i_in - i_out)

    return cross(right, right - 1) - cross(left, left + 1)


def _shape(h: np.ndarray, peak: int, half: int) -> np.ndarray:
    lo, hi = peak - half, peak + half + 1
    out = np.zeros(2 * half + 1)
    a, b = max(lo, 0), min(hi, h.size)
    out[a - lo : b - lo] = h[a:b]
    total = out.sum()
    return out / total if total > 0 else out


def used_channels(run: dict) -> list[int]:
    """The setup's detector inputs (all channels with photons when the setup names none)."""
    from ..setups import unwrap

    chs = sorted(
        {
            int(c)
            for d in (unwrap(run.get("setup") or {}).get("detectors") or {}).values()
            for c in (d or {}).get("chs") or []
        }
    )
    return chs or sorted(c for c, h in _channels(run).items() if h.sum() > 0)


def irf_shapes(run: dict, reference: dict | None = None) -> tuple[dict, list[str]]:
    """Every IRF of the run: per used channel and PIE window (the whole range without windows)
    ``{label: {...}}``, and the used channels' labels that show no IRF in any window.

    The offset -- dark counts and uncorrelated light, flat over the micro time -- is the window's
    20th-percentile bin; it is subtracted before the shape is measured. An IRF counts where its
    peak stands clear of that offset's noise (> 5 sqrt(offset) and > 20 counts). *reference* is
    an earlier accepted result of this analysis: its histograms give the shift and shape change.
    """
    from ..setups import unwrap

    res = float(run.get("micro_res_ns") or 0.0)
    hists = _channels(run)
    windows = dict(unwrap(run.get("setup") or {}).get("windows") or {})
    out, missing = {}, []
    for ch in used_channels(run):
        h = hists.get(ch)
        found = False
        if h is not None and h.sum() > 0 and res > 0:
            spans = {str(k): (int(v[0]), int(v[1])) for k, v in windows.items()} or {
                "": (0, h.size)
            }
            for wname, (lo, hi) in spans.items():
                part = np.asarray(h[lo:hi], float)
                if part.size < 8:
                    continue
                offset = float(np.percentile(part, 20))
                y = np.clip(part - offset, 0.0, None)
                peak = int(np.argmax(y))
                top = float(y[peak])
                if top < max(20.0, 5.0 * np.sqrt(offset + 1.0)) or peak in (0, y.size - 1):
                    continue
                fwhm = _width_at(y, peak, top / 2.0) * res
                if fwhm < 4.0 * res:  # a few bins above the rest: noise, not a response
                    continue
                found = True
                fw10 = _width_at(y, peak, top / 10.0) * res
                # side peaks: local maxima beyond 2 FWHM of the main one (reflections, afterpulses)
                far = max(2, int(round(2 * fwhm / res)))
                mask = np.ones(y.size, bool)
                mask[max(0, peak - far) : peak + far + 1] = False
                smooth = np.convolve(y, np.ones(3) / 3.0, mode="same")
                side = float(smooth[mask].max() / top) if mask.any() else 0.0
                label = f"{_label(run, ch)} {wname}".strip()
                row = {
                    "channel": ch,
                    "window": [lo, hi] if wname else None,
                    "offset_per_bin": offset,
                    "peak_counts": top,
                    "peak_ns": (lo + peak) * res,
                    "fwhm_ns": fwhm,
                    "fw10_ns": fw10,
                    "side_peak": side,
                    "shift_ns": None,
                    "shape_dev": None,
                    "histogram": part.tolist(),
                }
                ref = (reference or {}).get(label) if isinstance(reference, dict) else None
                if isinstance(ref, dict) and ref.get("histogram"):
                    r = np.clip(
                        np.asarray(ref["histogram"], float) - float(ref.get("offset_per_bin", 0.0)),
                        0.0,
                        None,
                    )
                    if r.max() > 0:
                        rpeak = int(np.argmax(r))
                        row["shift_ns"] = (peak - rpeak) * res
                        half = max(4, int(round(3 * fw10 / res)))
                        row["shape_dev"] = float(
                            0.5 * np.abs(_shape(y, peak, half) - _shape(r, rpeak, half)).sum()
                        )
                out[label] = row
        if not found:
            missing.append(_label(run, ch))
    return out, missing


@analysis("irf")
def irf(run: dict, params: dict) -> tuple[dict, str]:
    out, missing = irf_shapes(run, run.get("reference"))
    if not out:
        return {}, "no IRF: " + ", ".join(missing) if missing else "no photons"
    parts = [f"{k} {v['fwhm_ns']:.3f} ns" for k, v in out.items()]
    if missing:
        parts.append("no IRF: " + ", ".join(missing))
        out["_missing"] = {"count": float(len(missing)), "channels": missing}
    return out, "IRF FWHM: " + ", ".join(parts)


@analysis("background")
def background(run: dict, params: dict) -> tuple[dict, str]:
    t = float(run.get("elapsed_s") or 0.0)
    if t <= 0:
        return {}, "no acquisition time"
    out = {
        _label(run, ch): {"rate_hz": float(h.sum()) / t} for ch, h in sorted(_channels(run).items())
    }
    return out, "Background: " + ", ".join(f"{k} {v['rate_hz']:.0f} Hz" for k, v in out.items())


@analysis("dnl")
def dnl(run: dict, params: dict) -> tuple[dict, str]:
    min_counts = float(params.get("min_counts_per_bin", 100))
    out: dict[str, Any] = {}
    parts: list[str] = []
    for ch, h in sorted(_channels(run).items()):
        used = h[h > 0]
        if used.size == 0:
            continue
        first, last = int(np.argmax(h > 0)), int(h.size - np.argmax(h[::-1] > 0))
        core = h[first:last]
        mean = float(core.mean())
        if mean < min_counts:
            out[_label(run, ch)] = {
                "lut": None,
                "detail": f"{mean:.0f} counts per bin; measure until {min_counts:g}",
            }
            parts.append(f"{_label(run, ch)} too few counts")
            continue
        lut = np.ones_like(h)
        lut[first:last] = core / mean
        worst = float(np.max(np.abs(lut[first:last] - 1.0)) * 100.0)
        out[_label(run, ch)] = {
            "lut": lut.tolist(),
            "range": [first, last],
            "max_deviation_pct": worst,
            "mean_counts_per_bin": mean,
        }
        parts.append(f"{_label(run, ch)} ±{worst:.1f} %")
    return out, "DNL: " + ", ".join(parts) if parts else "no photons"


@analysis("g_factor")
def g_factor(run: dict, params: dict) -> tuple[dict, str]:
    from ..setups import unwrap

    setup = unwrap(run.get("setup") or {})
    r = float(params.get("r_assumed", 0.0))
    out, parts = {}, []
    if not setup.get("polarization_resolved"):
        return {}, ""  # nothing to say beside the other analyses of the step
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
        tau, why = measurements.tail_lifetime_ns(
            h, res, start_ns=peak + after, stop_ns=peak + after + span
        )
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


__all__ = [
    "ANALYSES",
    "analysis",
    "check_spec",
    "irf_shapes",
    "run_analyses",
    "run_analysis",
    "used_channels",
]
