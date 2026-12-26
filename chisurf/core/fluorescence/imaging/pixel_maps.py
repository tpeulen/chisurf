"""Per-pixel imaging maps: Number & Brightness (N&B) and phasor.

Qt-free helpers shared by the imaging N&B and phasor plugins. tttrlib is
imported lazily so this module stays importable (and partially testable) where
the compiled extension is absent.

- :func:`nb_maps` (from :mod:`.number_brightness`) computes the per-pixel
  Number & Brightness maps from an intensity frame-stack.
- :func:`phasor_maps` is a thin wrapper over the built-in
  ``tttrlib.CLSMImage.get_phasor`` (raw + optional IRF reference).
- :func:`maps_to_table` / :func:`write_imaging_hdf5` serialise per-pixel maps
  in the same layout the pixel-wise MLE writes (one dataset per column at the
  file root), which is also directly readable by ndxplorer.
"""

from __future__ import annotations

from typing import Any
from weakref import WeakValueDictionary

import numpy as np

from chisurf.core.fluorescence.detector_names import ACCEPTOR, ACCEPTOR_DIRECT, DONOR
from chisurf.core.frame_stack import FrameStack, compact, join
from chisurf.core.runtime.heap import trim_heap

from .intensity import clsm_counts, clsm_intensity_counts
from .number_brightness import nb_pipeline


def _ensure_stack(intensity: Any) -> np.ndarray:
    """Return an intensity image as a ``(n_frames, n_lines, n_pixel)`` stack."""
    arr = np.asarray(intensity, dtype=float)
    if arr.ndim == 2:
        return arr[None, ...]
    if arr.ndim == 3:
        return arr
    raise ValueError(f"Unsupported intensity shape {arr.shape!r}; expected 2D or 3D")


def intensity_maps(intensity_stack: Any) -> dict[str, np.ndarray]:
    """Return the summed per-pixel intensity map ``{"intensity": ...}``."""
    stack = _ensure_stack(intensity_stack)
    return {"intensity": stack.sum(axis=0)}


def micro_time_channels_per_period(tttr: Any) -> int:
    """Return the number of micro-time channels in **one laser period**.

    The header's ``number_of_micro_time_channels`` is the TAC/ADC bit-depth range
    (e.g. 32768), usually larger than the laser period. The physically correct
    length is ``laser_period / micro_time_resolution`` = ``macro_time_resolution
    / micro_time_resolution`` (macro-time ticks are the laser sync). Falls back to
    the header value when the resolutions are unavailable. Capped at the ADC range.
    """
    header = tttr.header
    adc = int(getattr(header, "number_of_micro_time_channels", 0) or 0)
    micro_res = float(getattr(header, "micro_time_resolution", 0.0) or 0.0)
    macro_res = float(getattr(header, "macro_time_resolution", 0.0) or 0.0)
    if micro_res > 0.0 and macro_res > 0.0:
        n = int(round(macro_res / micro_res))
        if adc > 0:
            n = min(n, adc)
        return max(1, n)
    return max(1, adc or 1)


def micro_time_histogram(tttr: Any, channels=None, n_channels: int | None = None) -> np.ndarray:
    """Return the micro-time (TAC) histogram for *channels*, one laser period long.

    The length is derived from the rep rate and micro-time resolution
    (:func:`micro_time_channels_per_period`), not from the (larger) ADC range or
    the highest occupied bin — so the decay spans exactly one laser period
    regardless of which bins happen to be empty. Photons past one period
    (jitter/after-pulses) are dropped.

    *n_channels* forces the length (e.g. to align an IRF histogram to the data's
    period so they share one micro-time axis).
    """
    micro = np.asarray(tttr.micro_times)
    if channels:
        idx = np.asarray(tttr.get_selection_by_channel([int(c) for c in channels]))
        micro = micro[idx]
    n = int(n_channels) if n_channels else micro_time_channels_per_period(tttr)
    n = max(1, n)
    if micro.size == 0:
        return np.zeros(n, dtype=float)
    return np.bincount(micro, minlength=n)[:n].astype(float)


def build_clsm(tttr: Any, channels=(0,)) -> Any:
    """Build a filled ``tttrlib.CLSMImage`` (markers auto-detected from header)."""
    import tttrlib

    return tttrlib.CLSMImage(tttr, channels=list(channels), fill=True)


# --- shared TTTR / CLSM cache -------------------------------------------------
# Bounded caches so the (expensive) TTTR load and per-window CLSM fills are done
# ONCE and reused across the imaging tools (Intensity/N&B/phasor) and across
# step revisits, instead of each plugin rebuilding them.
import logging as _logging  # noqa: E402
import threading  # noqa: E402
from collections import OrderedDict  # noqa: E402

_logger = _logging.getLogger(__name__)
_CLSM_CACHE: OrderedDict[tuple, Any] = OrderedDict()
_CACHE_LOCK = threading.RLock()  # cache is touched by the UI + a prefill thread
_CLSM_MAX = 16
#: The windowed images of at most this many files are kept: the tools work on one measurement
#: at a time, and a per-entry bound let 16 images of 16 different scans pile up in the worker.
_CLSM_FILES = 2
#: Together they hold at most this many pixels (frames x lines x pixels); the newest is always
#: kept. A pixel takes 16 bytes (its photon list), so a scan of 93 frames of 512 x 512 px is
#: 0.4 GB; it is built again in 0.4 s.
_CLSM_PIXELS = 30_000_000
#: Per-frame lifetimes and phasors are computed for this many pixels at a time.
_BLOCK_PIXELS = 10_000_000


def get_tttr(filename: str) -> Any:
    """Return a cached ``tttrlib.TTTR`` for *filename* (loads once per session).

    Opened through :func:`chisurf.plugins.core.formats.staging.open_tttr`, not
    ``tttrlib.TTTR`` directly. That function is where ChiSurf knows how to open
    a photon file -- it stages a slow or networked source locally with progress,
    resolves a container to the stream inside it, and applies the per-channel
    TAC-linearization LUTs. Reaching past it meant every per-pixel lifetime and
    phasor map was computed from *un-linearized* micro-times whenever the
    measurement had a LUT: not a failure, just quietly the wrong number.

    The reader caches what it opens under a byte budget, so this keeps no cache of its own: a
    second one held three readers here regardless of their size, and kept every one of them
    alive after the budgeted cache had let it go.
    """
    from chisurf.plugins.core.formats.staging import open_tttr

    return open_tttr(str(filename))


def _n_pixels(clsm: Any) -> int:
    """Pixels of all frames of *clsm*."""
    return int(clsm.n_frames) * int(clsm.n_lines) * int(clsm.n_pixel)


def _forget_clsm(clsm: Any) -> None:
    """Drop *clsm* from the cache: tttrlib keeps 40 bytes per pixel of every frame in an image that
    a per-frame lifetime or phasor was computed from (1 GB for 93 frames of 512 x 512 px)."""
    with _CACHE_LOCK:
        for key in [k for k, kept in _CLSM_CACHE.items() if kept is clsm]:
            del _CLSM_CACHE[key]


def cached_clsm(
    filename: str, channels, micro_time_ranges=None, micro_time_resolution_ps=None
) -> Any:
    """Return a cached windowed CLSM for ``(filename, channels, micro_time_ranges)``.

    Shared across the imaging tools (and warmed by the background prefill) so a
    given window's image is built once. Thread-safe: the fill runs outside the
    lock so a background prefill and the UI never block on each other for the
    dict (only the GIL serialises the actual C++ fill).
    """
    chs = tuple(int(x) for x in (channels or [0]))
    tttr = get_tttr(filename)
    mtr = tuple(
        tuple(int(v) for v in r)
        for r in ranges_for_data(micro_time_ranges, micro_time_resolution_ps, tttr)
    )
    key = (str(filename), chs, mtr)
    with _CACHE_LOCK:
        clsm = _CLSM_CACHE.get(key)
        if clsm is not None:
            _CLSM_CACHE.move_to_end(key)
            return clsm
        # Make room before the new image is built, not after: it is as large as the others of its
        # scan, and a long scan took the memory of two.
        coming = max((_n_pixels(v) for k, v in _CLSM_CACHE.items() if k[0] == key[0]), default=0)
        while _CLSM_CACHE and sum(map(_n_pixels, _CLSM_CACHE.values())) + coming > _CLSM_PIXELS:
            _CLSM_CACHE.popitem(last=False)
    clsm = build_clsm_windowed(tttr, list(chs), list(mtr))
    with _CACHE_LOCK:
        _CLSM_CACHE[key] = clsm
        recent = list(dict.fromkeys(k[0] for k in reversed(_CLSM_CACHE)))[:_CLSM_FILES]
        for stale in [k for k in _CLSM_CACHE if k[0] not in recent]:
            del _CLSM_CACHE[stale]
        while len(_CLSM_CACHE) > _CLSM_MAX or (
            len(_CLSM_CACHE) > 1 and sum(map(_n_pixels, _CLSM_CACHE.values())) > _CLSM_PIXELS
        ):
            _CLSM_CACHE.popitem(last=False)
    return clsm


def prefill_windows(filename: str, windows: dict) -> None:
    """Warm the CLSM cache for every window's channel-sets (background prefill).

    Builds the fills needed by the Intensity (``ch_p``/``ch_s``) and N&B/phasor
    (``chs``) steps, so that when the user advances the maps are already cached.
    """
    from tttrlib import polarization_channels

    seen: set = set()
    for det in windows.values():
        mtr = det.get("micro_time_ranges") or []
        channel_sets = [det.get("chs", [0]) or [0]]
        ch_p, ch_s = polarization_channels(det)
        if ch_p:
            channel_sets.append(ch_p)
        if ch_s:
            channel_sets.append(ch_s)
        for chs in channel_sets:
            width = det.get("micro_time_resolution_ps")
            key = (tuple(chs), tuple(tuple(r) for r in mtr), width)
            if key in seen:
                continue
            seen.add(key)
            try:
                cached_clsm(filename, list(chs), list(mtr), width)
            except Exception:
                _logger.debug("prefill of %r failed", chs, exc_info=True)


def clear_imaging_cache() -> None:
    """Drop all cached TTTR/CLSM objects (free memory / force a fresh rebuild)."""
    from chisurf.plugins.core.formats.staging import clear_tttr_cache

    with _CACHE_LOCK:
        _CLSM_CACHE.clear()
    clear_tttr_cache()


# --- worker process for GIL-holding reads -------------------------------------
# The tttrlib file read (``TTTR(path)``) holds the GIL for the bulk of the read,
# so binning on a background *thread* still freezes the UI. A worker *process*
# does the read + binning; only the small histogram arrays cross back. Spawn is
# safe here because this module is Qt-free (importing it in the child does not
# pull in the Qt stack), so the child stays lightweight.
_PROC_POOL: Any = None
_PROC_POOL_LOCK = threading.Lock()


def _get_proc_pool():
    """Return the lazily-created single-worker spawn process pool."""
    global _PROC_POOL
    with _PROC_POOL_LOCK:
        if _PROC_POOL is None:
            from chisurf.core.runtime.idle_pool import IdlePool

            # its TTTR cache is let go with the process after a minute without a read
            _PROC_POOL = IdlePool(1, name="imaging-read")
        return _PROC_POOL


def shutdown_proc_pool() -> None:
    """Shut down the worker process (best-effort; frees the child's TTTR cache)."""
    global _PROC_POOL
    with _PROC_POOL_LOCK:
        if _PROC_POOL is not None:
            try:
                _PROC_POOL.shutdown(wait=False, cancel_futures=True)
            except Exception:
                _logger.debug("proc pool shutdown failed", exc_info=True)
            _PROC_POOL = None


def _calibration_hist_worker(filename, chs, ch_p, ch_s, irf_files):
    """Read + bin the calibration decay/IRF histograms (runs in the worker process)."""
    tttr = get_tttr(filename)
    data = micro_time_histogram(tttr, chs)
    n = len(data)
    data_vv = micro_time_histogram(tttr, ch_p or chs, n_channels=n)
    data_vh = micro_time_histogram(tttr, ch_s, n_channels=n) if ch_s else np.zeros(n)
    raw = (
        raw_irf_components(list(irf_files), ch_p or chs, ch_s, n_channels=n)
        if irf_files
        else {"vv": None, "vh": None}
    )
    return {
        "data": data,
        "data_vv": data_vv,
        "data_vh": data_vh,
        "irf_vv_raw": raw["vv"],
        "irf_vh_raw": raw["vh"],
        "n": n,
    }


def calibration_histograms(filename, chs, ch_p, ch_s, irf_files) -> dict:
    """Compute the calibration decay/IRF histograms in a worker process.

    The tttrlib file read holds the GIL, so a background *thread* still freezes
    the UI; a worker process keeps the caller's UI fully responsive and only the
    small histogram arrays cross the process boundary. Falls back to an in-process
    read if the pool is unavailable (e.g. a platform without spawn).
    """
    args = (
        str(filename),
        list(chs or []),
        list(ch_p or []),
        list(ch_s or []),
        list(irf_files or []),
    )
    try:
        return _get_proc_pool().submit(_calibration_hist_worker, *args).result()
    except Exception:
        _logger.debug("calibration histogram worker failed; falling back in-process", exc_info=True)
        shutdown_proc_pool()  # drop a broken pool so the next call recreates it
        return _calibration_hist_worker(*args)


# --- per-window compute -------------------------------------------------------
# Runs in a worker PROCESS (see ``compute_windows``): both the TTTR read and the
# CLSM fill hold the GIL, so a background *thread* still freezes the UI — only a
# separate process keeps it responsive. Spawn is cheap here because this module
# is Qt-free (the child does NOT re-import the Qt stack). A single worker keeps
# the read/fill cached across windows; only the resulting arrays cross back.
def _movie_counts(stack: np.ndarray) -> np.ndarray:
    """Per-frame photon counts in the smallest integer type that holds them.

    A scan of 93 frames of 512 x 512 px is 195 MB as float64, once per window and imaging step, in
    the worker and again in the program; its counts of 0 to 9 fit 24 MB.
    """
    return stack.astype(np.min_scalar_type(int(stack.max(initial=0))), copy=False)


def _intensity_and_movie(clsm: Any) -> tuple[np.ndarray, np.ndarray]:
    """The summed intensity image and the per-frame counts of *clsm* (:func:`_movie_counts`)."""
    stack = clsm_counts(clsm)
    return stack.sum(axis=0).astype(np.float64), _movie_counts(stack)


#: The count movies the program holds, by scan and photon selection.
_MOVIES: WeakValueDictionary[tuple, np.ndarray] = WeakValueDictionary()


def _share_movie(selection: tuple, maps: dict) -> None:
    """Let every kind of map of one detection window hold the same count movie.

    Intensity, N&B, micro time and phasor each bring the frames of the window back from the worker:
    24 MB each for 93 frames of 512 x 512 px, four times the same numbers.
    """
    frames = maps.get("frames")
    if not isinstance(frames, np.ndarray):
        return
    held = _MOVIES.get(selection)
    if held is not None and held.dtype == frames.dtype and np.array_equal(held, frames):
        maps["frames"] = held
    else:
        _MOVIES[selection] = frames


def _per_frame(images: list, build, compute, empty: float = 0.0) -> list[np.ndarray | FrameStack]:
    """The maps *compute* returns for every frame of an image, a block of frames at a time.

    tttrlib holds 40 bytes per pixel of every frame while it computes per-frame lifetimes or
    phasors: 1 GB for 93 frames of 512 x 512 px, beside the image. A block has an image of its
    own, cropped to its frames; building it takes 0.5 s. *images* holds the first one, which is
    used up, and *build* makes the others. *empty* is the value of a pixel with too few photons.
    """
    n_frames, n_lines, n_pixel = images[0].shape
    step = max(1, _BLOCK_PIXELS // max(1, n_lines * n_pixel))
    if step >= n_frames:
        maps = [compact(a, empty) for a in compute(images.pop())]
        trim_heap()
        return maps
    blocks = []
    for first in range(0, n_frames, step):
        last = min(first + step, n_frames)
        clsm = images.pop() if images else build()
        clsm.crop(first, last, 0, n_lines, 0, n_pixel)
        blocks.append([compact(a, empty) for a in compute(clsm)])
        del clsm
    trim_heap()
    return [join(parts) for parts in zip(*blocks)]


def _window_worker(payload):
    """Compute one window's maps (with optional per-detector IRF / BG calibration).

    Every result also carries a display-only per-frame intensity stack under
    ``"frames"`` (and, for phasor, per-frame ``"g_frames"`` / ``"s_frames"``) so
    the movie docks never rebuild a CLSM on the UI/pipeline thread. Run in a
    worker process (:func:`compute_windows`) because the CLSM fill holds the GIL.
    """
    filename, chs, ch_p, ch_s, mtr, kind, params, irf_files, bg, width = payload
    clsm = cached_clsm(filename, chs, mtr, width)

    def rebuild():
        source = get_tttr(filename)
        return build_clsm_windowed(source, chs, ranges_for_data(mtr, width, source))

    if kind == "nb":
        stack = clsm_intensity_counts(clsm)
        nb = nb_pipeline(stack, params)
        return {
            "intensity": stack.sum(axis=0),
            "N": nb["N"],
            "B": nb["B"],
            "epsilon": nb["epsilon"],
            "n": nb["n"],
            "mean": nb["mean"],
            "variance": nb["variance"],
            "frames": _movie_counts(stack),
        }
    if kind == "mean_micro_time":
        tttr = get_tttr(filename)
        intensity, frames = _intensity_and_movie(clsm)
        # Resolve the micro-time resolution (s → ns) so the map is in nanoseconds;
        # -1 keeps tttrlib's default (units of the micro-time channel).
        res_ns = float(params.get("microtime_resolution", -1.0) or -1.0)
        if res_ns < 0.0:
            micro_res = float(getattr(tttr.header, "micro_time_resolution", 0.0) or 0.0)
            res_ns = micro_res * 1e9 if micro_res > 0.0 else -1.0
        n_ph = int(params.get("n_ph_min", 2))
        mt = np.asarray(clsm.get_mean_micro_time(tttr, res_ns, n_ph, True), dtype=float)
        # stack_frames=True → a single (1, n_lines, n_pixel) frame.
        if mt.ndim == 3:
            mt = mt[0]

        def per_frame(image):
            maps = np.array(image.get_mean_micro_time(tttr, res_ns, n_ph, False), dtype=np.float32)
            np.nan_to_num(maps, copy=False)
            return (np.maximum(maps, 0.0, out=maps),)

        # Unstacked (per-frame) stack for the movie dock — computed here in the
        # worker so the movie never rebuilds a CLSM on the UI/pipeline thread.
        _forget_clsm(clsm)
        images = [clsm]
        del clsm
        (mt_frames,) = _per_frame(images, rebuild, per_frame)
        return {
            "intensity": intensity,
            # tttrlib uses -1 for below-threshold pixels; imaging tools have
            # always represented those discriminated pixels as zero.
            "mean_micro_time": np.maximum(np.nan_to_num(mt), 0.0),
            "frames": frames,
            "mt_frames": mt_frames,
        }
    if kind == "phasor":
        intensity, frames = _intensity_and_movie(clsm)
        # Per-detector IRF list (from the calibration step) takes precedence.
        irf_file = (irf_files[0] if irf_files else None) or params.get("irf")
        irf = get_tttr(irf_file) if irf_file else None
        tttr = get_tttr(filename)
        freq = params.get("frequency", -1.0)
        n_ph = params.get("n_ph_min", 2)
        ph = phasor_maps(clsm, tttr, frequency=freq, tttr_irf=irf, n_ph_min=n_ph)

        def per_frame(image):
            maps = phasor_frames(image, tttr, frequency=freq, tttr_irf=irf, n_ph_min=n_ph)
            return maps["g"], maps["s"]

        _forget_clsm(clsm)
        images = [clsm]
        del clsm
        # tttrlib marks a pixel with fewer than n_ph_min photons with g = s = -1
        g_frames, s_frames = _per_frame(images, rebuild, per_frame, empty=-1.0)
        return {
            "intensity": intensity,
            "g": ph["g"],
            "s": ph["s"],
            "n_photons": ph["n_photons"],
            "frames": frames,
            "g_frames": g_frames,
            "s_frames": s_frames,
        }
    if kind == "intensity":
        frames = _movie_counts(clsm_counts(clsm))
        del clsm  # one image at a time: each is as large as the scan
        base_chs = ch_p or chs
        base = cached_clsm(filename, base_chs, mtr, width)
        n_par = clsm_counts(base).sum(axis=0).astype(np.float64)
        durations, n_pixel = total_line_durations(base)
        del base
        if ch_s and ch_s != base_chs:
            perpendicular = cached_clsm(filename, ch_s, mtr, width)
            n_perp = clsm_counts(perpendicular).sum(axis=0).astype(np.float64)
        else:
            n_perp = np.zeros_like(n_par)
        return {
            "n_par": n_par,
            "n_perp": n_perp,
            "durations": durations,
            "n_pixel": n_pixel,
            "bg": float(bg),
            "frames": frames,
        }
    raise ValueError(f"unknown window kind {kind!r}")


def compute_windows(filename, windows, kind, params=None, progress=None, use_process=True):
    """Compute every window's maps (cached, sequential).

    Returns ``{window_name: {key: 2-D array (or scalar)}}`` and reports per-window
    progress so a progress dialog advances immediately. Each window dict may carry
    per-detector calibration: ``irf`` (file path) and ``bg`` (background kHz).

    The per-window work (TTTR read + CLSM fill) both hold the GIL, so it runs in a
    **worker process** (``use_process``): only the resulting arrays cross back, and
    the caller's UI thread stays fully responsive. A single worker keeps the read
    cached across windows; it falls back in-process if the pool is unavailable.
    """
    params = params or {}
    items = list(windows.items())
    n = len(items)
    results: dict = {}
    pool = _get_proc_pool() if use_process else None
    for i, (name, det) in enumerate(items):
        if callable(progress):
            progress(i / max(n, 1), f"Window {name} ({i + 1}/{n})")
        payload = (
            filename,
            list(det.get("chs", [0]) or [0]),
            list(det.get("ch_p") or []),
            list(det.get("ch_s") or []),
            list(det.get("micro_time_ranges") or []),
            kind,
            params,
            list(det.get("irf") or []),
            float(det.get("bg") or 0.0),
            det.get("micro_time_resolution_ps"),
        )
        selection = (str(filename), repr((payload[1], payload[4], payload[9])))
        if pool is not None:
            try:
                results[name] = pool.submit(_window_worker, payload).result()
                _share_movie(selection, results[name])
                continue
            except Exception:
                _logger.debug("window worker (process) failed; in-process fallback", exc_info=True)
                shutdown_proc_pool()
                pool = None
        results[name] = _window_worker(payload)
        _share_movie(selection, results[name])
    if callable(progress):
        progress(1.0, "Done")
    return results


def ranges_for_data(ranges, width_ps, tttr):
    """Convert half-open setup gates to the source TTTR channel width."""
    if not width_ps or not ranges:
        return list(ranges or [])
    from tttrlib import micro_time_windows, micro_time_windows_at

    rec = micro_time_windows(gates={"gate": ranges}, micro_time_resolution_ps=width_ps)
    return micro_time_windows_at(rec, float(tttr.header.micro_time_resolution))["gates"].get(
        "gate", []
    )


def build_clsm_windowed(tttr: Any, channels, micro_time_ranges=None) -> Any:
    """Build a CLSM filled with photons in *channels* AND *micro_time_ranges*.

    Implements the user-defined detector/PIE-window selection (prompt/delay/…):
    ``CLSMImage.fill`` supports ``micro_time_ranges`` so the image is gated by
    the window's raw micro-time channels in addition to its detector channels.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        Source photon data.
    channels : sequence of int
        The window's detector channels.
    micro_time_ranges : sequence of (int, int), optional
        The window's gates as a setup holds them, half-open ``[start, stop)`` raw micro-time
        channels (``CLSMImage.fill`` takes inclusive ranges: converted here); empty/None keeps the
        full micro-time axis.
    """
    import tttrlib
    from tttrlib import ranges_to_inclusive

    chs = list(channels) if channels else [0]
    mtr = ranges_to_inclusive(micro_time_ranges)
    # Build the marker geometry unfilled (cheap), then fill exactly once with the
    # channel + micro-time selection. Filling twice (fill=True then a gated
    # refill) roughly doubled the per-window cost.
    clsm = tttrlib.CLSMImage(tttr, channels=chs, fill=False)
    clsm.fill(tttr, channels=chs, micro_time_ranges=mtr, clear=True)
    return clsm


#: Map a detector-window name to the per-pixel intensity column name expected by
#: ndxplorer's MFD equations (so 'FRET efficiency', 'Proximity ratio', ... compute
#: directly). Detector windows already encode the PIE combos (G|G = prompt donor,
#: R|G = prompt acceptor, R|R = delayed acceptor).
MFD_INTENSITY_COLUMNS = {
    DONOR: f"S_{DONOR} (kHz)",
    ACCEPTOR: f"S_{ACCEPTOR} (kHz)",
    ACCEPTOR_DIRECT: f"S_{ACCEPTOR_DIRECT} (kHz)",
}


def mfd_intensity_column(window_name: str) -> str:
    """Return the ndxplorer-MFD intensity column name for a detector window."""
    name = str(window_name).strip()
    return MFD_INTENSITY_COLUMNS.get(name.upper(), f"S_{name} (kHz)")


def windows_from_payload(payload: dict) -> dict[str, dict]:
    """Extract detector windows from a setup payload.

    Reads the shared detector-setup payload (``payload['detectors']``) produced by
    the step-0 detector wizard: per detector with routing channels its ``chs``, the
    explicit VV/VH channels (``ch_p``/``ch_s``, for
    polarization-resolved counts) and its half-open ``micro_time_ranges`` gates as tuples.
    Returns an empty dict when no detectors are set.
    """
    from tttrlib import (
        setup_detectors,
        setup_gates,
        setup_micro_time_resolution,
    )

    width = setup_micro_time_resolution(payload)
    dets = {str(k): v for k, v in ((payload or {}).get("detectors") or {}).items()}
    gates = setup_gates(payload)
    return {
        name: {
            "chs": chs,
            "ch_p": [int(c) for c in dets[name].get("ch_p") or []],
            "ch_s": [int(c) for c in dets[name].get("ch_s") or []],
            "micro_time_ranges": [tuple(g) for g in gates.get(name, [])],
            **({"micro_time_resolution_ps": width * 1e12} if width else {}),
        }
        for name, chs in setup_detectors(payload).items()
    }


def shift_wrap(arr: Any, shift: float) -> np.ndarray:
    """Circularly shift a 1-D array by *shift* channels (wrap-around).

    Like the micro-time shifter (``(t + shift) % n``): the shifted-out tail wraps
    to the front rather than being zero-filled — correct for a periodic IRF. The
    fractional part is linearly interpolated, also circularly.
    """
    arr = np.asarray(arr, dtype=float)
    if arr.size == 0 or not shift:
        return arr.copy()
    int_shift = int(np.floor(shift))
    frac = float(shift) - int_shift
    rolled = np.roll(arr, int_shift)
    if frac:
        rolled = (1.0 - frac) * rolled + frac * np.roll(rolled, 1)
    return rolled


def prepare_irf_hist(
    vv,
    vh,
    shift_vv: float = 0.0,
    shift_vh: float = 0.0,
    background_vv=None,
    background_vh=None,
) -> dict[str, np.ndarray]:
    """Prepare **already-computed** VV/VH IRF histograms (all histogram ops, fast).

    Circularly shifts each component (wrap-around), subtracts a per-polarization
    background (explicit, else the component minimum), and normalises each to unit
    area. Kept separate from :func:`prepare_irf` so interactive shift/background
    changes never re-histogram the raw photons.
    """

    def _prep(hist, background, shift) -> np.ndarray:
        hist = np.asarray(hist, dtype=float)
        if hist.size == 0:
            return hist
        if shift:
            hist = shift_wrap(hist, shift)
        bg = float(background) if background is not None else float(hist.min())
        hist = np.clip(hist - bg, 0.0, None)
        total = hist.sum()
        return hist / total if total > 0 else hist

    return {
        "vv": _prep(vv, background_vv, shift_vv),
        "vh": _prep(vh, background_vh, shift_vh),
    }


def raw_irf_components(
    irf_files, ch_p, ch_s, n_channels: int | None = None
) -> dict[str, np.ndarray]:
    """Return the raw (un-prepared) VV/VH IRF histograms, summed over *irf_files*."""

    def _component(channels) -> np.ndarray:
        acc: np.ndarray | None = None
        for path in irf_files or []:
            hist = micro_time_histogram(get_tttr(path), channels, n_channels=n_channels)
            acc = hist if acc is None else acc + hist
        return acc if acc is not None else np.zeros(int(n_channels or 1), dtype=float)

    return {"vv": _component(ch_p or []), "vh": _component(ch_s or [])}


def prepare_irf(
    irf_files,
    ch_p,
    ch_s,
    n_channels: int | None = None,
    background_vv=None,
    background_vh=None,
    shift_vv: float = 0.0,
    shift_vh: float = 0.0,
) -> dict[str, np.ndarray]:
    """Prepare a per-detector IRF from files: split VV/VH, shift, bg-correct, normalise.

    Convenience over :func:`raw_irf_components` + :func:`prepare_irf_hist` (mirrors
    the smMLE / anisotropy-wizard handling). Interactive callers should cache the
    raw components and call :func:`prepare_irf_hist` directly.
    """
    raw = raw_irf_components(irf_files, ch_p, ch_s, n_channels=n_channels)
    return prepare_irf_hist(
        raw["vv"],
        raw["vh"],
        shift_vv=shift_vv,
        shift_vh=shift_vh,
        background_vv=background_vv,
        background_vh=background_vh,
    )


def total_line_durations(clsm: Any) -> tuple[np.ndarray, int]:
    """Return ``(per-line total dwell summed over frames, n_pixel)`` for a CLSM.

    Used to convert per-pixel photon counts to a count rate (kHz), matching the
    pixel-MLE's ``counts / (line_duration / n_pixel * 1000)``.

    Line dwell is a raster-geometry property (independent of the frame), so the
    first frame is sampled and scaled by ``n_frames`` — ``n_lines`` calls instead
    of ``n_frames × n_lines``, which was a hot Python loop.
    """
    n_frames, n_lines, n_pixel = clsm.shape
    durations = np.fromiter(
        (clsm.get_line_duration(0, j) for j in range(n_lines)),
        dtype=float,
        count=n_lines,
    )
    return durations * float(n_frames), n_pixel


def phasor_maps(
    clsm: Any,
    tttr: Any,
    frequency: float = -1.0,
    tttr_irf: Any = None,
    n_ph_min: int = 2,
) -> dict[str, np.ndarray]:
    """Return per-pixel phasor maps ``g``, ``s`` and ``n_photons``.

    Thin wrapper over ``tttrlib.CLSMImage.get_phasor`` with all frames pooled per
    pixel (``stack_frames=True``). If ``tttr_irf`` is given, tttrlib applies the
    reference/IRF calibration (rotation + scaling onto the universal circle).

    Parameters
    ----------
    clsm : tttrlib.CLSMImage
        A filled CLSM image.
    tttr : tttrlib.TTTR
        The dataset the image was built from.
    frequency : float
        Modulation frequency; ``-1`` auto-derives it from the TTTR header.
    tttr_irf : tttrlib.TTTR, optional
        Reference/IRF dataset for phasor calibration.
    n_ph_min : int
        Minimum photons per pixel (below → 0/0 phasor).

    Returns
    -------
    dict of numpy.ndarray
        2-D maps ``g``, ``s`` and ``n_photons``.
    """
    ph = np.asarray(
        clsm.get_phasor(tttr, tttr_irf, float(frequency), int(n_ph_min), True),
        dtype=float,
    )
    # Shape is (n_frames, n_lines, n_pixel, 2) with stack_frames -> n_frames == 1.
    if ph.ndim == 4:
        ph = ph[0]
    g = np.nan_to_num(ph[..., 0])
    s = np.nan_to_num(ph[..., 1])
    intensity = clsm_intensity_counts(clsm)
    n_photons = intensity.sum(axis=0) if intensity.ndim == 3 else intensity
    return {"g": g, "s": s, "n_photons": n_photons}


def phasor_frames(
    clsm: Any,
    tttr: Any,
    frequency: float = -1.0,
    tttr_irf: Any = None,
    n_ph_min: int = 2,
) -> dict[str, np.ndarray]:
    """Return **per-frame** phasor stacks ``g`` and ``s`` (each ``(n_frames, y, x)``).

    Like :func:`phasor_maps` but **unstacked** (``stack_frames=False``), so each
    acquisition frame yields its own phasor image — the movie source for the
    phasor tool. Display-only (frame-resolved phasors are noisier than the pooled
    map and are not written to the HDF5).
    """
    ph = np.asarray(
        clsm.get_phasor(tttr, tttr_irf, float(frequency), int(n_ph_min), False),
        dtype=np.float32,  # shown as a movie only; float64 doubles hundreds of MB
    )
    # (n_frames, n_lines, n_pixel, 2) with stack_frames=False.
    return {"g": np.nan_to_num(ph[..., 0]), "s": np.nan_to_num(ph[..., 1])}


def maps_to_table(maps: dict[str, np.ndarray]):
    """Flatten 2-D per-pixel maps to a per-pixel-row table.

    Columns follow the pixel-wise-MLE convention: ``X pixel``, ``Y pixel`` plus
    one column per map. Rows are ordered row-major (``Y`` outer, ``X`` inner).

    Parameters
    ----------
    maps : dict of numpy.ndarray
        Named 2-D maps of identical shape ``(n_lines, n_pixel)``.

    Returns
    -------
    tttrlib.DataStore
        One row per pixel.
    """
    from chisurf.core.datastore import store_from_arrays

    shapes = {np.asarray(v).shape for v in maps.values()}
    if len(shapes) != 1:
        raise ValueError(f"maps must share one 2-D shape, got {shapes!r}")
    ny, nx = next(iter(shapes))
    yy, xx = np.indices((ny, nx))
    # Standard pixel-wise-MLE imaging layout: Y pixel = line, X pixel =
    # pixel-in-line, Pixel Number = Y * n_pixel + X.
    data = {
        "Y pixel": yy.ravel(),
        "X pixel": xx.ravel(),
        "Pixel Number": (yy * nx + xx).ravel(),
    }
    for name, arr in maps.items():
        data[name] = np.asarray(arr, dtype=float).ravel()
    return store_from_arrays(data)


def write_imaging_hdf5(df, path: str, source: str | None = None) -> None:
    """Write a per-pixel table in the standard imaging-HDF5 format.

    One dataset per column at the file root, which is the layout the companion
    viewer's fast path and ndxplorer both read, and which needs no optional HDF5
    package. When *source* is given, a ``meta`` child group holds a
    back-reference to the original photon-data (TTTR) file so downstream tools
    (e.g. CLSM Draw) can trace back.

    The back-reference used to be a second table written in a second call, which
    truncated the first one away; it is a child group of the same write now.

    Parameters
    ----------
    df : tttrlib.DataStore or mapping of str to array
        The per-pixel table.
    path : str
        Target file.
    source : str, optional
        Path of the photon file the maps were computed from.
    """
    from chisurf.core.datastore import write_table

    write_table(path, df, meta={"source_tttr": str(source)} if source is not None else None)


def read_imaging_source(path: str) -> str | None:
    """Return the back-referenced source-TTTR path stored in an imaging HDF5.

    The back-reference is optional — most imaging files carry none — so a
    missing ``meta`` group is not an error and reads as ``None``.

    Parameters
    ----------
    path : str
        Imaging HDF5 file.

    Returns
    -------
    str or None
    """
    from chisurf.core.datastore import read_table

    meta = read_table(path, group="meta")  # not the pixel table beside it
    if meta is None or "source_tttr" not in meta.column_names():
        return None
    return str(meta["source_tttr"].numpy()[0])


def read_imaging_table(path: str, key: str = "results"):
    """Return the per-pixel table of an imaging HDF5, whatever layout it is in.

    The columnar layout — a group of 1-D datasets, one per column — which is
    what this writes and what the companion viewer's fast path reads. A
    frame-written file from an earlier release is refused rather than read
    through an optional package that a solved environment does not carry.

    Parameters
    ----------
    path : str
        Imaging HDF5 file. Must exist.
    key : str
        Table key / group name.

    Returns
    -------
    tttrlib.DataStore

    Raises
    ------
    OSError
        When the file exists but neither layout could be read from it. This is
        deliberately **not** softened into "there is no table": a caller that
        merges into an existing file has to be able to tell "nothing was there"
        from "I could not read what was there", because the second one silently
        discards an analysis if it is treated as the first.
    """
    from chisurf.core.datastore import read_table

    store = read_table(path, group=key if key.startswith("/") else "/")
    if store is None:
        raise OSError(
            f"{path} is not a readable imaging table — it holds no 1-D column "
            "datasets. A file written by an earlier release is in the frame "
            "layout and has to be converted rather than read here."
        )
    return store


def add_maps_to_hdf5(path: str, maps: dict[str, np.ndarray], key: str = "results") -> list[str]:
    """Add per-pixel maps as additional columns to an imaging HDF5 in place.

    Rather than writing a separate file, the new maps are merged as extra data
    fields into the existing per-pixel ``results`` table (e.g. a pixel-wise-MLE
    lifetime map), aligned by ``X pixel`` / ``Y pixel``. Frame-collapsed maps
    (N&B, phasor) broadcast across any ``Z pixel`` / frame rows. If the file
    (or a compatible ``results`` table) does not exist, it is created from the
    maps alone.

    Parameters
    ----------
    path : str
        Target imaging HDF5 file.
    maps : dict of numpy.ndarray
        Named 2-D maps to add (e.g. ``{"N", "B", "epsilon"}`` or ``{"g", "s"}``).
    key : str
        HDF5 table key (default ``"results"``).

    Returns
    -------
    list of str
        The column names that were added/updated.
    """
    import os

    from chisurf.core.datastore import (
        column_names,
        column_values,
        new_store,
        numeric_column,
        read_table,
        row_count,
        store_from_arrays,
    )

    new = maps_to_table(maps)
    _keys = ("X pixel", "Y pixel", "Pixel Number")
    add_cols = [c for c in column_names(new) if c not in _keys]

    # "There is no file" and "I could not read the file" are different answers,
    # and conflating them loses data: this function REWRITES the table, so a
    # failed read used to mean every column already in the file — an expensive
    # lifetime fit, say — was silently dropped and the call still reported
    # success. A file that exists must be readable or this stops.
    base = None
    if os.path.exists(path):
        base = read_table(path, group=key if key.startswith("/") else "/")
        if base is None:
            raise OSError(
                f"{path} is not a readable imaging table — it holds no 1-D column "
                "datasets. A file written by an earlier release is in the frame "
                "layout and has to be converted rather than read here."
            )

    if base is not None and {"X pixel", "Y pixel"}.issubset(column_names(base)):
        # A left join on the pixel coordinate, done by index rather than by a
        # relational merge: both tables are per-pixel, so the key is a single
        # integer and the lookup is a dict. A base pixel the new maps do not
        # cover keeps NaN, which is what the left join gave.
        merged = new_store()
        base_names = column_names(base)
        stale = set(add_cols)
        for i, name in enumerate(base_names):
            if name not in stale:
                merged.add(name, np.array(column_values(base, i)))
        merged.set_n_rows(row_count(base))

        def _key(table):
            x = numeric_column(table, "X pixel").astype(np.int64)
            y = numeric_column(table, "Y pixel").astype(np.int64)
            return y * (int(max(x.max(initial=0), 0)) + 1) + x

        where = {int(k): i for i, k in enumerate(_key(new))}
        rows = np.array([where.get(int(k), -1) for k in _key(base)], dtype=np.int64)
        found = rows >= 0
        for name in add_cols:
            values = np.full(row_count(base), np.nan)
            values[found] = numeric_column(new, name)[rows[found]]
            merged.append_columns(store_from_arrays({name: values}))
    else:
        merged = new

    # Preserve the back-reference to the original photon data across the rewrite.
    source = read_imaging_source(path)
    write_imaging_hdf5(merged, path, source=source)
    return add_cols
