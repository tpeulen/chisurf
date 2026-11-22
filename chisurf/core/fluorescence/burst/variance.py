"""Burst variance analysis: one slicing engine and one static bound for BVA, SVA and AVA.

The three analyses ask the same question of a burst: does a statistic of two photon streams
scatter over the burst's slices more than shot noise allows?

========  =========================================  ===========================================
analysis  A / B                                      statistic, and what excess scatter means
========  =========================================  ===========================================
BVA       acceptor / donor (donor excitation)        proximity ratio n_A/N: FRET dynamics
SVA       donor excitation / acceptor excitation     stoichiometry n_A/N: bleaching, blinking,
                                                     two molecules in the focus
AVA       parallel / perpendicular of one detector   anisotropy (n_A - G n_B) /
          (G|G green, R|G FRET-sensitised,           ((1-3 l2) n_A + (2-3 l1) G n_B): a change of
          R|R red)                                   rotational mobility or local environment
========  =========================================  ===========================================

Every statistic is a function of the slice fraction ``n_A / N``, so the static simulation is
the same binomial for all three; only the transform applied to a slice differs.

Slices
    ``"photons"``: chunks of ``photons_per_slice`` photons of A ∪ B (BVA, Torella et al. 2011),
    without the trailing partial chunk. ``"time"``: abutting windows of ``window_ticks`` on a time
    axis (macro times, the folded µs-ALEX clock, or alternation-period indices), from the burst's
    earliest photon, without the trailing partial window. With ``align_ticks`` the grid starts
    at the first whole multiple after the earliest photon, which keeps whole µs-ALEX periods
    (SVA). A slice counts with ``min_photons`` photons; a burst is tested with ``min_slices``
    counted slices.

Static bound
    Each tested burst is simulated as a static molecule: binomial slices with its own slice
    photon numbers and its pooled ratio ``p = sum n_A / sum N``. The bound is the ``quantile`` of
    the simulated slice SD times ``sqrt(phi)``, where ``phi`` is the dispersion a population
    shares (1 for BVA and AVA; the quasi-binomial ``phi0`` for SVA). With measured background
    rates of A and B, each slice is a mixture: a fraction ``f_i = lambda d_i / N_i`` of its photons
    is background (split as the background rates), the rest signal at the ratio that reproduces
    the burst's pooled ratio; slices of different duration then scatter more, as they do in data. Because the bound takes the burst's
    own slice count and photon numbers into account, a static burst lands below it with
    probability ``quantile``. The mean shot-noise line ``sqrt(p (1 - p) / n)`` is not a bound
    and is used for plotting only.

Classifier
    ``1`` static (SD within the bound), ``0`` dynamic (above it), ``-1`` untested.

The computation is ``tttrlib.BurstVariance`` (C++, parallel over bursts). While the installed
tttrlib lacks that class, a NumPy implementation of the same definitions runs instead and logs
a warning once. The per-burst columns are declared in ``variance_columns.yaml``. The theory page
is ``docs/concepts/burst_variance.md``.
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Mapping

import numpy as np

try:
    from chisurf import logging
except ImportError:  # pragma: no cover - standalone use
    import logging

__all__ = [
    "COLUMNS",
    "VarianceResult",
    "burst_variance",
    "classify",
    "columns_of",
    "native_engine",
    "shot_noise_sd",
    "static_bound",
    "statistic",
    "stored_sd",
    "summary",
]

#: The BVA SD column, and its name in containers written before the variance columns were unified.
#: The variance analyses (the ``analysis`` key of ``variance_columns.yaml``).
ANALYSES = ("bva", "sva", "ava")
#: The detectors anisotropy variance is computed for: green, FRET-sensitised, red.
AVA_DETECTORS = ("G|G", "R|G", "R|R")
BVA_SD = "SD(Proximity Ratio)"
BVA_SD_LEGACY = "Proximity Ratio Std"
BVA_MEAN = "Proximity Ratio Mean"
BVA_CLASS = "BVA Class"
SVA_SD = "SD(Sapp)"
SVA_CLASS = "SVA Class"


def _declared_columns() -> list[dict]:
    import yaml

    path = pathlib.Path(__file__).with_name("variance_columns.yaml")
    return list(yaml.safe_load(path.read_text(encoding="utf-8"))["columns"])


#: ``[{analysis, column, source, term, units, description}]`` -- what the variance runs store.
COLUMNS: list[dict] = _declared_columns()


def columns_of(analysis: str) -> list[dict]:
    """The declared columns of one analysis (``"bva"``, ``"sva"`` or ``"ava"``)."""
    return [c for c in COLUMNS if c["analysis"] == analysis]


def ava_columns(detector: str) -> list[dict]:
    """The declared AVA columns of *detector* (``SD(r G|G)``, ``AVA Class G|G``)."""
    return [c for c in columns_of("ava") if c.get("detector") == detector]


def stored_sd(table: Mapping, analysis: str = "bva") -> np.ndarray | None:
    """The stored SD column of *analysis* in *table* (the legacy BVA name as fallback), or None."""
    names = [BVA_SD, BVA_SD_LEGACY] if analysis == "bva" else [SVA_SD, "SVA S SD"]
    keys = list(table.keys()) if hasattr(table, "keys") else list(table)
    for name in names:
        if name in keys:
            return np.asarray(table[name], dtype=float)
    return None


@dataclasses.dataclass
class VarianceResult:
    """Per-burst slice statistics (one entry per burst; NaN where untested) and the slices."""

    mean: np.ndarray
    sd: np.ndarray
    ratio: np.ndarray
    chi2: np.ndarray
    n_slices: np.ndarray
    mean_slice_photons: np.ndarray
    slice_photons: np.ndarray
    slice_a: np.ndarray
    slice_owner: np.ndarray
    ddof: int = 1
    engine: str = "tttrlib"
    #: ``"ratio"`` or ``"anisotropy"``, with the anisotropy's G, l1, l2.
    kind: str = "ratio"
    g_factor: float = 1.0
    l1: float = 0.0
    l2: float = 0.0
    #: The statistic of the pooled counts (the ratio itself for ``"ratio"``).
    pooled: np.ndarray | None = None
    #: Duration of every counted slice, in time-axis units (NaN: no axis).
    slice_duration: np.ndarray | None = None
    #: ``"photons"`` or ``"time"``.
    mode: str = "photons"

    @property
    def tested(self) -> np.ndarray:
        """Bursts with ``min_slices`` counted slices."""
        return np.isfinite(self.ratio)

    @property
    def dof(self) -> np.ndarray:
        """Degrees of freedom of :attr:`chi2` (slices - 1 where chi2 is defined, else 0)."""
        return np.where(np.isfinite(self.chi2), np.maximum(self.n_slices - 1, 0), 0).astype(np.int64)


def statistic(a, n, kind: str = "ratio", g_factor: float = 1.0, l1: float = 0.0, l2: float = 0.0):
    """The slice statistic of *a* stream-A photons out of *n*: ``a / n`` or the anisotropy.

    The anisotropy of A = parallel, B = perpendicular photons is
    ``(a - G b) / ((1 - 3 l2) a + (2 - 3 l1) G b)`` with ``b = n - a`` (Koshioka et al. 1995 /
    Schaffer et al. 1999 for the l1, l2 mixing of a high-NA objective).
    """
    a = np.asarray(a, dtype=float)
    n = np.asarray(n, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        if kind == "ratio":
            return a / n
        if kind != "anisotropy":
            raise ValueError(f"statistic must be 'ratio' or 'anisotropy', not {kind!r}")
        b = n - a
        return (a - g_factor * b) / ((1.0 - 3.0 * l2) * a + (2.0 - 3.0 * l1) * g_factor * b)


_WARNED = False


def native_engine():
    """``tttrlib.BurstVariance``, or None when the installed tttrlib predates it."""
    try:
        import tttrlib
    except ImportError:  # pragma: no cover
        return None
    return getattr(tttrlib, "BurstVariance", None)


def _native_supports(engine, kind: str) -> bool:
    """Whether *engine* has what a computation needs (statistic and slice durations are newer)."""
    if engine is None:
        return False
    return hasattr(engine, "set_statistic") or kind == "ratio"


def _warn_fallback() -> None:
    global _WARNED
    if not _WARNED:
        _WARNED = True
        logging.warning(
            "burst variance: the installed tttrlib has no BurstVariance (or not its statistic "
            "option); the NumPy implementation of the same slicing runs instead (slower; static "
            "bounds from NumPy's generator). Rebuild tttrlib."
        )


def burst_variance(
    first: np.ndarray,
    last: np.ndarray,
    mask_a: np.ndarray,
    mask_b: np.ndarray,
    *,
    time_axis: np.ndarray | None = None,
    tttr=None,
    mode: str = "photons",
    photons_per_slice: int = 5,
    window_ticks: float = 0.0,
    align_ticks: float = 0.0,
    align_offset: float = 0.0,
    min_photons: int = 1,
    min_slices: int = 2,
    ddof: int = 1,
    kind: str = "ratio",
    g_factor: float = 1.0,
    l1: float = 0.0,
    l2: float = 0.0,
    native: bool | None = None,
) -> VarianceResult:
    """Slice every burst and reduce its slices to the statistic of streams A and B.

    Parameters
    ----------
    first, last : ndarray of int
        Inclusive photon index range of every burst.
    mask_a, mask_b : ndarray of bool
        Per photon of the stream: in A, in B. Photons in neither are not counted.
    time_axis : ndarray of int, optional
        Per-photon time the ``"time"`` windows are cut on (macro times, a folded clock or
        period indices), required for ``"time"``. In ``"photons"`` mode it only gives the slice
        durations a background-aware bound needs.
    tttr : tttrlib.TTTR, optional
        The photon stream the indices point into; the native engine needs it.
    mode : {"photons", "time"}
        Slicing.
    photons_per_slice : int
        Photons per slice (``"photons"``).
    window_ticks, align_ticks, align_offset : float
        Window length and grid alignment, in *time_axis* units (``"time"``).
    min_photons, min_slices : int
        Fewest photons a slice needs to count; fewest counted slices a burst needs.
    ddof : int
        Delta degrees of freedom of the slice SD.
    kind : {"ratio", "anisotropy"}
        The slice statistic (:func:`statistic`); *g_factor*, *l1*, *l2* for the anisotropy.
    native : bool, optional
        Force (True) or refuse (False) the tttrlib engine; default: tttrlib when it has what the
        computation needs and *tttr* is given.

    Returns
    -------
    VarianceResult
    """
    if mode not in ("photons", "time"):
        raise ValueError(f"mode must be 'photons' or 'time', not {mode!r}")
    if kind not in ("ratio", "anisotropy"):
        raise ValueError(f"kind must be 'ratio' or 'anisotropy', not {kind!r}")
    first = np.asarray(first, dtype=np.int64)
    last = np.asarray(last, dtype=np.int64)
    mask_a = np.asarray(mask_a, dtype=bool)
    mask_b = np.asarray(mask_b, dtype=bool)
    if mode == "time":
        if time_axis is None:
            raise ValueError("time slicing needs a time axis")
        if not window_ticks > 0:
            raise ValueError("time slicing needs window_ticks > 0")
    elif int(photons_per_slice) < 1:
        raise ValueError("photons_per_slice must be >= 1")
    engine = native_engine()
    capable = _native_supports(engine, kind)
    use_native = capable and tttr is not None and mask_a.size > 0 if native is None else bool(native)
    if use_native and (not capable or tttr is None):
        raise RuntimeError("the tttrlib BurstVariance engine (with this statistic) needs a TTTR")
    if not use_native and native is None and not capable:
        _warn_fallback()
    stat = dict(kind=kind, g_factor=float(g_factor), l1=float(l1), l2=float(l2))
    if use_native:
        bv = engine(tttr)
        bv.set_masks(np.ascontiguousarray(mask_a, np.uint8), np.ascontiguousarray(mask_b, np.uint8))
        if time_axis is not None:
            bv.set_time_axis(np.ascontiguousarray(time_axis, np.int64))
        if hasattr(bv, "set_statistic"):
            bv.set_statistic(1 if kind == "anisotropy" else 0, stat["g_factor"], stat["l1"], stat["l2"])
        bv.compute(
            np.ascontiguousarray(np.stack([first, last], axis=1), np.int64),
            int(engine.TIME if mode == "time" else engine.PHOTONS),
            int(photons_per_slice), float(window_ticks), float(align_ticks), float(align_offset),
            int(min_photons), int(min_slices), int(ddof),
        )
        pooled = np.asarray(bv.get_pooled_statistic(), float) if hasattr(bv, "get_pooled_statistic") else bv.ratio
        duration = (np.asarray(bv.get_slice_duration(), float)
                    if hasattr(bv, "get_slice_duration") and time_axis is not None else None)
        result = VarianceResult(
            mean=bv.mean, sd=bv.sd, ratio=bv.ratio, chi2=bv.chi2, n_slices=bv.n_slices,
            mean_slice_photons=bv.mean_slice_photons, slice_photons=bv.slice_photons,
            slice_a=bv.slice_a, slice_owner=bv.slice_owner, ddof=int(ddof), engine="tttrlib",
            pooled=pooled, slice_duration=duration, mode=mode, **stat,
        )
        result._native = bv  # the bound is simulated by the same engine
        return result
    return _burst_variance_numpy(
        first, last, mask_a, mask_b, time_axis, mode, int(photons_per_slice), float(window_ticks),
        float(align_ticks), float(align_offset), int(min_photons), int(min_slices), int(ddof), stat,
    )


def _burst_variance_numpy(first, last, mask_a, mask_b, time_axis, mode, photons_per_slice,
                          window_ticks, align_ticks, align_offset, min_photons, min_slices, ddof,
                          stat):
    """The NumPy implementation of :func:`burst_variance` (same definitions as tttrlib)."""
    n_b = first.size
    n_total = mask_a.size
    gated = mask_a | mask_b
    first_c = np.clip(first, 0, max(n_total - 1, 0))
    last_c = np.clip(last, -1, n_total - 1)
    length = np.maximum(last_c - first_c + 1, 0)
    burst = np.repeat(np.arange(n_b), length)
    heads = np.concatenate(([0], np.cumsum(length)[:-1])).astype(np.int64)
    photon = np.arange(burst.size, dtype=np.int64) - np.repeat(heads, length) + np.repeat(first_c, length)
    keep = gated[photon] if photon.size else np.zeros(0, bool)
    burst, photon = burst[keep], photon[keep]
    in_a = mask_a[photon]
    t = None if time_axis is None else np.asarray(time_axis, dtype=np.float64)[photon]
    if mode == "photons":
        rank = np.arange(burst.size) - np.searchsorted(burst, burst, side="left")
        per = np.bincount(burst, minlength=n_b)
        k_all = per // photons_per_slice
        slice_i = rank // photons_per_slice
        inside = slice_i < k_all[burst]
    else:
        t_min = np.full(n_b, np.inf)
        t_max = np.full(n_b, -np.inf)
        np.minimum.at(t_min, burst, t)
        np.maximum.at(t_max, burst, t)
        if align_ticks > 0:
            t0 = (np.floor((t_min + align_offset) / align_ticks) + 1.0) * align_ticks - align_offset
            t_end = np.floor((t_max + align_offset) / align_ticks) * align_ticks - align_offset
        else:
            t0, t_end = t_min, t_max
        with np.errstate(invalid="ignore"):
            span = np.where(np.isfinite(t_end - t0), t_end - t0, 0.0)
        k_all = np.where(span > 0, np.floor(span / window_ticks), 0).astype(np.int64)
        k_all[~(t_max > t_min)] = 0
        slice_i = np.floor((t - t0[burst]) / window_ticks).astype(np.int64)
        inside = (slice_i >= 0) & (slice_i < k_all[burst])
    offset = np.concatenate(([0], np.cumsum(k_all)[:-1])).astype(np.int64)
    total = int(k_all.sum())
    key = offset[burst] + slice_i
    n = np.bincount(key[inside], minlength=total).astype(np.int64)
    a = np.bincount(key[inside & in_a], minlength=total).astype(np.int64)
    if mode == "time":
        duration = np.full(total, float(window_ticks))
    elif t is not None:
        lo = np.full(total, np.inf)
        hi = np.full(total, -np.inf)
        np.minimum.at(lo, key[inside], t[inside])
        np.maximum.at(hi, key[inside], t[inside])
        duration = hi - lo
    else:
        duration = np.full(total, np.nan)
    owner = np.repeat(np.arange(n_b), k_all)
    ok = n >= min_photons
    k = np.bincount(owner[ok], minlength=n_b)
    tested = k >= max(min_slices, 1)
    counted = ok & tested[owner]
    sa, sn, so = a[counted], n[counted], owner[counted]
    sum_a = np.bincount(so, weights=sa, minlength=n_b)
    sum_n = np.bincount(so, weights=sn, minlength=n_b)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.where(tested, sum_a / sum_n, np.nan)
        r = statistic(sa, sn, **stat)
        mean = np.where(tested, np.bincount(so, weights=r, minlength=n_b) / k, np.nan)
        dev2 = np.bincount(so, weights=(r - mean[so]) ** 2, minlength=n_b)
        dof = k - ddof
        sd = np.where(tested & (dof > 0), np.sqrt(dev2 / np.where(dof > 0, dof, 1)), np.nan)
        pw = p[so]
        term = (sa - sn * pw) ** 2 / (sn * pw * (1.0 - pw))
        chi2 = np.bincount(so, weights=np.nan_to_num(term, nan=0.0, posinf=0.0), minlength=n_b)
        pooled = np.where(tested, statistic(sum_a, sum_n, **stat), np.nan)
    binomial = tested & (p > 0) & (p < 1)
    return VarianceResult(
        mean=mean, sd=sd, ratio=p, chi2=np.where(binomial, chi2, np.nan),
        n_slices=k.astype(np.int64),
        mean_slice_photons=np.where(tested, sum_n / np.maximum(k, 1), np.nan),
        slice_photons=sn, slice_a=sa, slice_owner=so.astype(np.int64), ddof=ddof, engine="numpy",
        pooled=pooled, slice_duration=duration[counted], mode=mode, **stat,
    )


def _slice_ratios(result: VarianceResult, background: tuple[float, float] | None) -> np.ndarray | None:
    """Per counted slice, the A probability of a static molecule with *background* (rates of A
    and B per time-axis unit), or None for the plain binomial (no background or no durations).

    A fraction ``f_i = (b_A + b_B) d_i / N_i`` of slice *i* is background, A with probability
    ``q = b_A / (b_A + b_B)``; the signal ratio ``p_s`` is the one that keeps the burst's pooled
    ratio, ``p = sum((f_i q + (1 - f_i) p_s) N_i) / sum(N_i)``. Photon slices span ``N - 1``
    inter-photon intervals, so their duration is scaled by ``N / (N - 1)``.
    """
    if not background or result.slice_duration is None:
        return None
    rate_a, rate_b = (max(float(v), 0.0) for v in background)
    rate = rate_a + rate_b
    if rate <= 0.0:
        return None
    n = np.asarray(result.slice_photons, dtype=float)
    d = np.asarray(result.slice_duration, dtype=float)
    if not np.isfinite(d).all():
        return None
    if result.mode == "photons":
        d = d * np.where(n > 1, n / np.maximum(n - 1, 1), 1.0)
    f = np.clip(rate * d / np.maximum(n, 1), 0.0, 1.0)
    q = rate_a / rate
    owner = np.asarray(result.slice_owner, dtype=np.int64)
    nb = result.ratio.size
    sum_n = np.bincount(owner, weights=n, minlength=nb)
    sum_bg = np.bincount(owner, weights=f * n, minlength=nb)
    with np.errstate(invalid="ignore", divide="ignore"):
        p_s = (result.ratio * sum_n - q * sum_bg) / (sum_n - sum_bg)
    p_s = np.clip(np.nan_to_num(p_s, nan=0.0), 0.0, 1.0)
    return f * q + (1.0 - f) * p_s[owner]


def static_bound(
    result: VarianceResult,
    *,
    quantile: float = 0.95,
    n_mc: int = 300,
    seed: int = 11,
    dispersion: float = 1.0,
    background: tuple[float, float] | None = None,
) -> np.ndarray:
    """Per-burst static bound: *quantile* of the slice SD of simulated static molecules.

    Each tested burst is simulated *n_mc* times with its own slice photon numbers and pooled
    ratio (binomial; per slice with *background*, see :func:`_slice_ratios`), each slice
    transformed into the result's statistic, the SD taken with the result's ``ddof`` and
    scaled by ``sqrt(dispersion)``.

    Parameters
    ----------
    background : tuple of float, optional
        Background rates of stream A and B in photons per time-axis unit (per tick of the axis
        the slices were cut on).

    Returns
    -------
    ndarray
        One bound per burst (NaN where untested).
    """
    native = getattr(result, "_native", None)
    rates = tuple(float(v) for v in background) if background else (0.0, 0.0)
    if native is not None and (rates == (0.0, 0.0) or hasattr(native, "get_slice_duration")):
        args = [float(quantile), int(n_mc), int(seed), float(dispersion), int(result.ddof)]
        if hasattr(native, "get_slice_duration"):
            args += list(rates)
        return np.asarray(native.static_bound(*args), dtype=float)
    p = np.asarray(result.ratio, dtype=float)
    bound = np.full(p.size, np.nan)
    owner = np.asarray(result.slice_owner, dtype=np.int64)
    n = np.asarray(result.slice_photons, dtype=np.int64)
    if owner.size == 0 or n_mc < 2:
        return bound
    p_slice = _slice_ratios(result, background)
    rng = np.random.default_rng(seed)
    starts = np.searchsorted(owner, np.arange(p.size), side="left")
    stops = np.searchsorted(owner, np.arange(p.size), side="right")
    scale = np.sqrt(max(float(dispersion), 0.0))
    stat = dict(kind=result.kind, g_factor=result.g_factor, l1=result.l1, l2=result.l2)
    for b in np.flatnonzero((stops - starts > result.ddof) & np.isfinite(p)):
        windows = n[starts[b]:stops[b]]
        prob = p[b] if p_slice is None else p_slice[starts[b]:stops[b]]
        g = rng.binomial(np.broadcast_to(windows, (n_mc, windows.size)), prob)
        sds = np.nanstd(statistic(g, windows, **stat), axis=1, ddof=result.ddof)
        bound[b] = np.quantile(sds, quantile) * scale
    return bound


def classify(sd: np.ndarray, bound: np.ndarray) -> np.ndarray:
    """``1`` where ``sd <= bound``, ``0`` where above, ``-1`` where either is undefined (float)."""
    sd = np.asarray(sd, dtype=float)
    bound = np.asarray(bound, dtype=float)
    out = np.full(sd.shape, -1.0)
    ok = np.isfinite(sd) & np.isfinite(bound)
    out[ok & (sd <= bound)] = 1.0
    out[ok & (sd > bound)] = 0.0
    return out


def shot_noise_sd(ratio: np.ndarray, photons: np.ndarray | float, dispersion: float = 1.0) -> np.ndarray:
    """Mean slice SD of a static ratio, ``sqrt(phi p (1 - p) / n)`` (the plotted static line)."""
    p = np.asarray(ratio, dtype=float)
    n = np.asarray(photons, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n > 0, np.sqrt(max(dispersion, 0.0) * np.clip(p * (1 - p), 0, None) / n), np.nan)


def summary(classes: np.ndarray) -> dict:
    """Counts of a classifier column: tested, static, dynamic, dynamic fraction."""
    c = np.asarray(classes, dtype=float)
    tested = int(np.sum(c >= 0))
    dynamic = int(np.sum(c == 0))
    return {
        "bursts": int(c.size),
        "tested": tested,
        "static": int(np.sum(c == 1)),
        "dynamic": dynamic,
        "dynamic_fraction": float(dynamic / tested) if tested else float("nan"),
    }
