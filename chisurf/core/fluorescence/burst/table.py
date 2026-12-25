"""Per-burst tables: reading them.

A burst table is one row per burst and one column per measured quantity, and
every program in the field names those columns differently — ndX's
``Green Count Rate (KHz)``, the Seidel-style ``.bur`` headers, the plain
``i_dd``/``i_da``/``i_aa`` of this API. Which column is which channel is
decided once, by ``tttrlib.guess_burst_columns`` (shared with ndXplorer).

Channel roles follow the convention of
``tttrlib.corrected_es``: ``i_dd`` (donor emission under donor
excitation), ``i_da`` (acceptor emission under donor excitation, the FRET
channel), ``i_aa`` (acceptor emission under acceptor excitation) and ``tau_f``
(the fluorescence-averaged donor lifetime in presence of the acceptor).
"""

from __future__ import annotations

import pathlib

import numpy as np
import tttrlib

from chisurf.core.datastore import column_names

__all__ = [
    "read_burst_table",
    "columns_from_data",
    "maps_fret_channels",
]


def read_burst_table(path: str | pathlib.Path) -> dict[str, np.ndarray]:
    """Read a burst table into ``{column: array}``.

    Generic delimited text files (``.csv``, ``.tsv``, ``.txt``) use an
    auto-detected separator; ``.npz`` archives are read directly. Legacy ``.bur``
    files use the shared burst reader: companions join by physical row position
    before padding is removed, yielding one row per burst. Non-numeric columns
    are dropped; genuine zero-valued and nonfinite burst rows remain.

    A **container run** is also a burst table. A burst search over a `.pto` keeps
    its results inside the measurement and writes no ``.bur`` at all, so "the
    burst table" is a path like ``m000.pto/sliding_window_All 0.1500#60`` -- not
    a file on disk, and previously an error from every tool that read a table by
    name while the bursts sat in the file it had just been handed.

    Parameters
    ----------
    path : str or pathlib.Path
        The burst table: a delimited file, an ``.npz``, or a `.pto` run.

    Returns
    -------
    dict
        Numeric columns keyed by their header name.

    Raises
    ------
    ValueError
        If the file holds no numeric column.
    """
    path = pathlib.Path(path)
    if _is_container_run(path):
        return _read_container_run(path)
    if path.suffix.lower() == ".npz":
        with np.load(path) as data:
            return {k: np.asarray(data[k], dtype=float).ravel() for k in data.files}

    columns = _read_delimited(path)
    if not columns:
        raise ValueError(f"no numeric columns found in {path}")
    return columns


def _is_container_run(path: pathlib.Path) -> bool:
    """Whether *path* addresses a burst run inside a `.pto` container."""
    from chisurf.plugins.core.formats.fluorescence import burst_tree

    return bool(burst_tree.is_container_path(path))


def _read_container_run(path: pathlib.Path) -> dict[str, np.ndarray]:
    """Read the burst table of a `.pto` run into ``{column: array}``."""
    from chisurf.core.datastore import column_names, numeric_column
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    table, _ = read_burst_analysis(path, "PTO")
    columns: dict[str, np.ndarray] = {}
    for name in column_names(table):
        try:
            columns[name] = np.asarray(numeric_column(table, name), dtype=float)
        except Exception:
            continue  # a text column (the measurement names) -- not a channel
    if not columns:
        raise ValueError(f"no numeric columns in {path}")
    return columns


def _sniff_delimiter(path: pathlib.Path) -> str | None:
    """Return the separator of a delimited file, or ``None`` if it is not plain.

    A burst table is one of four separators and a header line. This answers by
    looking at the header rather than by sniffing the whole file, and answers
    ``None`` — rather than guessing — for a file with no clear separator.

    A ``#`` comment preamble is not a guess: the lines before the header that
    start with ``#`` are skipped (the reader is told to skip them too, see
    :func:`_has_comment_preamble`). ``csc accurate-fret --simulate`` writes the
    declared truth there, and its own reader used to reject the file it had just
    written.

    Parameters
    ----------
    path : pathlib.Path
        File to inspect.

    Returns
    -------
    str or None
    """
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            header = handle.readline()
            while header and header.lstrip().startswith("#"):
                header = handle.readline()
    except OSError:
        return None
    if not header.strip():
        return None
    # Precedence, not a count. Burst-table column names contain spaces --
    # "Duration (ms)", "Mean Macro Time (ms)" -- so on a wide header the spaces
    # outnumber the tabs and "most frequent character wins" picks the space,
    # which parses every row as one field. A real separator, if present, is
    # always the separator.
    for candidate in ("\t", ",", ";"):
        if candidate in header:
            return candidate
    return " " if " " in header else None


def _has_comment_preamble(path: pathlib.Path) -> bool:
    """Whether the file's first line is a ``#`` comment (a preamble before the header)."""
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            return handle.readline().lstrip().startswith("#")
    except OSError:
        return False


def _read_delimited(path: pathlib.Path) -> dict[str, np.ndarray]:
    """Read a delimited burst table into ``{column: float array}``.

    Legacy ``.bur`` files use the canonical companion merge and deinterleave.
    Other files use the threaded reader, which handles a plain delimited file
    with its header on the first line after an optional ``#`` preamble. Anything else — a
    decimal comma, whitespace alignment — reads as **no columns**, and the caller raises. There
    is deliberately no second reader behind this one: a fallback that needs an
    optional package is a path that works on a developer's machine and fails on
    everyone else's.

    Parameters
    ----------
    path : pathlib.Path
        File to read.

    Returns
    -------
    dict
        Numeric columns keyed by their header name.
    """
    from chisurf.core.datastore import (
        BOOL_DTYPE,
        STRING_DTYPE,
        column_values,
        read_csv_table,
    )

    legacy_bur = path.suffix.lower() == ".bur"
    if legacy_bur:
        from chisurf.plugins.core.formats.fluorescence.burst import read_bur_with_companions
        from chisurf.plugins.core.formats.fluorescence.burst_container import deinterleave_bursts

        # Merge first: companions share the physical grid, including padding.
        store = deinterleave_bursts(read_bur_with_companions(path))
    else:
        delimiter = _sniff_delimiter(path)
        comment = "#" if _has_comment_preamble(path) else None
        store = (
            read_csv_table(path, delimiter=delimiter, comment=comment)
            if delimiter is not None
            else None
        )
    if store is not None:
        columns = {}
        for index in range(store.n_columns()):
            column = store[index]
            # A burst table carries text columns -- "First File", "Last
            # File" -- and this returns numeric ones. The reader has already
            # typed them, so a text column is skipped by its dtype rather
            # than by trying to cast it and catching the failure.
            if column.dtype in (STRING_DTYPE, BOOL_DTYPE):
                continue
            # np.array, not np.asarray: the view keeps the WHOLE store
            # alive, text columns and all, and this returns the numeric ones
            # out of a wide burst table. Copying is what lets the rest go.
            # (Until 2026-08-07 it was also a use-after-free: the array did
            # not hold the store at all, and 84 of 154 rows of "First
            # Photon" read back as 3.3e-319.)
            values = np.array(column_values(store, index), dtype=float).ravel()
            if values.size and (legacy_bur or np.any(np.isfinite(values))):
                columns[str(column.name())] = values
        if columns:
            return columns

    return {}


def columns_from_data(data) -> dict[str, np.ndarray]:
    """Extract the numeric columns of an in-memory burst table.

    Works with anything column-addressable — a :class:`pandas.DataFrame`, a plain
    mapping of arrays, or the ``data_source.store`` of a live ndX window —
    so an analysis can run on data already loaded elsewhere instead of on a file
    exported in between.

    Parameters
    ----------
    data : mapping or DataFrame
        The table. Columns that cannot be read as floats are skipped.

    Returns
    -------
    dict
        Numeric columns keyed by their name (empty when there are none).
    """
    if data is None:
        return {}
    columns: dict[str, np.ndarray] = {}
    for name in column_names(data):
        try:
            values = np.asarray(data[name], dtype=float).ravel()
        except Exception:
            continue
        if values.size and np.any(np.isfinite(values)):
            columns[str(name)] = values
    return columns


#: Memo for :func:`maps_fret_channels`, keyed by ``(path, mtime, size)``. A run
#: inside a container is not a file of its own, so the container's stat is what
#: changes when a new search is written into it.
_MAPS_CACHE: dict[tuple, bool] = {}


def fret_detectors(settings: dict | None) -> dict[str, dict]:
    """The donor and acceptor detectors of a detector definition, by name.

    ``G|G`` is the donor and ``R|G`` the (FRET-sensitised) acceptor
    (:func:`chisurf.core.fluorescence.detector_names.role`; a custom name with ``donor`` /
    ``acceptor`` in it also counts). Returns ``{"donor": {...}, "acceptor": {...}}`` with the
    detectors found (``chs``, ``micro_time_ranges``); a role without a matching detector is absent.
    """
    from chisurf.core.fluorescence.detector_names import role

    found: dict[str, dict] = {}
    for name, detector in ((settings or {}).get("detectors") or {}).items():
        part = role(name)
        if part in ("donor", "acceptor") and part not in found:
            found[part] = dict(detector or {})
    return found


def maps_fret_channels(path, extra_hints: dict | None = None) -> bool:
    """Whether a burst table carries the columns a FRET analysis needs.

    A burst search run **without detector definitions** writes a table with no
    per-detector split at all — nine columns of burst geometry (`First Photon`,
    `Duration (ms)`, `Number of Photons`, …) and nothing to call I_DD. No
    mapping can recover the channels from it, so a tool handed that run can only
    report that the donor column is unmapped, which reads like a mapping bug
    rather than what it is: the wrong run.

    Use it to *choose* a run rather than to validate one — a container commonly
    holds several searches, and only some of them were run with channels.

    Parameters
    ----------
    path : path-like
        A ``.bur``, a burst folder, or a container run
        (``m000.pto/sliding_window_All 0.1500#60``).
    extra_hints : dict, optional
        Passed through to ``tttrlib.guess_burst_columns``.

    Returns
    -------
    bool
        ``True`` when both ``i_dd`` and ``i_da`` map. ``i_aa`` is not required:
        a two-colour measurement legitimately has none.
    """
    import pathlib as _pathlib

    resolved = _pathlib.Path(str(path))
    stat_target = resolved
    while stat_target != stat_target.parent and not stat_target.exists():
        stat_target = stat_target.parent
    try:
        info = stat_target.stat()
        key: tuple = (str(resolved), info.st_mtime_ns, info.st_size)
    except OSError:
        key = (str(resolved), 0, 0)
    if extra_hints:
        key = key + (tuple(sorted(map(str, extra_hints))),)
    cached = _MAPS_CACHE.get(key)
    if cached is not None:
        return cached

    try:
        columns = read_burst_table(resolved)
        names = list(columns)
        from chisurf.core.fluorescence.detector_names import guess_burst_columns

        mapped = guess_burst_columns(names, extra_hints)
        ok = bool(mapped.get("i_dd")) and bool(mapped.get("i_da"))
    except Exception:
        # Unreadable is not "does not map" -- it is unknown, and refusing a run
        # this cannot open would silently drop the only search there is.
        ok = True
    _MAPS_CACHE[key] = ok
    return ok
