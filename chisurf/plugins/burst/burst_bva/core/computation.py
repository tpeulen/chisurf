"""BVA computation functions."""

from __future__ import annotations

import pathlib
from collections.abc import Sequence
from typing import Any

import numpy as np

from chisurf.core.datastore import (
    as_store,
    column_names,
    concat_stores,
    new_store,
    numeric_column,
    row_count,
    store_from_arrays,
    take_columns,
)

try:
    from chisurf import logging
except ImportError:
    import logging

import tttrlib

# The shot-noise static line has one home: the core burst package. It is
# re-exported here because callers (the GUI tool, the burst-analysis workflow)
# reach for it next to ``compute_bva``.
from chisurf.core.fluorescence.burst.bva import compute_static_bva_line

__all__ = [
    "read_burst_analysis",
    "compute_static_bva_line",
    "compute_bva",
    "write_bva_container",
]


def read_burst_analysis(
    paris_path: pathlib.Path, tttr_file_type: str, pattern: str = "b*4*", row_stride: int = 2
) -> tuple[Any, dict[str, tttrlib.TTTR]]:
    """Read a burst-analysis folder as one table, plus the photon streams it names.

    The burst table and its ``…4`` companions are stacked *row-wise* within a
    directory and put *column-wise* beside each other across directories — the
    positional merge the
    [burst-companion contract](/subsystems/burst-companions.md) describes, which
    is why the row stride matters: a companion carries a zero row between every
    two bursts.

    Parameters
    ----------
    paris_path : pathlib.Path
        The burst-analysis folder holding ``bi4_bur`` and the companions.
    tttr_file_type : str
        Container type for :class:`tttrlib.TTTR`.
    pattern : str
        Which sub-directories to merge.
    row_stride : int
        Take every *n*-th line after the header, dropping the interleaved zero
        rows.

    Returns
    -------
    table : tttrlib.DataStore
        One row per burst.
    tttrs : dict of str to tttrlib.TTTR
        The measurements the ``First File`` column names, opened once each.

    Notes
    -----
    A `.pto` measurement container is read instead of a folder when one is
    passed, through the shared reader. The whole positional merge above — the
    row stride, the column-wise stacking — is bookkeeping for a padded text
    grid, and a container has none of it: the companions are tables joined by
    declared parentage. Without this branch the burst workflow had to write a
    `burst_analysis_handoff/` folder of `.bur` files just so this call had a
    directory, which put the same results in a second place that then went
    stale.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_tree import is_container_path

    paris_path = pathlib.Path(paris_path)
    # A run inside a container ('m000.pto/countrate_All 0.2000#60') is a path
    # that does not exist on disk, so `is_file()` answers about the wrong thing.
    if is_container_path(paris_path):
        from chisurf.plugins.core.formats.fluorescence.burst import (
            _read_burst_analysis_from_container,
        )

        return _read_burst_analysis_from_container(paris_path)

    data_path = paris_path.parent
    table = new_store()
    from chisurf.plugins.core.formats.fluorescence.burst_companion import is_companion_dir

    for path in sorted(paris_path.glob(pattern)):
        parts = []
        suffixes: tuple[str, ...] = (".bur",)
        if is_companion_dir(path.name):
            suffixes += ("." + path.name.lower(),)
        for fn in sorted(path.glob("*")):
            # Legacy tables are BUR files or <ending>/<stem>.<ending>
            # companions. Binary PTO caches and metadata beside them are not
            # text tables, even when the containing directory matches pattern.
            if not fn.is_file() or not fn.name.lower().endswith(suffixes):
                continue
            parts.append(_read_strided(fn, row_stride))
        if not parts:
            continue
        group = concat_stores(parts)
        if row_count(table) == 0:
            table = group
            continue
        # Column-wise, by position: a companion contributes the columns the
        # burst table does not already have, and a name it shares is the same
        # measurement read twice.
        fresh = [c for c in column_names(group) if c not in column_names(table)]
        table.append_columns(take_columns(group, fresh))

    # One pass over the *distinct* file names, not over the burst rows: a
    # measurement of 20 000 bursts names one file 20 000 times. Sentinel rows
    # ("0") are skipped -- tttrlib does not raise on that non-existent path, it
    # returns an empty object, and caching one here would put an empty
    # measurement into the mapping the BVA engine slices bursts out of.
    from chisurf.core.fluorescence.burst.photons import is_sentinel_file_reference

    tttrs: dict[str, tttrlib.TTTR] = {}
    for ff in dict.fromkeys(np.asarray(table["First File"]).tolist()):
        if ff in tttrs or is_sentinel_file_reference(ff):
            continue
        # ``ff`` is a filename string; coerce defensively so a stray numeric
        # value can't raise ``PosixPath / float`` on the path join.
        tttrs[ff] = tttrlib.TTTR(str(data_path / str(ff)), tttr_file_type)

    return table, tttrs


def _read_strided(path: pathlib.Path, row_stride: int) -> Any:
    """Read one tab-delimited burst file, keeping every *row_stride*-th data row.

    Parameters
    ----------
    path : pathlib.Path
        The file.
    row_stride : int
        Stride over the lines after the header, starting at the first burst row.

    Returns
    -------
    tttrlib.DataStore
        Columns typed from their text: numeric where every entry parses, text
        otherwise.
    """
    lines = path.read_text().splitlines()
    names = lines[0].rstrip("\t").split("\t")
    rows = [line.rstrip("\t").split("\t") for line in lines[2::row_stride]]
    # Padded rather than reshaped: a short line is a truncated file, and a
    # reshape would silently roll its fields into the next burst's row.
    text = np.array(
        [row[: len(names)] + [""] * (len(names) - len(row)) for row in rows], dtype=object
    ).reshape(len(rows), len(names))
    columns = {}
    for i, name in enumerate(names):
        values = text[:, i]
        # An empty cell is a value the writer could not determine (a count rate
        # of a stream with one photon); it is missing, not text. Typed as text,
        # the column of a file holding one met the float column of a file
        # without and the stack refused: "column 'G|G Count Rate (KHz)' is
        # float64 here and str there" on the bundled sm-DNA folder.
        blank = np.array([str(v).strip() == "" for v in values], dtype=bool)
        if blank.any() and not blank.all():
            try:
                numbers = np.full(values.shape, np.nan)
                numbers[~blank] = values[~blank].astype(float)
                columns[name] = numbers
                continue
            except (ValueError, OverflowError):
                pass
        # Integer first: a photon index is an int64 in the store and stays one,
        # where widening it to float costs the dtype for nothing.
        for dtype in (np.int64, float):
            try:
                columns[name] = values.astype(dtype)
                break
            except (ValueError, OverflowError):
                continue
        else:
            columns[name] = values.astype(str)
    return store_from_arrays(columns)


def _gated_photons(tttr, donor_channels, donor_ranges, acceptor_channels, acceptor_ranges) -> np.ndarray:
    """Indices of the photons in the donor or the acceptor stream (channel and inclusive
    micro-time range), sorted: the photons BVA slices."""
    routing = np.asarray(tttr.routing_channels)
    micro = np.asarray(tttr.micro_times)
    keep = np.zeros(routing.size, dtype=bool)
    for channels, ranges in ((donor_channels, donor_ranges), (acceptor_channels, acceptor_ranges)):
        on = np.isin(routing, list(channels))
        if ranges:
            inside = np.zeros(routing.size, dtype=bool)
            for lo, hi in ranges:
                inside |= (micro >= lo) & (micro <= hi)
            on &= inside
        keep |= on
    return np.flatnonzero(keep).astype(np.int64)


def _folded_stream(stream, fold):
    """*stream* (donor-excitation photons of an ALEX-converted measurement) on the folded clock.

    Time windows then cover donor-excitation time only -- on the raw clock a window shorter than
    the alternation period falls into the acceptor half and stays empty -- and stay real seconds:
    the folded stream's macro-time resolution is ``tick_scale`` times the raw one. Photon slices
    are unchanged (the donor and acceptor photons share one excitation slot, so their order is
    kept). A stream whose photons fold out of order (gates in different slots) is left unfolded.
    """
    folded = fold.fold_tttr(stream)
    if folded.size > 1 and np.any(np.diff(folded) < 0):
        logging.warning("BVA: donor and acceptor gates lie in different alternation slots; "
                        "the time windows stay on the raw clock")
        return stream
    out = tttrlib.TTTR(np.ascontiguousarray(folded, np.uint64),
                       np.ascontiguousarray(stream.micro_times, np.uint16),
                       np.ascontiguousarray(stream.routing_channels, np.int8),
                       np.ascontiguousarray(stream.event_types, np.int8))
    out.header.set_macro_time_resolution(float(stream.header.macro_time_resolution) * fold.tick_scale)
    out.header.set_micro_time_resolution(float(stream.header.micro_time_resolution))
    out.header.set_number_of_micro_time_channels(int(stream.header.number_of_micro_time_channels))
    return out


def _compute_bva_tttrlib(
    table: Any,
    tttrs: dict[str, tttrlib.TTTR],
    donor_channels,
    donor_micro_time_ranges,
    acceptor_channels,
    acceptor_micro_time_ranges,
    minimum_window_length: float,
    number_of_photons_per_slice: int,
    micro_time_resolution_ps: float | None,
    fold_alternation: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Fast path: per-burst proximity-ratio mean/std via the tttrlib C++ BVA
    (parallel over bursts). Returns arrays aligned to ``table`` row order.
    """
    from chisurf.core.fluorescence.excitation.alternation_fold import alternation_fold_for

    files = np.asarray(table["First File"])
    firsts = numeric_column(table, "First Photon")
    lasts = numeric_column(table, "Last Photon")

    n = row_count(table)
    means = np.full(n, np.nan)
    stds = np.full(n, np.nan)

    # Group burst rows by their source file, preserving original row indices.
    per_file: dict[str, tuple[list[int], list[int]]] = {}
    for i in range(n):
        ff = files[i]
        if ff not in tttrs:
            continue
        rows_idx, bursts = per_file.setdefault(ff, ([], []))
        rows_idx.append(i)
        bursts.append(int(firsts[i]))
        bursts.append(int(lasts[i]))

    def to_pairs(rs):
        return [(int(a), int(b)) for a, b in rs]

    from chisurf.core.fluorescence.burst.streams import ranges_in_data

    for ff, (rows_idx, bursts) in per_file.items():
        tttr = tttrs[ff]
        donor = to_pairs(ranges_in_data(donor_micro_time_ranges, micro_time_resolution_ps, tttr))
        acceptor = to_pairs(ranges_in_data(acceptor_micro_time_ranges, micro_time_resolution_ps, tttr))
        # The engine slices a burst over *all* of its photons (``n_events``), not over the donor
        # and acceptor photons it then counts: under PIE / µs-ALEX half the photons of a burst are
        # acceptor-excitation (or outside the gates), so a "5-photon" slice held ~2.5 FRET photons,
        # an empty slice counted as PR = 0 (pulling the mean down) and the SD came out 1.5-3x the
        # shot noise -- 85 % of a real µs-ALEX population looked dynamic. So the engine is handed
        # the gated donor + acceptor photons only, and each burst's range is mapped into that
        # stream; in photon mode trimmed to whole slices (Torella et al. 2011: n consecutive
        # photons per segment, no partial segment).
        selected = _gated_photons(tttr, donor_channels, donor, acceptor_channels, acceptor)
        stream = tttr[selected.astype(np.int32)]
        fold = alternation_fold_for(tttr, donor + acceptor, enabled=fold_alternation)
        if fold is not None:
            stream = _folded_stream(stream, fold)
        pairs = np.asarray(bursts, dtype=np.int64).reshape(-1, 2)
        start = np.searchsorted(selected, pairs[:, 0], side="left")
        stop = np.searchsorted(selected, pairs[:, 1], side="right") - 1  # inclusive
        if number_of_photons_per_slice > 0:
            n = int(number_of_photons_per_slice)
            whole = (stop - start + 1) // n
            stop = start + whole * n - 1
            empty = whole < 1
        else:
            empty = stop < start
        stop = np.where(empty, start, stop)  # placeholder range; the result is set to NaN below
        bva = tttrlib.BVA(stream)
        bva.set_donor(list(donor_channels), donor)
        bva.set_acceptor(list(acceptor_channels), acceptor)
        bva.compute(np.stack([start, stop], axis=1).astype(np.int64), int(number_of_photons_per_slice),
                    float(minimum_window_length))
        m = np.asarray(bva.get_proximity_ratio_mean(), dtype=float)
        sd = np.asarray(bva.get_proximity_ratio_std(), dtype=float)
        m[empty] = np.nan
        sd[empty] = np.nan
        for k, ri in enumerate(rows_idx):
            means[ri] = m[k]
            stds[ri] = sd[k]
    return means, stds


def compute_bva(
    df: Any,
    tttrs: dict[str, tttrlib.TTTR],
    donor_channels: Sequence[int] = (0, 8),
    donor_micro_time_ranges: Sequence[tuple[int, int]] = ((0, 4096),),
    acceptor_channels: Sequence[int] = (1, 9),
    acceptor_micro_time_ranges: Sequence[tuple[int, int]] = ((0, 4096),),
    minimum_window_length: float = 0.01,
    number_of_photons_per_slice: int = -1,
    progress_window=None,
    micro_time_resolution_ps: float | None = None,
    fold_alternation: bool = True,
) -> Any:
    """Compute BVA: proximity ratio mean and std per burst.

    Under µs-ALEX (``fold_alternation``, the default) the time windows run on the folded clock
    (:mod:`chisurf.core.fluorescence.excitation.alternation_fold`): the laser alternation is
    overlaid, so a window samples donor-excitation time only; its length stays in real seconds.
    Photon-count slices are not affected. No effect on PIE/TCSPC data.

    Runs on tttrlib's C++ ``BVA`` engine (parallel over bursts). There is no
    second implementation: the in-tree NumPy one was deleted once it was shown
    to agree with this to 3e-16 *after* its off-by-one was corrected -- it
    sliced ``[first:last]`` and so dropped the last photon of every burst.
    """
    if not hasattr(tttrlib, "BVA"):
        raise RuntimeError(
            "BVA needs tttrlib's BVA engine, which this build does not have. "
            "The in-tree NumPy path that used to stand in for it was removed: "
            "it sliced each burst as [first:last], dropping the last photon of "
            "every one, and returned all-zero ratios when the micro-time ranges "
            "were empty. Rebuild tttrlib."
        )
    means, stds = _compute_bva_tttrlib(
        df,
        tttrs,
        donor_channels,
        donor_micro_time_ranges,
        acceptor_channels,
        acceptor_micro_time_ranges,
        minimum_window_length,
        number_of_photons_per_slice,
        micro_time_resolution_ps,
        fold_alternation,
    )
    # Results are addressed by *original* row index: a ``.bur`` table is
    # interleaved (every other row is a sentinel whose ``First File`` names no
    # measurement), so a column shorter than the table would silently shift
    # every result onto the wrong burst.
    #
    # The input is left as it was: the GUIs keep the burst table they read and
    # recompute on it when a parameter changes, and appending in place made the
    # second run fail ("both stores have a column 'Proximity Ratio Mean'").
    out = as_store(df).copy()
    for name in ("Proximity Ratio Mean", "Proximity Ratio Std"):
        names = list(column_names(out))
        if name in names:
            out.remove_column(names.index(name))
    out.append_columns(
        store_from_arrays(
            {
                "Proximity Ratio Mean": means,
                "Proximity Ratio Std": stds,
            }
        )
    )
    if progress_window:
        progress_window.set_value(row_count(out))
    return out


def write_bva_container(
    df: Any,
    *,
    parameters: dict | None = None,
    progress_window=None,
    analysis_folder=None,
) -> list[str]:
    """Write the BVA result into each measurement's own container.

    One row per burst, joined to the burst table by declared key rather than by
    position, so the `2n+1` grid and the nameless trailing column the `.bv4`
    needed are not reproduced -- they are what the legacy merge counted against,
    and nothing here counts.

    Parameters
    ----------
    df : tttrlib.DataStore
        BVA results, carrying ``First File`` per row.
    parameters : dict, optional
        The analysis settings, which used to be dropped into the companion
        directory as ``bva_settings.json`` and then skipped on purpose by every
        reader of that directory.
    progress_window : optional
        Anything with ``set_value``.
    analysis_folder : str or Path, optional
        What the bursts were read from: a container receives every row, a burst
        folder is where relative ``First File`` names are resolved from. No
        ``bv4`` companion is written -- :func:`~chisurf.plugins.core.formats.fluorescence.legacy_export.export_legacy`
        produces it on request.

    Returns
    -------
    list of str
        The containers written.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        as_table,
        destination_for,
        run_column,
        write_per_source,
    )

    container, search_from = destination_for(analysis_folder)

    written = write_per_source(
        take_columns(
            as_table(df),
            ["First File", *run_column(df), "Proximity Ratio Mean", "Proximity Ratio Std"],
        ),
        name="bva",
        artifact_kind="burst_table",
        operation_type="burst_variance_analysis",
        row_grain="burst",
        parameters=parameters,
        derived_from="bursts",
        container=container,
        search_from=search_from,
    )
    if progress_window:
        progress_window.set_value(len(written))
    logging.info("BVA results written to %d container(s)", len(written))
    return written
