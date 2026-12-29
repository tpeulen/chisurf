"""GUI-free orchestration behind the Gopich-Szabo plugin.

Turns burst tables and TTTR files into :class:`PhotonBursts`, runs the fit, the
transition-time scan and the H2MM cross-check, and packages the result for the
GUI, the CLI and the RPC service alike.

The kinetics themselves live in
:mod:`chisurf.core.fluorescence.burst.gopich_szabo`; nothing here does maths
that a headless caller could not reach directly.
"""

from __future__ import annotations

import pathlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np

from chisurf.core.fluorescence.burst import gopich_szabo as gs
from chisurf.core.fluorescence.burst.photons import (
    StreamDef,
    alternation_folds,
    common_macro_time_resolution,
    extract_burst_photons,
    fold_tick_scale,
    is_sentinel_file_reference,
    load_bur_dataframe,
    load_tttrs_for_dataframe,
    streams_from_dicts,
)
from chisurf.core.fluorescence.burst.streams import require_fret_pair
from chisurf.core.fluorescence.excitation.alternation_fold import fold_provenance

__all__ = [
    "H2MM_MEMORY_BUDGET",
    "GsAnalysis",
    "analyse",
    "choose_h2mm_tick",
    "compare_with_h2mm",
    "default_stream_dicts",
    "load_photons",
    "recorded_streams",
    "simulate_two_state",
]


def default_stream_dicts() -> list[dict]:
    """Return the default two-colour stream definition as plain dictionaries."""
    return [
        {"name": "donor", "channels": [0, 8], "micro_time_ranges": []},
        {"name": "acceptor", "channels": [1, 9], "micro_time_ranges": []},
    ]


# ──────────────────────────────────────────────────────────────────────────────
# Loading
# ──────────────────────────────────────────────────────────────────────────────
def recorded_streams(source) -> dict:
    """The donor and acceptor streams the burst run *source* was searched with (``{}``: a ``.bur``
    table, which records none)."""
    from chisurf.plugins.burst.workspace_io import is_burst_source, run_fret_streams

    return run_fret_streams(source) if is_burst_source(source) else {}


def raw_folder(bur_path: str | pathlib.Path) -> pathlib.Path:
    """Return the folder that holds the raw files a burst table names.

    A burst selection writes ``<raw folder>/<analysis>/bi4_bur/<name>.bur``: the folder of the
    table and the two above it are searched. Without a hit it is the folder of the table.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_tree import is_container_path

    path = pathlib.Path(bur_path)
    if is_container_path(path):
        return path.parent  # its photons are its own
    names = np.asarray(load_bur_dataframe([path])["First File"]).tolist()
    name = next((str(n) for n in names if not is_sentinel_file_reference(n)), "")
    for folder in list(path.resolve().parents)[:3]:
        if name and (folder / name).is_file():
            return folder
    return path.parent


def load_photons(
    bur_paths: Sequence[str | pathlib.Path],
    data_dir: str | pathlib.Path,
    streams: Sequence[StreamDef] | Sequence[dict] | None = None,
    file_type: str = "auto",
    macro_time_resolution: float | None = None,
    min_photons: int = 10,
    max_bursts: int = 0,
    fold_alternation: bool = True,
    micro_time_resolution_ps: float | None = None,
) -> tuple[gs.PhotonBursts, dict]:
    """Load bursts from a burst run (or ``.bur`` tables) and their TTTR files.

    Parameters
    ----------
    bur_paths : sequence of path-like
        One burst run of a measurement container (``m000.pto/<run>``, as the Datasets workspace
        hands it over), or the ``.bur`` tables of a burst folder.
    data_dir : path-like
        Directory the ``First File`` entries resolve against.
    streams : sequence, optional
        :class:`StreamDef` objects or their dictionary form; default: the donor and acceptor a
        burst run was searched with (:func:`recorded_streams`), for a source that records none
        :func:`default_stream_dicts`. The **order defines the colour index**, so
        the first stream is colour 0 (the donor for a two-colour fit).
    file_type : str
        TTTR container type, ``"auto"`` to infer.
    macro_time_resolution : float, optional
        Seconds per macro-time tick. Read from the files' headers, which must agree, when
        omitted — the likelihood is in real time, so this is not optional
        information and a wrong value rescales every fitted rate.
    min_photons : int
        Bursts with fewer assigned photons are dropped. The default of 10 is
        higher than H2MM's because a continuous-time fit gains nothing from
        bursts too short to show a gap distribution.
    max_bursts : int
        Keep at most this many bursts (0 = all). Useful for a quick look.
    fold_alternation : bool
        Fold the µs-ALEX alternation out of the arrival times (default; no effect on TCSPC/PIE
        data). The seconds are real time either way: folded ticks are converted with the
        fold's tick scale. See :mod:`chisurf.core.fluorescence.excitation.alternation_fold`.
    micro_time_resolution_ps : float, optional
        Channel width of the streams' micro-time ranges; each measurement's own channels are
        computed from it. ``None``: the ranges are raw channels.

    Returns
    -------
    bursts : PhotonBursts
        Arrival times in **seconds**.
    info : dict
        ``{"n_bursts", "n_photons", "macro_time_resolution", "stream_names",
        "photons_per_stream"}``.

    Raises
    ------
    ValueError
        If no burst survives, or the macro-time resolution cannot be determined.
    """
    if streams is None:
        recorded = recorded_streams(bur_paths[0]) if bur_paths else {}
        if recorded:
            streams = [
                {
                    "name": part,
                    "channels": recorded[f"{part}_channels"],
                    "micro_time_ranges": recorded[f"{part}_micro_time_ranges"],
                }
                for part in ("donor", "acceptor")
            ]
            micro_time_resolution_ps = (
                micro_time_resolution_ps or recorded["micro_time_resolution_ps"]
            )
        else:
            streams = default_stream_dicts()
    stream_defs = [s if isinstance(s, StreamDef) else streams_from_dicts([s])[0] for s in streams]
    donor, acceptor = [*(s.channels for s in stream_defs), [], []][:2]
    require_fret_pair(donor, acceptor, "The kinetics fit")

    paths = [pathlib.Path(p) for p in bur_paths]
    from chisurf.plugins.core.formats.fluorescence.burst_tree import is_container_path

    container = None
    if any(is_container_path(p) for p in paths):
        if len(paths) != 1:
            raise ValueError("fit one burst run at a time")
        from chisurf.plugins.core.formats.address import container_of
        from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

        table, tttrs = read_burst_analysis(paths[0], file_type)
        container = container_of(paths[0])
    if container is None and len(paths) > 1:
        relative_sources: dict[str, pathlib.Path] = {}
        for path in paths:
            frame = load_bur_dataframe([path])
            for key in np.asarray(frame["First File"]).tolist():
                if is_sentinel_file_reference(key) or pathlib.Path(str(key)).is_absolute():
                    continue
                declared = (pathlib.Path(data_dir) / str(key)).resolve()
                local = (path.parent / str(key)).resolve()
                resolved = local if local.is_file() else declared
                if str(key) in relative_sources and relative_sources[str(key)] != resolved:
                    raise ValueError(
                        f"ambiguous relative source {key!r} across burst folders; "
                        "use absolute First File references"
                    )
                relative_sources[str(key)] = resolved
    if container is None:
        table = load_bur_dataframe(paths)
        tttrs = load_tttrs_for_dataframe(table, data_dir, file_type=file_type)
    if not tttrs:
        raise ValueError("none of the TTTR files referenced by the burst table could be loaded")

    if macro_time_resolution is None:
        macro_time_resolution = common_macro_time_resolution(tttrs)
    macro_time_resolution = float(macro_time_resolution)
    if not np.isfinite(macro_time_resolution) or macro_time_resolution <= 0.0:
        raise ValueError(
            "the macro-time resolution is unknown; pass it explicitly, because "
            "every fitted rate is proportional to it"
        )

    folds = alternation_folds(
        tttrs, stream_defs, micro_time_resolution_ps, enabled=bool(fold_alternation)
    )
    times, stream_idx, _micro, _channel, indices, rows = extract_burst_photons(
        table,
        tttrs,
        stream_defs,
        min_photons=int(min_photons),
        with_meta=True,
        with_rows=True,
        micro_time_resolution_ps=micro_time_resolution_ps,
        folds=folds,
    )
    if max_bursts and len(times) > int(max_bursts):
        times = times[: int(max_bursts)]
        stream_idx = stream_idx[: int(max_bursts)]
        indices = indices[: int(max_bursts)]
        rows = rows[: int(max_bursts)]

    tick_s = macro_time_resolution * fold_tick_scale(folds)
    seconds = [t.astype(np.float64) * tick_s for t in times]
    bursts = gs.PhotonBursts.from_lists(
        seconds, stream_idx, n_colors=len(stream_defs), min_photons=int(min_photons)
    )
    counts = np.bincount(bursts.colors, minlength=len(stream_defs))
    for stream, count in zip(stream_defs, counts):
        if not count:
            raise ValueError(
                f"no photon of the {stream.name} (channels "
                f"{', '.join(str(c) for c in stream.channels)}) in {len(bursts)} bursts; "
                "check its channels and gates"
            )
    # PhotonBursts also rejects singletons, even when the requested minimum
    # is one. Mirror that final retention in metadata without changing fit data.
    retained = [i for i, t in enumerate(times) if len(t) >= max(int(min_photons), 2)]
    files = np.asarray(table["First File"])
    lengths = [len(times[i]) for i in retained]
    keys = [str(files[rows[i]]) for i in retained]
    # The photons of a container run are the container's own, whatever file they once came from
    # (``First File``); that file need not be there any more.
    sources = [str((container or pathlib.Path(data_dir) / key).resolve()) for key in keys]
    identity = {
        "Photon": np.concatenate([indices[i] for i in retained]).tolist(),
        "Burst Row": np.repeat(rows[retained], lengths).tolist(),
        "First File": np.repeat(keys, lengths).tolist(),
        "Source": np.repeat(sources, lengths).tolist(),
    }
    info = {
        "n_bursts": len(bursts),
        "n_photons": bursts.n_photons,
        "macro_time_resolution": macro_time_resolution,
        **fold_provenance(
            next((f for f in folds.values() if f is not None), None), bool(fold_alternation)
        ),
        "stream_names": [s.name for s in stream_defs],
        "stream_definitions": [
            {
                "name": stream.name,
                "channels": list(stream.channels),
                "micro_time_ranges": [list(window) for window in stream.micro_time_ranges],
            }
            for stream in stream_defs
        ],
        "photons_per_stream": counts.tolist(),
        # The measurements themselves, not the `.bur` tables that point at
        # them: a result belongs beside the photons it was fitted to, and a
        # `.bur` lives one directory down in `bi4_bur/`.
        "tttr_files": list(dict.fromkeys(sources)),
        "photon_identity": identity,
        "input_burst_tables": [str(path.resolve()) for path in paths],
        "burst_row_convention": "zero-based position in stacked physical input BUR tables",
    }
    return bursts, info


def simulate_two_state(
    k_forward: float = 3000.0,
    k_backward: float = 1000.0,
    efficiencies: Sequence[float] = (0.25, 0.75),
    photon_rate: float = 50e3,
    n_bursts: int = 200,
    photons_per_burst: int = 200,
    seed: int = 1,
) -> gs.PhotonBursts:
    r"""Simulate coloured photons from a two-state interconverting molecule.

    Exact rather than approximate: the state trajectory is sampled by Gillespie
    between photon arrivals, so a fit of this data has a known right answer and
    the tool can be exercised — and verified — with no files at all.

    Parameters
    ----------
    k_forward, k_backward : float
        ``1 -> 2`` and ``2 -> 1`` rates in s\ :sup:`-1`.
    efficiencies : sequence of float
        Apparent FRET efficiency of each state.
    photon_rate : float
        Mean photon detection rate within a burst, s\ :sup:`-1`.
    n_bursts : int
        Number of bursts.
    photons_per_burst : int
        Photons per burst.
    seed : int
        Random seed.

    Returns
    -------
    PhotonBursts
    """
    rng = np.random.default_rng(int(seed))
    efficiency_array = np.asarray(efficiencies, dtype=float)
    p_first = k_backward / (k_forward + k_backward)
    times: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    for _ in range(int(n_bursts)):
        n = int(photons_per_burst)
        arrival = np.cumsum(rng.exponential(1.0 / photon_rate, n))
        state = 0 if rng.random() < p_first else 1
        clock = 0.0
        nxt = clock + rng.exponential(1.0 / (k_forward if state == 0 else k_backward))
        states = np.empty(n, dtype=int)
        for i in range(n):
            while nxt < arrival[i]:
                clock = nxt
                state = 1 - state
                nxt = clock + rng.exponential(1.0 / (k_forward if state == 0 else k_backward))
            states[i] = state
        colors.append((rng.random(n) < efficiency_array[states]).astype(np.int32))
        times.append(arrival)
    return gs.PhotonBursts.from_lists(times, colors, 2)


# ──────────────────────────────────────────────────────────────────────────────
# Analysis
# ──────────────────────────────────────────────────────────────────────────────
@dataclass
class GsAnalysis:
    """Everything one run of the tool produced.

    Attributes
    ----------
    fit : gopich_szabo.GsFitResult
        The maximum-likelihood fit.
    info : dict
        Data provenance from :func:`load_photons` (or the simulation settings).
    transit_times : numpy.ndarray
        Scanned transition durations in seconds (empty when not scanned).
    transit_delta : numpy.ndarray
        Log-likelihood relative to the instantaneous model, same length.
    state_path : numpy.ndarray
        Viterbi state per photon (empty when not decoded).
    h2mm : dict
        Cross-check against the discrete-time H2MM fit (empty when not run).
    """

    fit: gs.GsFitResult
    info: dict = field(default_factory=dict)
    transit_times: np.ndarray = field(default_factory=lambda: np.zeros(0))
    transit_delta: np.ndarray = field(default_factory=lambda: np.zeros(0))
    state_path: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    h2mm: dict = field(default_factory=dict)

    def transit_upper_bound(self, drop: float = 1.92) -> float:
        """Longest scanned crossing time the data cannot tell from the best, in seconds.

        The scan is the log-likelihood against a transition-path time; with no peak
        the data only bound that time from above. The bound is the end of the run of
        scan points, from the shortest up, within *drop* log units of the best
        (1.92 = half the 95 % chi-square quantile for one parameter). The best point
        itself is no bound -- it is the shortest time scanned, whatever the data say.
        """
        times = np.asarray(self.transit_times, dtype=float)
        delta = np.asarray(self.transit_delta, dtype=float)
        if not times.size:
            return float("nan")
        order = np.argsort(times)
        times, delta = times[order], delta[order]
        inside = np.isfinite(delta) & (delta >= np.nanmax(delta) - drop)
        last = int(np.argmin(inside)) - 1 if not inside.all() else times.size - 1
        return float(times[max(last, 0)])

    def report(self) -> str:
        """Return a human-readable summary of the run."""
        lines: list[str] = []
        n = self.fit.rate_matrix.shape[0]
        lines.append(
            f"{self.info.get('n_bursts', self.fit.n_bursts)} bursts, "
            f"{self.fit.n_photons:,} photons, {n} states"
        )
        lines.append("")
        lines.append("Rates (s^-1):")
        for source in range(n):
            for target in range(n):
                if source == target:
                    continue
                lines.append(
                    f"  k({source + 1} -> {target + 1}) = "
                    f"{self.fit.rate_matrix[target, source]:>12,.1f}"
                )
        if self.fit.efficiencies.size:
            lines.append("")
            held = " (held, not fitted)" if self.info.get("efficiencies_held") else ""
            lines.append(f"FRET efficiencies{held}:")
            for i, e in enumerate(self.fit.efficiencies):
                lines.append(f"  E({i + 1}) = {e:.4f}")
        if self.fit.relaxation_times.size:
            lines.append("")
            times = ", ".join(f"{t * 1e6:,.1f} us" for t in self.fit.relaxation_times)
            lines.append(f"Relaxation time(s): {times}")
        lines.append("")
        lines.append(f"logL = {self.fit.log_likelihood:,.2f}")
        lines.append(f"BIC  = {self.fit.bic:,.2f}   AIC = {self.fit.aic:,.2f}")
        if not self.fit.success:
            lines.append(f"Optimiser did not converge: {self.fit.message}")

        if self.transit_times.size:
            best = int(np.nanargmax(self.transit_delta))
            gain = float(self.transit_delta[best])
            lines.append("")
            lines.append("Transition-time scan:")
            if gain < 2.0:
                bound = self.transit_upper_bound()
                lines.append(
                    "  No support for a finite transition time. The scan bounds it "
                    f"below ~{bound * 1e6:,.2f} us (longest crossing within 1.92 log units "
                    "of the best, 95 %); a crossing faster than the photon rate is "
                    "invisible, so read this as an upper limit."
                )
            else:
                lines.append(
                    f"  Best at {self.transit_times[best] * 1e6:,.2f} us, "
                    f"gaining {gain:,.1f} log units over the instantaneous model."
                )
        if self.h2mm:
            lines.append("")
            lines.append("H2MM cross-check (discrete time, independent engine):")
            for key, value in self.h2mm.items():
                if isinstance(value, float):
                    lines.append(f"  {key}: {value:,.4g}")
                else:
                    lines.append(f"  {key}: {value}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Return a JSON-compatible summary of the whole run."""
        return {
            "fit": self.fit.to_dict(),
            "info": dict(self.info),
            "transit_times": np.asarray(self.transit_times, dtype=float).tolist(),
            "transit_delta": np.asarray(self.transit_delta, dtype=float).tolist(),
            "h2mm": dict(self.h2mm),
            "report": self.report(),
        }


def analyse(
    bursts: gs.PhotonBursts,
    n_states: int = 2,
    initial_rates=None,
    initial_efficiencies=None,
    fix_efficiencies: bool = False,
    method: str = "nelder-mead",
    max_iterations: int = 2000,
    scan_transition_time: bool = False,
    transit_points: int = 40,
    decode_states: bool = False,
    cross_check_h2mm: bool = False,
    info: dict | None = None,
    progress: Callable[[float, str], None] | None = None,
) -> GsAnalysis:
    """Fit a kinetic scheme to coloured photons and run the optional extras.

    Parameters
    ----------
    bursts : PhotonBursts
        Two-colour photons with arrival times in seconds.
    n_states : int
        Number of kinetic states.
    initial_rates, initial_efficiencies : array_like, optional
        Starting values; see :func:`chisurf.core.fluorescence.burst.gopich_szabo.fit`.
    fix_efficiencies : bool
        Hold the efficiencies fixed and fit only rates.
    method : str
        Optimiser, ``"nelder-mead"`` or ``"l-bfgs-b"``.
    max_iterations : int
        Optimiser iteration cap.
    scan_transition_time : bool
        Also scan the log-likelihood against a finite transition duration. Two
        states only — the transition-state construction is defined for a single
        barrier.
    transit_points : int
        Points in that scan.
    decode_states : bool
        Also compute the Viterbi state path.
    cross_check_h2mm : bool
        Also fit the same photons with the discrete-time H2MM engine and report
        the comparison. This is the sharpest available check on either result.
    info : dict, optional
        Provenance carried into the result.
    progress : callable, optional
        ``progress(fraction, message)``.

    Returns
    -------
    GsAnalysis
    """
    if progress is not None:
        progress(0.02, "fitting")
    fit = gs.fit(
        bursts,
        n_states=int(n_states),
        initial_rates=initial_rates,
        initial_efficiencies=initial_efficiencies,
        fix_efficiencies=bool(fix_efficiencies),
        method=method,
        max_iterations=int(max_iterations),
        progress=(lambda f, t: progress(0.02 + 0.6 * f, t)) if progress else None,
    )
    result = GsAnalysis(fit=fit, info=dict(info or {}))
    result.info["efficiencies_held"] = bool(fix_efficiencies)

    if scan_transition_time:
        if int(n_states) != 2:
            result.info["transition_scan_skipped"] = (
                "the transition-state model is defined for two states only"
            )
        else:
            if progress is not None:
                progress(0.65, "scanning transition time")
            times, delta, _ = gs.transition_time_scan(
                bursts,
                float(fit.rate_matrix[1, 0]),
                float(fit.rate_matrix[0, 1]),
                fit.efficiencies,
                transit_times=np.logspace(-6.0, -3.0, int(transit_points)),
            )
            result.transit_times = times
            result.transit_delta = delta

    if decode_states:
        if progress is not None:
            progress(0.85, "decoding states")
        result.state_path = gs.viterbi(
            bursts, fit.rate_matrix, gs.emission_from_efficiencies(fit.efficiencies)
        )

    if cross_check_h2mm:
        if progress is not None:
            progress(0.92, "cross-checking against H2MM")
        result.h2mm = compare_with_h2mm(bursts, fit, n_states=int(n_states))

    if progress is not None:
        progress(1.0, "done")
    return result


#: Default ceiling on the H2MM propagator cache. 256 MB is comfortably below
#: what a laptop can spare and far below where swapping starts.
H2MM_MEMORY_BUDGET = 256 * 1024 * 1024


def choose_h2mm_tick(
    gaps,
    relaxation_times,
    n_states: int = 2,
    tick: float | None = None,
    memory_budget_bytes: int = H2MM_MEMORY_BUDGET,
):
    """Pick a discrete-time tick that resolves the kinetics without exhausting RAM.

    H2MM caches one propagator **and one rho tensor per distinct inter-photon
    gap**, and the rho tensor is ``n_states**4`` doubles. The number of distinct
    gaps is set by the tick: make it small enough and every gap in the dataset
    rounds to its own integer, so the cache grows as
    ``n_photons * n_states**4 * 8 * 2`` bytes. At five states and a million
    photons that is five gigabytes — allocated in one go, with no warning, from
    a *derived* parameter the user never set.

    That is not hypothetical: the natural choice of tick (a fortieth of the
    fitted relaxation time) becomes arbitrarily small whenever a fit wanders
    towards fast rates, which is exactly what an optimiser does while it is
    still searching. So the tick is chosen for resolution and then **coarsened
    until the cache fits**, which costs a little time resolution and prevents
    the machine from swapping itself to death.

    Parameters
    ----------
    gaps : array_like
        Within-burst inter-photon gaps in seconds.
    relaxation_times : array_like
        Fitted relaxation times in seconds; the fastest sets the resolution
        target. Empty falls back to 100 µs.
    n_states : int
        Number of H2MM states — the cache grows as its fourth power.
    tick : float, optional
        Requested tick in seconds. Still coarsened if it breaks the budget.
    memory_budget_bytes : int
        Ceiling on the estimated cache size.

    Returns
    -------
    tick : float
        The tick to use, in seconds.
    note : str
        Empty when the requested tick was kept, otherwise an explanation of the
        coarsening — which belongs in the report, because a coarsened tick is a
        real limit on what the cross-check can resolve.

    Raises
    ------
    ValueError
        If *tick* is not a positive duration, or there are no usable gaps.
    """
    gaps = np.asarray(gaps, dtype=float)
    gaps = gaps[np.isfinite(gaps) & (gaps > 0.0)]
    if gaps.size == 0:
        raise ValueError("there are no positive inter-photon gaps to discretise")

    if tick is None:
        relaxation_times = np.asarray(relaxation_times, dtype=float)
        relaxation_times = relaxation_times[
            np.isfinite(relaxation_times) & (relaxation_times > 0.0)
        ]
        fastest = float(relaxation_times.min()) if relaxation_times.size else 1e-4
        tick = fastest / 40.0
    tick = float(tick)
    if not np.isfinite(tick) or tick <= 0.0:
        # A non-positive tick still produces a monotone integer sequence, so
        # H2MM fits it happily and returns rates with the wrong sign. Refuse
        # rather than hand back confident nonsense.
        raise ValueError(f"the tick must be a positive duration in seconds, got {tick}")

    # Two float64 caches per distinct gap: the propagator (n^2) and rho (n^4).
    per_slot = 8.0 * (n_states**2 + n_states**4)
    max_slots = max(int(memory_budget_bytes / per_slot), 16)

    requested = tick
    for _ in range(64):
        # Distinct gaps cannot exceed the photon count, whatever the tick.
        slots = min(np.unique(np.round(gaps / tick)).size, gaps.size)
        if slots <= max_slots:
            break
        # Grow geometrically towards the budget rather than one step at a time.
        tick *= max(2.0, float(slots) / max_slots)
    else:  # pragma: no cover - 64 doublings exceed any real dynamic range
        raise ValueError("no tick keeps the H2MM propagator cache inside the budget")

    if tick > requested * 1.000001:
        note = (
            f"tick coarsened from {requested * 1e9:,.3g} ns to {tick * 1e9:,.3g} ns "
            f"to keep the H2MM cache under "
            f"{memory_budget_bytes / (1024 * 1024):,.0f} MB; the cross-check "
            "therefore resolves less than the continuous-time fit does"
        )
        return tick, note
    return tick, ""


def compare_with_h2mm(
    bursts: gs.PhotonBursts,
    fit: gs.GsFitResult,
    n_states: int = 2,
    tick: float | None = None,
    memory_budget_bytes: int = H2MM_MEMORY_BUDGET,
) -> dict:
    """Fit the same photons with H2MM and compare the two answers.

    The two methods share no code and parameterise time differently — H2MM
    fits a per-tick transition **probability**, this module a **rate** — so
    agreement is real evidence and disagreement is a warning worth acting on.

    The comparison needs a tick, since H2MM is discrete-time. It is chosen as
    a fortieth of the fastest fitted relaxation time — fine enough to resolve
    the kinetics — and then **coarsened if necessary to stay inside a memory
    budget**; see :func:`choose_h2mm_tick` for why that second step is not
    optional.

    Parameters
    ----------
    bursts : PhotonBursts
        The same photons that were fitted.
    fit : gopich_szabo.GsFitResult
        The continuous-time fit to compare against.
    n_states : int
        Number of states for the H2MM fit.
    tick : float, optional
        Tick period in seconds; derived from *fit* when omitted. Passed
        explicitly it is used as given, but still checked against the budget.
    memory_budget_bytes : int
        Ceiling on the propagator cache; see :func:`choose_h2mm_tick`.

    Returns
    -------
    dict
        Rates, efficiencies and the ratio between the two, or ``{"error": ...}``
        when the comparison could not be made. Never raises: a cross-check that
        fails must not take the fit down with it.
    """
    try:
        # `fit_states` from `.engines`, not `.h2mm`: the latter is the
        # fallback engine and would run here even where the C++ one is
        # available. `prepare_bursts` is a data structure, not compute.
        from chisurf.plugins.burst.burst_h2mm.core.engines import fit_states
        from chisurf.plugins.burst.burst_h2mm.core.h2mm import prepare_bursts
    except Exception as exc:  # pragma: no cover - H2MM plugin missing
        return {"error": f"the H2MM engine is unavailable: {exc}"}

    try:
        gaps = np.diff(bursts.times)
        # Only within-burst gaps are real; the step across a burst boundary is not.
        within = np.ones(gaps.shape, dtype=bool)
        within[bursts.offsets[1:-1] - 1] = False
        gaps = gaps[within & (gaps > 0)]

        tick, budget_note = choose_h2mm_tick(
            gaps,
            fit.relaxation_times,
            n_states=int(n_states),
            tick=tick,
            memory_budget_bytes=int(memory_budget_bytes),
        )

        times, colors = [], []
        for b in range(len(bursts)):
            start = int(bursts.offsets[b])
            stop = int(bursts.offsets[b + 1])
            ticks = np.round(bursts.times[start:stop] / tick).astype(np.int64)
            # A tick cannot hold two photons in a discrete-time model.
            ticks = np.maximum.accumulate(ticks)
            ticks[1:] = np.where(ticks[1:] <= ticks[:-1], ticks[:-1] + 1, ticks[1:])
            times.append(ticks)
            colors.append(bursts.colors[start:stop].astype(np.int32))

        data = prepare_bursts(times, colors, n_streams=bursts.n_colors)
        model = fit_states(data, n_states=int(n_states), n_restarts=1, max_iter=300)

        # trans is a per-tick probability matrix, [source, target]; the rate is
        # the off-diagonal probability divided by the tick.
        rates = np.asarray(model.trans, dtype=float) / tick
        efficiencies = np.asarray(model.obs, dtype=float)[:, 1]
        order = np.argsort(efficiencies)
        efficiencies = efficiencies[order]
        rates = rates[np.ix_(order, order)]

        ours = np.sort(fit.efficiencies)
        out = {
            "tick_s": tick,
            **({"note": budget_note} if budget_note else {}),
            "h2mm_efficiencies": efficiencies.tolist(),
            "gs_efficiencies": ours.tolist(),
            "max_efficiency_difference": float(np.max(np.abs(efficiencies - ours))),
        }
        if int(n_states) == 2:
            out["h2mm_k12"] = float(rates[0, 1])
            out["h2mm_k21"] = float(rates[1, 0])
            gs_order = np.argsort(fit.efficiencies)
            matrix = fit.rate_matrix[np.ix_(gs_order, gs_order)]
            out["gs_k12"] = float(matrix[1, 0])
            out["gs_k21"] = float(matrix[0, 1])
            for key in ("k12", "k21"):
                theirs = out[f"h2mm_{key}"]
                mine = out[f"gs_{key}"]
                out[f"ratio_{key}"] = float(theirs / mine) if mine else float("nan")
        return out
    except Exception as exc:
        return {"error": f"the H2MM cross-check failed: {exc}"}


def write_container(
    source: str | pathlib.Path,
    analysis: GsAnalysis,
    *,
    parameters: dict | None = None,
    out_dir: str | pathlib.Path | None = None,
) -> str:
    """Write a Gopich–Szabo kinetic fit into the measurement's container.

    Three grains, because a kinetic fit genuinely has three. A FRET efficiency
    belongs to a *state*; a rate belongs to a *pair* of states; a Viterbi label
    belongs to a *photon*. The CSV export flattens all of them into
    ``quantity,value`` rows named ``k_12_per_s`` and ``E_1`` — readable, and not
    a table anything can join, sort or plot.

    Parameters
    ----------
    source : str or pathlib.Path
        The instrument file, or the container itself.
    analysis : GsAnalysis
        The run to record.
    parameters : dict, optional
        The settings. Their hash is the identity of the run.
    out_dir : str or pathlib.Path, optional

    Returns
    -------
    str
        Path of the container written.
    """
    from chisurf.core.datastore import store_from_arrays
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        container_for,
        open_measurement,
    )
    from chisurf.plugins.core.formats.pto import Measurement

    fit = analysis.fit
    path = np.asarray(analysis.state_path)
    simulated = analysis.info.get("source") == "simulation"
    identity = analysis.info.get("photon_identity")
    photon_columns = {}
    targets = [str(source)]
    if simulated:
        # A simulated trajectory is legitimate in its own empty container,
        # never as a decoded subset of an unrelated real instrument.
        standalone = pathlib.Path(source)
        if standalone.suffix.lower() != ".pto" or not standalone.is_file():
            raise ValueError("simulation export requires an existing standalone noninstrument PTO")
        with Measurement.open(standalone) as measurement:
            if measurement.instrument_uids:
                raise ValueError("simulation cannot be attached to a real instrument measurement")
        if path.size:
            photon_columns = {"Photon": np.arange(path.size, dtype=np.int64)}
    elif path.size or identity is not None:
        required = ("Photon", "Burst Row", "First File", "Source")
        if not isinstance(identity, dict) or any(key not in identity for key in required):
            raise ValueError("decoded measured photons require complete raw photon identity")
        photon_columns = {key: np.asarray(identity[key]) for key in required}
        if any(values.shape != (fit.n_photons,) for values in photon_columns.values()):
            raise ValueError("photon identity must match the exact fitted photon order")
        for key in ("Photon", "Burst Row"):
            values = photon_columns[key]
            if values.dtype.kind not in "iu" or np.any(values < 0):
                raise ValueError("photon identity indices must be nonnegative integers")
        if any(is_sentinel_file_reference(key) for key in photon_columns["First File"]):
            raise ValueError("photon identity cannot name sentinel measurements")
        targets = list(dict.fromkeys(photon_columns["Source"].astype(str).tolist()))
        if not targets or any(not pathlib.Path(target).is_file() for target in targets):
            raise ValueError("photon identity sources must name existing measurements")
        acceptable = {str(pathlib.Path(target).resolve()) for target in targets}
        acceptable.update(str(container_for(target, out_dir).resolve()) for target in targets)
        if str(pathlib.Path(source).resolve()) not in acceptable:
            raise ValueError("export source does not match measured photon identity")
    if path.size and (path.ndim != 1 or path.size != fit.n_photons):
        raise ValueError("state path must match the exact fitted photon identity")

    settings = dict(parameters or {})
    settings.update(
        gs_sources=targets if not simulated else [],
        gs_input_burst_tables=analysis.info.get("input_burst_tables", []),
        gs_burst_row_convention=analysis.info.get("burst_row_convention", ""),
        gs_photon_index_scope="simulation" if simulated else "raw measurement",
        gs_fit_photons=int(fit.n_photons),
        gs_fit_bursts=int(fit.n_bursts),
        gs_stream_definitions=analysis.info.get("stream_definitions", []),
        gs_macro_time_resolution=analysis.info.get("macro_time_resolution"),
    )
    efficiencies = np.atleast_1d(np.asarray(fit.efficiencies, dtype=float))
    n = int(fit.rate_matrix.shape[0])
    states = {
        "State": np.arange(n, dtype=np.int32),
        "E": efficiencies if efficiencies.size == n else np.full(n, float("nan")),
        "log_likelihood": np.full(n, float(fit.log_likelihood)),
        "bic": np.full(n, float(fit.bic)),
        "aic": np.full(n, float(fit.aic)),
    }
    # K[target, source], unchanged from the kinetic engine's convention.
    pairs = [(s, t) for s in range(n) for t in range(n) if s != t]
    written = []
    for target in targets:
        with open_measurement(target, out_dir) as measurement:
            state_uid = measurement.put_table(
                "gs states",
                store_from_arrays(states),
                artifact_kind="fit_result",
                operation_type="model_fitting",
                row_grain="state",
                parameters=settings,
                derived_from=measurement.instrument_uids,
                units={key: "dimensionless" for key in states},
            )
            if pairs:
                measurement.put_table(
                    "gs rates",
                    store_from_arrays(
                        {
                            "From": np.array([s for s, _ in pairs], dtype=np.int32),
                            "To": np.array([t for _, t in pairs], dtype=np.int32),
                            "k": np.array([float(fit.rate_matrix[t, s]) for s, t in pairs]),
                        }
                    ),
                    artifact_kind="parameter_table",
                    operation_type="model_fitting",
                    row_grain="pair",
                    parameters=settings,
                    derived_from=state_uid,
                    source_row_column="State",
                    target_row_column="From",
                    units={"From": "dimensionless", "To": "dimensionless", "k": "hertz"},
                )
            if path.size:
                selected = (
                    np.ones(path.size, dtype=bool)
                    if simulated
                    else photon_columns["Source"] == target
                )
                columns = {key: values[selected] for key, values in photon_columns.items()}
                columns["State"] = path[selected].astype(np.int32)
                measurement.put_table(
                    "gs state path",
                    store_from_arrays(columns),
                    artifact_kind="state_trajectory",
                    operation_type="model_fitting",
                    row_grain="photon",
                    parameters=settings,
                    derived_from=state_uid,
                    source_row_column="State",
                    target_row_column="State",
                    units={key: "dimensionless" for key in columns},
                )
            written.append(str(measurement.path))
    return written[0]
