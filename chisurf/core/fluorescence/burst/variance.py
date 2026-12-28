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

The analyses themselves are declared, not coded: ``variance_analyses.yaml`` names each one's
streams, statistic, slicing, clock, dispersion and stored columns, and :func:`analyse` /
:func:`analyse_run` compute any of them. The slicing and the bound are ``tttrlib.BurstVariance``
(C++, parallel over bursts); while the installed tttrlib lacks it, a NumPy implementation of the
same definitions runs instead and logs a warning once. The theory page is
``docs/concepts/burst_variance.md``.
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates

try:
    from chisurf import logging
except ImportError:  # pragma: no cover - standalone use
    import logging

__all__ = [
    "ANALYSES",
    "AnalysisResult",
    "COLUMNS",
    "MAPS",
    "VarianceResult",
    "analyse",
    "analyse_run",
    "analysis",
    "burst_variance",
    "classify",
    "column",
    "columns_of",
    "detectors_of",
    "native_engine",
    "read",
    "runnable",
    "shot_noise_sd",
    "static_bound",
    "statistic",
    "store",
    "stored",
    "summary",
]


#: The BVA SD column, and its name in containers written before the variance columns were unified.
def _declaration() -> dict:
    import yaml

    path = pathlib.Path(__file__).with_name("variance_analyses.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


_DECLARED = _declaration()
#: ``{name: spec}`` -- the declared analyses (``variance_analyses.yaml``), in order.
ANALYSES: dict[str, dict] = dict(_DECLARED["analyses"])
#: ``{name: spec}`` -- maps of one analysis's SD against another's.
MAPS: dict[str, dict] = dict(_DECLARED.get("maps") or {})
#: ``[{analysis, column, source, term, units, description}]`` -- the stored columns
#: (``{detector}`` filled per detector).
COLUMNS: list[dict] = list(_DECLARED["columns"])


def analysis(name: str) -> dict:
    """The declared analysis *name*."""
    try:
        return ANALYSES[name]
    except KeyError:
        raise ValueError(
            f"no burst variance analysis {name!r}; declared: {sorted(ANALYSES)}"
        ) from None


def detectors_of(name: str) -> tuple[str, ...]:
    """The detectors an analysis runs for one result each (``("",)``: one result)."""
    return tuple(analysis(name).get("per_detector") or ("",))


def columns_of(name: str, detector: str = "") -> list[dict]:
    """The declared columns of analysis *name* (``{detector}`` filled with *detector*)."""
    out = []
    for c in COLUMNS:
        if c["analysis"] != name:
            continue
        entry = dict(c)
        entry["column"] = (
            c["column"].format(detector=detector) if "{detector}" in c["column"] else c["column"]
        )
        out.append(entry)
    return out


def column(name: str, source: str, detector: str = "") -> str:
    """The stored column of analysis *name* that holds *source* (``sd``, ``classes``, ...)."""
    for c in columns_of(name, detector):
        if c["source"] == source:
            return c["column"]
    raise KeyError(f"{name} stores no {source!r} column")


def stored(table: Mapping, name: str, source: str, detector: str = "") -> np.ndarray | None:
    """The stored *source* column of analysis *name* in *table* (``None``: not there)."""
    keys = list(table.keys()) if hasattr(table, "keys") else list(table)
    column_name = column(name, source, detector)
    return np.asarray(table[column_name], dtype=float) if column_name in keys else None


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

    if TYPE_CHECKING:  # no field: the tttrlib object it came from, set by burst_variance
        _native: Any = dataclasses.field(init=False)

    @property
    def tested(self) -> np.ndarray:
        """Bursts with ``min_slices`` counted slices."""
        return np.isfinite(self.ratio)

    @property
    def dof(self) -> np.ndarray:
        """Degrees of freedom of :attr:`chi2` (slices - 1 where chi2 is defined, else 0)."""
        return np.where(np.isfinite(self.chi2), np.maximum(self.n_slices - 1, 0), 0).astype(
            np.int64
        )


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
    use_native = (
        capable and tttr is not None and mask_a.size > 0 if native is None else bool(native)
    )
    if use_native and (not capable or tttr is None):
        raise RuntimeError("the tttrlib BurstVariance engine (with this statistic) needs a TTTR")
    if not use_native and native is None and not capable:
        _warn_fallback()
    stat: dict[str, Any] = dict(kind=kind, g_factor=float(g_factor), l1=float(l1), l2=float(l2))
    if use_native:
        bv = engine(tttr)
        bv.set_masks(np.ascontiguousarray(mask_a, np.uint8), np.ascontiguousarray(mask_b, np.uint8))
        if time_axis is not None:
            bv.set_time_axis(np.ascontiguousarray(time_axis, np.int64))
        if hasattr(bv, "set_statistic"):
            bv.set_statistic(
                1 if kind == "anisotropy" else 0, stat["g_factor"], stat["l1"], stat["l2"]
            )
        bv.compute(
            np.ascontiguousarray(np.stack([first, last], axis=1), np.int64),
            int(engine.TIME if mode == "time" else engine.PHOTONS),
            int(photons_per_slice),
            float(window_ticks),
            float(align_ticks),
            float(align_offset),
            int(min_photons),
            int(min_slices),
            int(ddof),
        )
        pooled = (
            np.asarray(bv.get_pooled_statistic(), float)
            if hasattr(bv, "get_pooled_statistic")
            else bv.ratio
        )
        duration = (
            np.asarray(bv.get_slice_duration(), float)
            if hasattr(bv, "get_slice_duration") and time_axis is not None
            else None
        )
        result = VarianceResult(
            mean=bv.mean,
            sd=bv.sd,
            ratio=bv.ratio,
            chi2=bv.chi2,
            n_slices=bv.n_slices,
            mean_slice_photons=bv.mean_slice_photons,
            slice_photons=bv.slice_photons,
            slice_a=bv.slice_a,
            slice_owner=bv.slice_owner,
            ddof=int(ddof),
            engine="tttrlib",
            pooled=pooled,
            slice_duration=duration,
            mode=mode,
            **stat,
        )
        result._native = bv  # the bound is simulated by the same engine
        return result
    return _burst_variance_numpy(
        first,
        last,
        mask_a,
        mask_b,
        time_axis,
        mode,
        int(photons_per_slice),
        float(window_ticks),
        float(align_ticks),
        float(align_offset),
        int(min_photons),
        int(min_slices),
        int(ddof),
        stat,
    )


def _burst_variance_numpy(
    first,
    last,
    mask_a,
    mask_b,
    time_axis,
    mode,
    photons_per_slice,
    window_ticks,
    align_ticks,
    align_offset,
    min_photons,
    min_slices,
    ddof,
    stat,
):
    """The NumPy implementation of :func:`burst_variance` (same definitions as tttrlib)."""
    n_b = first.size
    n_total = mask_a.size
    gated = mask_a | mask_b
    first_c = np.clip(first, 0, max(n_total - 1, 0))
    last_c = np.clip(last, -1, n_total - 1)
    length = np.maximum(last_c - first_c + 1, 0)
    burst = np.repeat(np.arange(n_b), length)
    heads = np.concatenate(([0], np.cumsum(length)[:-1])).astype(np.int64)
    photon = (
        np.arange(burst.size, dtype=np.int64)
        - np.repeat(heads, length)
        + np.repeat(first_c, length)
    )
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
        mean=mean,
        sd=sd,
        ratio=p,
        chi2=np.where(binomial, chi2, np.nan),
        n_slices=k.astype(np.int64),
        mean_slice_photons=np.where(tested, sum_n / np.maximum(k, 1), np.nan),
        slice_photons=sn,
        slice_a=sa,
        slice_owner=so.astype(np.int64),
        ddof=ddof,
        engine="numpy",
        pooled=pooled,
        slice_duration=duration[counted],
        mode=mode,
        **stat,
    )


def _slice_ratios(
    result: VarianceResult, background: tuple[float, float] | None
) -> np.ndarray | None:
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
    stat: dict[str, Any] = dict(
        kind=result.kind, g_factor=result.g_factor, l1=result.l1, l2=result.l2
    )
    for b in np.flatnonzero((stops - starts > result.ddof) & np.isfinite(p)):
        windows = n[starts[b] : stops[b]]
        prob = p[b] if p_slice is None else p_slice[starts[b] : stops[b]]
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


def shot_noise_sd(
    ratio: np.ndarray, photons: np.ndarray | float, dispersion: float = 1.0
) -> np.ndarray:
    """Mean slice SD of a static ratio, ``sqrt(phi p (1 - p) / n)`` (the plotted static line)."""
    p = np.asarray(ratio, dtype=float)
    n = np.asarray(photons, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(
            n > 0, np.sqrt(max(dispersion, 0.0) * np.clip(p * (1 - p), 0, None) / n), np.nan
        )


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


# -- the generic analysis: any declared entry of variance_analyses.yaml ------------------------- #
@dataclasses.dataclass
class AnalysisResult:
    """One declared analysis of one burst table (for one detector of a per-detector analysis).

    Every per-burst array has one entry per row of the burst table it was computed on (NaN / -1
    where a burst was not tested or names no measurement).
    """

    analysis: str
    detector: str
    mean: np.ndarray
    sd: np.ndarray
    pooled: np.ndarray
    ratio: np.ndarray
    chi2: np.ndarray
    dof: np.ndarray
    p: np.ndarray
    bound: np.ndarray
    classes: np.ndarray
    n_slices: np.ndarray
    mean_slice_photons: np.ndarray
    selected: np.ndarray
    dispersion: float = 1.0
    parameters: dict = dataclasses.field(default_factory=dict)

    @property
    def tested(self) -> np.ndarray:
        return self.classes >= 0

    def source(self, name: str) -> np.ndarray:
        """The array a declared column's ``source`` names."""
        return np.asarray(getattr(self, name), dtype=float)

    def summary(self, alpha: float = 0.01) -> dict:
        """Counts: bursts, tested, static, dynamic, dynamic fraction; the population the
        dispersion was measured on, and how many of it fall below *alpha* (quasi-binomial)."""
        out = summary(self.classes)
        sel = self.selected & self.tested
        out.update(
            selected=int(self.selected.sum()),
            selected_tested=int(sel.sum()),
            selected_dynamic=int((sel & (self.classes == 0)).sum()),
            below_alpha=int((sel & (self.p < alpha)).sum()) if np.isfinite(self.p).any() else 0,
            dispersion=float(self.dispersion),
            quantile=float(self.parameters.get("quantile", 0.95)),
        )
        return out


def _settings(name: str, overrides: Mapping | None) -> dict:
    """The analysis's declared slicing and bound settings with *overrides* applied (flat keys:
    ``photons_per_slice``, ``window_ms``, ``mode``, ``clock``, ``min_photons``, ``min_slices``,
    ``quantile``, ``ddof``, ``fold_alternation``, ``population``, ``detectors``)."""
    spec = analysis(name)
    out = {
        **dict(spec.get("slices") or {}),
        "quantile": float(spec.get("quantile", 0.95)),
        "ddof": int(spec.get("ddof", 1)),
        "fold_alternation": True,
        "detectors": list(spec.get("per_detector") or ()),
    }
    disp = spec.get("dispersion")
    if isinstance(disp, Mapping) and disp.get("population") is not None:
        out["population"] = list(disp["population"])
    for key, value in dict(overrides or {}).items():
        if value is not None:
            out[key] = value
    return out


def _detector(setup: Mapping, name: str, role: str | None = None) -> dict | None:
    """The setup detector *name*, else the one of *role* (donor / acceptor under another name)."""
    detectors = dict((setup or {}).get("detectors") or {})
    if name in detectors:
        return dict(detectors[name])
    if role:
        from chisurf.core.fluorescence.burst.table import fret_detectors

        return fret_detectors(dict(setup or {})).get(role)
    return None


def _gate_mask(tttr, channels, gates, setup: Mapping) -> np.ndarray:
    """Per photon of *tttr*: in *channels* and inside a gate (setup channels, ``[start, stop)``;
    converted to the data's micro-time channels)."""
    import tttrlib

    from chisurf.core.fluorescence.burst.streams import (
        FULL_MICRO_TIME,
        ranges_in_data,
        ranges_to_inclusive,
    )

    width = tttrlib.setup_micro_time_resolution(dict(setup or {}))
    routing = np.asarray(tttr.routing_channels)
    on = np.isin(routing, [int(c) for c in channels])
    ranges = ranges_to_inclusive(gates) or [FULL_MICRO_TIME]
    if ranges == [FULL_MICRO_TIME]:
        return on
    micro = np.asarray(tttr.micro_times)
    inside = np.zeros(routing.size, dtype=bool)
    for lo, hi in ranges_in_data(ranges, width * 1e12 if width else None, tttr):
        inside |= (micro >= lo) & (micro <= hi)
    return on & inside


def streams(name: str, setup: Mapping, detector: str = "") -> tuple[dict, dict] | str:
    """The two streams of analysis *name* in *setup*: ``({channel: gates}, {channel: gates})``, or
    why the setup cannot give them (a string)."""
    import tttrlib

    spec = analysis(name)
    sides = []
    for key in ("a", "b"):
        side = spec[key]
        if isinstance(side, str):  # VV / VH of one detector
            det = _detector(setup, detector)
            if not det:
                return f"no {detector} detector"
            ch_p, ch_s = tttrlib.polarization_channels(det)
            if not ch_p or not ch_s or set(ch_p) & set(ch_s):
                return f"{detector} is not polarisation resolved (no separate VV and VH channels)"
            chs = ch_p if side == "VV" else ch_s
            sides.append({int(c): list(det.get("micro_time_ranges") or []) for c in chs})
            continue
        stream: dict = {}
        for det_name in side["detectors"]:
            det = _detector(setup, det_name, side.get("role"))
            if not det:
                return f"no {det_name} detector"
            for c in det.get("chs") or []:
                stream.setdefault(int(c), []).extend(
                    list(det.get("micro_time_ranges") or []) or [None]
                )
        sides.append(stream)
    return sides[0], sides[1]


def runnable(name: str, setup: Mapping) -> str | None:
    """Why analysis *name* cannot run on *setup* (``None``: it can, for at least one detector)."""
    reasons = []
    for det in detectors_of(name):
        got = streams(name, setup, det)
        if not isinstance(got, str):
            return None
        reasons.append(got)
    needed = analysis(name).get("needs", "other detectors")
    if len(reasons) > 1:  # one result per detector: each lacks the same
        return f"needs {needed}, which this setup does not have."
    return f"needs {needed}. In this setup: {'; '.join(reasons)}."


def _masks(tttr, sides, setup) -> tuple[np.ndarray, np.ndarray]:
    out = []
    for side in sides:
        mask = np.zeros(len(tttr), dtype=bool)
        for channel, gates in side.items():
            gates = [g for g in gates if g is not None]
            mask |= _gate_mask(tttr, [channel], gates, setup)
        out.append(mask)
    return out[0], out[1]


def _gates_in_data(tttr, sides, setup) -> list[tuple[int, int]]:
    """The inclusive gates of both streams in *tttr*'s micro-time channels (the excitation
    windows the alternation fold places its slots for)."""
    import tttrlib

    from chisurf.core.fluorescence.burst.streams import ranges_in_data, ranges_to_inclusive

    width = tttrlib.setup_micro_time_resolution(dict(setup or {}))
    out: list[tuple[int, int]] = []
    for side in sides:
        for gates in side.values():
            gates = [g for g in gates if g is not None]
            for r in ranges_in_data(
                ranges_to_inclusive(gates), width * 1e12 if width else None, tttr
            ):
                if r not in out:
                    out.append(r)
    return out


def _clock(tttr, setup, settings: dict, sides=()) -> tuple[dict, float, dict]:
    """The slicing keywords of :func:`burst_variance` on the clock the settings ask for, the
    seconds per unit of its time axis, and the provenance of the clock."""
    from chisurf.core.fluorescence.excitation.alternation_fold import (
        alternation_fold_for,
        fold_provenance,
    )

    resolution = float(tttr.header.macro_time_resolution)
    macro = np.asarray(tttr.macro_times, dtype=np.int64)
    clock = settings.get("clock", "macro")
    fold = None
    if clock in ("folded", "periods"):
        windows = _gates_in_data(tttr, sides, setup)
        fold = alternation_fold_for(
            tttr,
            windows or None,
            setup=None if windows else setup,
            enabled=bool(settings.get("fold_alternation", True)),
        )
    window_ms = settings.get("window_ms")
    if settings.get("mode", "photons") == "photons":
        return (
            {
                "mode": "photons",
                "photons_per_slice": int(settings["photons_per_slice"]),
                "time_axis": macro,
            },
            resolution,
            fold_provenance(None, False),
        )
    kwargs: dict = {"mode": "time"}
    if clock == "periods" and fold is not None:
        # whole alternation periods from the burst's first complete one
        period_s = float(fold.period) * resolution
        n = (
            max(1, int(np.ceil(float(window_ms or 0.0) * 1e-3 / period_s - 1e-9)))
            if window_ms
            else max(1, int(settings.get("periods", 2)))
        )
        axis = fold.cycles(macro, np.asarray(tttr.micro_times))
        kwargs.update(time_axis=axis, window_ticks=float(n), align_ticks=1.0)
        return kwargs, period_s, {**fold_provenance(fold, True), "window_periods": n}
    seconds = float(window_ms) * 1e-3 if window_ms else 2e-4
    if clock == "folded" and fold is not None:
        axis = fold.fold_tttr(tttr)
        resolution *= fold.tick_scale  # windows of one excitation's time, still real seconds
        kwargs.update(time_axis=np.asarray(axis, np.int64), window_ticks=seconds / resolution)
        return kwargs, resolution, fold_provenance(fold, True)
    kwargs.update(time_axis=macro, window_ticks=seconds / resolution)
    return kwargs, resolution, fold_provenance(None, clock != "macro")


def quasi_binomial(
    chi2: np.ndarray, dof: np.ndarray, selection: np.ndarray | None = None
) -> tuple[np.ndarray, float]:
    """p-values against the dispersion ``phi0`` the *selection* shares.

    ``phi0 = median(chi2/dof) / median_d(chi2.median(d) / d)`` over the selected bursts with
    ``dof >= 2``; ``p = chi2.sf(chi2 / phi0, dof)``: a burst is flagged only when it is more
    heterogeneous than the typical burst of its population.
    """
    from chisurf.core.math import special as stats

    chi2 = np.asarray(chi2, dtype=float)
    dof = np.asarray(dof)
    sel = np.ones(chi2.shape, bool) if selection is None else np.asarray(selection, bool)
    ok = sel & (dof >= 2) & np.isfinite(chi2)
    phi0 = 1.0
    if ok.any():
        ratio = float(np.median(stats.chi2.median(dof[ok]) / dof[ok]))
        phi0 = float(np.median(chi2[ok] / dof[ok]) / ratio)
    phi0 = phi0 if np.isfinite(phi0) and phi0 > 0 else 1.0
    with np.errstate(invalid="ignore"):
        p = np.where(dof > 0, stats.chi2.sf(chi2 / phi0, np.maximum(dof, 1)), np.nan)
    return p, phi0


def analyse(
    name: str,
    table: Mapping,
    tttrs: Mapping,
    setup: Mapping,
    overrides: Mapping | None = None,
    *,
    background_khz: Mapping[str, float] | None = None,
    n_mc: int = 300,
    seed: int = 11,
) -> dict[str, AnalysisResult]:
    """Analysis *name* of every burst of *table* (``First File``, ``First Photon``, ``Last Photon``).

    Parameters
    ----------
    table, tttrs
        The burst table and the photon streams its ``First File`` names.
    setup
        The detector setup the streams are taken from.
    overrides
        Settings over the declared ones (:func:`_settings`).
    background_khz
        Background rate per detector (kHz): mixed into the static simulations.

    Returns
    -------
    dict
        ``{detector: AnalysisResult}`` (``""`` for an analysis that is not per detector);
        detectors the setup cannot give are left out.
    """
    spec = analysis(name)
    settings = _settings(name, overrides)
    files = np.asarray(table["First File"])
    firsts = np.asarray(table["First Photon"]).astype(np.int64)
    lasts = np.asarray(table["Last Photon"]).astype(np.int64)
    n_rows = files.size
    kind = spec.get("statistic", "ratio")
    detectors = [d for d in (settings.get("detectors") or [""])] or [""]
    out: dict[str, AnalysisResult] = {}
    for det in detectors:
        sides = streams(name, setup, det)
        if isinstance(sides, str):
            continue
        det_spec = _detector(setup, det) if det else {}
        assert det_spec is not None  # streams() found it
        stat: dict[str, Any] = {"kind": kind}
        if kind == "anisotropy":
            stat.update(
                g_factor=float(det_spec.get("g_factor", 1.0) or 1.0),
                l1=float(det_spec.get("l1", 0.0) or 0.0),
                l2=float(det_spec.get("l2", 0.0) or 0.0),
            )
        arrays = {
            k: np.full(n_rows, np.nan)
            for k in ("mean", "sd", "pooled", "ratio", "chi2", "bound", "mean_slice_photons")
        }
        arrays["n_slices"] = np.zeros(n_rows)
        arrays["dof"] = np.zeros(n_rows)
        per_file = []
        clock_info: dict = {}
        for ff in dict.fromkeys(files.tolist()):
            tttr = tttrs.get(ff)
            if tttr is None:
                continue
            rows = np.flatnonzero(files == ff)
            mask_a, mask_b = _masks(tttr, sides, setup)
            kwargs, axis_seconds, clock_info = _clock(tttr, setup, settings, sides)
            res = burst_variance(
                firsts[rows],
                lasts[rows],
                mask_a,
                mask_b,
                tttr=tttr if native_engine() is not None else None,
                min_photons=int(settings.get("min_photons", 1)),
                min_slices=int(settings.get("min_slices", 2)),
                ddof=int(settings["ddof"]),
                **stat,
                **kwargs,
            )
            for key in ("mean", "sd", "pooled", "ratio", "chi2", "mean_slice_photons"):
                arrays[key][rows] = getattr(res, key)
            arrays["n_slices"][rows] = res.n_slices
            arrays["dof"][rows] = res.dof
            per_file.append((rows, res, axis_seconds))
        # the population a shared dispersion is measured on, then the bound
        disp = spec.get("dispersion")
        selected = np.isfinite(arrays["ratio"])
        p = np.full(n_rows, np.nan)
        phi0 = 1.0
        if isinstance(disp, Mapping) and disp.get("model") == "quasi_binomial":
            column_name = disp.get("column")
            values = (
                np.asarray(table[column_name], dtype=float)
                if column_name and column_name in table
                else arrays["pooled"]
            )
            lo, hi = (float(v) for v in settings.get("population", (-np.inf, np.inf)))
            with np.errstate(invalid="ignore"):
                selected = np.isfinite(values) & (values >= lo) & (values <= hi)
            p, phi0 = quasi_binomial(arrays["chi2"], arrays["dof"], selected)
        for rows, res, axis_seconds in per_file:
            background: tuple[float, float] | None = None
            rates = dict(background_khz or {})
            if rates:
                if isinstance(spec["a"], str):  # unpolarised background, half in each channel
                    half = 0.5 * float(rates.get(det, 0.0)) * 1e3 * axis_seconds
                    background = (half, half)
                else:
                    side_a, side_b = (
                        sum(float(rates.get(d, 0.0)) for d in spec[k]["detectors"])
                        * 1e3
                        * axis_seconds
                        for k in ("a", "b")
                    )
                    background = (side_a, side_b)
                if not any(background):
                    background = None
            arrays["bound"][rows] = static_bound(
                res,
                quantile=float(settings["quantile"]),
                n_mc=n_mc,
                seed=seed,
                dispersion=phi0,
                background=background,
            )
        classes = classify(arrays["sd"], arrays["bound"])
        parameters = {
            "analysis": name,
            "detector": det,
            "statistic": stat,
            **{k: v for k, v in settings.items() if k != "detectors"},
            "n_mc": int(n_mc),
            "seed": int(seed),
            "dispersion": float(phi0),
            "background_khz": dict(background_khz or {}) or None,
            "clock": clock_info,
            "engine": "tttrlib" if native_engine() is not None else "numpy",
            **{f"class_{k}": v for k, v in summary(classes).items()},
        }
        out[det] = AnalysisResult(
            analysis=name,
            detector=det,
            p=p,
            classes=classes,
            selected=selected,
            dispersion=float(phi0),
            parameters=parameters,
            **arrays,
        )
    return out


def store(name: str, results: Mapping[str, AnalysisResult], table, run) -> list[str]:
    """``<run>/<run name>``: the declared columns of every detector of *results*, one row per
    burst of *table*, under the analysis's operation type."""
    from chisurf.core.datastore import as_store, store_from_arrays, take_columns
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        as_table,
        destination_for,
        run_column,
        write_per_source,
    )

    spec = analysis(name)
    columns, units = {}, {}
    parameters: dict = {}
    for det, result in results.items():
        for entry in columns_of(name, det):
            columns[entry["column"]] = result.source(entry["source"])
            units[entry["column"]] = entry.get("units", "dimensionless")
        parameters[det or name] = result.parameters
    if not columns:
        return []
    base = as_store(table).copy()
    out = take_columns(as_table(base), ["First File", *run_column(base)])
    out.append_columns(store_from_arrays(columns))
    container, search_from = destination_for(run)
    return write_per_source(
        out,
        name=spec.get("run", name),
        artifact_kind="burst_table",
        operation_type=spec.get("operation", name),
        row_grain="burst",
        parameters=parameters if len(parameters) > 1 else next(iter(parameters.values())),
        derived_from="bursts",
        container=container,
        search_from=search_from,
        units=units,
    )


def read(name: str, run) -> dict[str, np.ndarray]:
    """The stored columns of analysis *name* in *run* (``{}`` when it has none), by column name."""
    from chisurf.core.fluorescence.burst.table import read_burst_table

    table = read_burst_table(str(run))
    out = {}
    for det in detectors_of(name):
        for entry in columns_of(name, det):
            if entry["column"] in table:
                out[entry["column"]] = np.asarray(table[entry["column"]], dtype=float)
    return out


def stored_run(name: str, run) -> tuple[dict[str, np.ndarray], dict]:
    """The columns and the settings of the newest result of analysis *name* in the container run
    *run* (``({}, {})``: none).

    A repeated analysis with other settings is stored beside the earlier one, the newest last.
    """
    from chisurf.core.fluorescence.burst.table import columns_from_data
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.pto import Measurement

    container, member = split_address(str(run))
    if container is None:
        return {}, {}
    wanted = f"{member}/{analysis(name).get('run', name)}"
    with Measurement.open(container) as measurement:
        found = [a.uid for a in measurement.artifacts() if a.name == wanted]
        if not found:
            return {}, {}
        settings = measurement.provenance(found[-1]).get("settings") or {}
        return columns_from_data(measurement.get_store(found[-1])), dict(settings)


def stored_background_khz(run) -> RunRates:
    """The background the pipeline stored for *run* (``{detector: kHz}``, empty: none or a folder;
    its ``reason``: why none was determined)
    (:func:`~chisurf.plugins.core.formats.fluorescence.run_background.stored_rates`)."""
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates, stored_rates

    container, member = split_address(str(run))
    if container is None:
        return RunRates()
    try:
        rates = stored_rates(container, str(member or "").strip("/"))
    except Exception:  # noqa: BLE001 - no stored background: the plain binomial bound
        return RunRates()
    return RunRates(
        {k: v for k, v in rates.items() if v > 0}, rates.reason, modelled=rates.modelled
    )


def analyse_run(
    run,
    setup: Mapping | None = None,
    analyses: Mapping[str, Mapping | None] | None = None,
    *,
    store_results: bool = True,
    use_background: bool = True,
    file_type: str | None = None,
) -> tuple[dict[str, dict[str, AnalysisResult]], list[str]]:
    """The declared analyses of a burst *run* (a container run, or a legacy burst folder).

    Parameters
    ----------
    analyses
        ``{name: overrides}`` of the analyses to run (default: every declared one).
    store_results
        Store each beside the bursts (:func:`store`).
    use_background
        Mix the run's stored background into the static bounds.

    Returns
    -------
    tuple
        ``{name: {detector: AnalysisResult}}`` and notes (what did not run, and why).
    """
    from pathlib import Path

    from chisurf.plugins.burst.burst_bva.core.computation import read_burst_analysis
    from chisurf.plugins.core.formats.pto import queue_writers

    if not setup:
        from chisurf.plugins.burst.workspace_io import run_setup

        setup = run_setup(run)
    setup = dict(setup or {})
    file_type = file_type or (setup.get("tttr_reading") or {}).get("file_type") or "PTO"
    table, tttrs = read_burst_analysis(Path(str(run)), file_type, pattern="bi4_bur")
    background = stored_background_khz(run) if use_background else None
    notes = []
    if background is not None:
        said = background.note("The static bounds are shot noise only")
        if said or not background:
            notes.append(said or "No stored background: the static bounds are shot noise only.")
    results: dict[str, dict[str, AnalysisResult]] = {}
    wanted = dict(analyses) if analyses is not None else {k: None for k in ANALYSES}
    # the results go into containers other background analyses write too: wait for them
    with queue_writers(120.0):
        for name, overrides in wanted.items():
            reason = runnable(name, setup)
            if reason is not None:
                notes.append(f"{analysis(name).get('label', name)} skipped: it {reason}")
                continue
            got = analyse(name, table, tttrs, setup, overrides, background_khz=background or None)
            for det in detectors_of(name):
                if (
                    det
                    and det not in got
                    and det in (dict(overrides or {}).get("detectors") or detectors_of(name))
                ):
                    why = streams(name, setup, det)
                    notes.append(f"{analysis(name).get('label', name)} {det}: {why}.")
            if not got:
                continue
            results[name] = got
            if store_results:
                store(name, got, table, run)
    return results, notes
