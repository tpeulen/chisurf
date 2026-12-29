"""Defined, portable H2MM result tables — openable directly in ndxplorer (ndX).

The analysis produces a Viterbi state per photon; joined with the per-photon
metadata (:class:`~.photons.PhotonMeta`) this becomes a **per-photon table** and,
aggregated, a **per-burst table**. Both are written as plain **numeric** tables
(one row per point) that ndX opens through its generic CSV / MFD-HDF5 readers:

* the time axis is named ``"Mean Macro Time (s)"`` — the column ndX auto-selects
  as an axis;
* ``State`` (the H2MM Viterbi assignment) is an integer column that ndX reads as
  a categorical colour / Z axis;
* everything is numeric, so nothing is dropped on import.

HDF5 is written as one dataset per column at the file root, which is what ndX's
reader takes straight into a store; CSV is a comma-delimited header + numeric
rows.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass

import numpy as np

from chisurf.core.datastore import column_names, store_from_arrays
from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR

from .h2mm import BurstPhotons
from .photons import PhotonMeta


@dataclass
class H2mmTables:
    """The per-photon and per-burst result tables, as columnar stores."""

    photons: object  # tttrlib.DataStore — one row per photon
    bursts: object  # tttrlib.DataStore — one row per burst


def build_tables(
    data: BurstPhotons,
    meta: PhotonMeta,
    path: np.ndarray,
    fret: np.ndarray,
    base_time_s: float,
    *,
    stream_groups=None,
    micro_time_ns: float | None = None,
    burst_sources=None,
) -> H2mmTables:
    """Assemble the per-photon and per-burst ndX tables.

    The per-burst table is written so it opens directly onto ndxplorer's
    static/dynamic **FRET-line** plot (efficiency vs donor micro time): a per-colour
    ``Mean Microtime (<name>)`` column (the mean TCSPC micro time of that stream's
    photons — an IRF-uncorrected donor-lifetime proxy, ndX's FRET-line X axis) plus
    ``FRET efficiency`` / ``Proximity ratio`` (measured apparent E, its Y axis) and
    the H2MM ``Dominant State`` / ``Number of Transitions`` for colouring and
    dynamics.

    Parameters
    ----------
    data : BurstPhotons
        Engine-layout photon data (provides ``streams``/burst offsets).
    meta : PhotonMeta
        Per-photon macro/micro/channel/burst arrays aligned with ``data``.
    path : numpy.ndarray
        Per-photon Viterbi state (length ``N``, from :func:`~.engines.viterbi`).
    fret : numpy.ndarray
        Per-state apparent FRET efficiency (for the model ``Mean FRET E`` column).
    base_time_s : float
        Seconds per base time unit (macro-time → seconds).
    stream_groups : sequence of (str, sequence of int), optional
        Named base-stream roles ``(name, stream_indices)`` in role order — donor
        first, acceptor second, then any acceptor-excitation. Each yields a
        ``Mean Microtime (<name>)`` column; the first two define the measured E /
        proximity ratio. Several indices per role support nanotime divisors.
        Defaults to ``[("G|G", (0,)), ("R|G", (1,))]`` limited to what exists.
    micro_time_ns : float, optional
        Nanoseconds per micro-time channel. When given the ``Mean Microtime``
        columns are in ns; otherwise they are ``NaN``.
    burst_sources : array_like, optional
        Source index of each analysed burst — which measurement it came from.
        Written as a per-photon ``Source`` column, because ``Photon`` numbers
        restart in every measurement and are ambiguous without it.

    Returns
    -------
    H2mmTables
        ``photons`` (one row per photon) and ``bursts`` (one row per burst).
    """
    macro_s = meta.macro_time.astype(np.float64) * float(base_time_s)
    photon_columns = {
        "Mean Macro Time (s)": macro_s,  # ndX auto-axis name
        "Macro Time": meta.macro_time,
        "Micro Time": meta.micro_time,
        "Channel": meta.channel,
        "Stream": data.streams.astype(np.int64),
        "State": path.astype(np.int64),
        "Burst": meta.burst_id,
    }
    # Where each photon sits in its measurement's raw arrays. ``Burst`` counts
    # only the bursts that survived extraction, so it cannot take a per-photon
    # result back to the file; this can, which is what lets another analysis
    # (the state-split MLE) slice the same photons this table describes.
    if getattr(meta, "photon_index", None) is not None:
        photon_columns["Photon"] = np.asarray(meta.photon_index, dtype=np.int64)
    if burst_sources is not None:
        # ``Photon`` restarts at 0 in every measurement, so on its own it points
        # at several photons at once. The source index disambiguates it.
        sources = np.asarray(burst_sources, dtype=np.int64)
        ids = np.asarray(meta.burst_id, dtype=np.int64)
        if sources.size and ids.max(initial=-1) < sources.size:
            photon_columns["Source"] = sources[ids]
    photons = store_from_arrays(photon_columns)

    if stream_groups is None:
        stream_groups = [(DONOR, (0,))]
        if int(data.n_streams) > 1:
            stream_groups.append((ACCEPTOR, (1,)))
    groups = [(str(name), np.atleast_1d(np.asarray(idx, dtype=int))) for name, idx in stream_groups]

    # Per-burst aggregation.
    offsets = data.burst_offsets
    n_bursts = data.n_bursts
    n_states = int(fret.shape[0])
    streams_all = np.asarray(data.streams)
    micro_all = np.asarray(meta.micro_time, dtype=np.float64)
    fret_arr = np.asarray(fret, dtype=np.float64)

    cols: dict[str, list] = {"Burst": [], "Number of Photons": [], "Mean Macro Time (s)": []}
    for name, _ in groups:
        cols[f"Mean Microtime ({name})"] = []
    cols["FRET efficiency"] = []
    cols["Proximity ratio"] = []
    cols["Dominant State"] = []
    cols["Number of Transitions"] = []
    cols["Mean FRET E"] = []

    donor_idx = groups[0][1]
    acceptor_idx = groups[1][1] if len(groups) > 1 else np.array([], dtype=int)
    for b in range(n_bursts):
        s = int(offsets[b])
        e = int(offsets[b + 1])
        seg = path[s:e]
        strm = streams_all[s:e]
        micro = micro_all[s:e]
        occ = np.bincount(seg, minlength=n_states).astype(np.float64)

        cols["Burst"].append(b)
        cols["Number of Photons"].append(e - s)
        cols["Mean Macro Time (s)"].append(float(meta.macro_time[s]) * base_time_s)
        for name, idx in groups:
            mask = np.isin(strm, idx)
            if micro_time_ns is not None and mask.any():
                cols[f"Mean Microtime ({name})"].append(
                    float(micro[mask].mean()) * float(micro_time_ns)
                )
            else:
                cols[f"Mean Microtime ({name})"].append(np.nan)
        d = int(np.count_nonzero(np.isin(strm, donor_idx)))
        a = int(np.count_nonzero(np.isin(strm, acceptor_idx)))
        pr = a / (d + a) if (d + a) > 0 else np.nan
        cols["FRET efficiency"].append(pr)  # measured apparent E (uncorrected)
        cols["Proximity ratio"].append(pr)
        cols["Dominant State"].append(int(np.argmax(occ)))
        cols["Number of Transitions"].append(int(np.count_nonzero(np.diff(seg))))
        cols["Mean FRET E"].append(
            float((occ * fret_arr).sum() / occ.sum()) if occ.sum() > 0 else np.nan
        )

    return H2mmTables(photons=photons, bursts=store_from_arrays(cols))


def build_dwell_table(
    data: BurstPhotons,
    meta: PhotonMeta,
    dwells,
    base_time_s: float,
    *,
    stream_groups=None,
    micro_time_ns: float | None = None,
) -> object:
    """Assemble a **per-dwell** ndX table (one row per Viterbi dwell).

    A dwell is a maximal same-state run within a burst — the natural unit for
    dwell-level filtering in ndxplorer (min photons, drop burst-edge dwells,
    select by state/duration). Each row carries the dwell's state, photon count,
    duration, measured E / S, per-colour ``Mean Microtime (<name>)`` (so a per-dwell
    FRET-line plot lands cleanly on the static line, each dwell being a single
    state), an ``Is Edge`` flag (1 if the dwell touches its burst's first or last
    photon) and ``Mean Macro Time (s)`` for the time axis.

    Parameters
    ----------
    data : BurstPhotons
        Engine-layout photon data (burst offsets + per-photon streams).
    meta : PhotonMeta
        Per-photon macro/micro arrays aligned with ``data``.
    dwells : sequence of Dwell
        The analysis dwell records (``H2mmAnalysis.dwells``).
    base_time_s : float
        Seconds per base time unit.
    stream_groups : sequence of (str, sequence of int), optional
        Named base-stream roles (see :func:`build_tables`).
    micro_time_ns : float, optional
        Nanoseconds per micro-time channel for the ``Mean Microtime`` columns.

    Returns
    -------
    tttrlib.DataStore
        One row per dwell.
    """
    if stream_groups is None:
        stream_groups = [(DONOR, (0,))]
        if int(data.n_streams) > 1:
            stream_groups.append((ACCEPTOR, (1,)))
    groups = [(str(name), np.atleast_1d(np.asarray(idx, dtype=int))) for name, idx in stream_groups]

    offsets = np.asarray(data.burst_offsets, dtype=np.int64)
    streams_all = np.asarray(data.streams)
    n = int(streams_all.size)

    # Every dwell at once: a dwell is the photon range [start, stop) of one burst, so its sums are
    # differences of prefix sums (integer times: exact). The per-dwell loop this replaced took
    # ~27 s for the 500k dwells of a 2.5M-photon run.
    def field(name, dtype):
        return np.fromiter((getattr(d, name) for d in dwells), dtype=dtype, count=len(dwells))

    starts, stops = field("start", np.int64), field("stop", np.int64)
    bursts, states = field("burst", np.int64), field("state", np.int64)
    n_ph, durs = field("n_photons", np.int64), field("dur", np.float64)
    e_meas, s_meas = field("e", np.float64), field("s", np.float64)
    edges = np.fromiter(
        (
            bool(getattr(d, "is_edge"))
            if getattr(d, "is_edge", None) is not None
            else (int(d.start) == int(offsets[d.burst]) or int(d.stop) == int(offsets[d.burst + 1]))
            for d in dwells
        ),
        dtype=bool,
        count=len(dwells),
    )
    width = stops - starts

    def prefix(values):
        out = np.zeros(n + 1, dtype=values.dtype)
        np.cumsum(values, out=out[1:])
        return out

    macro_sum = prefix(np.asarray(meta.macro_time, dtype=np.int64)[:n])
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_macro = np.where(
            width > 0,
            (macro_sum[stops] - macro_sum[starts]) / np.where(width > 0, width, 1) * base_time_s,
            np.nan,
        )

    cols: dict[str, np.ndarray] = {
        "Dwell": np.arange(len(dwells), dtype=np.int64),
        "Burst": bursts,
        "State": states,
        "Number of Photons": n_ph,
        "Dwell Time (ms)": durs * base_time_s * 1e3,
        "Mean Macro Time (s)": mean_macro,
    }
    micro_int = np.asarray(meta.micro_time, dtype=np.int64)[:n]
    for name, idx in groups:
        from chisurf.core.fluorescence.channels import channel_mask

        mask = channel_mask(streams_all, idx)
        count = prefix(mask.astype(np.int64))
        total = prefix(np.where(mask, micro_int, 0))
        k = count[stops] - count[starts]
        values = np.full(len(dwells), np.nan)
        if micro_time_ns is not None:
            some = k > 0
            values[some] = (
                (total[stops][some] - total[starts][some]) / k[some] * float(micro_time_ns)
            )
        cols[f"Mean Microtime ({name})"] = values
    cols["FRET efficiency"] = e_meas
    cols["Proximity ratio"] = e_meas.copy()
    cols["Stoichiometry"] = s_meas
    # The dwell record already carries this (it is what the dwell-time histogram filters on);
    # recomputing it here is how the two could come to disagree about which dwells are censored.
    cols["Is Edge"] = edges.astype(np.int64)
    return store_from_arrays(cols)


def write_csv(df, path: str | pathlib.Path) -> str:
    """Write a table to an ndX-openable CSV file.

    Comma-delimited, header first, which is the shape ndX's threaded reader
    takes straight into a store.
    """
    from chisurf.core.datastore import write_csv_table

    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_csv_table(path, df, delimiter=",")
    return str(path)


#: The columns the per-burst H2MM table carries (and a legacy ``bh4`` exports). ``H2MM Fitted`` is 0 for a burst H2MM skipped
#: (too few photons), so "not fitted" is a value rather than an absence.
H2MM_COMPANION_COLUMNS = [
    "H2MM State",
    "H2MM Transitions",
    "H2MM Mean E",
    "H2MM Photons",
    "H2MM Fitted",
]


#: Name of the per-photon state path table inside an H2MM run of a container.
STATES_TABLE = "h2mm states"


def write_h2mm_container(
    source,
    burst_df,
    dwell_df=None,
    *,
    photon_df=None,
    decay_df=None,
    parameters: dict | None = None,
) -> str:
    """Write the H2MM result into the measurement's container, at both grains.

    H2MM is the analysis the burst-companion format could not hold, and its own
    docstring says why: ``h2mm_bursts.csv`` is indexed by a *compacted* burst
    number — the bursts H2MM kept — and "one dropped burst shifts every later
    row", so it cannot be joined back to the burst table at all. The `bh4`
    companion exists to work around that, and the dwells, the state decays and
    the state-annotated photons live in four more files outside the format
    because a dwell is not a burst.

    Here a dwell table is simply *finer*: it declares `dwell` grain and carries
    the burst key it already has, so the join is stated rather than counted and
    a compacted index is no longer a problem to be avoided.

    Parameters
    ----------
    source : str or Path
        The instrument file, or the container.
    burst_df : table
        Per-burst H2MM results.
    dwell_df : table, optional
        Per-dwell results from :func:`build_dwell_table`, carrying ``Burst``.
    parameters : dict, optional
        The model settings; their hash is the identity of the run.

    Returns
    -------
    str
        Path of the container written.
    """
    from chisurf.plugins.core.formats.analysis_path import artifact_name
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        analysis_run,
        write_burst_artifact,
    )

    # A run of its own, derived from the burst table the HMM read.
    run, parent = analysis_run(source, "h2mm", parameters)
    written = write_burst_artifact(
        source,
        burst_df,
        name=artifact_name(run, "h2mm"),
        artifact_kind="burst_table",
        operation_type="photon_hmm",
        row_grain="burst",
        parameters=parameters,
        derived_from=parent or "bursts",
    )
    if dwell_df is not None and len(dwell_df):
        write_burst_artifact(
            source,
            dwell_df,
            name=artifact_name(run, "h2mm dwells"),
            artifact_kind="dwell_table",
            operation_type="photon_hmm",
            row_grain="dwell",
            parameters=parameters,
            derived_from=artifact_name(run, "h2mm"),
            source_row_column="Burst",
            units={
                "Dwell Time (ms)": "milliseconds",
                "Mean Macro Time (s)": "seconds",
                "FRET efficiency": "dimensionless",
                "Proximity ratio": "dimensionless",
                "Number of Photons": "photons",
            },
        )
    if photon_df is not None and len(photon_df):
        # The Viterbi state of every analysed photon, keyed by its position in the measurement
        # (``Photon``): what a state-split burst MLE reads back (:mod:`..burst_states`).
        write_burst_artifact(
            source,
            photon_df,
            name=artifact_name(run, STATES_TABLE),
            artifact_kind="state_trajectory",
            operation_type="photon_hmm",
            row_grain="photon",
            parameters=parameters,
            derived_from=artifact_name(run, "h2mm"),
            source_row_column="Burst",
            units={key: "dimensionless" for key in column_names(photon_df)},
        )
    if decay_df is not None and len(decay_df):
        write_burst_artifact(
            source,
            decay_df,
            name=artifact_name(run, "h2mm state decays"),
            artifact_kind="decay",
            operation_type="photon_hmm",
            row_grain="histogram_bin",
            parameters=parameters,
            derived_from=artifact_name(run, "h2mm"),
        )
    return written


def write_burst_states(
    burst_df,
    burst_rows,
    data: BurstPhotons,
    path: np.ndarray,
    fret: np.ndarray,
    search_from=None,
    *,
    container=None,
    parameters: dict | None = None,
    photon_meta=None,
    dwell_df=None,
    decays_of=None,
) -> list[str]:
    """Write per-measurement H2MM results, one row per burst, into each container.

    With *photon_meta* (``photon_index`` per photon) the per-photon state path goes in too, with
    *dwell_df* (from :func:`build_dwell_table`) the dwells, and with *decays_of(photon_mask)*
    (returning a decay table) the per-state decays -- each restricted to the measurement's own
    bursts, ``Burst`` being the row in that measurement's burst table. A container is the only
    place an H2MM run is recorded; loose files are an explicit export.

    The H2MM burst table is indexed by a *compacted* burst number --
    ``extract_burst_photons`` skips bursts below ``min_photons`` -- so it cannot
    be joined back to the burst table by position. These tables are the shape the
    burst table itself has: one per measurement, one row per burst **of that
    measurement**, with zeros and ``H2MM Fitted = 0`` for a burst that was not
    analysed. A skipped burst is a row with a sentinel, never an absent row, so
    :func:`~chisurf.plugins.core.formats.fluorescence.burst_folder_export.export_burst_folder` can turn
    the run into a ``bh4`` companion that cannot misalign.

    Parameters
    ----------
    burst_df : tttrlib.DataStore
        The burst table the analysis was built from (needs ``First File``).
        Rows read from a container also carry ``Burst Run``, the search they
        belong to; each search's rows are written into a run derived from it.
    burst_rows : array_like
        Row position in *burst_df* of each analysed burst, from
        ``extract_burst_photons(..., with_rows=True)``. This is the mapping that
        makes the rows line up.
    data : BurstPhotons
        Engine-layout photons (for the per-burst offsets).
    path : numpy.ndarray
        Per-photon Viterbi state.
    fret : numpy.ndarray
        Per-state apparent FRET efficiency.
    search_from : path-like, optional
        Where relative ``First File`` names are resolved from, so the container
        lands beside the instrument file.
    container : path-like, optional
        The measurement container the bursts were read from; every row goes
        into it (one container is one measurement) instead of one found from
        ``First File``.
    parameters : dict, optional
        The model settings; their hash is the identity of the run.

    Returns
    -------
    list of str
        The containers written -- empty when the row mapping is unavailable,
        which is the honest outcome for an analysis that cannot say which burst
        is which.
    """
    if burst_rows is None or burst_df is None:
        return []
    if "First File" not in column_names(burst_df):
        return []
    rows = np.asarray(burst_rows, dtype=np.int64)
    if rows.size == 0:
        return []

    offsets = np.asarray(data.burst_offsets)
    n_states = int(np.asarray(fret).shape[0])
    fret_arr = np.asarray(fret, dtype=np.float64)

    # Per analysed burst: dominant state, transitions, occupancy-weighted E.
    n_analysed = min(rows.size, len(offsets) - 1)
    dominant = np.zeros(n_analysed, dtype=np.float64)
    transitions = np.zeros(n_analysed, dtype=np.float64)
    mean_e = np.zeros(n_analysed, dtype=np.float64)
    photons = np.zeros(n_analysed, dtype=np.float64)
    for b in range(n_analysed):
        seg = path[int(offsets[b]) : int(offsets[b + 1])]
        if seg.size == 0:
            continue
        occ = np.bincount(seg, minlength=n_states).astype(np.float64)
        dominant[b] = float(np.argmax(occ))
        transitions[b] = float(np.count_nonzero(np.diff(seg)))
        mean_e[b] = float((occ * fret_arr).sum() / occ.sum()) if occ.sum() else np.nan
        photons[b] = float(seg.size)

    from chisurf.plugins.core.formats.fluorescence.burst_container import resolve_source
    from chisurf.plugins.core.formats.fluorescence.burst_tree import RUN_COLUMN

    files = np.asarray(burst_df["First File"]).astype(str)
    # The search each row came from, when it was read from a container: two
    # searches of one measurement are two burst grids, and the result of each
    # is derived from its own -- not from whichever was written last.
    runs = (
        np.asarray(burst_df[RUN_COLUMN]).astype(str)
        if RUN_COLUMN in column_names(burst_df)
        else np.full(files.shape, "", dtype=object)
    )
    where = {int(r): i for i, r in enumerate(rows[:n_analysed])}
    written = []
    for name, run in dict.fromkeys(zip(files.tolist(), runs.tolist())):
        # ``.bur`` tables are zero-interleaved, and the loader keeps those
        # padding rows: their "First File" reads as "0". They are not a
        # measurement and must not become a result.
        if "." not in name:
            continue
        # Every burst of this measurement (of this search), in burst-table order.
        mine = np.flatnonzero((files == name) & (runs == run))
        table = np.zeros((mine.size, len(H2MM_COMPANION_COLUMNS)), dtype=float)
        for local, global_row in enumerate(mine):
            k = where.get(int(global_row))
            if k is None:
                continue  # not analysed: zeros, and Fitted stays 0
            table[local] = (
                dominant[k],
                transitions[k],
                0.0 if np.isnan(mean_e[k]) else mean_e[k],
                photons[k],
                1.0,
            )
        frame = store_from_arrays(
            {column: table[:, j] for j, column in enumerate(H2MM_COMPANION_COLUMNS)}
        )
        # The analysed bursts of this measurement, and their row in its burst table.
        local_of = np.full(n_analysed, -1, dtype=np.int64)
        for local, global_row in enumerate(mine):
            k = where.get(int(global_row))
            if k is not None:
                local_of[k] = local
        photon_df = decay_df = dwells = None
        if n_analysed and (local_of >= 0).any():
            counts = np.diff(offsets[: n_analysed + 1])
            burst_of_photon = np.repeat(np.arange(n_analysed), counts)
            in_mine = local_of[burst_of_photon] >= 0
            index = getattr(photon_meta, "photon_index", None) if photon_meta is not None else None
            if index is not None:
                photon_df = store_from_arrays(
                    {
                        "Photon": np.asarray(index, dtype=np.int64)[: in_mine.size][in_mine],
                        "Burst": local_of[burst_of_photon[in_mine]],
                        "State": np.asarray(path, dtype=np.int8)[: in_mine.size][in_mine],
                    }
                )
            if decays_of is not None:
                decay_df = decays_of(in_mine)
            if dwell_df is not None and len(dwell_df):
                d_burst = np.asarray(dwell_df["Burst"], dtype=np.int64)
                keep = (d_burst >= 0) & (d_burst < n_analysed)
                keep[keep] &= local_of[d_burst[keep]] >= 0
                if keep.any():
                    columns = {c: np.asarray(dwell_df[c])[keep] for c in column_names(dwell_df)}
                    columns["Burst"] = local_of[d_burst[keep]]
                    dwells = store_from_arrays(columns)
        written.append(
            write_h2mm_container(
                run or (container if container is not None else resolve_source(name, search_from)),
                frame,
                dwells,
                photon_df=photon_df,
                decay_df=decay_df,
                parameters=parameters,
            )
        )
    return written
