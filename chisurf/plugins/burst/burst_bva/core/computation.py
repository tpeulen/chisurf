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

# The mean shot-noise line (the plotted static line) has one home: the core
# burst package. It is re-exported here because callers (the GUI tool, the
# burst-analysis workflow) reach for it next to ``compute_bva``. The per-burst
# static *bound* the BVA class is read against is
# :func:`chisurf.core.fluorescence.burst.variance.static_bound`.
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


def _stream_mask(tttr, channels, ranges) -> np.ndarray:
    """Per photon: in *channels* and inside one of the inclusive micro-time *ranges* (none: all)."""
    routing = np.asarray(tttr.routing_channels)
    on = np.isin(routing, list(channels))
    if ranges:
        micro = np.asarray(tttr.micro_times)
        inside = np.zeros(routing.size, dtype=bool)
        for lo, hi in ranges:
            inside |= (micro >= lo) & (micro <= hi)
        on &= inside
    return on


def _compute_bva_variance(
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
    quantile: float = 0.95,
    n_mc: int = 300,
    seed: int = 11,
    min_photons_per_slice: int = 1,
    background_khz: tuple[float, float] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    """Per-burst slice proximity-ratio mean, SD and BVA class, on the burst-variance engine.

    Results are aligned to ``table`` row order. The slices are cut from the gated donor and
    acceptor photons only: under PIE / µs-ALEX half the photons of a burst are acceptor
    excitation (or outside the gates), and slicing over all of them made a "5-photon" slice hold
    ~2.5 FRET photons and an SD 1.5-3x the shot noise. Photon slices drop the trailing partial
    slice (Torella et al. 2011: n consecutive photons per segment); SDs are population SDs
    (ddof 0), as BVA has always reported them. Time windows are a fixed grid from the burst's
    first gated photon, on the folded clock under µs-ALEX. With *background_khz* (acceptor,
    donor) the static bound mixes that background into the simulated slices.
    """
    from chisurf.core.fluorescence.burst import variance
    from chisurf.core.fluorescence.burst.streams import ranges_in_data
    from chisurf.core.fluorescence.excitation.alternation_fold import alternation_fold_for

    files = np.asarray(table["First File"])
    firsts = numeric_column(table, "First Photon")
    lasts = numeric_column(table, "Last Photon")

    n = row_count(table)
    means = np.full(n, np.nan)
    stds = np.full(n, np.nan)
    classes = np.full(n, -1.0)
    by_photons = int(number_of_photons_per_slice) > 0

    per_file: dict[str, list[int]] = {}
    for i in range(n):
        if files[i] in tttrs:
            per_file.setdefault(files[i], []).append(i)

    def to_pairs(rs):
        return [(int(a), int(b)) for a, b in rs]

    engines = set()
    for ff, rows_idx in per_file.items():
        tttr = tttrs[ff]
        donor = to_pairs(ranges_in_data(donor_micro_time_ranges, micro_time_resolution_ps, tttr))
        acceptor = to_pairs(ranges_in_data(acceptor_micro_time_ranges, micro_time_resolution_ps, tttr))
        mask_a = _stream_mask(tttr, acceptor_channels, acceptor)
        mask_b = _stream_mask(tttr, donor_channels, donor)
        rows = np.asarray(rows_idx, dtype=np.int64)
        resolution = float(tttr.header.macro_time_resolution)
        axis = np.asarray(tttr.macro_times, dtype=np.int64)
        kwargs: dict[str, Any] = {"time_axis": axis}
        if by_photons:
            kwargs.update(mode="photons", photons_per_slice=int(number_of_photons_per_slice))
        else:
            fold = alternation_fold_for(tttr, donor + acceptor, enabled=fold_alternation)
            if fold is not None:
                # windows of donor-excitation time only, still real seconds
                axis = fold.fold_tttr(tttr)
                resolution *= fold.tick_scale
            kwargs.update(mode="time", time_axis=axis,
                          window_ticks=float(minimum_window_length) / resolution)
        res = variance.burst_variance(
            firsts[rows].astype(np.int64), lasts[rows].astype(np.int64), mask_a, mask_b,
            tttr=tttr if variance.native_engine() is not None else None,
            min_photons=int(min_photons_per_slice), min_slices=2, ddof=0, **kwargs,
        )
        engines.add(res.engine)
        background = None
        if background_khz:
            # kHz -> photons per tick of the axis the slices were cut on
            background = tuple(float(v) * 1e3 * resolution for v in background_khz)
        bound = variance.static_bound(res, quantile=quantile, n_mc=n_mc, seed=seed,
                                      background=background)
        means[rows] = res.mean
        stds[rows] = res.sd
        classes[rows] = variance.classify(res.sd, bound)
    diagnostics = {
        "quantile": float(quantile),
        "n_mc": int(n_mc),
        "seed": int(seed),
        "min_photons_per_slice": int(min_photons_per_slice),
        "ddof": 0,
        "background_khz": None if not background_khz else [float(v) for v in background_khz],
        "engine": ",".join(sorted(engines)) or "none",
        **{f"class_{k}": v for k, v in variance.summary(classes).items()},
    }
    return means, stds, classes, diagnostics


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
    quantile: float = 0.95,
    n_mc: int = 300,
    seed: int = 11,
    background_khz: tuple[float, float] | None = None,
) -> Any:
    """Compute BVA: per burst the slice proximity-ratio mean, its SD and the BVA class.

    The columns are the BVA entries of ``variance_columns.yaml``: ``Proximity Ratio Mean``,
    ``SD(Proximity Ratio)`` and ``BVA Class`` (1 static, 0 dynamic, -1 untested: fewer than two
    slices). A burst is static when its SD is within its own static bound, the *quantile* of the
    SD of *n_mc* simulated static bursts with its slice photon numbers and proximity ratio
    (:func:`chisurf.core.fluorescence.burst.variance.static_bound`), with the measured
    *background_khz* (acceptor, donor) mixed in when given. The run's diagnostics
    (dynamic fraction, quantile, engine) are in ``out.bva_diagnostics`` (not columns).

    Under µs-ALEX (``fold_alternation``, the default) the time windows run on the folded clock
    (:mod:`chisurf.core.fluorescence.excitation.alternation_fold`): the laser alternation is
    overlaid, so a window samples donor-excitation time only; its length stays in real seconds.
    Photon-count slices are not affected. No effect on PIE/TCSPC data.

    Runs on the burst-variance engine shared with SVA (``tttrlib.BurstVariance``, parallel over
    bursts; a NumPy implementation of the same definitions when the installed tttrlib predates
    it).
    """
    from chisurf.core.fluorescence.burst import variance

    means, stds, classes, diagnostics = _compute_bva_variance(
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
        quantile,
        n_mc,
        seed,
        background_khz=background_khz,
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
    values = {"mean": means, "sd": stds, "classes": classes}
    declared = variance.columns_of("bva")
    for name in [c["column"] for c in declared] + [variance.BVA_SD_LEGACY]:
        names = list(column_names(out))
        if name in names:
            out.remove_column(names.index(name))
    out.append_columns(store_from_arrays({c["column"]: values[c["source"]] for c in declared}))
    try:
        out.bva_diagnostics = diagnostics
    except AttributeError:  # a store type without instance attributes
        pass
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

    from chisurf.core.fluorescence.burst import variance

    container, search_from = destination_for(analysis_folder)
    parameters = dict(parameters or {})
    parameters.update(getattr(df, "bva_diagnostics", None) or {})

    written = write_per_source(
        take_columns(
            as_table(df),
            ["First File", *run_column(df), *(c["column"] for c in variance.columns_of("bva"))],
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
