"""Burst variance analysis: one slicing engine and one static bound for BVA and SVA.

BVA and SVA ask the same question of a burst: does a two-stream photon ratio
``r = n_A / (n_A + n_B)`` scatter over the burst's slices more than shot noise allows?

========  =========================================  ===========================================
analysis  A / B                                      r, and what excess scatter means
========  =========================================  ===========================================
BVA       acceptor / donor (donor excitation)        proximity ratio: FRET dynamics
SVA       donor excitation / acceptor excitation     stoichiometry: bleaching, blinking, two
                                                     molecules in the focus
========  =========================================  ===========================================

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
    shares (1 for BVA; the quasi-binomial ``phi0`` for SVA). Because the bound takes the burst's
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
    "stored_sd",
    "summary",
]

#: The BVA SD column, and its name in containers written before the variance columns were unified.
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
    """The declared columns of one analysis (``"bva"`` or ``"sva"``)."""
    return [c for c in COLUMNS if c["analysis"] == analysis]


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

    @property
    def tested(self) -> np.ndarray:
        """Bursts with ``min_slices`` counted slices."""
        return np.isfinite(self.ratio)

    @property
    def dof(self) -> np.ndarray:
        """Degrees of freedom of :attr:`chi2` (slices - 1 where chi2 is defined, else 0)."""
        return np.where(np.isfinite(self.chi2), np.maximum(self.n_slices - 1, 0), 0).astype(np.int64)


_WARNED = False


def native_engine():
    """``tttrlib.BurstVariance``, or None when the installed tttrlib predates it."""
    try:
        import tttrlib
    except ImportError:  # pragma: no cover
        return None
    return getattr(tttrlib, "BurstVariance", None)


def _warn_fallback() -> None:
    global _WARNED
    if not _WARNED:
        _WARNED = True
        logging.warning(
            "burst variance: the installed tttrlib has no BurstVariance; the NumPy implementation "
            "of the same slicing runs instead (slower; static bounds from NumPy's generator). "
            "Rebuild tttrlib."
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
    native: bool | None = None,
) -> VarianceResult:
    """Slice every burst and reduce its slices to the statistics of ``n_A / (n_A + n_B)``.

    Parameters
    ----------
    first, last : ndarray of int
        Inclusive photon index range of every burst.
    mask_a, mask_b : ndarray of bool
        Per photon of the stream: in A, in B. Photons in neither are not counted.
    time_axis : ndarray of int, optional
        Per-photon time the ``"time"`` windows are cut on (macro times, a folded clock or
        period indices). Required for ``"time"``.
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
    native : bool, optional
        Force (True) or refuse (False) the tttrlib engine; default: tttrlib when it has it and
        *tttr* is given.

    Returns
    -------
    VarianceResult
    """
    if mode not in ("photons", "time"):
        raise ValueError(f"mode must be 'photons' or 'time', not {mode!r}")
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
    use_native = engine is not None and tttr is not None if native is None else bool(native)
    if use_native and (engine is None or tttr is None):
        raise RuntimeError("the tttrlib BurstVariance engine needs tttrlib >= BurstVariance and a TTTR")
    if not use_native and native is None and engine is None:
        _warn_fallback()
    if use_native:
        bv = engine(tttr)
        bv.set_masks(np.ascontiguousarray(mask_a, np.uint8), np.ascontiguousarray(mask_b, np.uint8))
        if mode == "time":
            bv.set_time_axis(np.ascontiguousarray(time_axis, np.int64))
        bv.compute(
            np.ascontiguousarray(np.stack([first, last], axis=1), np.int64),
            int(engine.TIME if mode == "time" else engine.PHOTONS),
            int(photons_per_slice), float(window_ticks), float(align_ticks), float(align_offset),
            int(min_photons), int(min_slices), int(ddof),
        )
        result = VarianceResult(
            mean=bv.mean, sd=bv.sd, ratio=bv.ratio, chi2=bv.chi2, n_slices=bv.n_slices,
            mean_slice_photons=bv.mean_slice_photons, slice_photons=bv.slice_photons,
            slice_a=bv.slice_a, slice_owner=bv.slice_owner, ddof=int(ddof), engine="tttrlib",
        )
        result._native = bv  # the bound is simulated by the same engine
        return result
    return _burst_variance_numpy(
        first, last, mask_a, mask_b, time_axis, mode, int(photons_per_slice), float(window_ticks),
        float(align_ticks), float(align_offset), int(min_photons), int(min_slices), int(ddof),
    )


def _burst_variance_numpy(first, last, mask_a, mask_b, time_axis, mode, photons_per_slice,
                          window_ticks, align_ticks, align_offset, min_photons, min_slices, ddof):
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
    if mode == "photons":
        rank = np.arange(burst.size) - np.searchsorted(burst, burst, side="left")
        per = np.bincount(burst, minlength=n_b)
        k_all = per // photons_per_slice
        slice_i = rank // photons_per_slice
        inside = slice_i < k_all[burst]
    else:
        t = np.asarray(time_axis, dtype=np.float64)[photon]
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
        r = sa / sn
        mean = np.where(tested, np.bincount(so, weights=r, minlength=n_b) / k, np.nan)
        dev2 = np.bincount(so, weights=(r - mean[so]) ** 2, minlength=n_b)
        dof = k - ddof
        sd = np.where(tested & (dof > 0), np.sqrt(dev2 / np.where(dof > 0, dof, 1)), np.nan)
        pw = p[so]
        term = (sa - sn * pw) ** 2 / (sn * pw * (1.0 - pw))
        chi2 = np.bincount(so, weights=np.nan_to_num(term, nan=0.0, posinf=0.0), minlength=n_b)
    binomial = tested & (p > 0) & (p < 1)
    return VarianceResult(
        mean=mean, sd=sd, ratio=p, chi2=np.where(binomial, chi2, np.nan),
        n_slices=k.astype(np.int64),
        mean_slice_photons=np.where(tested, sum_n / np.maximum(k, 1), np.nan),
        slice_photons=sn, slice_a=sa, slice_owner=so.astype(np.int64), ddof=ddof, engine="numpy",
    )


def static_bound(
    result: VarianceResult,
    *,
    quantile: float = 0.95,
    n_mc: int = 300,
    seed: int = 11,
    dispersion: float = 1.0,
) -> np.ndarray:
    """Per-burst static bound: *quantile* of the slice SD of simulated static molecules.

    Each tested burst is simulated *n_mc* times with its own slice photon numbers and pooled
    ratio (binomial), the SD taken with the result's ``ddof``, and scaled by ``sqrt(dispersion)``.

    Returns
    -------
    ndarray
        One bound per burst (NaN where untested).
    """
    native = getattr(result, "_native", None)
    if native is not None:
        return np.asarray(native.static_bound(float(quantile), int(n_mc), int(seed),
                                              float(dispersion), int(result.ddof)), dtype=float)
    p = np.asarray(result.ratio, dtype=float)
    bound = np.full(p.size, np.nan)
    owner = np.asarray(result.slice_owner, dtype=np.int64)
    n = np.asarray(result.slice_photons, dtype=np.int64)
    if owner.size == 0 or n_mc < 2:
        return bound
    rng = np.random.default_rng(seed)
    starts = np.searchsorted(owner, np.arange(p.size), side="left")
    stops = np.searchsorted(owner, np.arange(p.size), side="right")
    scale = np.sqrt(max(float(dispersion), 0.0))
    for b in np.flatnonzero((stops - starts > result.ddof) & np.isfinite(p)):
        windows = n[starts[b]:stops[b]]
        g = rng.binomial(np.broadcast_to(windows, (n_mc, windows.size)), p[b])
        bound[b] = np.quantile((g / windows).std(axis=1, ddof=result.ddof), quantile) * scale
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

