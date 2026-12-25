"""Burst selection and summarization functions."""

from __future__ import annotations

import json
import logging
import shutil
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import tttrlib

import chisurf
import chisurf.core.fluorescence.burst.kalman as kalman_mod
from chisurf.core.datastore import rows_from_table, store_from_rows
from chisurf.core.fluorescence.burst import (
    burst_filter,
    count_rate_filter,
    cusum_filter,
    tttrlib_search,
)
from chisurf.core.fluorescence.burst.tttrlib_search import tttrlib_burst_filter
from chisurf.core.math.signal import fill_small_gaps_in_array
from chisurf.core.math.signal import find_bursts as signal_find_bursts
from chisurf.plugins.core.formats.fluorescence.burst import (
    generate_burst_dataframe,
    write_mti_summary,
)
from chisurf.plugins.core.formats.fluorescence.burst_container import new_run_name
from chisurf.plugins.core.formats.fluorescence.burst_manifest import (
    describe_tttr_source,
    write_analysis_manifest,
)

from .contract import RESULT_TABLES
from .io import (
    get_unique_folder_path,
    load_tttr,
    write_bur,
    write_container,
    zip_output_folder,
)
from .models import (
    AnalysisRequest,
    AnalysisResult,
    AnalysisSettings,
    BurstDetectionSettings,
    BurstFilterMode,
    DeltaMacroTimeFilterSettings,
    PhotonFilterSettings,
)
from .serialization import to_jsonable


def _recorded_alex(tttr) -> dict:
    """Return explicitly recorded phase windows, in seconds, without inferring them."""
    try:
        tags = json.loads(tttr.header.json).get("tags", [])
        value = next(t["value"] for t in tags if t.get("name") == "ChiSurf_AcquisitionSettings")
        experiment = json.loads(value).get("experiment", {})
        windows = experiment.get("alex_windows_s")
        period = experiment.get("alex_period_us")
        if experiment.get("preset") == "alex" and period and windows:
            return {
                "period_s": float(period) * 1e-6,
                "windows_s": windows,
                "macro_time_resolution_s": float(tttr.header.macro_time_resolution),
            }
    except (AttributeError, KeyError, StopIteration, TypeError, ValueError):
        pass
    return {}


#: Which filter ran -> its `_mmfdb_operation.algorithm` term.
#:
#: `operation_type` says a burst selection happened; this says how, which is
#: what makes two selections of one measurement comparable or not. Both
#: `COUNT_RATE` and `BURST` are the classic photons-in-a-time-window rate
#: threshold -- `count_rate_filter` selects on photons per window and
#: `burst_filter` is the L/m/T form of the same test -- so both are
#: `sliding_window`.
#:
#: `TTTRLIB` is not here: its algorithm is whatever the registry advertised and
#: is read from the settings. A mode absent from both records nothing rather
#: than the nearest guess.
_FILTER_ALGORITHM = {
    BurstFilterMode.COUNT_RATE: "sliding_window",
    BurstFilterMode.BURST: "sliding_window",
    BurstFilterMode.BOCPD: "bocpd",
    BurstFilterMode.KALMAN: "kalman",
    BurstFilterMode.CUSUM: "cusum_sprt",
}


def _selection_algorithm(settings) -> str:
    """The mmfdb term for the search `settings` selected, or "" if unrecorded."""
    try:  # an enum member or its string value
        used = BurstFilterMode(getattr(settings, "used_filter", None))
    except ValueError:
        return ""
    if used == BurstFilterMode.TTTRLIB:
        return str(getattr(getattr(settings, "tttrlib_search", None), "algorithm", "") or "")
    return _FILTER_ALGORITHM.get(used, "")


def _manifest_settings(analysis_settings) -> dict:
    """The burst-search settings, in a JSON-safe shape for the manifest."""
    try:
        return {
            k: v
            for k, v in asdict(analysis_settings).items()
            if isinstance(v, (bool, int, float, str, list, dict, type(None)))
        }
    except Exception:
        return {}


def _delta_macro_time_ms(tttr: tttrlib.TTTR) -> np.ndarray:
    """Return delta macro times in milliseconds."""
    from chisurf.plugins.core.formats.photon_views import photon_column

    macro_times = photon_column(tttr, "macro_times")  # no copy of the column
    d_t = np.diff(macro_times, prepend=macro_times[0])
    return d_t * tttr.header.macro_time_resolution * 1000.0


def _delta_macro_time_mask(
    tttr: tttrlib.TTTR, delta_settings: DeltaMacroTimeFilterSettings
) -> np.ndarray:
    """Boolean mask of photons whose inter-photon gap is inside ``[dT_min, dT_max]`` (ms).

    A photon-stream pre-filter: photons with a large delta macro time are the
    sparse, low-rate background between bursts, so keeping only the interval
    thins the stream to the burst-like photons before the burst search runs.
    """
    mask = np.ones(len(tttr), dtype=bool)
    if not (delta_settings.dT_min_active or delta_settings.dT_max_active):
        return mask
    delta_t = _delta_macro_time_ms(tttr)
    if delta_settings.dT_min_active:
        mask &= delta_t >= delta_settings.dT_min
    if delta_settings.dT_max_active:
        mask &= delta_t <= delta_settings.dT_max
    return mask


def _run_burst_search(
    tttr: tttrlib.TTTR,
    settings: PhotonFilterSettings,
    burst_detection: BurstDetectionSettings | None,
) -> np.ndarray:
    """Run the configured burst search on ``tttr`` and return a boolean mask.

    Only the search itself lives here — the channel/micro-time/delta-macro-time
    pre-filters are applied by :func:`apply_photon_filters`. Factoring it out is
    what lets the search run on a *reduced* photon stream (the delta-macro-time
    pre-filter) rather than the whole file.
    """
    len(tttr)
    used_filter = BurstFilterMode(settings.used_filter)

    # A registry-driven tttrlib search needs the tttrlib burst-search registry.
    # When the installed tttrlib does not publish it, fall back to the built-in
    # sliding-window burst search instead of aborting the whole analysis (which
    # would leave every downstream plot empty). Warn once so the substitution is
    # visible; the user can upgrade tttrlib or pick a built-in mode explicitly.
    if used_filter == BurstFilterMode.TTTRLIB and not tttrlib_search.is_available():
        if tttrlib_search.SEARCH_DETECTORS in (settings.tttrlib_search.parameters or {}):
            raise RuntimeError(
                "Detector-scoped burst search requires a tttrlib burst-search registry."
            )
        import chisurf

        chisurf.logging.warning(
            "burst_selection: the installed tttrlib publishes no burst-search "
            "registry; falling back to the built-in sliding-window burst search. "
            "Upgrade tttrlib or choose a built-in filter mode to silence this."
        )
        used_filter = BurstFilterMode.BURST

    if used_filter == BurstFilterMode.LEE:
        from chisurf.core.fluorescence.burst.lee import lee_burst_mask, tttrlib_lee_mask

        lee = settings.lee_filter
        detection = burst_detection or BurstDetectionSettings()
        kw: dict[str, Any] = dict(
            m=int(lee.m),
            s0=float(lee.s0),
            threshold=float(lee.threshold),
            min_photons=int(detection.min_photons),
            plus_minus=int(lee.plus_minus),
        )
        # tttrlib's registered 'lee' search; the numpy definition only for a
        # tttrlib that predates it (same result, tested)
        mask = tttrlib_lee_mask(tttr, **kw)
        if mask is not None:
            return mask
        times_ms = np.asarray(tttr.macro_times, dtype=np.float64) * (
            tttr.header.macro_time_resolution * 1e3
        )
        return lee_burst_mask(times_ms, **kw)

    if used_filter == BurstFilterMode.COUNT_RATE:
        count_rate_settings = settings.count_rate_filter
        selection = count_rate_filter(
            tttr=tttr,
            n_ph_max=count_rate_settings.n_ph_max,
            time_window=count_rate_settings.time_window,
            invert=settings.invert_filter or count_rate_settings.invert,
            make_mask=True,
        )
        return np.asarray(selection) >= 0

    if used_filter == BurstFilterMode.BURST:
        detection = burst_detection or BurstDetectionSettings()
        detection_window = min(
            settings.delta_macro_time_filter.dT_max / 1000.0,
            detection.time_window,
        )
        selection = burst_filter(
            tttr=tttr,
            min_ph=detection.min_photons,
            ph_window=detection.photon_window,
            time_window=detection_window,
        )
        return np.asarray(selection, dtype=bool)

    if used_filter == BurstFilterMode.BOCPD:
        # BOCPD now lives in tttrlib (burst_search_bocpd). The settings
        # and mode name are unchanged, so saved projects keep working.
        bocpd_settings = settings.bocpd_filter
        min_counts = burst_detection.min_photons if burst_detection else 20
        if tttrlib_search.is_available():
            selection = tttrlib_burst_filter(
                tttr=tttr,
                algorithm="bocpd",
                parameters=dict(
                    L=min_counts,
                    dt=bocpd_settings.dt,
                    prior_count=bocpd_settings.prior_count,
                    prior_duration=bocpd_settings.prior_duration,
                    changepoint_prob=bocpd_settings.changepoint_prob,
                    max_run=256,
                    per_channel=True,
                ),
            )
            return np.asarray(selection, dtype=bool)
        # fallback: direct call on timestamps
        from chisurf.core.fluorescence.burst.bocpd import bocpd_filter

        return bocpd_filter(
            tttr,
            min_ph=min_counts,
            dt=bocpd_settings.dt,
            prior_count=bocpd_settings.prior_count,
            prior_duration=bocpd_settings.prior_duration,
            changepoint_prob=bocpd_settings.changepoint_prob,
        )

    if used_filter == BurstFilterMode.KALMAN:
        # The Kalman detector now lives in tttrlib (burst_search_kalman), so
        # this mode runs the C++ implementation rather than the numba one that
        # used to live in chisurf.core.fluorescence.burst.kalman. The settings
        # and the mode name are unchanged, so saved projects keep working.
        #
        # ``is_available`` tests the *registry*, which is what the generic
        # ``algorithm=`` call below goes through. A tttrlib too old to publish
        # it still has the search itself, so the fallback calls that method
        # directly rather than reimplementing the recursion in Python.
        kalman_settings = settings.kalman_filter
        min_counts = burst_detection.min_photons if burst_detection else 60
        if tttrlib_search.is_available():
            selection = tttrlib_burst_filter(
                tttr=tttr,
                algorithm="kalman",
                parameters=dict(
                    L=min_counts,
                    dt=kalman_settings.dt,
                    q=kalman_settings.q,
                    r_scale=kalman_settings.r_scale,
                    z_thresh=kalman_settings.z_thresh,
                    min_len=kalman_settings.min_len,
                    merge_gap=kalman_settings.merge_gap,
                    per_channel=True,
                ),
            )
            return np.asarray(selection, dtype=bool)
        return np.asarray(
            kalman_mod.kalman_filter(
                tttr,
                min_ph=min_counts,
                dt=kalman_settings.dt,
                q=kalman_settings.q,
                r_scale=kalman_settings.r_scale,
                z_thresh=kalman_settings.z_thresh,
                min_len=kalman_settings.min_len,
                merge_gap=kalman_settings.merge_gap,
                per_channel=True,
            ),
            dtype=bool,
        )

    if used_filter == BurstFilterMode.CUSUM:
        cusum_settings = settings.cusum_filter
        selection = cusum_filter(
            tttr=tttr,
            min_ph=cusum_settings.min_photons,
            background_rate=cusum_settings.background_rate,
            sb_ratio=cusum_settings.sb_ratio,
            alpha=cusum_settings.alpha,
            beta=cusum_settings.beta,
        )
        return np.asarray(selection, dtype=bool)

    if used_filter == BurstFilterMode.TTTRLIB:
        # The algorithm and its parameters come from tttrlib's registry, so this
        # one branch covers every search tttrlib offers, present and future.
        # (Unavailable-registry is handled by the fallback above, so reaching
        # here means the registry is present.)
        tttrlib_settings = settings.tttrlib_search
        selection = tttrlib_burst_filter(
            tttr=tttr,
            algorithm=tttrlib_settings.algorithm,
            parameters=tttrlib_settings.parameters,
        )
        return np.asarray(selection, dtype=bool)

    raise ValueError(f"Unsupported filter mode: {settings.used_filter}")


def _search_and_apply_interval(
    tttr: tttrlib.TTTR,
    delta_mask: np.ndarray,
    settings: PhotonFilterSettings,
    burst_detection: BurstDetectionSettings | None,
) -> np.ndarray:
    """Search the whole stream, then let the delta-macro-time interval remove.

    The interval used to be applied the other way round -- as a *pre-filter*,
    building a reduced ``tttrlib`` object from the photons inside it and
    searching that. The reasoning was that a photon the interval excluded should
    not be able to seed a burst, which is true; the consequence was not
    anticipated. Every burst search is ultimately a statement about
    inter-photon times, and the interval is the same kind of statement, so on
    the reduced stream the search can find that *every* photon qualifies: a
    sliding window asking for ``m`` consecutive photons inside ``T`` is
    guaranteed to say yes once the interval has bounded the gap below ``T/m``,
    and a search scoring against an estimated background has no background left
    to estimate.

    That does not fail. It returns two or three enormous "bursts" covering the
    measurement, with a burst count, a mean size and a mean duration that all
    look like an analysis. A real session produced **8 bursts** in the written
    table while the panel above it said 866 -- and the panel was right, because
    the photon-filter wizard has always done it this way round.

    Measured on the bundled DNA measurement (sliding window, dT <= 0.0101 ms,
    60-photon minimum): searching first gives **801 bursts of mean 136.5
    photons**, pre-filtering gives 745 of mean 138.6 where it works at all --
    the same analysis when the pre-filter is healthy, and the only one that
    survives when it is not.

    The interval keeps its meaning: a photon outside it is not selected, so it
    cannot extend a burst. What it can no longer do is invent one.
    """
    selection = np.asarray(_run_burst_search(tttr, settings, burst_detection), dtype=bool)
    return selection & np.asarray(delta_mask, dtype=bool)


def apply_photon_filters(
    tttr: tttrlib.TTTR,
    settings: PhotonFilterSettings,
    burst_detection: BurstDetectionSettings | None = None,
) -> np.ndarray:
    """Apply ChiSurf-compatible photon pre-filters to a TTTR object.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        TTTR object.
    settings : PhotonFilterSettings
        Photon filter settings.
    burst_detection : BurstDetectionSettings, optional
        Burst filter settings used when ``settings.used_filter`` is ``"burst"``.

    Returns
    -------
    numpy.ndarray
        Boolean selection mask.
    """
    selected = np.ones(len(tttr), dtype=bool)

    # Explicit detector-scoped TTTR searches select seed photons themselves.
    # Their inclusive intervals describe entire bursts in the original stream;
    # post-masking those intervals by detector would split bursts and discard
    # the other colours that downstream analysis must count.
    detector_search = (
        settings.filter_active
        and settings.used_filter == BurstFilterMode.TTTRLIB
        and tttrlib_search.SEARCH_DETECTORS in (settings.tttrlib_search.parameters or {})
    )

    if settings.channels and not detector_search:
        mask = tttrlib.TTTRMask()
        mask.select_channels(tttr, settings.channels, mask=True)
        selected = np.logical_and(selected, mask.get_mask())

    if settings.microtime_ranges and not detector_search:
        mask = tttrlib.TTTRMask()
        mask.select_microtime_ranges(tttr, settings.microtime_ranges)
        mask.flip()
        selected = np.logical_and(selected, mask.get_mask())

    # The delta-macro-time interval is a mask AND-ed onto the burst-search
    # result, and the search runs on the whole stream. It used to be the other
    # way round -- the interval reduced the stream first and the search saw only
    # what survived -- on the reasoning that an excluded photon should not be
    # able to seed a burst. See :func:`_search_and_apply_interval` for what that
    # did instead. With no search running, the interval is the selection itself.
    delta_mask = _delta_macro_time_mask(tttr, settings.delta_macro_time_filter)

    used_filter = BurstFilterMode(settings.used_filter)

    if settings.filter_active:
        selection = _search_and_apply_interval(tttr, delta_mask, settings, burst_detection)
        selected = np.logical_and(selected, selection)
    else:
        selected = np.logical_and(selected, delta_mask)

    if settings.invert_filter and used_filter != BurstFilterMode.COUNT_RATE:
        selected = ~selected

    if settings.use_gap_fill and settings.max_gap > 0:
        selected = fill_small_gaps_in_array(selected, max_gap=settings.max_gap)

    return selected.astype(dtype=np.uint8)


def find_bursts(selected_mask: Iterable[int], max_gap: int = 4) -> np.ndarray:
    """Find burst start/stop pairs from a selected-photon mask.

    Parameters
    ----------
    selected_mask : iterable of int
        Boolean or integer selection mask.
    max_gap : int, default=4
        Maximum number of unselected photons to bridge inside a burst.

    Returns
    -------
    numpy.ndarray
        Array with shape ``(n_bursts, 2)`` containing start/stop photon indices.
    """
    mask = np.asarray(selected_mask, dtype=np.uint8)
    if len(mask) <= max_gap:
        return np.array([], dtype=np.uint64)
    return signal_find_bursts(mask, max_gap=max_gap)


def drop_short_bursts(start_stop: np.ndarray, min_photons: int) -> np.ndarray:
    """Return only the bursts holding at least *min_photons* photons.

    A burst-level criterion, and therefore one that has to be applied to the
    burst list rather than inside a search: only the sliding-window
    (``"burst"``) search enforces a photon minimum itself, so a count-rate,
    CUSUM, Kalman, or tttrlib-registry search used to return every contiguous
    run of selected photons -- down to two -- while the analysis folder's own
    name (``countrate_All 0.1500#60``) claimed a minimum of 60. This is what
    makes the claim true for every search.

    Parameters
    ----------
    start_stop : numpy.ndarray
        ``(n_bursts, 2)`` array of first/last photon indices, the *last* index
        inclusive (:func:`find_bursts`).
    min_photons : int
        Minimum photons per burst. Values below 2 leave *start_stop* untouched
        -- a "burst" of one photon is already dropped downstream.

    Returns
    -------
    numpy.ndarray
        The rows of *start_stop* whose photon count reaches *min_photons*, in
        their original order.
    """
    start_stop = np.asarray(start_stop)
    if min_photons < 2 or start_stop.size == 0:
        return start_stop
    counts = start_stop[:, 1].astype(np.int64) - start_stop[:, 0].astype(np.int64) + 1
    return start_stop[counts >= int(min_photons)]


def summarize_bursts(
    start_stop: np.ndarray,
    filename: str | Path,
    tttr: tttrlib.TTTR,
    windows: dict[str, tuple[int, int]] | None = None,
    detectors: dict[str, dict[str, Any]] | None = None,
    macro_time_resolution: float | None = None,
):
    """Generate a ChiSurf-compatible burst summary DataFrame.

    Parameters
    ----------
    start_stop : numpy.ndarray
        Burst start/stop indices.
    filename : str or Path
        Source TTTR filename.
    tttr : tttrlib.TTTR
        TTTR object.
    windows : dict, optional
        PIE windows.
    detectors : dict, optional
        Detector definitions.
    macro_time_resolution : float, optional
        Macro-time resolution override for output durations.

    Returns
    -------
    pandas.DataFrame
        Burst summary table.
    """
    return generate_burst_dataframe(
        start_stop=start_stop,
        filename=filename,
        tttr=tttr,
        windows=windows or {},
        detectors=detectors or {},
        include_interleaved_zeros=True,
        macro_time_resolution=macro_time_resolution,
    )


def legacy_output_folder_name(settings: AnalysisSettings) -> str:
    """Return the legacy output folder name for analysis settings."""
    channels = settings.photon_filter.channels
    channel_text = ",".join(str(channel) for channel in channels) if channels else "All"
    mode = BurstFilterMode(settings.photon_filter.used_filter)
    if mode == BurstFilterMode.COUNT_RATE:
        prefix = "countrate"
    elif mode == BurstFilterMode.BOCPD:
        prefix = "bocpd"
    elif mode == BurstFilterMode.KALMAN:
        prefix = "kalman"
    elif mode == BurstFilterMode.CUSUM:
        prefix = "cusum"
    elif mode == BurstFilterMode.TTTRLIB:
        prefix = settings.photon_filter.tttrlib_search.algorithm
    else:
        prefix = "burstwise"
    return (
        f"{prefix}_{channel_text} "
        f"{settings.photon_filter.delta_macro_time_filter.dT_max:.4f}"
        f"#{settings.burst_detection.min_photons}"
    )


def _all_containers(paths) -> bool:
    """Return whether every input is already a `.pto` measurement container.

    The test for "does this run need a folder at all". A container is the
    measurement *and* everything computed from it, so results belong inside it;
    a vendor file has nowhere to put them and still needs the legacy layout for
    the tools that read one.

    Parameters
    ----------
    paths : sequence
        The analysis inputs.

    Returns
    -------
    bool
        ``False`` for an empty list -- nothing to decide about, and defaulting
        to "container" there would silently suppress a folder someone asked for.
    """
    from chisurf.plugins.core.formats.pto import SUFFIX

    paths = list(paths or [])
    return bool(paths) and all(Path(p).suffix.lower() == SUFFIX for p in paths)


def _prepare_legacy_output_folder(request: AnalysisRequest) -> Path | None:
    """Resolve and create the legacy output folder for a request."""
    if not request.files or not request.settings.output_formats:
        return None
    first_file = Path(request.files[0]).resolve()
    folder_name = request.legacy_output_folder_name or legacy_output_folder_name(request.settings)
    output_folder = get_unique_folder_path(first_file.parent / folder_name)
    output_folder.mkdir(parents=True, exist_ok=True)
    return output_folder


def _write_legacy_output_info(request: AnalysisRequest, output_folder: Path) -> None:
    """Write legacy ``Info`` files for a request."""
    info_dir = output_folder / "Info"
    info_dir.mkdir(parents=True, exist_ok=True)
    payload = asdict(request.settings)
    payload.update(request.legacy_parameters)
    payload.update(
        {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "selected_setup": request.selected_setup,
            "channels": request.settings.photon_filter.channels,
            "microtime_ranges": request.settings.photon_filter.microtime_ranges,
            "files": [Path(file_name).name for file_name in request.files],
        }
    )
    with (info_dir / "photon_selection_parameters.json").open("w") as fp:
        json.dump(payload, fp, indent=4, default=str)
    with (info_dir / "datetime.txt").open("w") as fp:
        fp.write(f"Date: {time.strftime('%Y-%m-%d')}\nTime: {time.strftime('%H:%M:%S')}\n")


def _measurement_name(path) -> Path:
    """Return the name a burst table should record for *path*.

    A vendor file names itself. A container names the instrument file it holds
    -- there is only ever one measurement in a container, and that measurement
    is the `.spc`/`.ptu` it was packed from, not the box it is packed in. A
    container stacking several vendor files (one split measurement) has no
    single answer and keeps its own name, which is honest: those bursts really
    do span the set.

    Parameters
    ----------
    path : str or pathlib.Path

    Returns
    -------
    pathlib.Path
        A name, not a path to open — only its ``.name`` reaches the table.
    """
    path = Path(path)
    if path.suffix.lower() != ".pto":
        return path
    try:
        from chisurf.plugins.core.formats.pto import Measurement

        with Measurement.open(path, writable=False) as measurement:
            embedded = [
                m.name for m in measurement.artifacts() if m.uid in measurement.instrument_uids
            ]
    except Exception:  # noqa: BLE001 - naming must never fail an analysis
        return path
    return path.with_name(embedded[0]) if len(embedded) == 1 else path


def analyze_file(
    path: str | Path,
    *,
    settings: AnalysisSettings | None = None,
    filetype: str | None = None,
    windows: dict[str, Any] | None = None,
    detectors: dict[str, dict[str, Any]] | None = None,
    output_dir: str | Path | None = None,
    mti_output_dir: str | Path | None = None,
    macro_time_resolution: float | None = None,
    rows: bool = True,
) -> AnalysisResult:
    """Run burst selection for one TTTR file.

    Parameters
    ----------
    path : str or Path
        TTTR file path.
    settings : AnalysisSettings, optional
        Analysis settings.
    filetype : str, optional
        TTTR file type.
    windows : dict, optional
        The windows record (``tttrlib.micro_time_windows``: PIE windows, detector gates and the
        channel width they are in). They are checked as given -- a binning is named -- and
        applied in the measurement's own channels.
    detectors : dict, optional
        Detector definitions (routing channels; the gates are the record's).
    output_dir : str or Path, optional
        Directory for ``.bur`` output.
    mti_output_dir : str or Path, optional
        Legacy analysis directory where the ``Info/*.mti`` sidecar is written.
    macro_time_resolution : float, optional
        Macro-time resolution override for output durations.
    rows : bool
        ``False``: the result's ``dataframes`` stay empty and the burst table is only on
        ``result._table`` -- for an in-process caller that keeps the table (21 808 bursts as
        row dictionaries are 1.9 M objects, and rebuilding the table from them 2 s).

    Returns
    -------
    AnalysisResult
        Analysis result.
    """
    normalized_path = str(Path(path).resolve())
    analysis_settings = settings or AnalysisSettings()
    tttr = load_tttr(path, filetype=filetype)
    if len(tttr) == 0:
        return AnalysisResult(
            files=[str(path)],
            dataframes={str(path): []},
            metadata={"n_photons": 0, "n_selected": 0, "n_bursts": 0},
            output_paths={},
            output_paths_by_file={normalized_path: {}},
        )
    # The shared pre-flight of every PIE analysis: do the windows hold the excitation pulses
    # this measurement shows? Reported, never corrected here -- the user decides.
    from tttrlib import as_micro_time_windows

    from chisurf.core.fluorescence.excitation import (
        applied_windows,
        windows_message,
        windows_preflight,
    )

    record = as_micro_time_windows(windows or None)
    window_warning = windows_message(windows_preflight(tttr, record, detectors=detectors or {}))
    # what is applied: the windows and gates in this measurement's channels
    applied = applied_windows(record, detectors, tttr)
    output_resolution = (
        float(tttr.header.macro_time_resolution)
        if macro_time_resolution is None
        else float(macro_time_resolution)
    )
    alex = _recorded_alex(tttr)
    # The search, the selection mask and the table in one native pass when the configuration
    # is one it reproduces (okf/architecture/fused-burst-pipeline.md); None: the Python path.
    from chisurf.core.fluorescence.burst import fused_pipeline

    fused = (
        fused_pipeline.search_and_summarize(
            tttr, analysis_settings, applied, str(_measurement_name(path)), output_resolution
        )
        if fused_pipeline.enabled()
        else None
    )
    if fused is not None:
        start_stop, df, fused_result = fused
        n_selected = int(fused_result.stats()["selected_photons"])
    else:
        selected = apply_photon_filters(
            tttr,
            analysis_settings.photon_filter,
            burst_detection=analysis_settings.burst_detection,
        )
        # Both bounds come from the settings, and used not to. ``max_gap`` was left
        # at this function's own default of 4, so a run configured to bridge nothing
        # still bridged four photons; ``min_photons`` was applied by the
        # sliding-window search alone, so every other search returned runs of two
        # photons as bursts.
        photon_filter = analysis_settings.photon_filter
        search_gap = photon_filter.max_gap if photon_filter.use_gap_fill else 0
        start_stop = find_bursts(selected, max_gap=search_gap)
        # The floor of 2 is what keeps the reported ``n_bursts`` equal to the number
        # of rows in the table: the summarizer already skips a burst whose last
        # photon is not past its first, so counting those here reported thousands of
        # bursts that were never written.
        start_stop = drop_short_bursts(
            start_stop, max(2, analysis_settings.burst_detection.min_photons)
        )
        df = summarize_bursts(
            start_stop,
            # The *measurement's* name, which for a container is the instrument
            # file inside it rather than the container itself. `First File` names
            # what a burst was found in, and a reader resolving it against an
            # unpacked folder would otherwise look for an `m000.pto` that is not
            # there beside the `m000.spc` it just recovered. It is also what makes
            # the analysis of a container and of the vendor file it holds produce
            # byte-identical tables, which is the claim `.pto` has to be able to
            # make about the folder it replaces.
            _measurement_name(path),
            tttr,
            windows=applied["windows"],
            detectors=applied["detectors"],
            macro_time_resolution=output_resolution,
        )
        n_selected = int(np.count_nonzero(selected))

    output_paths: dict[str, str] = {}
    # An explicit `output_dir` is a request for the legacy folder, and the
    # folder is defined by its `.bur` plus `Info/` sidecars -- the same
    # "the request implies the format" rule the request path applies for
    # `legacy_output`. Without this, `analyze_file(..., output_dir=...)`
    # under the `["pto"]` default returned success and wrote nothing.
    # An explicitly *empty* `output_formats` still means "write nothing".
    formats = list(analysis_settings.output_formats)
    if output_dir is not None and formats and "bur" not in formats:
        formats.append("bur")
    if "bur" in formats and output_dir is not None:
        bur_path = Path(output_dir) / f"{Path(path).stem}.bur"
        write_bur(df, bur_path)
        output_paths["bur"] = str(bur_path)
        if mti_output_dir is not None:
            max_macro_time = float(tttr.macro_times[-1]) * output_resolution
            write_mti_summary(Path(path), Path(mti_output_dir), max_macro_time, append=True)
            output_paths["mti_dir"] = str(Path(mti_output_dir) / "Info")

            # Record *how* the source was read, not only that it was. A burst
            # table is a set of pointers back into a photon stream, so anything
            # that later wants those photons has to reopen the file — and with
            # nothing written down it has to guess the container type, which is
            # how ".spc" came to be opened as a type tttrlib does not have.
            from chisurf.core.fluorescence.excitation import STORED_WINDOWS_KEY

            try:
                write_analysis_manifest(
                    Path(mti_output_dir),
                    [
                        describe_tttr_source(
                            path,
                            tttr,
                            settings={
                                STORED_WINDOWS_KEY: record,
                                "detectors": dict(detectors or {}),
                                "macro_time_resolution": output_resolution,
                                "alex_phase": alex,
                            },
                        )
                    ],
                    settings=_manifest_settings(analysis_settings),
                    software_version=getattr(chisurf, "__version__", None),
                )
            except Exception:
                logging.exception("could not write the burst reading manifest")

    result = AnalysisResult(
        files=[str(path)],
        dataframes={str(path): rows_from_table(df)} if rows else {},
        metadata={
            "n_photons": int(len(tttr)),
            "n_selected": n_selected,
            "n_bursts": int(len(start_stop)),
            "macro_time_resolution": output_resolution,
            "alex_phase": alex,
        },
        output_paths=output_paths,
        output_paths_by_file={normalized_path: dict(output_paths)},
        warnings=[f"{Path(path).name}: {window_warning}"] if window_warning else [],
    )
    # The table itself, for the caller that stores it (:func:`_search_file`): rebuilding it from
    # the rows cost 0.6 s per file. In-process only -- never part of what is returned or sent.
    result._table = df
    return result


#: Upper bound on the processes a batch search uses; ``CHISURF_BURST_WORKERS=1`` searches the files
#: one after the other.
MAX_SEARCH_WORKERS = 8
#: Files smaller than this on average are searched one after the other (a 300 MB file takes 2 s).
MIN_PARALLEL_BYTES = 32 * 1024 * 1024


def _search_workers(request: AnalysisRequest, legacy_output_folder: Path | None) -> int:
    """How many processes search *request*'s files: one per file, never more than the cores.

    A batch writing the legacy folder stays sequential (its ``Info`` sidecars are appended
    file by file), and so does one where two files would land in the same container.
    """
    import os

    files = list(request.files)
    if len(files) < 2 or legacy_output_folder is not None:
        return 1
    try:
        size = sum(Path(f).stat().st_size for f in files)
    except OSError:
        return 1
    if size < MIN_PARALLEL_BYTES * len(files):
        return 1  # starting a worker (~1 s) costs more than searching a small file
    from chisurf.plugins.core.formats.fluorescence.burst_container import container_for

    targets = {
        str(container_for(f, request.container_dirs.get(str(f)) or request.output_dir))
        for f in files
    }
    if len(targets) != len(files):
        return 1
    cap = os.environ.get("CHISURF_BURST_WORKERS")
    limit = int(cap) if cap and cap.isdigit() else MAX_SEARCH_WORKERS
    return max(1, min(len(files), limit, (os.cpu_count() or 2) - 1))


def _first_resolution(request: AnalysisRequest) -> float | None:
    """The first file's macro-time resolution, which a batch reports every duration in."""
    try:
        return float(
            load_tttr(request.files[0], filetype=request.filetype).header.macro_time_resolution
        )
    except Exception:  # noqa: BLE001 - each file then reports in its own
        return None


def _search_file(
    path,
    request: AnalysisRequest,
    bur_output_dir,
    legacy_output_folder: Path | None,
    macro_time_resolution: float | None,
    keep_table: bool = False,
) -> tuple[AnalysisResult, dict[str, str]]:
    """Search one file of *request* and store its bursts; the result and where they went.

    With *keep_table* the result carries no rows: its table stays on ``result._table`` (an
    in-process caller only -- a table does not cross a process boundary).
    """
    store = "pto" in request.settings.output_formats
    out_dir = request.container_dirs.get(str(path)) or request.output_dir
    raw_data = "sidecar" if str(path) in request.container_dirs else "embed"
    # A new container hashes (or embeds) the whole photon file -- 1.5 s for 300 MB, outside the
    # GIL -- so it is made while the search runs rather than after it.
    preparing = _prepare_container(path, out_dir, raw_data) if store else None
    try:
        result = analyze_file(
            path,
            settings=request.settings,
            filetype=request.filetype,
            windows=request.windows,
            detectors=request.detectors,
            output_dir=bur_output_dir,
            mti_output_dir=legacy_output_folder if legacy_output_folder is not None else None,
            macro_time_resolution=macro_time_resolution,
            rows=not keep_table,
        )
    finally:
        if preparing is not None:
            preparing.join()
    table = getattr(result, "_table", None) if keep_table else result.__dict__.pop("_table", None)
    stored: dict[str, str] = {}
    if store:
        stored = _store_file(
            path,
            request,
            # the search's own table: rebuilding it from the rows cost 0.6 s per file
            table if table is not None else store_from_rows(result.dataframes.get(str(path), [])),
            result.metadata.get("alex_phase", {}),
        )
    return result, stored


def _store_file(path, request: AnalysisRequest, table, alex_phase: dict) -> dict[str, str]:
    """Write one file's burst *table* into its measurement container as a run; where it went."""
    out_dir = request.container_dirs.get(str(path)) or request.output_dir
    # A project's analysis container links the photons; the project decides whether the photon
    # dataset itself is linked or embedded.
    raw_data = "sidecar" if str(path) in request.container_dirs else "embed"
    parameters = {
        **to_jsonable(request.settings),
        "micro_time_windows": request.windows,
        "detectors": request.detectors,
        "channel_settings": request.channel_settings,
        "alex_phase": alex_phase or {},
    }
    # A search with other settings is a new analysis ("... (2)"), never hidden under
    # the run of the same name; the same settings again replace that run.
    run = new_run_name(path, legacy_output_folder_name(request.settings), parameters, out_dir)
    container = write_container(
        path,
        table,
        parameters=parameters,
        algorithm=_selection_algorithm(request.settings),
        out_dir=out_dir,
        raw_data=raw_data,
        # Named the way the folder layout names its directory, so a container holding
        # several analyses of one measurement is addressed exactly as a folder of them
        # is: `m000.pto/countrate_All 0.1500#60`.
        run=run,
    )
    # The path a downstream step is pointed at. It reads like a folder because that is
    # the point; `burst_tree` resolves it.
    return {"pto": container, "output_folder": f"{container}/{run}" if run else container}


def store_results(request: AnalysisRequest, result: dict[str, Any]) -> AnalysisResult:
    """Write the bursts of a search that wrote nothing into the measurements' containers.

    The second half of :func:`analyze_request`, for a search run ahead of time with an empty
    ``output_formats`` (the pipeline searches while the user still looks at the settings, and
    keeps the result only when they go on): *result* is that search's result (its
    ``dataframes`` per file and ``metadata["alex_phase_by_file"]``), *request* the one the
    search would have run with -- same settings, now with ``output_formats`` ``["pto"]``.
    Writes each file's run exactly as the search would have; returns where they went (the
    paths, the metadata) -- *without* the burst rows, which the caller already holds: sending
    20 000 bursts back through the service envelope took 6 s, writing them 0.3 s. An in-process
    search hands its tables over as they are (``result["tables"]``, see
    :data:`.contract.RESULT_TABLES`); they are written without a detour through rows.

    Raises
    ------
    ValueError
        When *request* asks for anything but containers (a legacy folder or ``.bur`` tables
        are written by the search itself), or a file of *request* has no bursts in *result*.
    """
    formats = list(request.settings.output_formats)
    if formats != ["pto"] or request.legacy_output:
        raise ValueError("only containers can be written after the search; search again instead")
    frames = dict(result.get("dataframes") or {})
    tables = dict(result.get(RESULT_TABLES) or {})
    metadata = dict(result.get("metadata") or {})
    phases = dict(metadata.get("alex_phase_by_file") or {})
    output_paths: dict[str, str] = {}
    by_file: dict[str, dict[str, str]] = {}
    for path in request.files:
        table = tables.get(str(path))
        if table is None:
            rows = frames.get(str(path))
            if rows is None:
                raise ValueError(f"the search has no bursts of {Path(path).name}")
            table = store_from_rows(rows)
        stored = _store_file(path, request, table, phases.get(str(path), {}))
        for key, value in stored.items():
            output_paths.setdefault(key, value)
        by_file[str(path)] = stored
    return AnalysisResult(
        files=request.files,
        dataframes={},
        output_paths=output_paths,
        output_paths_by_file=by_file,
        metadata=metadata,
        warnings=list(result.get("warnings") or []),
    )


def _prepare_container(path, out_dir, raw_data: str):
    """Create *path*'s container in a thread, if it does not exist yet; the thread (or ``None``)."""
    import threading

    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        container_for,
        open_measurement,
    )
    from chisurf.plugins.core.formats.pto import is_measurement

    if is_measurement(container_for(path, out_dir)):
        return None

    def create() -> None:
        try:
            with open_measurement(path, out_dir, raw_data=raw_data):
                pass
        except Exception:  # noqa: BLE001 - the write after the search makes it, and says why
            logging.exception("could not prepare the container of %s", path)

    thread = threading.Thread(target=create, name="burst-container", daemon=True)
    thread.start()
    return thread


def _search_in_parallel(request, workers, bur_output_dir, resolution, progress_callback):
    """``{path: (result, stored)}`` of every file, searched in *workers* processes.

    Spawned, not forked: the GUI process holds threads and a GL context a fork would copy
    half of.
    """
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor, as_completed

    done: dict[str, tuple[AnalysisResult, dict[str, str]]] = {}
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
        futures = {
            pool.submit(_search_file, path, request, bur_output_dir, None, resolution): str(path)
            for path in request.files
        }
        for future in as_completed(futures):
            done[futures[future]] = future.result()
            if progress_callback is not None:
                progress_callback(len(done), len(futures), futures[future])
    return done


def analyze_request(
    request: AnalysisRequest,
    *,
    progress_callback: Callable[[int, int, str], None] | None = None,
    keep_tables: bool = False,
) -> AnalysisResult:
    """Run burst selection for a complete analysis request.

    Parameters
    ----------
    request : AnalysisRequest
        Analysis request.
    progress_callback : callable, optional
        Called as ``progress_callback(done, total, path)`` after each file
        finishes -- one file is the natural chunk here, so a batch reports
        real incremental progress instead of a single opaque call the caller
        can only watch as a busy spinner. Not used for cancellation: this is
        report-only, called directly and never expected to raise.
    keep_tables : bool
        In-process callers only: each file's burst table is handed over as it is, on
        ``result._tables`` (``{file: table}``), and its rows are not built. A file searched in a
        worker process still comes back as rows (a table does not cross a process boundary).

    Returns
    -------
    AnalysisResult
        Combined analysis result.
    """
    frames: dict[str, list[dict[str, Any]]] = {}
    tables: dict[str, Any] = {}
    output_paths: dict[str, str] = {}
    output_paths_by_file: dict[str, dict[str, str]] = {}
    metadata: dict[str, Any] = {
        "n_files": len(request.files),
        "n_bursts": 0,
        "n_selected": 0,
        "n_photons": 0,
        # what a later :func:`store_results` records with each file's run
        "alex_phase_by_file": {},
    }
    # A measurement that is already a container gets **no folder at all**. The
    # container holds the photons and every result computed from them, which is
    # the whole point of it; writing a parameter-named directory beside it puts
    # the same bursts in two places, freshly numbered on every run, and the two
    # then disagree the moment one of them is re-run. `.pto` in, `.pto` out.
    legacy_output = request.legacy_output and not _all_containers(request.files)
    if request.legacy_output and not legacy_output:
        chisurf.logging.info(
            "burst selection: the source is a .pto container, so the results go "
            "into it rather than into a burstwise folder beside it"
        )
    # Where a folder *is* written, the legacy layout is the `.bur` plus its
    # `Info/` sidecars -- that is what a reader (ndX) opens the folder for.
    # Asking for the folder while asking for no format that goes in it produced
    # a directory holding two Info files and nothing else, which ndX refused
    # with "No .bur files in 'bi4_bur' or 'bur'". So the request implies the
    # format.
    if legacy_output and "bur" not in request.settings.output_formats:
        request.settings.output_formats = list(request.settings.output_formats) + ["bur"]
    # Only where a folder was asked for and suppressed: the results still have
    # to land somewhere, and for a container that somewhere is the container. An
    # explicitly empty `output_formats` means "write nothing" and stays that.
    if request.legacy_output and not legacy_output and "pto" not in request.settings.output_formats:
        request.settings.output_formats = list(request.settings.output_formats) + ["pto"]
    legacy_output_folder = _prepare_legacy_output_folder(request) if legacy_output else None
    bur_output_dir = (
        legacy_output_folder / "bi4_bur"
        if legacy_output_folder is not None and "bur" in request.settings.output_formats
        else request.output_dir
    )
    batch_macro_time_resolution: float | None = None
    total_files = len(request.files)
    warnings: list[str] = []

    def merge(path, result: AnalysisResult, stored: dict[str, str]) -> None:
        frames.update(result.dataframes)
        table = result.__dict__.pop("_table", None)
        if keep_tables and table is not None:
            tables[str(path)] = table
        output_paths.update(result.output_paths)
        output_paths_by_file.update(result.output_paths_by_file)
        for key, value in stored.items():
            output_paths.setdefault(key, value)
            output_paths_by_file.setdefault(str(path), {})[key] = value
        warnings.extend(result.warnings or [])
        for key in ("n_bursts", "n_selected", "n_photons"):
            metadata[key] += int(result.metadata.get(key, 0))
        metadata["alex_phase_by_file"][str(path)] = result.metadata.get("alex_phase", {}) or {}

    workers = _search_workers(request, legacy_output_folder)
    if workers > 1:
        # Every file is searched and stored on its own: one process per file, the
        # results merged in file order so the outcome is the sequential one.
        batch_macro_time_resolution = _first_resolution(request)
        done = _search_in_parallel(
            request, workers, bur_output_dir, batch_macro_time_resolution, progress_callback
        )
        for path in request.files:
            merge(path, *done[str(path)])
    else:
        for file_index, path in enumerate(request.files):
            result, stored = _search_file(
                path,
                request,
                bur_output_dir,
                legacy_output_folder,
                batch_macro_time_resolution,
                keep_table=keep_tables,
            )
            if batch_macro_time_resolution is None and "macro_time_resolution" in result.metadata:
                batch_macro_time_resolution = float(result.metadata["macro_time_resolution"])
            merge(path, result, stored)
            if progress_callback is not None:
                progress_callback(file_index + 1, total_files, str(path))

    if legacy_output_folder is not None:
        _write_legacy_output_info(request, legacy_output_folder)
        output_paths["output_folder"] = str(legacy_output_folder)
        metadata["output_folder"] = str(legacy_output_folder)
        if request.settings.zip_output:
            zip_path = zip_output_folder(legacy_output_folder)
            output_paths["zip"] = str(zip_path)
            if request.settings.remove_folder:
                shutil.rmtree(legacy_output_folder)
                output_paths["output_folder"] = str(zip_path)
                metadata["output_folder"] = str(zip_path)

    combined = AnalysisResult(
        files=request.files,
        dataframes=frames,
        output_paths=output_paths,
        output_paths_by_file=output_paths_by_file,
        metadata=metadata,
        warnings=warnings,
    )
    if keep_tables:
        combined._tables = tables
    return combined
