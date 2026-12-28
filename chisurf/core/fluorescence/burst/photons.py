"""Slice a burst table and its TTTR files into per-burst photon streams.

A burst is stored as a ``.bur`` table row carrying ``First File`` /
``First Photon`` / ``Last Photon`` — integer photon indices into the raw
``tttrlib.TTTR`` object. Turning those rows back into photons, and assigning
each photon to a *stream* from its routing channel and micro-time window, is the
first step of every photon-by-photon analysis: H2MM, the Gopich-Szabo
likelihood, 2CDE, BVA and burst-wise lifetime fitting all start here.

It lives in core rather than in whichever plugin needed it first because the
step is genuinely shared and the alternative — each plugin re-deriving the same
index arithmetic — is how the channel and micro-time conventions drift apart.
What stays in a plugin is only the packing into that engine's own layout.

A *stream* is a detector category (``G|G``, ``R|G``, an ALEX excitation window, a
nanotime slice), defined by :class:`StreamDef`. Photons matching no stream are
dropped, which is how acceptor-after-acceptor-excitation photons are excluded
from a two-colour kinetic fit.
"""

from __future__ import annotations

import pathlib
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import tttrlib
from tttrlib import micro_time_mask

from chisurf.core.datastore import (
    column_names,
    concat_stores,
    numeric_column,
    row_count,
    take_columns,
)
from chisurf.core.fluorescence.channels import channel_mask
from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR
from chisurf.core.fluorescence.excitation.alternation_fold import AlternationFold

__all__ = [
    "PhotonMeta",
    "StreamDef",
    "alternation_folds",
    "common_macro_time_resolution",
    "default_streams",
    "extract_burst_photons",
    "fold_tick_scale",
    "is_sentinel_file_reference",
    "load_bur_dataframe",
    "load_tttrs_for_dataframe",
    "named_measurement",
    "stream_index_arrays",
    "streams_from_dicts",
]


@dataclass
class StreamDef:
    """Definition of one photon stream (a detector category).

    Attributes
    ----------
    name : str
        Human-readable stream name, usually a detector name (``"G|G"``, ``"R|G"``).
    channels : list of int
        TCSPC routing channel numbers assigned to this stream.
    micro_time_ranges : list of tuple[int, int]
        Inclusive micro-time windows (``[]`` accepts any micro time). This is
        how a pulsed-interleaved excitation window is expressed: the same
        detector channel becomes two streams by splitting on nanotime.
    """

    name: str
    channels: list[int]
    micro_time_ranges: list[tuple[int, int]] = field(default_factory=list)


def default_streams() -> list[StreamDef]:
    """Return the canonical 2-colour donor/acceptor stream definition."""
    return [
        StreamDef(DONOR, [0, 8], []),
        StreamDef(ACCEPTOR, [1, 9], []),
    ]


def streams_from_dicts(items: Sequence[dict]) -> list[StreamDef]:
    """Build :class:`StreamDef` objects from JSON-compatible dictionaries.

    Parameters
    ----------
    items : sequence of dict
        Each with ``name``, ``channels`` and optional ``micro_time_ranges``.

    Returns
    -------
    list of StreamDef
    """
    out: list[StreamDef] = []
    for it in items:
        ranges = [(int(a), int(b)) for a, b in (it.get("micro_time_ranges") or [])]
        out.append(
            StreamDef(
                name=str(it.get("name", f"stream{len(out)}")),
                channels=[int(c) for c in it.get("channels", [])],
                micro_time_ranges=ranges,
            )
        )
    return out


def stream_index_arrays(
    channels: np.ndarray,
    micro_times: np.ndarray,
    streams: Sequence[StreamDef],
) -> np.ndarray:
    """Map each photon to a stream index (``-1`` where no stream matches).

    Parameters
    ----------
    channels : numpy.ndarray
        Per-photon routing channel.
    micro_times : numpy.ndarray
        Per-photon TCSPC micro time.
    streams : sequence of StreamDef
        Stream definitions; earlier definitions win where they overlap.

    Returns
    -------
    numpy.ndarray
        ``(n_photons,)`` int32 stream index, ``-1`` for unassigned photons.
    """
    idx = np.full(channels.shape[0], -1, dtype=np.int32)
    # Assign in reverse so earlier stream definitions take precedence.
    for s_i in range(len(streams) - 1, -1, -1):
        s = streams[s_i]
        mask = channel_mask(channels, s.channels)
        idx[mask & micro_time_mask(micro_times, s.micro_time_ranges, inclusive=True)] = s_i
    return idx


@dataclass
class PhotonMeta:
    """Per-photon metadata aligned with the concatenated photon layout.

    Each array has length ``N`` (total analysed photons) in the same photon
    order as the extracted stream arrays, so a decoded state path can be joined
    column-wise to build a per-photon result table.

    Attributes
    ----------
    macro_time : numpy.ndarray
        Per-photon (time-scaled) integer macro time.
    micro_time : numpy.ndarray
        Per-photon TCSPC micro time.
    channel : numpy.ndarray
        Per-photon routing channel.
    burst_id : numpy.ndarray
        Zero-based index of the burst each photon belongs to. A *compacted*
        index over the bursts that survived extraction — not a row in the burst
        table (see ``with_rows``).
    photon_index : numpy.ndarray
        Position of the photon in its measurement's raw TTTR arrays. This is the
        only key that joins an extracted photon back to the file it came from:
        ``burst_id`` counts survivors and the concatenated order counts nothing
        at all, so without it a per-photon result (a Viterbi state, say) cannot
        be handed to any other analysis that slices the raw arrays itself.
    burst_rows : numpy.ndarray or None
        Row in the burst table of each kept burst (indexed by ``burst_id``), as
        ``extract_burst_photons(..., with_rows=True)`` returns it; ``None`` when
        the rows were not requested. Anything writing one row per burst back
        beside the burst table needs it to stay aligned.
    """

    macro_time: np.ndarray
    micro_time: np.ndarray
    channel: np.ndarray
    burst_id: np.ndarray
    photon_index: np.ndarray | None = None
    burst_rows: np.ndarray | None = None


def alternation_folds(
    tttrs: dict[str, tttrlib.TTTR],
    streams: Sequence[StreamDef],
    micro_time_resolution_ps: float | None = None,
    enabled: bool = True,
    setup: dict | None = None,
) -> dict:
    """The µs-ALEX fold of every measurement, ``{First File: AlternationFold or None}``.

    ``None`` for a measurement that is not ALEX-converted (TCSPC/PIE micro times) or when
    *enabled* is off. The slots are placed around the stream gates (in the measurement's own
    channels) and the gated detectors of *setup*, so that each excitation window lies inside
    one slot. See :mod:`chisurf.core.fluorescence.excitation.alternation_fold`.
    """
    from chisurf.core.fluorescence.burst.streams import ranges_in_data
    from chisurf.core.fluorescence.excitation.alternation_fold import alternation_fold_for

    out = {}
    for ff, tttr in tttrs.items():
        windows = [
            r
            for s in streams
            for r in ranges_in_data(s.micro_time_ranges, micro_time_resolution_ps, tttr)
        ]
        out[ff] = alternation_fold_for(tttr, windows, setup=setup, enabled=enabled)
    return out


def fold_tick_scale(folds: dict | None) -> float:
    """Real macro ticks per folded tick of *folds* (1.0 when nothing is folded).

    Every rate or time an analysis reports from folded macro times is converted to seconds with
    ``macro_time_resolution * fold_tick_scale(folds)``.

    Raises
    ------
    ValueError
        If the measurements were folded with different tick scales (one clock cannot serve them).
    """
    scales = {round(f.tick_scale, 12) for f in (folds or {}).values() if f is not None}
    if len(scales) > 1:
        raise ValueError(f"measurements fold to different time scales {sorted(scales)}")
    if scales and any(f is None for f in (folds or {}).values()):
        raise ValueError("some measurements are ALEX-converted and folded, others are not")
    return scales.pop() if scales else 1.0


def common_macro_time_resolution(tttrs: dict[str, tttrlib.TTTR]) -> float:
    """Seconds per macro-time tick of all *tttrs*; 0.0 when no header tells it.

    For a fit that pools the photons of several measurements in ticks (H2MM, Gopich-Szabo).

    Raises
    ------
    ValueError
        If the measurements were counted with different clocks: their ticks are not one time.
    """
    known: list[float] = []
    for tttr in tttrs.values():
        header = getattr(tttr, "header", None)
        # a file that failed to open is an empty object with a negative resolution
        resolution = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
        if np.isfinite(resolution) and resolution > 0.0:
            known.append(resolution)
    if known and not np.allclose(known, known[0], rtol=1e-6, atol=0.0):
        clocks = ", ".join(f"{r * 1e9:g} ns" for r in sorted(set(known)))
        raise ValueError(
            f"the measurements were counted with different macro-time clocks ({clocks}): "
            "analyse them one at a time"
        )
    return known[0] if known else 0.0


def extract_burst_photons(
    df,
    tttrs: dict[str, tttrlib.TTTR],
    streams: Sequence[StreamDef],
    time_scale: int = 1,
    min_photons: int = 3,
    with_meta: bool = False,
    with_rows: bool = False,
    micro_time_resolution_ps: float | None = None,
    fold_alternation: bool = True,
    folds: dict | None = None,
):
    """Slice bursts into per-burst ``(times, stream_index)`` arrays.

    Parameters
    ----------
    df : tttrlib.DataStore or pandas.DataFrame
        Burst table with ``First File`` / ``First Photon`` / ``Last Photon``.
        ``Last Photon`` is **inclusive**, as written by
        :mod:`chisurf.plugins.core.formats.fluorescence.burst`.
    tttrs : dict
        Maps the ``First File`` value to a ``tttrlib.TTTR`` object.
    streams : sequence of StreamDef
        Photon-stream definitions; photons matching no stream are dropped.
    time_scale : int
        Optional integer down-scaling of macro times (coarser base unit).
    min_photons : int
        Bursts with fewer assigned photons than this are skipped.
    with_meta : bool
        Also return per-photon ``(micro_time, channel)`` arrays (same filter and
        order as the stream arrays) for building a per-photon result table.
    micro_time_resolution_ps : float or None
        Channel width of the stream gates in picoseconds; each source converts them to its own
        micro-time resolution. None leaves channel numbers unchanged.
    fold_alternation : bool
        Fold the µs-ALEX alternation out of the macro times (the default; nothing happens to
        TCSPC/PIE data). The returned times are then on the folded clock -- convert them to
        seconds with ``fold_tick_scale(alternation_folds(...))`` -- and are sorted per burst.
        A folded burst keeps its complete alternation periods only: the partial first and last
        period (cut by the burst search at an arbitrary phase) would show up as a short S≈0/1
        state at every burst edge (:meth:`~chisurf.core.fluorescence.excitation.alternation_fold.AlternationFold.interior`).
        With aligned excitation windows only the photons of the common window are kept
        (:meth:`~chisurf.core.fluorescence.excitation.alternation_fold.AlternationFold.in_common_window`):
        outside it one excitation is gated and the other is not, which a photon HMM fits as a
        state visited once per period.
    folds : dict, optional
        Precomputed :func:`alternation_folds` (overrides *fold_alternation*), so a caller that
        needs the tick scale computes the folds once.
    with_rows : bool
        Also return the **positions in** ``df`` **of the bursts that survived**.
        Bursts too short, too empty, or from a file that is not loaded are
        skipped here, so the returned lists are a *compacted* sequence and their
        index is not a row index into the burst table. Anything that has to write
        a result back beside the ``.bur`` files — one row per burst, aligned —
        needs this mapping; without it a dropped burst silently shifts every
        later row.

    Returns
    -------
    times : list of numpy.ndarray
        Per-burst monotonically non-decreasing integer macro times (folded for ALEX data, see
        *fold_alternation*).
    stream_idx : list of numpy.ndarray
        Per-burst photon stream indices in ``[0, len(streams))``.
    micro, channel, index : list of numpy.ndarray
        Only when ``with_meta`` — matching per-burst micro-time / channel arrays,
        and the photons' positions in the measurement's raw TTTR arrays.
    rows : numpy.ndarray
        Only when ``with_rows`` — the ``df`` row position of each kept burst.
    """
    # The three columns once, as arrays, rather than a tuple per row: this
    # loop runs over every burst of a measurement.
    files = np.asarray(df["First File"])
    firsts = numeric_column(df, "First Photon")
    lasts = numeric_column(df, "Last Photon")

    from chisurf.core.fluorescence.burst.streams import ranges_in_data

    if folds is None:
        folds = alternation_folds(tttrs, streams, micro_time_resolution_ps, fold_alternation)
    cache: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    cycles: dict[str, np.ndarray] = {}
    data_streams = {}
    for ff, tttr in tttrs.items():
        data_streams[ff] = [
            StreamDef(
                s.name,
                s.channels,
                ranges_in_data(s.micro_time_ranges, micro_time_resolution_ps, tttr),
            )
            for s in streams
        ]
        fold = folds.get(ff)
        micro = np.asarray(tttr.micro_times)
        cache[ff] = (
            fold.fold_tttr(tttr) if fold is not None else np.asarray(tttr.macro_times),
            np.asarray(tttr.routing_channels),
            micro,
        )
        if fold is not None:
            # whole periods and the aligned common window only (AlternationFold.interior /
            # in_common_window): elsewhere one excitation is gated and the other is not
            cycles[ff] = np.where(
                fold.in_common_window(micro),
                fold.cycles(tttr.macro_times, micro),
                np.iinfo(np.int64).min,
            )

    times_out: list[np.ndarray] = []
    streams_out: list[np.ndarray] = []
    micro_out: list[np.ndarray] = []
    chan_out: list[np.ndarray] = []
    index_out: list[np.ndarray] = []
    rows_out: list[int] = []
    for position in range(row_count(df)):
        ff = files[position]
        if ff not in cache:
            continue
        first = int(firsts[position])
        last = int(lasts[position])
        # ``Last Photon`` is the burst's last photon *inclusive* (that is what
        # the ``.bur`` writer stores: ``Number of Photons == last - first + 1``),
        # so every slice runs to ``last + 1`` and ``last == first`` is a legal
        # one-photon burst rather than an empty one.
        if last < first:
            continue
        macro, chan, micro = cache[ff]

        mt = macro[first : last + 1]
        ch = chan[first : last + 1]
        mi = micro[first : last + 1]

        s_idx = stream_index_arrays(ch, mi, data_streams[ff])
        keep = s_idx >= 0
        if ff in cycles:
            # folded: whole alternation periods only, the partial first/last are edge artefacts
            cyc = cycles[ff][first : last + 1]
            common = cyc != np.iinfo(np.int64).min
            inner = np.zeros(cyc.size, dtype=bool)
            inner[common] = AlternationFold.interior(cyc[common])
            keep &= inner
        if keep.sum() < min_photons:
            continue

        t = mt[keep].astype(np.int64)
        if time_scale > 1:
            t = t // time_scale
        s = s_idx[keep].astype(np.int32)

        # load-bearing for folded ALEX times: a late slot-0 photon folds after an early slot-1 one
        order = np.argsort(t, kind="stable")
        times_out.append(t[order])
        streams_out.append(s[order])
        rows_out.append(position)
        if with_meta:
            micro_out.append(mi[keep][order])
            chan_out.append(ch[keep][order])
            # Where these photons sit in the measurement's own arrays: the burst
            # starts at ``first``, ``keep`` selects the stream-assigned ones, and
            # ``order`` is the sort applied above.
            index_out.append((first + np.nonzero(keep)[0][order]).astype(np.int64))

    rows = np.asarray(rows_out, dtype=np.int64)
    if with_meta and with_rows:
        return times_out, streams_out, micro_out, chan_out, index_out, rows
    if with_meta:
        return times_out, streams_out, micro_out, chan_out, index_out
    if with_rows:
        return times_out, streams_out, rows
    return times_out, streams_out


def load_bur_dataframe(paths: Sequence[str | pathlib.Path]):
    """Read and stack one or more ``.bur`` files into one burst table.

    Parameters
    ----------
    paths : sequence of path-like
        ``.bur`` burst tables.

    Returns
    -------
    tttrlib.DataStore
        The rows of every file, stacked. Columns line up by name, so tables
        written by different runs combine even when their column order differs.
        The unnamed column the file's trailing tab reads as is dropped: it is
        the layout of the file, not data, and it reached analysis tables (and
        ``Bursts.table``) as a column called ``""``. The interleaved zero rows
        stay; callers select real rows themselves.

    Raises
    ------
    ValueError
        If no paths were given.
    """
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file

    frames = [read_bur_file(p) for p in paths]
    if not frames:
        raise ValueError("no .bur files provided")
    table = concat_stores(frames)
    names = column_names(table)
    named = [name for name in names if str(name).strip()]
    return table if len(named) == len(names) else take_columns(table, named)


def is_sentinel_file_reference(value: object) -> bool:
    """Return ``True`` for the ``First File`` value of an empty ``.bur`` row.

    A Seidel/PARIS ``.bur`` table is ``2n+1`` interleaved: every other row is an
    all-zero sentinel that :func:`chisurf.plugins.core.formats.fluorescence.burst.read_bur_file`
    keeps on purpose, because the ``…4`` companion files align to it by position.
    Those rows carry ``"0"`` (or an empty cell) instead of a measurement name, and
    ``tttrlib`` does *not* raise on the resulting non-existent path — it returns an
    empty object — so a caller that reads the header of "the first file" silently
    reads the header of nothing. A real name whose file is gone does the same:
    :func:`named_measurement` is what raises for it.

    The cell reaches this function in whichever spelling the reader produced,
    and that is not one spelling. A ``First File`` column whose *every* value
    parses as a number is typed numerically, so the sentinel arrives as
    ``0.0``/``np.float64(0.0)`` rather than ``"0"``; a column that is typed as
    text but has empty sentinel cells arrives as ``nan``. Matching only the
    string ``"0"`` therefore recognised the sentinel in some tables and not in
    others — and the ones it missed were loaded, which is how an *empty* TTTR
    gets cached under the key ``0.0``. Anything numerically zero is a sentinel.

    Parameters
    ----------
    value : object
        A ``First File`` cell.

    Returns
    -------
    bool
    """
    text = str(value).strip()
    if text == "" or text.lower() == "nan":
        return True
    try:
        return float(text) == 0.0
    except ValueError:
        # A measurement name, which is the overwhelmingly common case.
        return False


def named_measurement(data_dir: str | pathlib.Path, name: object) -> pathlib.Path:
    """The raw file a burst table's ``First File`` cell names, in *data_dir*.

    Parameters
    ----------
    data_dir : path-like
        Directory a relative name resolves against.
    name : object
        A ``First File`` cell that is no sentinel (:func:`is_sentinel_file_reference`).

    Raises
    ------
    FileNotFoundError
        If there is no such file. ``tttrlib`` opens a missing file as a stream without
        photons, and an analysis of its bursts would return numbers for nothing.
    """
    path = pathlib.Path(data_dir) / str(name)
    if not path.is_file():
        raise FileNotFoundError(f"{path}: the burst table names this raw file, and it is not there")
    return path


def load_tttrs_for_dataframe(
    df,
    data_dir: str | pathlib.Path,
    file_type: str = "SPC-130",
) -> dict[str, tttrlib.TTTR]:
    """Load the TTTR object referenced by each unique ``First File`` value.

    Sentinel rows (see :func:`is_sentinel_file_reference`) are skipped, so the
    returned mapping contains real measurements only and the *first* entry is a
    real measurement — which is what callers deriving the macro-time resolution
    from a header depend on.

    Parameters
    ----------
    df : tttrlib.DataStore or pandas.DataFrame
        Burst table with a ``First File`` column.
    data_dir : path-like
        Directory the relative ``First File`` names resolve against.
    file_type : str
        TTTR container type, or ``"auto"`` (the default in spirit) to let the
        library identify it from the file. Names ``tttrlib`` does not accept are
        resolved rather than passed through — see
        :func:`chisurf.plugins.core.formats.staging.resolve_container_type`.

    Returns
    -------
    dict
        Maps each ``First File`` value to its loaded ``tttrlib.TTTR``.

    Notes
    -----
    Opens through :func:`chisurf.plugins.core.formats.staging.open_tttr`, the single seam that
    stages slow storage and applies the active setup's per-channel TAC-linearization
    LUTs and micro-time shifts. Reading these files with a bare ``tttrlib.TTTR``
    would silently produce *un-linearized* micro times here while every other reader
    in the tree produced linearized ones — a discrepancy that shows up as a lifetime
    shift, not as an error.
    """
    from chisurf.plugins.core.formats.staging import open_tttr

    data_dir = pathlib.Path(data_dir)
    tttrs: dict[str, tttrlib.TTTR] = {}
    # dict.fromkeys, not Series.unique: a store's column is not a Series, and
    # both keep first-appearance order -- which is what makes the *first* entry
    # the first real measurement rather than the alphabetically smallest.
    for ff in dict.fromkeys(np.asarray(df["First File"]).tolist()):
        if ff in tttrs or is_sentinel_file_reference(ff):
            continue
        candidate = pathlib.Path(ff)
        path = candidate if candidate.is_absolute() and candidate.exists() else data_dir / ff
        routine = None if (not file_type or str(file_type).lower() == "auto") else file_type
        tttrs[ff] = open_tttr(path, routine)
    return tttrs
