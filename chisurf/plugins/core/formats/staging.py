"""Staged loading of large data files from slow (network) storage.

Large TTTR files (PTU/HT3/SPC) are read by ``tttrlib`` in a single blocking
C++ call that offers no progress callback, so loading a multi-GB file from a
slow network share freezes the caller (and, in the GUI, the whole interface).

This module provides a transport-agnostic, **GUI-free** building block that
gives back genuine progress *and* transfer speed for that case:

1. Probe the source throughput by timing a small head read.
2. If the source is *slow* (and large enough to matter), stream-copy it to a
   local temporary file with our own chunked read loop -- which is where the
   ``progress_cb`` (bytes/percent/MB-s/ETA) information comes from -- and hand
   the local copy to the reader. The subsequent ``tttrlib`` parse then runs
   against fast local disk.
3. If the source is *fast* (local SSD, fast NAS) the probe bytes are discarded
   and the original path is returned unchanged -- no needless copy.

The staged copy is **ephemeral**: :func:`staged_source` deletes it once the
caller is done. It is usable from the server and
the command line as well as from the window.

Examples
--------
>>> from chisurf.plugins.core.formats import staging
>>> with staging.staged_source(path) as local:  # doctest: +SKIP
...     tttr = tttrlib.TTTR(str(local))

Readers that just want a ``tttrlib.TTTR`` use :func:`open_tttr`, which stages
on slow storage, parses, and deletes the temp in one call.
"""

from __future__ import annotations

import collections
import contextlib
import logging
import mmap
import os
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from chisurf.plugins.core.formats.address import container_of, join_address, split_address
from chisurf.plugins.core.formats.decimate import DEFAULT_MAX_POINTS as _DECIMATE_DEFAULT_MAX_POINTS
from chisurf.plugins.core.formats.micro_time import correct_alternation_header

__all__ = [
    "CancelCallback",
    "ProgressCallback",
    "StagingCancelled",
    "TTTR_EXTENSIONS",
    "TTTR_FILE_FILTER",
    "VENDOR_EXTENSIONS",
    "format_rate",
    "import_measurement",
    "open_tttr",
    "save_tttr",
    "stage_path_if_slow",
    "staged_source",
]

#: The vendor formats ChiSurf reads photons from.
#:
#: **Import sources, not the working format.** Each is a recording as some
#: instrument's software wrote it; opening one produces the measurement's
#: container, inside which those exact bytes are kept and remain recoverable.
VENDOR_EXTENSIONS: tuple[str, ...] = (
    ".ptu",
    ".phu",
    ".ht3",
    ".ht2",
    ".pt3",
    ".pt2",
    ".t3r",
    ".spc",
    ".set",
    ".hdf5",
    ".h5",
    ".photons",
    ".cz-raw",
    ".sm",
)

#: Every extension a photon measurement may arrive as, **container first**.
#:
#: Order is the point: this seeds the file-dialog filters, and the first entry
#: is what a dialog offers by default. `.pto` is ChiSurf's format for TTTR data;
#: everything after it is something to import.
TTTR_EXTENSIONS: tuple[str, ...] = (".pto",) + VENDOR_EXTENSIONS


def _filter(label: str, extensions) -> str:
    return f"{label} ({' '.join('*' + e for e in extensions)})"


#: File-dialog filter for opening photon data.
#:
#: One definition, because a dialog that lists a different set from the reader
#: is a dialog that hides files ChiSurf can open — which is how `.pto` was
#: absent from every one of them while being the format they all produce.
TTTR_FILE_FILTER: str = ";;".join(
    (
        _filter("Photon data", TTTR_EXTENSIONS),
        _filter("Photon container", (".pto",)),
        _filter("Vendor photon files", VENDOR_EXTENSIONS),
        "All files (*)",
    )
)

# --- Tunables ---------------------------------------------------------------
# Defaults may be overridden via the ``data_loading`` section of
# ``chisurf.settings.cs_settings`` (see :func:`_settings`), which is editable
# through the "Data loading" settings AutoForm. They are intentionally
# conservative: the only cost of a wrong "slow" guess is one extra local copy;
# the cost of a wrong "fast" guess is a frozen-feeling load with no progress.

#: Files smaller than this are loaded directly -- staging overhead is not worth
#: it and a progress bar on a sub-second copy only flickers.
DEFAULT_MIN_SIZE = 32 * 1024 * 1024  # 32 MiB

#: Sources slower than this (measured over the probe) are staged locally.
DEFAULT_THRESHOLD_MBPS = 40.0

#: Chunk size for both the probe and the copy loop.
DEFAULT_CHUNK_BYTES = 4 * 1024 * 1024  # 4 MiB

#: How much of the head to read before deciding slow-vs-fast...
DEFAULT_PROBE_BYTES = 8 * 1024 * 1024  # 8 MiB
#: ...but stop probing early once this much wall-clock has elapsed, so we never
#: block for long on a very slow link just to make the decision.
DEFAULT_PROBE_MIN_SECONDS = 0.3
#: ...and require at least this many bytes before trusting the measurement.
DEFAULT_PROBE_MIN_BYTES = 1 * 1024 * 1024  # 1 MiB

#: Minimum wall-clock between successive ``progress_cb`` invocations, to avoid
#: flooding a GUI marshal queue on a fast link.
DEFAULT_PROGRESS_INTERVAL = 0.1


#: ``progress_cb(bytes_done, total_bytes, mbps, eta_seconds)``. ``eta_seconds``
#: is ``None`` until a rate can be estimated.
ProgressCallback = Callable[[int, int, float, float | None], None]
#: ``cancel_cb() -> bool``; return ``True`` to abort the copy.
CancelCallback = Callable[[], bool]


class StagingCancelled(Exception):
    """Raised by :func:`stage_path_if_slow` when ``cancel_cb`` requests abort."""


#: Default values for the ``data_loading`` settings section. These seed both
#: the runtime fallbacks (:func:`_settings`) and the AutoForm JSON view-spec
#: (``chisurf/plugins/core/formats/staging_settings.view.json``); keep the two in sync.
DEFAULTS = {
    "enabled": True,
    # Opening a vendor photon file produces the measurement's container, which
    # is what makes `.pto` the format ChiSurf works in rather than one it can
    # also write. Off means a vendor file is read where it lies.
    "import_to_container": True,
    "min_size": DEFAULT_MIN_SIZE,
    "threshold_mbps": DEFAULT_THRESHOLD_MBPS,
    "chunk_bytes": DEFAULT_CHUNK_BYTES,
    "probe_bytes": DEFAULT_PROBE_BYTES,
    "probe_min_seconds": DEFAULT_PROBE_MIN_SECONDS,
    "probe_min_bytes": DEFAULT_PROBE_MIN_BYTES,
    "progress_interval": DEFAULT_PROGRESS_INTERVAL,
    # Budget for chisurf.plugins.core.formats.decimate.thin_for_plot: how many points one
    # raw per-photon plot (a time trace, a delta-time diagnostic) draws in
    # total, across every curve in it -- a caller with several layers splits
    # this with `per_curve_budget` rather than spending it once per curve. Same
    # "how much of a big file do we touch" concern as staging, which is why it
    # lives here rather than a separate settings section.
    "max_plot_points": _DECIMATE_DEFAULT_MAX_POINTS,
}


def _settings() -> dict:
    """Return the ``data_loading`` settings section merged over :data:`DEFAULTS`."""
    cfg = dict(DEFAULTS)
    try:
        import chisurf.core.settings as settings

        section = settings.cs_settings.get("data_loading")
        if isinstance(section, dict):
            cfg.update(section)
    except Exception:
        pass
    return cfg


def _cache_dir() -> Path:
    """Directory used for ephemeral staging copies."""
    try:
        import chisurf.core.settings as settings

        base = Path(settings._chisurf_user_cache_dir)
    except Exception:
        base = Path(tempfile.gettempdir()) / "chisurf"
    staging = base / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    return staging


def format_rate(mbps: float) -> str:
    """Format a transfer rate in MB/s (or GB/s for fast links)."""
    if mbps >= 1000.0:
        return f"{mbps / 1000.0:.2f} GB/s"
    return f"{mbps:.1f} MB/s"


def _emit(
    cb: ProgressCallback | None,
    done: int,
    total: int,
    t0: float,
    state: dict,
    *,
    force: bool = False,
) -> None:
    """Throttled progress emission with rate/ETA derived from ``t0``."""
    if cb is None:
        return
    now = perf_counter()
    if not force and (now - state["last"]) < state["interval"]:
        return
    state["last"] = now
    elapsed = now - t0
    rate_bps = (done / elapsed) if elapsed > 0 else 0.0
    mbps = rate_bps / 1e6
    eta = ((total - done) / rate_bps) if rate_bps > 0 else None
    cb(done, total, mbps, eta)


def stage_path_if_slow(
    src,
    *,
    progress_cb: ProgressCallback | None = None,
    cancel_cb: CancelCallback | None = None,
    min_size: int | None = None,
    threshold_mbps: float | None = None,
    chunk_bytes: int | None = None,
    probe_bytes: int | None = None,
) -> tuple[Path, bool]:
    """Copy *src* to a fast local temp file when it lives on slow storage.

    The source is opened once. A small head is read and timed; if the measured
    throughput is at or above ``threshold_mbps`` (or the file is below
    ``min_size``, or the whole file fit in the probe) the original path is
    returned unchanged. Otherwise the already-read probe bytes plus the rest of
    the file are streamed to a temp file in the chisurf cache dir, invoking
    ``progress_cb`` throughout, and that temp path is returned.

    Parameters
    ----------
    src : str or pathlib.Path
        Source file to (maybe) stage.
    progress_cb : callable, optional
        Called as ``progress_cb(bytes_done, total_bytes, mbps, eta_seconds)``
        during the copy. Not called when the file is not staged.
    cancel_cb : callable, optional
        Polled between chunks; if it returns ``True`` the partial copy is
        removed and :class:`StagingCancelled` is raised.
    min_size, threshold_mbps, chunk_bytes, probe_bytes
        Override the module defaults (themselves overridable via settings).

    Returns
    -------
    (pathlib.Path, bool)
        ``(path_to_open, was_staged)``. When ``was_staged`` is ``True`` the
        caller owns the returned temp file and must delete it (use
        :func:`staged_source` to do this automatically).
    """
    cfg = _settings()
    min_size = int(cfg["min_size"] if min_size is None else min_size)
    threshold_mbps = float(cfg["threshold_mbps"] if threshold_mbps is None else threshold_mbps)
    chunk_bytes = int(cfg["chunk_bytes"] if chunk_bytes is None else chunk_bytes)
    probe_bytes = int(cfg["probe_bytes"] if probe_bytes is None else probe_bytes)
    probe_min_seconds = float(cfg["probe_min_seconds"])
    probe_min_bytes = int(cfg["probe_min_bytes"])
    interval = float(cfg["progress_interval"])

    src = Path(src)
    # Staging globally disabled, or file too small for staging to be worthwhile.
    if not cfg.get("enabled", True):
        return src, False
    total = src.stat().st_size
    if total < min_size:
        return src, False

    state = {"last": 0.0, "interval": interval}

    fh = open(src, "rb")
    try:
        # --- Probe: read the head and time it -------------------------------
        probe = bytearray()
        t0 = perf_counter()
        while len(probe) < probe_bytes:
            if cancel_cb is not None and cancel_cb():
                raise StagingCancelled()
            chunk = fh.read(min(chunk_bytes, probe_bytes - len(probe)))
            if not chunk:
                break  # whole file smaller than probe window
            probe += chunk
            elapsed = perf_counter() - t0
            if elapsed >= probe_min_seconds and len(probe) >= probe_min_bytes:
                break

        elapsed = perf_counter() - t0
        mbps = ((len(probe) / 1e6) / elapsed) if elapsed > 0 else float("inf")

        # Fast enough, or the probe already drained the file -> don't stage.
        if mbps >= threshold_mbps or len(probe) >= total:
            return src, False

        # --- Slow: stream-copy probe bytes + remainder to a temp file -------
        staging_dir = Path(tempfile.mkdtemp(prefix="stage-", dir=_cache_dir()))
        # Preserve the original filename so tttrlib's container-type detection
        # (which keys off the extension/name) behaves identically.
        dst = staging_dir / src.name
        try:
            done = 0
            with open(dst, "wb") as out:
                out.write(probe)
                done = len(probe)
                _emit(progress_cb, done, total, t0, state, force=True)
                while True:
                    if cancel_cb is not None and cancel_cb():
                        raise StagingCancelled()
                    chunk = fh.read(chunk_bytes)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    _emit(progress_cb, done, total, t0, state)
            _emit(progress_cb, done, total, t0, state, force=True)
            return dst, True
        except BaseException:
            # Cancel or I/O error: drop the partial copy before propagating.
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise
    finally:
        fh.close()


@contextlib.contextmanager
def staged_source(
    src,
    *,
    progress_cb: ProgressCallback | None = None,
    cancel_cb: CancelCallback | None = None,
    **kwargs,
):
    """Context manager yielding a local path, deleting any staged temp on exit.

    >>> with staged_source(path) as local:        # doctest: +SKIP
    ...     tttr = tttrlib.TTTR(str(local))
    """
    local, staged = stage_path_if_slow(src, progress_cb=progress_cb, cancel_cb=cancel_cb, **kwargs)
    try:
        yield local
    finally:
        if staged:
            shutil.rmtree(local.parent, ignore_errors=True)


#: ``(container, mtime, size) -> linked photon file``: opening the container to ask costs ~60 ms,
#: and every burst step asks again for the same container.
_SIDECAR_LINKS: dict[tuple, Path | None] = {}


def _sidecar_photons(local: Path) -> Path | None:
    """The photon file a sidecar ``.pto`` links (``None``: not a container, or it embeds them)."""
    if Path(local).suffix.lower() != ".pto":
        return None
    try:
        info = Path(local).stat()
    except OSError:
        return None
    key = (str(Path(local).resolve()), info.st_mtime_ns, info.st_size)
    if key not in _SIDECAR_LINKS:
        if len(_SIDECAR_LINKS) > 256:
            _SIDECAR_LINKS.clear()
        _SIDECAR_LINKS[key] = _read_sidecar_link(Path(local))
    linked = _SIDECAR_LINKS[key]
    return linked if linked is not None and linked.exists() else None


def _read_sidecar_link(local: Path) -> Path | None:
    """:func:`_sidecar_photons` without the memo."""
    try:
        from chisurf.plugins.core.formats.pto import Measurement, is_measurement

        if not is_measurement(local):
            return None
        with Measurement.open(local) as m:
            if not m.is_sidecar():
                return None
            linked = m.external_path()
    except Exception:  # noqa: BLE001 - not readable as a container: tttrlib says why
        return None
    return Path(linked) if linked is not None and Path(linked).exists() else None


def _tttrlib_source(local: Path, member: str) -> str:
    """The address ``tttrlib`` opens *member* of the container *local* under:
    ``<container>/<member>`` (:mod:`chisurf.plugins.core.formats.address`)."""
    return join_address(local, member)


#: Default RNG seed for LUT dithering. tttrlib's ``apply_luts_and_shifts``
#: distributes fractional micro-time bins stochastically (Felekyan dithering,
#: which avoids the binning artifacts of deterministic rounding). Seed ``-1``
#: (and ``0``) mean "random" -> non-reproducible reads; any *positive* fixed
#: seed makes dithering reproducible, so reading the same file twice yields the
#: same decay. We default to a fixed positive seed for reproducibility.
LUT_DITHER_SEED = 42


def _photon_groups(path: Path) -> list[str]:
    """The numbered photon groups (``/photon_data0``, ...) of a multispot file."""
    with open(path, "rb") as file:
        if file.read(8) != b"\x89HDF\r\n\x1a\n":
            return []
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as content:
            # Group names stand in the file as plain text: ended by a zero byte (old layout), or
            # with their length in the byte before (new layout).
            numbers = set()
            for m in re.finditer(rb"(?s)(.)photon_data(\d{1,4})(\0?)", content):
                length = m[1][0] - len(b"photon_data")
                if 0 <= length <= len(m[2]):
                    digits = m[2][:length]
                else:
                    digits = m[2] if m[3] else b""
                if digits:
                    numbers.add(int(digits))
    return [f"/photon_data{number}" for number in sorted(numbers)]


def open_tttr(
    src,
    routine=None,
    *,
    channel_luts: dict | None = None,
    channel_shifts: dict | None = None,
    apply_lut: bool | None = None,
    lut_seed: int = LUT_DITHER_SEED,
    cache: bool = True,
    progress_cb: ProgressCallback | None = None,
    cancel_cb: CancelCallback | None = None,
    **stage_kwargs,
):
    """Build a :class:`tttrlib.TTTR`, staging *src* locally first when slow.

    Drop-in replacement for ``tttrlib.TTTR(path[, routine])`` that adds the
    slow-storage staging + progress behaviour. The staged temp copy (if any) is
    deleted once parsing finishes -- ``tttrlib`` has the events in memory by
    then, so the on-disk copy is no longer needed.

    When a channel definition (setup) is associated with the read, this is also
    the single seam that applies **per-routing-channel TAC linearization LUTs**
    and **photon-level micro-time shifts**, so every reader that passes a setup's
    correction becomes LUT-aware. With no LUT/shift (the default) the returned
    object is identical to a plain ``tttrlib.TTTR(...)`` open.

    Parameters
    ----------
    src : str or pathlib.Path
        File to read.
    routine : str or int, optional
        ``tttrlib`` container type. **Prefer ``None``**: the library identifies
        the container from the file, so guessing one from an extension is
        unnecessary and gets it wrong. Ambiguous and misspelled names are resolved
        by :func:`resolve_container_type` rather than reaching ``tttrlib``,
        which answers an unknown type with an empty object rather than an error.
    channel_luts : dict, optional
        Mapping ``{routing_channel: NTAC_fract}`` of cumulative TAC-linearization
        LUTs (see :mod:`chisurf.plugins.tttr.tttr_lut_tools.api.lut`). Only
        applied when *apply_lut* is true.
    channel_shifts : dict, optional
        Mapping ``{routing_channel: int}`` of photon-level micro-time shifts
        (wrapping, applied after any LUT). Independent of *apply_lut*.
    apply_lut : bool
        Master gate for LUT linearization. When false, *channel_luts* is ignored
        (raw micro-times); *channel_shifts* is still applied if given.
    lut_seed : int
        RNG seed for the LUT dithering (see :data:`LUT_DITHER_SEED`). A positive
        value makes reads reproducible; ``-1``/``0`` request random dithering.
    cache : bool
        Return a **shared** handle for a file already open under the same
        correction, instead of reading it again. Default. Every step of a burst
        workflow reads the same measurement, so this is the difference between
        one open and one per step.

        The handle is shared, so **a caller that mutates the object must pass
        ``cache=False``** — ``alex_to_microtime`` folds the alternation in place,
        and doing that to a shared handle would silently change what every other
        holder sees. Keyed on the file's mtime and size, so a rewritten
        measurement is re-read.

        A read that carries a LUT or a micro-time shift is **never** shared,
        whatever this is set to: applying one rewrites the micro times in place,
        so the object is already a mutated one.
    progress_cb, cancel_cb
        Forwarded to :func:`stage_path_if_slow`.
    **stage_kwargs
        Forwarded to :func:`stage_path_if_slow` (e.g. ``threshold_mbps``).
    """
    import tttrlib

    supported_container_types()  # tttrlib's table of formats is filled by one thread
    # When the caller does not specify the correction (apply_lut is None), consult
    # the process-global active-setup context so every read through this single
    # seam is LUT-aware without threading the setup to each call site. Pass
    # apply_lut=False explicitly to force a raw read (inspection/editor tools).
    if apply_lut is None:
        from chisurf.plugins.core.formats.lut_context import get_active_setup_lut

        ctx_luts, ctx_shifts, ctx_apply = get_active_setup_lut()
        apply_lut = ctx_apply
        if channel_luts is None:
            channel_luts = ctx_luts
        if channel_shifts is None:
            channel_shifts = ctx_shifts

    # A container type the library does not know is not an error it reports: it
    # prints to stderr and returns an object with zero photons, which reads
    # downstream as an empty measurement. Resolve it to something accepted, or
    # to auto-detection, before it gets that far.
    container = resolve_container_type(routine)

    # A photon container may name the member to read -- "run.pto/m001.ptu".
    # Only the container is a file, so staging must not see the member or it
    # stages a file that does not exist.
    found, member = split_address(src)
    path = found if found is not None else Path(os.fspath(src))
    selector = member or ""
    if not path.exists():
        # tttrlib opens a missing file as a stream without photons
        raise FileNotFoundError(f"no such photon file: {path}")

    # A `.pto` names its own members' formats. The routine a caller carries is
    # the detector setup's *vendor* type ("SPC-130"), which describes the file
    # that was embedded, not the container: handed to the reader it makes
    # tttrlib parse the container's bytes as raw SPC records -- more photons
    # than were measured, at the wrong times, with no error. The container
    # always auto-detects.
    if path.suffix.lower() == ".pto" or names_other_format(path, container):
        container = None

    # Only a *plain* read is shareable. ``apply_setup_lut`` below rewrites the
    # micro times in place, so a corrected object is a mutated one: handing the
    # same instance to a second caller — or worse, letting a later correction
    # land on an instance somebody already holds — is how a LUT toggle ends up
    # showing the corrected decay for the raw one. Corrected reads are rare
    # (an inspection preview), and the workflow's repeated reads are all plain.
    # Exactly the condition ``apply_setup_lut`` below acts on. Testing
    # ``apply_lut`` alone looks equivalent and is not: selecting *any* detector
    # setup turns that flag on, while most setups carry no LUT at all, so the
    # correction is a no-op and every read was being treated as mutated and
    # never shared. That is the whole cache off, in the one configuration the
    # workflow always runs in.
    corrected = bool(apply_lut and channel_luts) or bool(channel_shifts)
    # An analysis container of the project links its photons rather than embedding them:
    # tttrlib reads the linked file (a container without photons is no stream). The read is
    # *that* file's, and so is the cache key -- every burst step writes its results into the
    # container, and a key on the container's mtime re-read the unchanged photons once per step.
    linked = _sidecar_photons(path) if not selector else None
    if linked is not None:
        path, container = linked, None
    key = None
    if cache and not corrected:
        # An uncorrected read is the same photons whatever the LUT gate says: keyed with the
        # gate, a setup without LUTs held a second copy of every file beside the raw one.
        key = _cache_key(
            path,
            selector,
            container if container is not None or selector else detected_container(path),
            None,
            None,
            False,
            LUT_DITHER_SEED,
        )
        cached = _cache_get(key)
        if cached is not None:
            return cached

    def read():
        with staged_source(
            path, progress_cb=progress_cb, cancel_cb=cancel_cb, **stage_kwargs
        ) as local:
            spec = _tttrlib_source(local, selector)
            for wait in (0.05, 0.2, None):
                try:
                    tttr = (
                        tttrlib.TTTR(spec) if container is None else tttrlib.TTTR(spec, container)
                    )
                    break
                except RuntimeError:
                    # Windows refuses to open a container while its new version takes its name
                    if wait is None or path.suffix.lower() != ".pto":
                        raise
                    time.sleep(wait)
        if len(tttr) == 0 and (groups := _photon_groups(path)):
            raise ValueError(
                f"{path} keeps its photons in one group per spot ({', '.join(groups)}); only a "
                "single /photon_data group can be read. Write each spot to a file of its own."
            )
        correct_alternation_header(tttr, path.name)
        apply_setup_lut(
            tttr, channel_luts, channel_shifts, apply_lut=bool(apply_lut), lut_seed=lut_seed
        )
        return tttr

    if key is None:
        return read()
    # One read per file at a time: a caller asking while another reads it (the pipeline reads a
    # file ahead in the background) waits for that read instead of reading it a second time.
    with _reading_lock(key):
        cached = _cache_get(key)
        if cached is not None:
            return cached
        tttr = read()
        _cache_store(key, tttr)
    return tttr


#: key -> the lock of the read in progress
_READING: dict[tuple, threading.Lock] = {}
_READING_GUARD = threading.Lock()


@contextlib.contextmanager
def _reading_lock(key):
    with _READING_GUARD:
        lock = _READING.setdefault(key, threading.Lock())
    with lock:
        try:
            yield
        finally:
            with _READING_GUARD:
                _READING.pop(key, None)


_BH_RECORD_SPC600_256 = 8  #: tttrlib's record type of the SPC files with 256 channels
#: Micro-time channels of the formats that hold fewer than a 16-bit micro time can count.
_MICRO_TIME_CHANNELS = {".spc": 4096, ".ptu": 32768, ".ht3": 32768}


def save_tttr(tttr, path, container: str | None = None) -> None:
    """Write the photons *tttr* to *path*, in the format of its suffix or *container*.

    tttrlib answers a write that failed with ``False``, and stores a micro time that the format
    cannot hold as its largest one: both are errors here.

    Raises
    ------
    ValueError
        If the format holds fewer micro-time channels than the photons use.
    OSError
        If the file could not be written.
    """
    import numpy as np

    path = Path(path)
    suffix = path.suffix.lower()
    channels = _MICRO_TIME_CHANNELS.get(suffix)
    if suffix == ".spc" and tttr.header.tttr_record_type == _BH_RECORD_SPC600_256:
        channels = 256
    micro = np.asarray(tttr.micro_times)
    if channels is not None and micro.size and int(micro.max()) >= channels:
        raise ValueError(
            f"a {suffix} file holds {channels} micro-time channels, these photons use "
            f"{int(micro.max()) + 1}"
        )
    written = tttr.write(str(path)) if container is None else tttr.write(str(path), container)
    if written is False:
        raise OSError(f"{path.name} could not be written completely")


def open_tttr_joined(paths, routine=None, **kwargs):
    """The photon streams *paths*, one after the other, as one :class:`tttrlib.TTTR`.

    A single stream is the shared handle of :func:`open_tttr`. Several are joined in an object of
    the caller's own: ``append`` writes into the stream it is called on, and called on the shared
    handle of the first file it lengthened that file's photons for every other holder -- once
    more with every call.
    """
    paths = list(paths)
    if not paths:
        raise ValueError("no photon stream to open")
    if len(paths) == 1:
        return open_tttr(paths[0], routine, **kwargs)
    joined = open_tttr(paths[0], routine, **{**kwargs, "cache": False})
    for path in paths[1:]:
        joined.append(open_tttr(path, routine, **kwargs))
    return joined


def prefetch_tttr(paths, **kwargs) -> threading.Thread:
    """Read *paths* into the shared cache in a background thread (what the steps after will ask for).

    The next step's own :func:`open_tttr` then finds the reading there, or waits for it rather
    than reading the file again -- on the UI thread, where a 300 MB file froze the window 0.25 s.
    """

    def work() -> None:
        for path in paths:
            try:
                open_tttr(str(path), **kwargs)
            except Exception:  # noqa: BLE001 - the step reading it reports why
                pass

    thread = threading.Thread(target=work, name="tttr-prefetch", daemon=True)
    thread.start()
    return thread


# ── one open per measurement ─────────────────────────────────────────────────
#
# A workflow pass opened the same file once per step: the diagnostics preview,
# each move of the visible window, the burst search, the background estimate.
# On a `.sm` that is 90 ms wasted; on a 20 M-photon `.pto` it is a third of a
# second each, and the steps are not even aware of one another. Since this
# function is already *the* seam every reader goes through, the handle can be
# kept here and handed back instead.
#
# THE CONTRACT, and it is load-bearing: the returned object is **shared**.
# A caller that mutates it -- ``alex_to_microtime`` is the one mutator in the
# tree, and it deliberately does not come through here -- corrupts every other
# holder's view with nothing to say so. Such a caller passes ``cache=False``
# and gets an object of its own.

#: LRU of opened measurements, newest last. Bounded by photons rather than by
#: entries: "four files" means 40 MB of one measurement and 4 GB of another.
_TTTR_CACHE: collections.OrderedDict[tuple, object] = collections.OrderedDict()

#: Bytes the cache may hold in total. Measured, not assumed: a 11.7 M-photon
#: container costs 407 MB resident — about 35 bytes per photon, not the ~16 a
#: record count suggests — so a budget expressed in photons was quietly worth
#: 2.2 GB. This is a GUI process; half a gigabyte is already generous.
_TTTR_CACHE_BYTES = 512 * 1024 * 1024


_PHOTON_H5 = "PHOTON-HDF5"  # tttrlib's name of the container type
#: First bytes of the formats that name themselves, and the container type they are.
_SIGNATURES = ((b"PQTTTR", "PTU"), (b"\x89HDF\r\n\x1a\n", _PHOTON_H5))


def names_other_format(path, container) -> bool:
    """Whether the first bytes of *path* say that it is no *container* (a tttrlib type, or its number).

    The routine is the detector setup's, and a setup nobody saved says "SPC-130": a PTU file read
    as raw SPC records gives thousands of photons that were never measured, with no error.
    """
    if container is None:
        return False
    names = supported_container_types()
    if isinstance(container, int):
        container = names[container] if 0 <= container < len(names) else ""
    try:
        with open(path, "rb") as file:
            head = file.read(8)
    except OSError:
        return False
    named = next((name for magic, name in _SIGNATURES if head.startswith(magic)), None)
    wrong = named != container and (
        named is not None or container in [name for _magic, name in _SIGNATURES]
    )
    if wrong:
        logging.info("%s is no %s file; its format is read from the file", path, container)
    return wrong


def detected_container(path) -> str | None:
    """The container type tttrlib detects in *path* (a header read), or ``None``.

    In the cache key: a read that names the type ("PTU") and one that lets tttrlib detect it are the same
    reading; keyed apart, the burst search re-read the file its own preview had just read.
    """
    import tttrlib

    try:
        index = int(tttrlib.inferTTTRFileType(str(path)))
    except Exception:  # noqa: BLE001 - undetectable: keyed as asked
        return None
    names = supported_container_types()
    return names[index] if 0 <= index < len(names) else None


def _cache_key(path, selector, container, channel_luts, channel_shifts, apply_lut, lut_seed):
    """A key that changes whenever the bytes or the correction would.

    The file's mtime and size are in it, so rewriting a measurement re-reads it
    rather than serving the previous contents; so is the LUT/shift correction,
    because two setups over one file are two different readings of it.
    """
    try:
        info = Path(path).stat()
    except OSError:
        return None
    import numpy as np

    lut = (
        None
        if not channel_luts
        else tuple(
            sorted(
                (str(k), tuple(np.asarray(v).ravel().tolist()[:8]), int(np.size(v)))
                for k, v in channel_luts.items()
            )
        )
    )
    shifts = (
        None
        if not channel_shifts
        else tuple(sorted((str(k), float(v)) for k, v in channel_shifts.items()))
    )
    return (
        str(Path(path).resolve()),
        selector or "",
        container,
        info.st_mtime_ns,
        info.st_size,
        bool(apply_lut),
        int(lut_seed),
        lut,
        shifts,
    )


#: Fallback cost per photon when the reader cannot report its own footprint.
#: Measured on an ALEX container (407 MB for 11.7 M photons).
_BYTES_PER_PHOTON = 35


def _cache_bytes(tttr) -> int:
    """What an entry costs in memory, for the size bound.

    ``tttrlib`` knows its own footprint; the photon count is only the fallback,
    and it is a poor one — the records carry macro time, micro time, routing
    channel and event type, so a count understates the cost by about half.
    """
    for attribute in ("get_memory_usage_bytes", "nbytes"):
        value = getattr(tttr, attribute, None)
        if value is None:
            continue
        try:
            return int(value() if callable(value) else value)
        except Exception:
            continue
    try:
        return int(len(tttr)) * _BYTES_PER_PHOTON
    except Exception:
        return 0


#: Seconds without a read after which the cache lets its measurements go. The newest is kept
#: however large it is while it is worked on (:func:`_cache_store`); without an end to that, the
#: last file opened (0.8 GB for 65 M photons) stayed for the rest of the session. A tool that
#: still shows a file holds its own reference and keeps it.
TTTR_CACHE_IDLE_S = 300.0
#: Called with the release: caches made from the measurements (the filled images of the imaging
#: tools hold an index per photon) go when these do.
ON_IDLE: list[Callable[[], None]] = []
_IDLE_LOCK = threading.Lock()
_idle_timer: threading.Timer | None = None
_last_use = 0.0


def _touch() -> None:
    """Note a use of the cache, and see to it that it is let go when none follows."""
    global _idle_timer, _last_use
    with _IDLE_LOCK:
        _last_use = time.monotonic()
        if _idle_timer is None:
            _start_idle_timer(TTTR_CACHE_IDLE_S)


def _start_idle_timer(seconds: float) -> None:
    """Look at the cache again in *seconds* (the caller holds the lock)."""
    global _idle_timer
    timer = threading.Timer(seconds, _release_idle)
    timer.daemon, timer.name = True, "tttr-cache-idle"
    try:
        timer.start()
    except RuntimeError:  # no threads on this host (the web page): the size bound is all
        return
    _idle_timer = timer


def _release_idle() -> None:
    """The timer's end: clear the cache if it went unused, else wait for the rest of the time."""
    global _idle_timer
    with _IDLE_LOCK:
        _idle_timer = None
        left = TTTR_CACHE_IDLE_S - (time.monotonic() - _last_use)
        if left > 0.0:
            _start_idle_timer(left)
            return
    clear_tttr_cache()
    for clear in ON_IDLE:
        clear()


def _cache_get(key):
    """Return a cached measurement and mark it most-recently used."""
    if key is None:
        return None
    tttr = _TTTR_CACHE.get(key)
    if tttr is not None:
        try:
            _TTTR_CACHE.move_to_end(key)
        except KeyError:  # let go by another thread meanwhile: the handle itself is still good
            pass
        _touch()
    return tttr


def _cache_store(key, tttr) -> None:
    """Keep *tttr* under *key*, evicting least-recently-used entries.

    The newest entry is always kept, however large. That is the measurement the
    user is working on, and every step of the workflow is about to ask for it
    again; refusing to hold one bigger than the budget would put exactly the
    heaviest file back on the read-it-every-time path. Everything older is
    evicted until the total fits.
    """
    if _cache_bytes(tttr) <= 0:
        return
    _TTTR_CACHE[key] = tttr
    _touch()
    total = sum(_cache_bytes(t) for t in _TTTR_CACHE.values())
    while total > _TTTR_CACHE_BYTES and len(_TTTR_CACHE) > 1:
        _, evicted = _TTTR_CACHE.popitem(last=False)
        total -= _cache_bytes(evicted)


def clear_tttr_cache() -> None:
    """Forget every cached measurement.

    For tests, and for a caller that wants the memory back. Anything still
    referenced elsewhere stays alive in its holder.
    """
    _TTTR_CACHE.clear()


def tttr_cache_stats() -> dict:
    """``{"entries", "bytes"}`` currently held. For diagnostics and tests."""
    return {
        "entries": len(_TTTR_CACHE),
        "bytes": sum(_cache_bytes(t) for t in _TTTR_CACHE.values()),
    }


#: Names that were once used as container types but that ``tttrlib`` has never
#: accepted. ``"SPC"`` in particular was written by hand in a dozen call sites
#: (and in an extension→routine table), where it produced
#: "Container type SPC not supported" and an unreadable file — for a format
#: ``tttrlib`` detects perfectly well on its own.
_CONTAINER_ALIASES = {
    "SPC": None,  # ambiguous between SPC-130 and SPC-600: let it detect
    "BH": None,
    "SPC130": "SPC-130",
    "SPC-132": "SPC-130",
    "BH132": "SPC-130",  # the name chisurf's own photon reader used
    "BH630_X48": "SPC-600_4096",
    "HDF5": "PHOTON-HDF5",
    "PHOTONHDF5": "PHOTON-HDF5",
}


def import_measurement(src, *, out_dir=None, create: bool | None = None):
    """Return the container for *src*, importing a vendor file into one.

    The seam that makes `.pto` the format ChiSurf works in rather than one it
    can also write. A vendor file is a *recording*, in whatever the instrument's
    software emits; opening it here produces the measurement's container with
    those exact bytes inside it, and everything computed afterwards goes in the
    same file instead of into directories beside it.

    Nothing is lost and nothing is moved: the vendor file stays where it is,
    byte-for-byte recoverable from the container
    (:meth:`~chisurf.plugins.core.formats.pto.Measurement.disassemble`), and deleting the
    original is the user's decision, never this function's.

    Parameters
    ----------
    src : str or pathlib.Path
        A vendor photon file, or a container (returned unchanged).
    out_dir : str or pathlib.Path, optional
        Where the container goes. Defaults to beside *src* — wrong for
        read-only source media, right everywhere else.
    create : bool, optional
        Whether to create the container when it does not exist yet. Defaults to
        the ``data_loading.import_to_container`` setting, which is on.

        Passing ``False`` asks only "is there one?": the answer is the existing
        container or *src* unchanged. That is what a read-only inspection wants,
        and what a caller must pass when it is looking at someone else's file.

    Returns
    -------
    pathlib.Path
        The container, or *src* when there is none and none was created.
    """
    from chisurf.plugins.core.formats.pto import SUFFIX, Measurement, is_measurement

    path = container_of(src)
    if is_measurement(path):
        return path

    target_dir = Path(out_dir) if out_dir is not None else path.parent
    target = target_dir / (path.stem + SUFFIX)
    if is_measurement(target):
        return target

    if create is None:
        create = bool(_settings().get("import_to_container", True))
    if not create or not path.exists():
        return path

    try:
        with Measurement.create(path, out_dir=out_dir, or_open=True):
            pass
    except Exception as exc:
        # An unwritable directory is the ordinary case here -- data on a
        # read-only share, or a colleague's folder -- and it must not stop the
        # file being read. The vendor path still works; only the container does
        # not exist.
        logging.info("could not import %s into a container: %s", path, exc)
        return path
    return target


#: tttrlib fills its table of formats on the first use, without a lock of its own: two threads that
#: opened their first file at the same moment crashed the program.
_FORMATS_LOCK = threading.Lock()


def supported_container_types() -> tuple:
    """Container types this ``tttrlib`` build accepts.

    Asked of the library rather than hard-coded, because a list written down
    here goes stale silently: the previous one omitted ``CZ-RAW``, ``SM`` and
    ``PHOTONS`` and would have rejected them as unknown.
    """
    import tttrlib

    with _FORMATS_LOCK:
        return tuple(tttrlib.TTTR.get_supported_container_names())


def resolve_container_type(routine=None):
    """Turn a caller's container-type argument into one ``tttrlib`` accepts.

    **Auto-detection is the right default and is what most callers should pass.**
    ``tttrlib`` identifies the container from the file itself, so guessing one
    from a file extension — the mistake that produced ``"SPC"`` — is both
    unnecessary and wrong. A routine should only be given when it is *known*:
    recorded with the measurement, or chosen by the user for a format the file
    cannot distinguish (SPC-130 against SPC-600, which differ in record layout).

    Parameters
    ----------
    routine : str or int, optional
        Requested container type. ``None``, empty, or an unrecognised name
        yields ``None`` (auto-detect); a known other name of a type is translated.

    Returns
    -------
    str or int or None
        A value safe to hand to ``tttrlib``, or ``None`` to auto-detect.

    Notes
    -----
    This never raises. ``tttrlib`` does not raise either on a bad container
    type — it prints to stderr and hands back an object with **zero photons**,
    which downstream looks like an empty measurement rather than a failed read.
    Silently degrading to auto-detection is strictly better than that.
    """
    if routine is None or isinstance(routine, int):
        return routine
    name = str(routine).strip()
    if not name:
        return None
    supported = supported_container_types()
    if name in supported:
        return name
    upper = name.upper()
    if upper in _CONTAINER_ALIASES:
        mapped = _CONTAINER_ALIASES[upper]
        logging.info(
            "container type %r is not a tttrlib type; %s",
            name,
            f"reading as {mapped}" if mapped else "detecting it from the file",
        )
        return mapped
    for candidate in supported:
        if candidate.upper() == upper:
            return candidate
    logging.warning(
        "unknown container type %r (tttrlib offers %s); detecting from the file",
        name,
        ", ".join(supported),
    )
    return None


def _check_lut_fits(tttr, luts: dict) -> None:
    """Raise when a linearization table belongs to another instrument than the file.

    The table of the active detector setup reaches every file that is opened. One with 3666
    channels put all photons of a file with 256 channels into channel 0, without a message.
    """
    import numpy as np

    channels = int(tttr.header.number_of_micro_time_channels or 0)
    micro_times, routing = np.asarray(tttr.micro_times), np.asarray(tttr.routing_channels)
    for channel, table in luts.items():
        photons = micro_times[routing == channel]
        if photons.size and ((0 < channels < table.size) or np.mean(photons >= table.size) > 0.01):
            raise ValueError(
                f"The micro-time linearization of the detector setup has {table.size} channels for "
                f"routing channel {channel}, but the file has {channels or 'an unknown number of'} "
                f"channels and photons up to channel {int(photons.max())}. Select the detector "
                "setup of this file, or switch the linearization off in the setup."
            )


def apply_setup_lut(
    tttr,
    channel_luts: dict | None,
    channel_shifts: dict | None = None,
    *,
    apply_lut: bool = True,
    lut_seed: int = LUT_DITHER_SEED,
) -> bool:
    """Apply per-channel TAC-linearization LUTs + shifts to *tttr* **in place**.

    The single sanctioned way to LUT-correct a ``tttrlib.TTTR`` you already have
    (e.g. a raw object opened for a decay preview). Any code that produces a
    micro-time histogram from a setup that carries LUTs should call this before
    histogramming — otherwise the decay is raw and ignores the LUT. Reads opened
    through :func:`open_tttr` already run this.

    LUT first (linearize the TAC axis), then the wrapping photon-level shift, so
    the shift moves photons in uniform corrected bins. Uses a fixed positive
    dither seed for reproducibility.

    Parameters
    ----------
    tttr : tttrlib.TTTR
        Object to correct in place.
    channel_luts : dict or None
        ``{routing_channel: NTAC_fract}``; ignored when *apply_lut* is false or empty.
    channel_shifts : dict or None
        ``{routing_channel: int}`` photon-level shifts (applied regardless of *apply_lut*).
    apply_lut : bool
        Master gate for the LUT linearization.
    lut_seed : int
        Dither seed (see :data:`LUT_DITHER_SEED`).

    Returns
    -------
    bool
        ``True`` if a LUT was applied.
    """
    applied = False
    if apply_lut and channel_luts:
        import numpy as np

        luts = {int(k): np.asarray(v, dtype=np.float64) for k, v in channel_luts.items()}
        if luts:
            _check_lut_fits(tttr, luts)
            tttr.apply_channel_luts(luts, {})
            tttr.apply_luts_and_shifts(int(lut_seed), True)
            applied = True
    if channel_shifts:
        from chisurf.plugins.core.formats.tttr_shift import apply_shifts

        apply_shifts(tttr, 0, {int(k): int(v) for k, v in channel_shifts.items()})
    return applied
