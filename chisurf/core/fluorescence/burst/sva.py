"""Stoichiometry variance analysis (SVA): burst variance analysis with S instead of E.

A doubly labelled molecule keeps its stoichiometry while it crosses the focus. A burst whose
stoichiometry changes *inside* the burst is something else: two molecules in the focus at once
(a donor-only and an acceptor-only one, or two labelled species), an acceptor that bleaches or
blinks slower than the window, or a dye that changes brightness. SVA finds those bursts the way
BVA finds conformational dynamics: by comparing the scatter of a sub-burst statistic with the
scatter shot noise alone produces.

Windows
    Every burst is cut into abutting windows of a fixed **time**, aligned to its first photon.
    Under µs-ALEX the window is a whole number of alternation periods (default 2), so every
    window samples donor and acceptor excitation equally -- a photon-count segment, as BVA uses,
    would fall inside one laser half-period and make S jump by the alternation alone. For PIE any
    fixed time window works. The trailing partial window is dropped.

Counts
    Per window ``n_G`` = donor-excitation photons of both detectors (``G|G`` + ``R|G``),
    ``n_R`` = acceptor-excitation photons (``R|R``), ``N = n_G + n_R``. Windows with
    ``N < n_min`` are dropped; a burst needs two windows to be tested.

Statistic
    With constant stoichiometry ``n_G | N`` is binomial with the burst's own ``p``::

        chi2 = sum_i (n_G,i - N_i p)^2 / (N_i p (1 - p)),   p = sum n_G / sum N,

    distributed as chi2 with ``k - 1`` degrees of freedom for ``k`` windows.

Quasi-binomial null
    The plain binomial over-flags: focus mismatch of the two lasers, background and fast
    blinking give every molecule some excess dispersion (on µs-ALEX data 7-13 % of the
    donor-only bursts fall below p = 0.01). So the p-value is taken against the dispersion the
    selected population shares, ``phi0 = median(chi2/dof) / median(chi2_dof)/dof`` over the
    selection, ``p = chi2.sf(chi2 / phi0, dof)``: a burst is flagged only when it is more
    heterogeneous than typical bursts of its own population.

Static region (the keep rule)
    BVA-style: every burst is simulated as a static molecule with its own window photon numbers
    ``N_i`` and its own S (binomial), the window-S SD of the simulations is scaled by
    ``sqrt(phi0)``, and its 99 % quantile is the burst's bound. A burst inside the bound is
    consistent with constant stoichiometry; one above it changed its S within the burst and is
    what the burst cleanup removes. Unlike a p-value threshold it takes the burst's own window
    photon numbers into account, which is what a BVA static line does.

The windowing, the counts and the static bound are the shared burst-variance engine
(:mod:`chisurf.core.fluorescence.burst.variance`, ``tttrlib.BurstVariance``) with A = donor
excitation, B = acceptor excitation. Stored per burst are ``SD(Sapp)`` and ``SVA Class`` (declared
in ``variance_columns.yaml``). The diagnostics (phi0, flagged fraction, window settings) are the
operation's parameters. The theory page is ``docs/concepts/sva.md``.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence

import numpy as np

from chisurf.core.fluorescence.burst import variance

__all__ = [
    "SvaResult",
    "COLUMNS",
    "compute_sva",
    "population_s",
    "quasi_binomial_p",
    "read_sva",
    "shot_noise_sd",
    "static_bound",
    "sva_from_photons",
    "window_ticks",
    "write_sva",
]

#: The run name of the stored result (``m.pto/<run>/sva``).
RUN_NAME = "sva"
#: The operation type the result is recorded under (``mmfdb_flr_ext.dic``).
OPERATION = "stoichiometry_variance_analysis"
#: An excitation period at least this long (seconds) is a µs alternation, and the windows are
#: whole periods; shorter is PIE (ns), where any fixed time window samples both lasers.
ALTERNATION_MIN_PERIOD_S = 1e-6
#: The PIE window when no length is given (seconds).
PIE_WINDOW_S = 2e-4


#: ``[{column, source, term, units, description}]`` -- what a stored SVA result holds: its two
#: entries of the unified ``variance_columns.yaml`` (``SD(Sapp)``, ``SVA Class``).
COLUMNS: list[dict] = variance.columns_of("sva")


@dataclasses.dataclass
class SvaResult:
    """Per-burst SVA of one burst run (arrays of one entry per burst, NaN where untested)."""

    chi2: np.ndarray
    dof: np.ndarray
    p_binomial: np.ndarray
    p: np.ndarray
    s: np.ndarray
    s_sd: np.ndarray
    n_window: np.ndarray
    windows: np.ndarray
    bound: np.ndarray
    selected: np.ndarray
    phi0: float
    window_ticks: int
    window_s: float
    n_min: int
    parameters: dict = dataclasses.field(default_factory=dict)

    @property
    def tested(self) -> np.ndarray:
        """Bursts with a p-value (two or more windows and ``0 < S < 1``)."""
        return np.isfinite(self.p)

    def source(self, name: str) -> np.ndarray:
        """The array a declared column's ``source`` names."""
        return np.asarray(getattr(self, name), dtype=float)

    @property
    def static(self) -> np.ndarray:
        """1 inside the static region (or untested: kept), 0 above the burst's bound."""
        return (~self.outside).astype(float)

    @property
    def sva_class(self) -> np.ndarray:
        """Burst classifier: 1 = static burst, 0 = dynamic / flagged burst, -1 = untested."""
        cls = np.full(self.p.shape, -1.0, dtype=float)
        tested = self.tested
        cls[tested & (~self.outside)] = 1.0
        cls[tested & self.outside] = 0.0
        return cls

    @property
    def outside(self) -> np.ndarray:
        """Bursts whose window-S SD is above their static bound: S changed within the burst."""
        with np.errstate(invalid="ignore"):
            return np.isfinite(self.bound) & (self.s_sd > self.bound)

    def summary(self, alpha: float = 0.01) -> dict:
        """Counts of the selection: tested, outside the static region, below p = *alpha*, phi0."""
        sel = self.selected & self.tested
        flagged = sel & self.outside
        return {
            "bursts": int(self.p.size),
            "selected": int(self.selected.sum()),
            "tested": int(sel.sum()),
            "flagged": int(flagged.sum()),
            "flagged_fraction": float(flagged.sum() / max(int(sel.sum()), 1)),
            "below_alpha": int((sel & (self.p < alpha)).sum()),
            "quantile": float(self.parameters.get("quantile", 0.99)),
            "alpha": float(alpha),
            "phi0": float(self.phi0),
            "window_ms": float(self.window_s * 1e3),
        }


def window_ticks(header, periods: int = 2, window_ms: float | None = None) -> tuple[int, float]:
    """The SVA window in macro-time ticks and seconds for a measurement *header*.

    Under µs-ALEX (excitation period >= 1 µs: the micro time is the alternation phase) the window
    is *periods* whole periods -- or *window_ms* rounded up to whole periods. Under PIE it is
    *window_ms* (default 0.2 ms).

    Parameters
    ----------
    header : tttrlib.TTTRHeader
        ``macro_time_resolution``, ``micro_time_resolution``, ``number_of_micro_time_channels``.
    periods : int
        Alternation periods per window (µs-ALEX).
    window_ms : float, optional
        Window length in milliseconds.

    Returns
    -------
    tuple of (int, float)
        Ticks and seconds.
    """
    macro = float(header.macro_time_resolution)
    period_s = float(header.number_of_micro_time_channels) * float(header.micro_time_resolution)
    if period_s >= ALTERNATION_MIN_PERIOD_S:
        per = max(1, int(round(period_s / macro)))
        n = int(periods)
        if window_ms is not None:
            n = max(1, int(np.ceil(window_ms * 1e-3 / (per * macro) - 1e-9)))
        ticks = n * per
    else:
        seconds = (window_ms * 1e-3) if window_ms is not None else PIE_WINDOW_S
        ticks = max(1, int(round(seconds / macro)))
    return ticks, ticks * macro


def sva_from_photons(
    macro: np.ndarray,
    green: np.ndarray,
    red: np.ndarray,
    first: np.ndarray,
    last: np.ndarray,
    width: int,
    n_min: int = 5,
    whole_periods: bool = False,
    tttr=None,
) -> dict[str, np.ndarray]:
    """Window counts and the binomial chi² of every burst.

    Parameters
    ----------
    macro : ndarray of int
        Macro times of the photon stream the burst indices point into (raw, or folded µs-ALEX
        times; windows start at a burst's earliest photon).
    green, red : ndarray of bool
        Per photon: donor excitation (both detectors), acceptor excitation.
    first, last : ndarray of int
        Inclusive photon index range of every burst.
    width : int
        Window length in macro-time ticks.
    n_min : int
        Fewest photons a window needs to count.
    whole_periods : bool
        *macro* are alternation-period indices (the folded clock, counted in periods) and
        *width* is periods per window: windows start at a burst's first *complete* period, so
        the partial first and last period (cut by the burst search at an arbitrary phase) are
        not counted.
    tttr : tttrlib.TTTR, optional
        The stream the indices point into: the windows are cut by ``tttrlib.BurstVariance``.
        Without it the NumPy implementation of the same windowing runs.

    Windows span the burst's earliest to latest *counted* photon (donor or acceptor
    excitation); photons in neither stream do not move the window grid.

    Returns
    -------
    dict
        ``chi2``, ``dof``, ``s``, ``s_sd``, ``n_window`` and ``windows`` per burst; NaN (``dof``
        0) where a burst has fewer than two windows of ``n_min`` photons, or ``S`` is 0 or 1.
    """
    res = variance.burst_variance(
        first, last, np.asarray(green, bool), np.asarray(red, bool),
        time_axis=np.asarray(macro, dtype=np.int64), tttr=tttr, mode="time",
        window_ticks=float(width), align_ticks=1.0 if whole_periods else 0.0,
        min_photons=int(n_min), min_slices=2, ddof=1,
    )
    tested = res.tested
    out = {
        "chi2": res.chi2,
        "dof": res.dof,
        "s": res.ratio,
        "s_sd": np.where(tested, res.sd, np.nan),
        "n_window": res.mean_slice_photons,
        "windows": res.n_slices.astype(np.int64),
        "window_n": res.slice_photons.astype(np.int64),
        "window_owner": res.slice_owner.astype(np.int64),
        "variance": res,
    }
    return out


def static_bound(
    window_n: np.ndarray,
    window_owner: np.ndarray,
    s: np.ndarray,
    phi0: float,
    *,
    q: float = 0.99,
    n_mc: int = 300,
    seed: int = 11,
    result: "variance.VarianceResult | None" = None,
    background: tuple[float, float] | None = None,
) -> np.ndarray:
    """Per-burst upper bound (quantile *q*) of the window-S SD of a static molecule.

    :func:`chisurf.core.fluorescence.burst.variance.static_bound` with the windows of SVA: each
    tested burst is simulated *n_mc* times with its own window photon numbers and its own S
    (binomial), the SD (ddof 1) is scaled by ``sqrt(phi0)``, the dispersion every molecule of the
    population shares.

    Parameters
    ----------
    window_n, window_owner : ndarray of int
        Photon number of every tested window and the burst it belongs to (:func:`sva_from_photons`).
    s : ndarray
        Per-burst S (NaN: untested).
    phi0 : float
        Shared dispersion (:func:`quasi_binomial_p`).
    result : VarianceResult, optional
        The engine result the windows came from (``sva_from_photons(...)["variance"]``): the
        bound is then simulated by the same engine (tttrlib when it cut the windows).

    Returns
    -------
    ndarray
        The bound per burst (NaN where untested).
    """
    if result is None:
        s = np.asarray(s, dtype=float)
        empty = np.full(s.size, np.nan)
        result = variance.VarianceResult(
            mean=empty, sd=empty, ratio=s, chi2=empty, n_slices=np.zeros(s.size, np.int64),
            mean_slice_photons=empty, slice_photons=np.asarray(window_n, np.int64),
            slice_a=np.zeros(np.size(window_n), np.int64),
            slice_owner=np.asarray(window_owner, np.int64), ddof=1, engine="numpy",
        )
    return variance.static_bound(result, quantile=q, n_mc=n_mc, seed=seed, dispersion=phi0,
                                 background=background)


def quasi_binomial_p(
    chi2: np.ndarray, dof: np.ndarray, selection: np.ndarray | None = None
) -> tuple[np.ndarray, float]:
    """p-values against the dispersion ``phi0`` the selection shares.

    ``phi0 = median(chi2/dof) / median_d(chi2.median(d) / d)`` over the selected bursts with
    ``dof >= 2``: the median reduced chi² of the population relative to what a pure binomial
    gives. Every molecule of the population shares it (focus mismatch, background, blinking
    faster than the window), so a burst is flagged only when it is more heterogeneous than the
    typical burst of its population.

    Parameters
    ----------
    chi2, dof : ndarray
        Per burst (NaN / 0 where untested).
    selection : ndarray of bool, optional
        The population ``phi0`` is measured on (default: every tested burst).

    Returns
    -------
    tuple of (ndarray, float)
        p-values (NaN where untested) and ``phi0``.
    """
    from scipy import stats

    chi2 = np.asarray(chi2, dtype=float)
    dof = np.asarray(dof)
    sel = np.ones(chi2.shape, bool) if selection is None else np.asarray(selection, bool)
    ok = sel & (dof >= 2) & np.isfinite(chi2)
    if ok.any():
        ratio = float(np.median(stats.chi2.median(dof[ok]) / dof[ok]))
        phi0 = float(np.median(chi2[ok] / dof[ok]) / ratio)
    else:
        phi0 = 1.0
    phi0 = phi0 if np.isfinite(phi0) and phi0 > 0 else 1.0
    with np.errstate(invalid="ignore"):
        p = np.where(dof > 0, stats.chi2.sf(chi2 / phi0, np.maximum(dof, 1)), np.nan)
    return p, phi0


def shot_noise_sd(s: np.ndarray, n_window: float, phi0: float = 1.0) -> np.ndarray:
    """The window-S standard deviation shot noise alone gives: ``sqrt(phi0 S(1-S) / <N>)``."""
    s = np.asarray(s, dtype=float)
    return np.sqrt(phi0 * s * (1.0 - s) / max(float(n_window), 1e-12))


def _streams(setup: Mapping):
    from chisurf.core.experiments.pda2c.burstwise import Stream
    from chisurf.core.fluorescence import detector_names as names

    detectors = (setup or {}).get("detectors") or {}
    missing = [d for d in (names.DONOR, names.ACCEPTOR, names.ACCEPTOR_DIRECT) if d not in detectors]
    if missing:
        raise ValueError(
            f"the detector setup has no {', '.join(missing)}: SVA needs the donor and acceptor "
            "detector under donor excitation and the acceptor under acceptor excitation"
        )
    return (
        Stream.from_detector(detectors[names.DONOR]),
        Stream.from_detector(detectors[names.ACCEPTOR]),
        Stream.from_detector(detectors[names.ACCEPTOR_DIRECT]),
    )


def _in_data_channels(streams, setup: Mapping, tttr):
    """*streams* with their gates converted from the setup's micro-time channels to *tttr*'s.

    A setup recorded at 32 ps applied to 8 ps data would otherwise gate a quarter of the window.
    Without a known setup resolution the gates are taken as data channels (unchanged).
    """
    from tttrlib import setup_micro_time_resolution

    from chisurf.core.experiments.pda2c.burstwise import Stream
    from chisurf.core.fluorescence.burst.streams import ranges_in_data

    width = setup_micro_time_resolution(dict(setup or {}))
    if not width:
        return tuple(streams)
    out = []
    for stream in streams:
        ranges = ranges_in_data([stream.micro_time_range], width * 1e12, tttr)
        out.append(Stream(stream.channels, tuple(ranges[0])) if ranges else stream)
    return tuple(out)


def population_s(table: Mapping, fallback: np.ndarray | None = None) -> tuple[np.ndarray, str]:
    """The stoichiometry a population is selected on: the accurate ``S`` the Accurate-FRET step
    stored beside the bursts, else the raw ``S`` of the gated photon counts of the table, else
    *fallback*.

    Returns
    -------
    tuple of (ndarray, str)
        Per-burst S and which one it is.
    """
    if "S" in table:
        return np.asarray(table["S"], dtype=float), "accurate S (stored calibration)"
    try:
        from chisurf.plugins.burst.accurate_fret.core import guess_columns

        guess = guess_columns(list(table))
        dd, da, aa = (np.asarray(table[guess[k]], dtype=float) for k in ("i_dd", "i_da", "i_aa"))
    except Exception:  # noqa: BLE001 - a table without gated streams: the caller's own S
        if fallback is None:
            raise
        return np.asarray(fallback, dtype=float), "raw S (SVA windows)"
    with np.errstate(invalid="ignore", divide="ignore"):
        return (dd + da) / (dd + da + aa), "raw S (no stored calibration)"


def _selection(table: Mapping, s: np.ndarray, s_range: Sequence[float]) -> np.ndarray:
    """The population phi0 is measured on: the S window on :func:`population_s`."""
    values, _source = population_s(table, s)
    lo, hi = float(s_range[0]), float(s_range[1])
    with np.errstate(invalid="ignore"):
        return np.isfinite(values) & (values >= lo) & (values <= hi)


def compute_sva(
    run: str,
    setup: Mapping | None = None,
    *,
    periods: int = 2,
    window_ms: float | None = 1.0,
    n_min: int = 5,
    s_range: Sequence[float] = (-0.2, 1.2),
    quantile: float = 0.95,
    n_mc: int = 300,
    seed: int = 11,
    tttr=None,
    table: Mapping | None = None,
    fold_alternation: bool = True,
    background_khz: Mapping[str, float] | None = None,
) -> SvaResult:
    """SVA of every burst of a container run.

    Under µs-ALEX the windows are cut on the folded clock by default
    (:mod:`chisurf.core.fluorescence.excitation.alternation_fold`): a window is ``periods`` whole
    alternation periods counted from the burst's first *complete* period, so the partial first
    and last period -- where the burst search cut one excitation's window -- no longer enter the
    first and last window. Recorded in ``parameters["alternation_fold"]`` (``window_ticks`` is
    then in folded ticks). Windows shorter than a period are not offered on either clock: the two
    excitation gates do not fill their slots equally, so a sub-period window would see S vary
    with its position in the period.

    Parameters
    ----------
    run : str
        A container run (``m.pto/<run>``).
    setup : mapping, optional
        The detector setup (``detectors`` with ``G|G``, ``R|G``, ``R|R``); default: the one the
        container stores beside its background.
    periods : int
        µs-ALEX: alternation periods per window.
    window_ms : float, optional
        Window length; under µs-ALEX rounded up to whole periods. PIE default 0.2 ms.
    n_min : int
        Fewest photons a window needs.
    s_range : sequence of float
        The population ``phi0`` is measured on (accurate S when stored).
    quantile, n_mc, seed : float, int, int
        The static region: quantile of *n_mc* static simulations per burst (:func:`static_bound`).
    tttr : tttrlib.TTTR, optional
        The run's photon stream, if already open.
    table : mapping, optional
        The run's burst table, if already read.
    fold_alternation : bool
        Fold the µs-ALEX alternation out of the clock (default; no effect on PIE data).
    background_khz : mapping, optional
        Background rate per detector (``G|G``, ``R|G``, ``R|R``; kHz), mixed into the static
        simulations (:func:`chisurf.core.fluorescence.burst.variance.static_bound`).
    """
    from chisurf.core.fluorescence.burst.table import read_burst_table
    from chisurf.plugins.core.formats.address import split_address

    container, member = split_address(str(run))
    if container is None or not member:
        raise ValueError(f"{run}: SVA reads a container run, e.g. m.pto/<run>")
    if setup is None:
        from chisurf.plugins.burst.alex_suite.gui.alternation_model import container_setup

        setup = container_setup(container)
    donor, acceptor, direct = _streams(setup)
    if table is None:
        table = read_burst_table(str(run))
    if tttr is None:
        from chisurf.plugins.core.formats.staging import open_tttr

        tttr = open_tttr(str(container))
    from chisurf.core.fluorescence.excitation.alternation_fold import (
        alternation_fold_for,
        fold_provenance,
    )

    donor, acceptor, direct = _in_data_channels((donor, acceptor, direct), setup, tttr)
    ticks, seconds = window_ticks(tttr.header, periods, window_ms)
    fold = alternation_fold_for(tttr, setup=setup, enabled=fold_alternation)
    routing = np.asarray(tttr.routing_channels)
    micro = np.asarray(tttr.micro_times)
    macro, width = np.asarray(tttr.macro_times), ticks
    axis_seconds = float(tttr.header.macro_time_resolution)  # seconds per unit of the window axis
    if fold is not None:
        axis_seconds *= float(fold.period)  # the folded axis counts whole periods
        # folded: a window is a number of whole periods from the first complete one
        width = max(1, int(round(ticks / fold.period)))
        macro = fold.cycles(macro, micro)
        ticks = width * fold.slot_length
    green = donor.mask(routing, micro) | acceptor.mask(routing, micro)
    red = direct.mask(routing, micro)
    counts = sva_from_photons(
        macro,
        green,
        red,
        np.asarray(table["First Photon"]),
        np.asarray(table["Last Photon"]),
        width,
        n_min,
        whole_periods=fold is not None,
        tttr=tttr,
    )
    from scipy import stats

    selected = _selection(table, counts["s"], s_range)
    with np.errstate(invalid="ignore"):
        binomial = np.where(
            counts["dof"] > 0, stats.chi2.sf(counts["chi2"], np.maximum(counts["dof"], 1)), np.nan
        )
    p, phi0 = quasi_binomial_p(counts["chi2"], counts["dof"], selected)
    from chisurf.core.fluorescence import detector_names as names

    background = None
    if background_khz:
        rates = {k: float(v) for k, v in background_khz.items()}
        a_khz = rates.get(names.DONOR, 0.0) + rates.get(names.ACCEPTOR, 0.0)
        b_khz = rates.get(names.ACCEPTOR_DIRECT, 0.0)
        background = (a_khz * 1e3 * axis_seconds, b_khz * 1e3 * axis_seconds)
    bound = static_bound(counts["window_n"], counts["window_owner"], counts["s"], phi0,
                         q=quantile, n_mc=n_mc, seed=seed, result=counts["variance"],
                         background=background)
    parameters = {
        "periods": int(periods),
        "window_ms": None if window_ms is None else float(window_ms),
        "window_ticks": int(ticks),
        "alternation_fold": fold_provenance(fold, fold_alternation),
        "n_min": int(n_min),
        "s_range": [float(s_range[0]), float(s_range[1])],
        "phi0": float(phi0),
        "quantile": float(quantile),
        "n_mc": int(n_mc),
        "seed": int(seed),
        "keep_rule": "window-S SD inside the static region (quantile of binomial simulations x sqrt(phi0))",
        "engine": counts["variance"].engine,
        "background_khz": None if not background_khz else {k: float(v) for k, v in background_khz.items()},
        "tested": int(np.isfinite(p).sum()),
        "dynamic": int((np.isfinite(bound) & (counts["s_sd"] > bound)).sum()),
        "statistic": "binomial chi2 of donor-excitation photons over windows; quasi-binomial p",
    }
    return SvaResult(
        chi2=counts["chi2"],
        dof=counts["dof"],
        p_binomial=binomial,
        p=p,
        s=counts["s"],
        s_sd=counts["s_sd"],
        n_window=counts["n_window"],
        windows=counts["windows"],
        bound=bound,
        selected=selected,
        phi0=phi0,
        window_ticks=int(ticks),
        window_s=float(seconds),
        n_min=int(n_min),
        parameters=parameters,
    )


def write_sva(run: str, result: SvaResult) -> list[str]:
    """Store *result* beside the bursts: ``<run>/sva``, one row per burst, declared columns.

    The burst table and ndX read the run's results by name, so the columns appear beside the
    burst's other properties.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_container import write_per_source

    n = int(result.p.size)
    table = {"First File": np.asarray([""] * n, dtype=object)}
    units = {}
    for entry in COLUMNS:
        table[entry["column"]] = result.source(entry["source"])
        units[entry["column"]] = entry.get("units", "dimensionless")
    return write_per_source(
        table,
        container=str(run),
        name=RUN_NAME,
        artifact_kind="burst_table",
        operation_type=OPERATION,
        algorithm="variance",
        row_grain="burst",
        parameters=result.parameters,
        derived_from="bursts",
        units=units,
    )


def read_sva(run: str) -> dict[str, np.ndarray]:
    """The stored SVA columns of *run* (``{}`` when it has none), by declared column name."""
    from chisurf.core.fluorescence.burst.table import read_burst_table

    table = read_burst_table(str(run))
    return {e["column"]: np.asarray(table[e["column"]], dtype=float)
            for e in COLUMNS if e["column"] in table}
