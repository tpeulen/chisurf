"""FRET-2CDE / ALEX-2CDE computation functions.

2CDE (Tomov et al., Biophys. J. 2012) is a per-burst *feature* that flags
within-burst dynamics from per-photon kernel-density estimates of two photon
streams.  The heavy lifting is done by the tttrlib ``TwoCDE`` burst feature
(parallel, bit-exact port of the FRETBursts reference); without it the plugin
raises -- there is no NumPy fallback.
"""

from __future__ import annotations

import pathlib
from collections.abc import Sequence

import numpy as np

from chisurf.core.datastore import numeric_column, row_count

try:
    from chisurf import logging
except ImportError:  # pragma: no cover - standalone use
    import logging

import tttrlib

from chisurf.plugins.burst.burst_bva.core.computation import read_burst_analysis

# Column names written into the burst dataframe.
COLUMN_FRET_2CDE = "FRET-2CDE"
COLUMN_ALEX_2CDE = "ALEX-2CDE"
STREAM_ALGORITHM_VERSION = 2


def column_for_variant(variant: str) -> str:
    """Return the dataframe column a 2CDE *variant* is written to.

    A computed frame carries **only** the column of the variant it was computed
    for, so every consumer has to derive the name from the variant that ran —
    never from a live control that may have moved since. One mapping, so the
    core, the service, the CLI and the GUI cannot drift apart.

    Parameters
    ----------
    variant : str
        ``"fret"`` (FRET-2CDE) or ``"alex"`` (ALEX-2CDE).

    Returns
    -------
    str
        ``COLUMN_ALEX_2CDE`` for ``"alex"``, ``COLUMN_FRET_2CDE`` otherwise.
    """
    return COLUMN_ALEX_2CDE if variant == "alex" else COLUMN_FRET_2CDE


# The burst-analysis reader is shared with the BVA plugin (identical file
# layout: First File / First Photon / Last Photon columns).


def applied_streams(
    variant: str,
    donor_channels: Sequence[int],
    donor_micro_time_ranges: Sequence[tuple[int, int]],
    acceptor_channels: Sequence[int],
    acceptor_micro_time_ranges: Sequence[tuple[int, int]],
    acceptor_excitation_channels: Sequence[int] | None = None,
    acceptor_excitation_micro_time_ranges: Sequence[tuple[int, int]] | None = None,
    names: Sequence[str] = ("donor", "acceptor"),
) -> dict[str, tuple[list[int], list[tuple[int, int]]]]:
    """The two streams :func:`compute_2cde` splits the photons into, ``{name: (channels,
    inclusive ranges)}`` -- what the excitation-window pre-flight checks.

    FRET-2CDE reads the donor and the acceptor stream; ALEX-2CDE the donor-excitation stream (the
    donor arguments) and the acceptor-excitation stream (the acceptor-excitation arguments, or the
    acceptor ones when they are ``None``). *names* name the donor and acceptor stream (the setup's
    detector names when the streams came from one).
    """
    donor, acceptor = list(names)[:2]
    donor_chs = (
        list(dict.fromkeys([*donor_channels, *acceptor_channels]))
        if variant == "alex"
        else list(donor_channels)
    )
    streams = {donor: (donor_chs, _to_pairs(donor_micro_time_ranges))}
    if variant == "alex":
        chs = (
            acceptor_channels
            if acceptor_excitation_channels is None
            else (acceptor_excitation_channels)
        )
        mtr = (
            acceptor_micro_time_ranges
            if acceptor_excitation_micro_time_ranges is None
            else (acceptor_excitation_micro_time_ranges)
        )
        name = acceptor if acceptor_excitation_channels is None else "acceptor excitation"
        streams[name] = (list(chs), _to_pairs(mtr))
    else:
        streams[acceptor] = (list(acceptor_channels), _to_pairs(acceptor_micro_time_ranges))
    return streams


def _to_pairs(ranges) -> list[tuple[int, int]]:
    return [(int(a), int(b)) for a, b in ranges]


def _phase_pairs(ranges) -> list[tuple[float, float]]:
    return [(float(a), float(b)) for a, b in ranges]


def compute_2cde(
    df,
    tttrs: dict[str, tttrlib.TTTR],
    donor_channels: Sequence[int] = (0, 8),
    donor_micro_time_ranges: Sequence[tuple[int, int]] = ((0, 32768),),
    acceptor_channels: Sequence[int] = (1, 9),
    acceptor_micro_time_ranges: Sequence[tuple[int, int]] = ((0, 32768),),
    tau: float = 100e-6,
    kernel: str = "laplace",
    variant: str = "fret",
    acceptor_excitation_channels: Sequence[int] | None = None,
    acceptor_excitation_micro_time_ranges: Sequence[tuple[int, int]] | None = None,
    micro_time_resolution_ps: float | None = None,
    alex_donor_channel_ranges=None,
    alex_acceptor_channel_ranges=None,
    donor_macro_phase_ranges=(),
    acceptor_macro_phase_ranges=(),
    acceptor_excitation_macro_phase_ranges=(),
    alternation_period_ticks: float = 0,
    alternation_offset_ticks: float = 0,
    progress_window=None,
):
    """Compute the per-burst 2CDE feature and add it as a dataframe column.

    Parameters
    ----------
    df : pandas.DataFrame
        Burst table with ``First File`` / ``First Photon`` / ``Last Photon``.
    tttrs : dict
        Mapping of ``First File`` value to its :class:`tttrlib.TTTR`.
    donor_channels, acceptor_channels : list of int
        Routing channels for the donor / acceptor streams.  For ``variant ==
        "alex"`` these are the donor-excitation and acceptor-excitation streams.
    donor_micro_time_ranges, acceptor_micro_time_ranges : list of (int, int)
        Inclusive micro-time windows per stream.
    tau : float
        Kernel time constant in seconds.
    kernel : str
        ``"laplace"`` (Tomov original) or ``"gaussian"`` (smooth variant).
    variant : str
        ``"fret"`` (FRET-2CDE) or ``"alex"`` (ALEX-2CDE).
    acceptor_excitation_channels, acceptor_excitation_micro_time_ranges
        Explicit ALEX acceptor-excitation stream; when ``None`` the
        ``acceptor_*`` arguments are reused (FRET naming).
    progress_window : object, optional
        Object with ``set_value`` for progress reporting.

    Returns
    -------
    pandas.DataFrame
        ``df`` with a ``FRET-2CDE`` or ``ALEX-2CDE`` column added.
    """
    if variant not in ("fret", "alex"):
        raise ValueError("2CDE variant must be 'fret' or 'alex'")
    from chisurf.core.fluorescence.burst.streams import require_fret_pair

    require_fret_pair(donor_channels, acceptor_channels, "2CDE")
    if variant == "alex":
        d_ranges = _to_pairs(donor_micro_time_ranges or ())
        acc_ranges = _to_pairs(acceptor_micro_time_ranges or ())
        d_ranges = list(dict.fromkeys(d_ranges + acc_ranges))
        a_ranges = _to_pairs(acceptor_excitation_micro_time_ranges or ())
        d_phase = _phase_pairs(donor_macro_phase_ranges or ())
        a_phase = _phase_pairs(acceptor_excitation_macro_phase_ranges or ())
        separated_micro = bool(d_ranges and a_ranges) and all(
            d1 < a0 or a1 < d0 for d0, d1 in d_ranges for a0, a1 in a_ranges
        )
        # Macro-phase disjointness, including wrapped ranges, is validated by tttrlib.
        separated_phase = bool(alternation_period_ticks and d_phase and a_phase)
        if not (separated_micro or separated_phase):
            raise ValueError(
                "ALEX-2CDE requires separated donor- and acceptor-excitation windows; configure the setup and recompute"
            )
    column = column_for_variant(variant)
    n = row_count(df)
    values = np.full(n, np.nan)

    # The three columns once, as arrays, rather than a tuple per burst.
    files = np.asarray(df["First File"])
    firsts = numeric_column(df, "First Photon")
    lasts = numeric_column(df, "Last Photon")

    per_file: dict[str, tuple[list[int], list[tuple[int, int]]]] = {}
    for i in range(n):
        ff = files[i]
        if ff not in tttrs:
            continue
        rows_idx, bursts = per_file.setdefault(ff, ([], []))
        rows_idx.append(i)
        bursts.append((int(firsts[i]), int(lasts[i])))

    a_ex_ch = (
        acceptor_channels if acceptor_excitation_channels is None else acceptor_excitation_channels
    )
    a_ex_mtr = (
        acceptor_micro_time_ranges
        if acceptor_excitation_micro_time_ranges is None
        else acceptor_excitation_micro_time_ranges
    )

    if not hasattr(tttrlib, "TwoCDE"):
        raise RuntimeError(
            "2CDE needs tttrlib's TwoCDE engine, which this build does not "
            "have. The in-tree NumPy path that used to stand in for it was "
            "removed: it silently ignored the kernel argument for ALEX-2CDE "
            "(always Laplace), so it answered a different question than the "
            "one asked. Rebuild tttrlib."
        )
    done = 0
    for ff, (rows_idx, bursts) in per_file.items():
        tttr = tttrs[ff]
        burst_pairs = np.asarray(bursts, dtype=np.int64).reshape(-1, 2)
        from chisurf.core.fluorescence.burst.streams import ranges_in_data

        d_ranges = ranges_in_data(donor_micro_time_ranges, micro_time_resolution_ps, tttr)
        a_ranges = ranges_in_data(acceptor_micro_time_ranges, micro_time_resolution_ps, tttr)
        ax_ranges = ranges_in_data(a_ex_mtr, micro_time_resolution_ps, tttr)
        donor_gates = alex_donor_channel_ranges
        if variant == "alex" and not donor_gates and d_ranges != a_ranges:
            donor_gates = {}
            for channels, ranges in ((donor_channels, d_ranges), (acceptor_channels, a_ranges)):
                for channel in channels:
                    donor_gates.setdefault(channel, []).extend(ranges)
        else:
            donor_gates = {
                int(c): ranges_in_data(ranges, micro_time_resolution_ps, tttr)
                for c, ranges in (donor_gates or {}).items()
            }
        acceptor_gates = {
            int(c): ranges_in_data(ranges, micro_time_resolution_ps, tttr)
            for c, ranges in (alex_acceptor_channel_ranges or {}).items()
            if ranges
        }
        vals = _compute_file_cpp(
            tttr,
            burst_pairs,
            tau,
            kernel,
            variant,
            donor_channels,
            d_ranges,
            acceptor_channels,
            a_ranges,
            a_ex_ch,
            ax_ranges,
            donor_macro_phase_ranges,
            acceptor_macro_phase_ranges,
            acceptor_excitation_macro_phase_ranges,
            alternation_period_ticks,
            alternation_offset_ticks,
            donor_gates,
            acceptor_gates,
        )
        for k, ri in enumerate(rows_idx):
            values[ri] = vals[k]
        done += len(rows_idx)
        if progress_window:
            progress_window.set_value(done)

    df[column] = values
    return df


def _compute_file_cpp(
    tttr,
    burst_pairs,
    tau,
    kernel,
    variant,
    d_ch,
    d_mtr,
    a_ch,
    a_mtr,
    aex_ch,
    aex_mtr,
    d_phase=(),
    a_phase=(),
    aex_phase=(),
    period=0,
    offset=0,
    donor_gates=None,
    acceptor_gates=None,
) -> np.ndarray:
    """Fast path: tttrlib.TwoCDE burst feature (parallel over bursts)."""
    eng = tttrlib.TwoCDE(tttr)
    k = tttrlib.TwoCDE.GAUSSIAN if kernel == "gaussian" else tttrlib.TwoCDE.LAPLACE
    if period:
        eng.set_alternation(float(period), float(offset))
    if variant == "alex":
        excitation_ranges = list(dict.fromkeys(_to_pairs(d_mtr) + _to_pairs(a_mtr)))
        eng.set_donor_excitation(
            list(dict.fromkeys([*d_ch, *a_ch])), excitation_ranges, _phase_pairs(d_phase)
        )
        eng.set_acceptor_excitation(list(aex_ch), _to_pairs(aex_mtr), _phase_pairs(aex_phase))
        for stream, gates in (
            ("donor_excitation", donor_gates),
            ("acceptor_excitation", acceptor_gates),
        ):
            for channel, ranges in (gates or {}).items():
                eng.set_stream_channel_ranges(stream, int(channel), _to_pairs(ranges))
        eng.compute(burst_pairs, float(tau), tttrlib.TwoCDE.ALEX_2CDE, k)
    else:
        eng.set_donor(list(d_ch), _to_pairs(d_mtr), _phase_pairs(d_phase))
        eng.set_acceptor(list(a_ch), _to_pairs(a_mtr), _phase_pairs(a_phase))
        eng.compute(burst_pairs, float(tau), tttrlib.TwoCDE.FRET_2CDE, k)
    return np.asarray(eng.two_cde)


def write_2cde_container(
    df,
    variant: str = "fret",
    *,
    parameters: dict | None = None,
    progress_window=None,
    analysis_folder=None,
) -> list[str]:
    """Write the 2CDE result into each measurement's own container.

    One row per burst, joined to the burst table by declared key. The `2n+1`
    grid and the nameless trailing column the `.2c4` needed are not reproduced:
    they exist so a positional merge has something to count against, and nothing
    here counts.

    Parameters
    ----------
    df : pandas.DataFrame
        Computed 2CDE values, carrying ``First File`` per row.
    variant : str
        ``"fret"`` or ``"alex"``. Decides the column, and is part of the run's
        settings, so recomputing the other variant adds an artifact rather than
        overwriting this one.
    parameters : dict, optional
        The analysis settings, which used to be dropped into the companion
        directory as ``2cde_settings.json`` and then skipped on purpose by every
        reader of that directory.
    progress_window : optional
        Anything with ``set_value``.
    analysis_folder : str or Path, optional
        What the bursts were read from. A container (``m000.pto`` or a run in
        it) receives every row; a burst folder is where relative ``First File``
        names are resolved from, so the container lands beside the instrument
        file rather than in the working directory. A ``…4`` companion is no
        longer written -- :func:`~chisurf.plugins.core.formats.fluorescence.burst_folder_export.export_burst_folder`
        produces it on request.

    Returns
    -------
    list of str
        The containers written.

    Raises
    ------
    ValueError
        When no burst has a value. Readers take the newest result, so a column of nothing
        but NaN would hide a good one.
    """
    from chisurf.core.datastore import take_columns
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        as_table,
        destination_for,
        run_column,
        write_per_source,
    )

    column = column_for_variant(variant)
    if row_count(df) and not np.isfinite(numeric_column(df, column)).any():
        raise ValueError(
            f"no burst has a {column} value: the file holds no photons of the donor and the "
            "acceptor in the channels and micro-time windows used. An earlier result is kept."
        )
    container, search_from = destination_for(analysis_folder)
    settings = {
        **(parameters or {}),
        "variant": variant,
        "stream_algorithm_version": STREAM_ALGORITHM_VERSION,
    }
    written = write_per_source(
        take_columns(as_table(df), ["First File", *run_column(df), column]),
        name=f"2cde {variant}",
        artifact_kind="burst_table",
        operation_type="burst_2cde",
        row_grain="burst",
        parameters=settings,
        derived_from="bursts",
        units={column: "dimensionless"},
        container=container,
        search_from=search_from,
    )
    if progress_window:
        progress_window.set_value(len(written))
    logging.info("2CDE (%s) written to %d container(s)", variant, len(written))
    return written
