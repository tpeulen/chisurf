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

# BVA is the declared ``bva`` analysis of :mod:`chisurf.core.fluorescence.burst.variance`; its
# plotted mean shot-noise line is :func:`chisurf.core.fluorescence.burst.variance.shot_noise_sd`.

__all__ = [
    "read_burst_analysis",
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
            # Tables of a burst folder are BUR files or <ending>/<stem>.<ending>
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
    # ("0") name no measurement and are skipped; any other name whose file is not
    # there raises FileNotFoundError with the path.
    from chisurf.core.fluorescence.burst.photons import (
        is_sentinel_file_reference,
        named_measurement,
    )
    from chisurf.plugins.core.formats.staging import open_tttr

    tttrs: dict[str, tttrlib.TTTR] = {}
    for ff in dict.fromkeys(np.asarray(table["First File"]).tolist()):
        if ff in tttrs or is_sentinel_file_reference(ff):
            continue
        tttrs[ff] = open_tttr(named_measurement(data_path, ff), tttr_file_type)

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
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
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


def _setup_of(
    donor_channels,
    donor_micro_time_ranges,
    acceptor_channels,
    acceptor_micro_time_ranges,
    micro_time_resolution_ps,
):
    """The tool's donor / acceptor channels and inclusive gates as a detector setup (``G|G``, ``R|G``)."""

    def detector(channels, ranges):
        gates = [[int(lo), int(hi) + 1] for lo, hi in (ranges or [])]
        return {"chs": [int(c) for c in channels], "micro_time_ranges": gates}

    setup = {
        "detectors": {
            "G|G": detector(donor_channels, donor_micro_time_ranges),
            "R|G": detector(acceptor_channels, acceptor_micro_time_ranges),
        }
    }
    if micro_time_resolution_ps:
        setup["tttr_reading"] = {"micro_time_resolution": float(micro_time_resolution_ps)}
    return setup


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
    """BVA of every burst of *df*: the declared ``bva`` analysis
    (:func:`chisurf.core.fluorescence.burst.variance.analyse`) with this tool's settings.

    The donor and acceptor are the tool's channels and inclusive micro-time ranges (in channels
    of *micro_time_resolution_ps*, else of the data); ``number_of_photons_per_slice`` > 0 slices
    by photons, else by *minimum_window_length* seconds (folded clock under µs-ALEX). The result
    is *df* with the declared columns (``Proximity Ratio Mean``, ``SD(Proximity Ratio)``,
    ``BVA Class``) appended; the input is left as it was. The run's diagnostics are in
    ``out.bva_diagnostics`` (not columns). *background_khz* is (acceptor, donor).
    """
    from chisurf.core.fluorescence.burst import variance
    from chisurf.core.fluorescence.burst.streams import require_fret_pair

    require_fret_pair(donor_channels, acceptor_channels, "Burst variance")
    setup = _setup_of(
        donor_channels,
        donor_micro_time_ranges,
        acceptor_channels,
        acceptor_micro_time_ranges,
        micro_time_resolution_ps,
    )
    by_photons = int(number_of_photons_per_slice) > 0
    overrides = {
        "mode": "photons" if by_photons else "time",
        "photons_per_slice": max(int(number_of_photons_per_slice), 1),
        "window_ms": float(minimum_window_length) * 1e3,
        "fold_alternation": bool(fold_alternation),
        "quantile": float(quantile),
    }
    rates = None
    if background_khz:
        rates = {"R|G": float(background_khz[0]), "G|G": float(background_khz[1])}
    result = variance.analyse(
        "bva", as_store(df), tttrs, setup, overrides, background_khz=rates, n_mc=n_mc, seed=seed
    )[""]
    # Results are addressed by *original* row index (a .bur table interleaves sentinel rows), and
    # the input is left as it was: the GUIs recompute on the table they read.
    out = as_store(df).copy()
    declared = variance.columns_of("bva")
    for name in [c["column"] for c in declared]:
        names = list(column_names(out))
        if name in names:
            out.remove_column(names.index(name))
    out.append_columns(
        store_from_arrays({c["column"]: result.source(c["source"]) for c in declared})
    )
    try:
        photons = result.mean_slice_photons[np.isfinite(result.mean_slice_photons)]
        out.bva_diagnostics = {
            **result.parameters,
            "median_slice_photons": float(np.median(photons)) if photons.size else float("nan"),
        }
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
    needed are not reproduced -- they are what the merge of a burst folder counts against,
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
        ``bv4`` companion is written -- :func:`~chisurf.plugins.core.formats.fluorescence.burst_folder_export.export_burst_folder`
        produces it on request.

    Returns
    -------
    list of str
        The containers written.
    """
    from chisurf.core.fluorescence.burst import variance
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        as_table,
        destination_for,
        run_column,
        write_per_source,
    )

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
