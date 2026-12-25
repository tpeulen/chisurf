"""Burst-wise two-colour PDA of a selected burst population.

The reader (:class:`~chisurf.core.experiments.pda2c.reader.Pda2cReader`) reads
whole photon streams or *every* burst of a run. A FRET analysis of ALEX/PIE
data needs a population instead — the doubly labelled molecules, picked by
their stoichiometry — and needs the photons counted in the *donor-excitation*
window only, because under alternation the acceptor detector also sees the
acceptor-excitation photons, which are not FRET signal.

This module builds that histogram:

1. **select** the bursts of a container run (``m.pto/<run>``) by stoichiometry
   and photon number, on the accurate values the Accurate-FRET step stored
   beside the bursts when there are any (else the raw ``S``);
2. **segment** every selected burst into abutting windows of exactly ``T``,
   started at the burst's own first photon, keeping complete windows only —
   so the observation time, and with it the background per window
   (rate × ``T``), is a constant rather than a distribution. Under µs-ALEX the
   windows run on the folded clock by default
   (:mod:`chisurf.core.fluorescence.excitation.alternation_fold`): a window of
   real length ``T`` then always holds the donor-excitation time ``T / tick_scale``
   rather than two or three half-periods depending on where it starts;
3. **count** the green and red photons of each window inside each colour's
   micro-time gate (donor excitation);
4. return a PDA :class:`~chisurf.core.data.DataCurve` the PDA models fit, and
   that a ChiSurf session (``*.cs.pto``) stores and reopens.

:func:`apply_accurate_corrections` writes the Hellenkamp factors (α, β, γ, δ)
of the same calibration onto a PDA model's nuisance group, in the model's
own detection/excitation parametrisation.

The concept page is ``docs/concepts/pda2c.md``; the workflow is
``docs/guides/11_pda2c.md`` (*PDA of a selected burst population*).
"""

from __future__ import annotations

import dataclasses
import pathlib
from collections.abc import Mapping, Sequence

import numpy as np

__all__ = [
    "BurstPopulation",
    "Stream",
    "accurate_calibration",
    "apply_accurate_corrections",
    "pda_curve",
    "select_bursts",
    "window_counts",
]


@dataclasses.dataclass(frozen=True)
class Stream:
    """One detection colour: routing channels and an inclusive micro-time gate."""

    channels: tuple[int, ...]
    micro_time_range: tuple[int, int]

    @classmethod
    def from_detector(cls, detector: Mapping) -> Stream:
        """From a setup detector (``{"chs": [...], "micro_time_ranges": [[start, stop)]}``)."""
        ranges = detector.get("micro_time_ranges") or [[0, 2**31]]
        start, stop = (int(v) for v in ranges[0])
        return cls(tuple(int(c) for c in detector["chs"]), (start, stop - 1))

    def mask(self, routing: np.ndarray, micro: np.ndarray) -> np.ndarray:
        """``True`` for the photons of this stream."""
        lo, hi = self.micro_time_range
        return np.isin(routing, self.channels) & (micro >= lo) & (micro <= hi)


@dataclasses.dataclass
class BurstPopulation:
    """The bursts picked for PDA, as photon index ranges of the run's stream."""

    first: np.ndarray
    last: np.ndarray
    rows: np.ndarray
    n_total: int
    s_source: str

    def __len__(self) -> int:
        return int(self.first.size)


def _run_columns(run: str) -> dict:
    from chisurf.core.fluorescence.burst.table import read_burst_table

    return read_burst_table(run)


def accurate_calibration(run: str) -> dict:
    """The accurate-FRET record stored beside *run*'s bursts (``{}``: none).

    Returns
    -------
    dict
        ``{"E", "S", "Population"}`` per burst and the factors ``alpha``,
        ``beta``, ``gamma``, ``delta``, ``r0`` — as the Accurate-FRET step
        (window or ``csc accurate-fret``) wrote them.
    """
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.pto import Measurement

    container, member = split_address(str(run))
    if container is None or not member:
        return {}
    prefix = member.rstrip("/") + "/"
    out: dict = {}
    with Measurement.open(container, writable=False) as m:
        records = [(a.uid, m.provenance(a.uid)) for a in m.artifacts()]
        # The run's burst table, then what was derived from it: the accurate values
        # name the table as their parent, the calibration names the accurate values.
        tables = {
            uid
            for uid, p in records
            if p.get("kind") == "burst_table" and str(p.get("name", "")).startswith(prefix)
        }
        accurate = [
            uid
            for uid, p in records
            if p.get("name") == "accurate fret" and tables & set(p.get("parents") or [])
        ]
        if not accurate:
            return {}
        values_uid = accurate[-1]  # newest
        calibration = [
            uid
            for uid, p in records
            if p.get("name") == "accurate fret calibration"
            and values_uid in set(p.get("parents") or [])
        ]
        for uid, keys, scalar in (
            (values_uid, ("E", "S", "Population"), False),
            *(
                ((calibration[-1], ("alpha", "beta", "gamma", "delta", "r0"), True),)
                if calibration
                else ()
            ),
        ):
            store = m.get_store(uid)
            columns = {store.column(i).name(): store.column(i) for i in range(store.n_columns())}
            for key in keys:
                if key not in columns:
                    continue
                values = np.asarray(columns[key].numpy())
                if scalar:
                    if values.size:
                        out[key] = float(values[0])
                else:
                    out[key] = values
    return out


def select_bursts(
    run: str,
    *,
    s_range: tuple[float, float] = (0.3, 0.75),
    min_photons: int = 0,
    max_photons: int | None = None,
    population: int | None = None,
    use_accurate: bool = True,
    columns: Mapping | None = None,
    mask: np.ndarray | None = None,
    mask_name: str = "",
) -> BurstPopulation:
    """Pick the bursts of *run* inside a stoichiometry window.

    Parameters
    ----------
    run : str
        A container run (``m.pto/<run>``).
    s_range : tuple of float
        Inclusive stoichiometry window; the doubly labelled population.
    min_photons, max_photons : int
        Burst photon-number window (all photons of the burst).
    population : int, optional
        Restrict to one Accurate-FRET population label (``0``, ``1``, …).
    use_accurate : bool
        Use the accurate ``S`` stored beside the bursts when there is one;
        otherwise the uncorrected ``S`` of the gated photon counts.
    columns : mapping, optional
        The run's columns, if already read.
    mask : ndarray of bool, optional
        One entry per burst of the run: further filters the selection must pass
        (photobleaching / blinking filters such as |T_GX - T_RR| or ALEX-2CDE).
    mask_name : str
        What *mask* stands for, recorded with the selection.
    """
    from chisurf.plugins.burst.accurate_fret.core import guess_columns

    table = dict(columns) if columns is not None else _run_columns(run)
    first = np.asarray(table["First Photon"], dtype=np.int64)
    last = np.asarray(table["Last Photon"], dtype=np.int64)
    n = np.asarray(table["Number of Photons"], dtype=float)

    stored = accurate_calibration(run) if use_accurate else {}
    if "S" in stored and np.asarray(stored["S"]).size == first.size:
        s = np.asarray(stored["S"], dtype=float)
        source = "accurate S (stored calibration)"
    else:
        guess = guess_columns(list(table))
        dd, da, aa = (np.asarray(table[guess[k]], dtype=float) for k in ("i_dd", "i_da", "i_aa"))
        with np.errstate(invalid="ignore", divide="ignore"):
            s = (dd + da) / (dd + da + aa)
        source = "raw S (no stored calibration)"

    keep = np.isfinite(s) & (s >= s_range[0]) & (s <= s_range[1]) & (n >= min_photons)
    if max_photons is not None:
        keep &= n <= max_photons
    if population is not None and "Population" in stored:
        keep &= np.asarray(stored["Population"]) == int(population)
    if mask is not None:
        mask = np.asarray(mask, dtype=bool)
        if mask.shape != keep.shape:
            raise ValueError(f"mask has {mask.size} entries, the run {keep.size} bursts")
        keep &= mask
        source += f"; filtered by {mask_name or 'a burst mask'}"
    rows = np.flatnonzero(keep)
    return BurstPopulation(first[rows], last[rows], rows, int(first.size), source)


def window_counts(
    tttr,
    population: BurstPopulation,
    green: Stream,
    red: Stream,
    window_length: float,
    fold=None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Green and red counts of every complete time window of every selected burst.

    A burst ``[first, last]`` is cut into windows ``[t0 + kT, t0 + (k+1)T)``
    from its earliest photon ``t0``; a window that is not entirely inside the
    burst (the remainder at its end) is dropped, so every kept window lasted
    exactly ``T``.

    With *fold* (an :class:`~chisurf.core.fluorescence.excitation.alternation_fold.AlternationFold`)
    the windows are cut on the folded clock, ``T`` still in real seconds (one folded tick is
    ``tick_scale`` macro ticks), from the start of the burst's first *complete* alternation
    period to the start of its last: the partial periods at the edges, cut by the burst search at
    an arbitrary phase, would give the first window less donor-excitation time than the others.

    Returns
    -------
    green, red : ndarray of int
        Gated counts per window.
    burst : ndarray of int
        Index into *population* of each window's burst.
    """
    routing = np.asarray(tttr.routing_channels)
    micro = np.asarray(tttr.micro_times)
    if fold is not None:
        macro = fold.fold_tttr(tttr)
        cycles = fold.cycles(tttr.macro_times, micro)
        starts = fold.cycle_starts(macro, micro)
    else:
        macro = np.asarray(tttr.macro_times, dtype=np.int64)
    resolution = float(tttr.header.macro_time_resolution) * (
        fold.tick_scale if fold is not None else 1.0
    )
    ticks = float(window_length) / resolution
    if abs(ticks - round(ticks)) < 1e-9 * ticks:
        # 1 ms / 12.5 ns is 80000.00000000001 in floating point; a photon on the boundary
        # would land in the earlier window.
        ticks = float(round(ticks))

    in_g = green.mask(routing, micro)
    in_r = red.mask(routing, micro)
    g_out, r_out, b_out = [], [], []
    for index, (a, b) in enumerate(zip(population.first, population.last)):
        t = macro[a : b + 1]
        if t.size == 0:
            continue
        if fold is None:
            t0, t_end = t[0], t[-1]
        else:
            cyc = cycles[a : b + 1]
            c_min, c_max = cyc.min(), cyc.max()
            # cycle starts are exactly slot_length apart within a file
            t0 = starts[a] - (cyc[0] - c_min - 1) * fold.slot_length
            t_end = t0 + (c_max - c_min - 1) * fold.slot_length
        n_windows = int((t_end - t0) // ticks)
        if n_windows < 1:
            continue
        k = np.floor((t - t0) / ticks).astype(np.int64)
        inside = (k >= 0) & (k < n_windows)
        g_out.append(np.bincount(k[inside & in_g[a : b + 1]], minlength=n_windows))
        r_out.append(np.bincount(k[inside & in_r[a : b + 1]], minlength=n_windows))
        b_out.append(np.full(n_windows, index, dtype=np.int64))
    if not g_out:
        empty = np.zeros(0, dtype=np.int64)
        return empty, empty, empty
    return np.concatenate(g_out), np.concatenate(r_out), np.concatenate(b_out)


def pda_curve(
    run: str,
    *,
    green: Stream,
    red: Stream,
    window_length: float = 1e-3,
    min_photons: int = 10,
    max_photons: int = 120,
    population: BurstPopulation | None = None,
    name: str | None = None,
    tttr=None,
    fold_alternation: bool = True,
    **selection,
):
    """A PDA data curve of the selected bursts of *run*.

    Parameters
    ----------
    run : str
        A container run (``m.pto/<run>``).
    green, red : Stream
        Donor- and acceptor-detection streams, both gated on the donor
        excitation.
    window_length : float
        Observation time ``T`` in seconds.
    min_photons, max_photons : int
        Kept windows: ``min_photons <= green + red <= max_photons``.
    population : BurstPopulation, optional
        The selection; :func:`select_bursts` with ``**selection`` otherwise.
    name : str, optional
        Dataset name.
    tttr : tttrlib.TTTR, optional
        The run's photon stream, if already open.
    fold_alternation : bool
        µs-ALEX: cut the windows on the folded clock (default; no effect on PIE/TCSPC data), so
        every window of real length ``T`` holds the same donor-excitation time. Recorded in
        ``meta_data["burst_selection"]["alternation_fold"]``.

    Returns
    -------
    chisurf.core.data.DataCurve
        S1S2 counts (rows green, columns red) flattened row-major, with the
        ``pda`` record the PDA models read and a provenance record of the
        selection in ``meta_data["burst_selection"]``.
    """
    import chisurf.core.data
    import chisurf.core.fluorescence.tcspc as tcspc
    from chisurf.core.experiments.pda2c.reader import Pda2cReader
    from chisurf.plugins.core.formats.address import split_address
    from chisurf.plugins.core.formats.staging import open_tttr

    container, _member = split_address(str(run))
    if container is None:
        raise FileNotFoundError(f"{run} is not a container run")
    if population is None:
        population = select_bursts(run, **selection)
    if tttr is None:
        tttr = open_tttr(str(container))

    from chisurf.core.fluorescence.excitation.alternation_fold import (
        alternation_fold_for,
        fold_provenance,
    )

    fold = alternation_fold_for(
        tttr, [green.micro_time_range, red.micro_time_range], enabled=fold_alternation
    )
    g, r, burst = window_counts(tttr, population, green, red, window_length, fold=fold)
    total = g + r
    keep = (total >= int(min_photons)) & (total <= int(max_photons))
    g, r, burst = g[keep], r[keep], burst[keep]

    n_max = int(max_photons)
    s1s2 = np.zeros((n_max + 1, n_max + 1), dtype=float)
    np.add.at(s1s2, (g, r), 1.0)
    counts = np.bincount(g + r, minlength=n_max + 1)[: n_max + 1].astype(float)
    ps = counts / counts.sum() if counts.sum() > 0 else counts

    rr, cc = np.indices(s1s2.shape)
    y = s1s2.ravel(order="C")
    reader = Pda2cReader(
        channels=[list(green.channels), list(red.channels)],
        micro_time_ranges=[list(green.micro_time_range), list(red.micro_time_range)],
        reading_routine="PTO",
        record_provenance=False,
    )
    import chisurf as cs
    from chisurf.core.experiments import types as experiment_types
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    try:
        ensure_experiments_registered()
        pda_exp = cs.experiment.get("PDA") or experiment_types.get("pda")
    except Exception:
        pda_exp = experiment_types.get("pda")

    reader.experiment = pda_exp
    reader.maximum_number_of_photons = n_max
    reader.minimum_number_of_photons = int(min_photons)
    reader.minimum_time_window_length = float(window_length)
    reader.segmentation = "time-bins"
    pda = {
        "maximum_number_of_photons": n_max,
        "minimum_number_of_photons": int(min_photons),
        "minimum_time_window_length": float(window_length),
        "segmentation": "time-bins",
        "observation_time": float(window_length),
        "channels": [list(green.channels), list(red.channels)],
        "s1s2": s1s2,
        "ps": ps,
        "row_indices": rr.ravel().tolist(),
        "col_indices": cc.ravel().tolist(),
        "ndim": 2,
        "shape": s1s2.shape,
        "size": int(y.size),
        "tttr_indices": None,
    }
    meta = {
        "grid": {"ndim": 2, "shape": s1s2.shape, "order": "C", "size": int(y.size)},
        "filenames": [{"path": str(container), "format": "PTO"}],
        "reading_routine": "PTO",
        "micro_time_ranges": [list(green.micro_time_range), list(red.micro_time_range)],
        "burst_selection": {
            "run": str(run),
            "bursts_selected": len(population),
            "bursts_in_run": population.n_total,
            "stoichiometry_source": population.s_source,
            "windows": int(g.size),
            "window_length_s": float(window_length),
            "alternation_fold": fold_provenance(fold, fold_alternation),
            "selection": {
                k: (list(v) if isinstance(v, tuple) else v)
                for k, v in selection.items()
                if not isinstance(v, np.ndarray)
            },
        },
    }
    data = chisurf.core.data.DataCurve(
        name=name or f"{pathlib.Path(str(container)).stem} PDA",
        filename=str(container),
        load_filename_on_init=False,
        data_reader=reader,
        pda=pda,
        meta_data=meta,
        x=np.arange(y.size),
        y=y,
        ey=tcspc.counting_noise(y),
    )
    data.experiment = pda_exp
    data.data_kind = "histogram"
    return data


def apply_accurate_corrections(
    model,
    *,
    alpha: float,
    beta: float,
    gamma: float,
    delta: float,
    background_green_khz: float = 0.0,
    background_red_khz: float = 0.0,
    window_length: float = 1e-3,
    fix: bool = True,
) -> None:
    """Write the Hellenkamp correction factors onto a PDA model's nuisance group.

    The PDA forward model (``pdagauss.py``) detects a FRET species as
    ``G = gG·cGD·QYD·ExDG·(1−E)`` and
    ``R = gR·[cRD·QYD·ExDG·(1−E) + cRA·QYA·(ExDG·E + ExAG)]``. With
    ``QYD = QYA = gG = cGD = cRA = ExDG = 1`` and ``cGA = 0`` this is the
    accurate-FRET convention exactly when

    - ``gR = γ`` (detection-efficiency × quantum-yield ratio),
    - ``cRD = α/γ`` (so the donor leakage ``gR·cRD`` is ``α·I_DD``),
    - ``ExAG = δ·β`` (direct excitation ``δ·I_AA``, with ``I_AA = β·γ·N``
      for a 1:1-labelled molecule).

    The model's own ``alpha``/``delta`` read-outs are defined differently
    (a leakage *fraction* and ``ExAG/ExDG``); they are recomputed, not set.

    Parameters
    ----------
    model
        A PDA model with ``nuisance`` (:class:`Pda2cFretNuisance`).
    alpha, beta, gamma, delta : float
        The accurate-FRET factors.
    background_green_khz, background_red_khz : float
        Background rates of the two gated streams; the model takes mean
        counts per observation, ``rate × T``.
    window_length : float
        Observation time ``T`` in seconds.
    fix : bool
        Fix every term that was set, so a fit varies only the distances.
    """
    n = model.nuisance
    values = {
        "QYD": 1.0,
        "QYA": 1.0,
        "gG": 1.0,
        "gR": float(gamma),
        "cGD": 1.0,
        "cGA": 0.0,
        "cRD": float(alpha) / float(gamma),
        "cRA": 1.0,
        "ExDG": 1.0,
        "ExAG": float(delta) * float(beta),
        # the PDA model's parameter names
        "BG": float(background_green_khz) * 1e3 * float(window_length),  # nomenclature: ok
        "BR": float(background_red_khz) * 1e3 * float(window_length),  # nomenclature: ok
    }
    for key, value in values.items():
        setattr(n, key, value)
    if fix:
        for parameter in _nuisance_parameters(n, list(values)):
            parameter.fixed = True
    n.update_correction_factors()


def _nuisance_parameters(nuisance, names: Sequence[str]):
    """The ``FittingParameter`` objects behind the named nuisance terms."""
    by_name = {}
    for value in vars(nuisance).values():
        name = getattr(value, "name", None)
        if name is not None and hasattr(value, "fixed"):
            by_name[str(name)] = value
    return [by_name[name] for name in names if name in by_name]


@dataclasses.dataclass
class StateFit:
    """The best of several starts of an ``n``-state Gaussian-distance PDA fit."""

    n_states: int
    fit: object
    states: list
    x_donor_only: float
    chi2r: float
    starts: int

    def summary(self) -> dict:
        return {
            "n_states": self.n_states,
            "chi2r": float(self.chi2r),
            "x_donor_only": float(self.x_donor_only),
            "states": [dict(s) for s in self.states],
            "starts": self.starts,
        }


def fit_states(
    data,
    *,
    n_states: int,
    corrections: Mapping[str, float],
    forster_radius: float,
    background_green_khz: float = 0.0,
    background_red_khz: float = 0.0,
    donor_only: bool = True,
    starts: Sequence[Sequence[float]] | None = None,
    r_max: float = 100.0,
    sigma_min: float | None = None,
) -> StateFit:
    """Fit ``n_states`` Gaussian distance states with the corrections fixed.

    Every state has a free mean, width and amplitude; ``x_DOnly`` (an
    acceptor-dark/donor-only fraction inside the selection) is free when
    *donor_only*. The fit is started from each of *starts* (lists of means,
    default: spread over 40–90 Å) and the lowest reduced chi² is kept.
    Amplitudes are bounded at zero and means at *r_max* (100 Å is E ≈ 0.01 at
    R0 ≈ 50 Å: a state beyond it is the donor-only fraction under another name).

    Parameters
    ----------
    data : chisurf.core.data.DataCurve
        From :func:`pda_curve`.
    n_states : int
        Number of Gaussian distance states.
    corrections : mapping
        ``alpha``, ``beta``, ``gamma``, ``delta`` (:func:`accurate_calibration`).
    forster_radius : float
        R0 in Å.
    background_green_khz, background_red_khz : float
        Gated background rates of the two streams.
    sigma_min : float, optional
        Lower bound of every state width in Å. Without it a state can collapse
        to a needle (σ ≈ 1 Å) that the shot-noise-limited histogram cannot
        tell from a physical width (linker, κ², acceptor brightness: ≳ 4 Å).
    """
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.models.pda2c.pdagauss import Pda2cGaussianDistanceModel

    window = float(data.pda.get("observation_time") or data.pda["minimum_time_window_length"])
    if starts is None:
        grid = np.linspace(40.0, 90.0, n_states + 2)[1:-1]
        starts = [list(grid), list(grid[::-1] * 0.9 + 5.0)] if n_states > 1 else [[50.0], [70.0]]
    best: StateFit | None = None
    for start in starts:
        fit = Fit(model_class=Pda2cGaussianDistanceModel, data=data)
        model = fit.model
        apply_accurate_corrections(
            model,
            alpha=corrections["alpha"],
            beta=corrections["beta"],
            gamma=corrections["gamma"],
            delta=corrections["delta"],
            background_green_khz=background_green_khz,
            background_red_khz=background_red_khz,
            window_length=window,
        )
        fret = model.fret_parameters
        fret.forster_radius = float(forster_radius)
        fret._forster_radius.fixed = True
        fret.xDOnly = 0.02 if donor_only else 0.0
        fret._xDonly.fixed = not donor_only
        model.fit_settings.n_min = int(data.pda["minimum_number_of_photons"])
        distances = model.distances
        while len(distances) < n_states:
            distances.append()
        for i in range(n_states):
            distances._means[i].value = float(start[i])
            distances._means[i].ub = float(r_max)
            distances._means[i].fixed = False
            distances._sigmas[i].value = max(6.0, float(sigma_min or 0.0))
            distances._sigmas[i].fixed = False
            if sigma_min is not None:
                distances._sigmas[i].lb = float(sigma_min)
                distances._sigmas[i].ub = 60.0
                distances._sigmas[i].bounds_on = True
            distances._amplitudes[i].value = 1.0 / n_states
            distances._amplitudes[i].lb = 0.0
            distances._amplitudes[i].ub = 1.0
            distances._amplitudes[i].bounds_on = True
            distances._amplitudes[i].fixed = n_states == 1
        model.find_parameters()
        fit.run()
        chi2r = float(fit.chi2r)
        if best is None or chi2r < best.chi2r:
            weights = np.asarray([p.value for p in distances._amplitudes[:n_states]], dtype=float)
            weights = weights / weights.sum() if weights.sum() > 0 else weights
            states = [
                {
                    "R": float(distances._means[i].value),
                    "sigma": float(distances._sigmas[i].value),
                    "x": float(weights[i]),
                }
                for i in range(n_states)
            ]
            states.sort(key=lambda s: s["R"])
            best = StateFit(n_states, fit, states, float(fret.xDOnly), chi2r, len(starts))
    if best is None:
        raise ValueError("no starting distances were given")
    return best


@dataclasses.dataclass
class DynamicFit:
    """A two-state exchange model fitted to several observation times at once."""

    host: object
    fits: list
    windows_ms: list
    states: list
    x1: float
    k_ex: float
    chi2r: float

    def summary(self) -> dict:
        return {
            "model": "dynamic two-state",
            "windows_ms": list(self.windows_ms),
            "states": [dict(s) for s in self.states],
            "x1": float(self.x1),
            "k_ex_per_s": float(self.k_ex),
            "relaxation_time_ms": float(1e3 / self.k_ex) if self.k_ex > 0 else float("inf"),
            "chi2r": float(self.chi2r),
            "x_donor_only": [float(f.model.fret_parameters.xDOnly) for f in self.fits],
        }


def fit_dynamic(
    curves: Sequence,
    *,
    corrections: Mapping[str, float],
    forster_radius: float,
    background_green_khz: float = 0.0,
    background_red_khz: float = 0.0,
    starts: Sequence[float] = (50.0, 70.0),
    sigma: float = 4.0,
    k_ex_starts: Sequence[float] = (300.0, 3000.0),
    donor_only: bool = True,
) -> DynamicFit:
    """Two states in exchange, one rate, fitted jointly to several window lengths.

    One histogram measures only transitions per window ``K = k_ex·T``; the same
    molecules cut into windows of different ``T`` must be explained by one
    ``k_ex`` (and one pair of states), which is what separates a broad static
    distribution from narrow states in exchange. ``R1``, ``R2``, their widths,
    ``x1`` and ``k_ex`` are linked across the curves; each curve keeps its own
    corrections, background (rate × its ``T``) and donor-only fraction.

    Parameters
    ----------
    curves : sequence of DataCurve
        :func:`pda_curve` of the same selection at different ``window_length``.
    starts : (float, float)
        Initial distances of the two states (e.g. AV of the two structures).
    sigma : float
        Initial width of each state (free, linked, bounded 1–15 Å).
    k_ex_starts : sequence of float
        Initial exchange rates (1/s); the best start is kept.
    """
    import chisurf.core.fitting.fit as fit_mod
    from chisurf.core.models.global_model.globalfit import GlobalFitModel
    from chisurf.core.models.pda2c.dynamic import Pda2cDynamicTwoStateModel

    best: DynamicFit | None = None
    for k_start in k_ex_starts:
        fits = []
        for curve in curves:
            fit = fit_mod.Fit(model_class=Pda2cDynamicTwoStateModel, data=curve)
            model = fit.model
            window = float(
                curve.pda.get("observation_time") or curve.pda["minimum_time_window_length"]
            )
            apply_accurate_corrections(
                model,
                alpha=corrections["alpha"],
                beta=corrections["beta"],
                gamma=corrections["gamma"],
                delta=corrections["delta"],
                background_green_khz=background_green_khz,
                background_red_khz=background_red_khz,
                window_length=window,
            )
            fret = model.fret_parameters
            fret.forster_radius = float(forster_radius)
            fret._forster_radius.fixed = True
            fret.xDOnly = 0.02 if donor_only else 0.0
            fret._xDonly.fixed = not donor_only
            model.fit_settings.n_min = int(curve.pda["minimum_number_of_photons"])
            st = model.states
            for p, v, lb, ub in (
                (st._R1, starts[0], 20.0, 100.0),
                (st._R2, starts[1], 20.0, 100.0),
                (st._s1, sigma, 1.0, 15.0),
                (st._s2, sigma, 1.0, 15.0),
                (st._x1, 0.5, 0.0, 1.0),
                (st._kex, k_start, 0.0, 1e5),
            ):
                p.value, p.lb, p.ub, p.bounds_on, p.fixed = float(v), lb, ub, True, False
            fits.append(fit)
        lead = fits[0].model.states
        for fit in fits[1:]:
            st = fit.model.states
            for name in ("_R1", "_R2", "_s1", "_s2", "_x1", "_kex"):
                getattr(st, name).link = getattr(lead, name)
        for fit in fits:
            fit.model.find_parameters()
        host = fit_mod.Fit(model_class=GlobalFitModel, data=fits[0].data)
        host.model.fits = fits
        host.model.find_parameters()
        host.run()
        chi2r = float(host.chi2r)
        if best is None or chi2r < best.chi2r:
            states = [
                {"R": float(lead.R1), "sigma": float(lead.s1)},
                {"R": float(lead.R2), "sigma": float(lead.s2)},
            ]
            best = DynamicFit(
                host,
                fits,
                [1e3 * float(f.data.pda["observation_time"]) for f in fits],
                states,
                float(lead.x1),
                float(lead.k_ex),
                chi2r,
            )
    if best is None:
        raise ValueError("no starting exchange rates were given")
    return best
