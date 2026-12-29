"""BID → Analysis: burst lists of another program, imported into the measurement's container.

A burst list (``.bid``, ``.bst`` or ``.txt``) holds the first and the last photon of each burst.
For each list this finds the photon file of the same name, tabulates the bursts
(:func:`~chisurf.plugins.core.formats.fluorescence.burst.generate_burst_dataframe`) and writes
the burst table, with the list it came from, into ``<stem>.pto``.

From a script: :func:`convert_bid_file`, :func:`convert_many`.
"""

from __future__ import annotations

import os
import pathlib
from collections.abc import Iterable
from typing import Any

import numpy as np

from chisurf import logging
from chisurf.core.datastore import row_count
from chisurf.core.datastore import set_constant as _set_constant

try:
    import tttrlib
except Exception:  # pragma: no cover
    tttrlib = None

from chisurf.plugins.core.formats.fluorescence.burst import generate_burst_dataframe

#: The extensions of photon files looked for beside a burst list. The file type is detected from
#: the file.
from chisurf.plugins.core.formats.staging import TTTR_EXTENSIONS as _TTTR_EXTENSIONS

#: The suffixes of a burst-ID selection file.
BID_SUFFIXES = (".bid", ".bst", ".txt")


def find_bid_for(tttr_path: os.PathLike | str) -> pathlib.Path | None:
    """The burst-ID selection beside the photon file *tttr_path* (same stem), or ``None``."""
    tttr_path = pathlib.Path(tttr_path)
    for suffix in BID_SUFFIXES:
        for candidate in (tttr_path.with_suffix(suffix), tttr_path.with_suffix(suffix.upper())):
            if candidate.is_file():
                return candidate
    return None


def _find_tttr_by_stem(start_dir: pathlib.Path, bid_stem: str) -> pathlib.Path | None:
    """Find TTTR file matching a BID stem by searching up the directory tree.

    Searches up to 4 levels up from start_dir.

    More permissive matching:
    - exact stem match (stem.ext)
    - files that start with the BID stem (stem*ext)
    - BID stem starts with the TTTR stem (to allow BID suffixes like "_state1")
    Preference order: exact > candidate.stem startswith(BID) > BID startswith(candidate.stem) > substring fallback.
    """

    def _score(candidate: pathlib.Path) -> tuple:
        cstem = candidate.stem
        if cstem == bid_stem:
            return (0, -len(cstem))
        if cstem.startswith(bid_stem):
            return (1, -len(cstem))
        if bid_stem.startswith(cstem):
            # Prefer longer candidate stems when BID has extra suffix
            return (2, -len(cstem))
        if cstem in bid_stem:
            return (3, -len(cstem))
        return (9, len(cstem))  # non-match

    current_dir = start_dir
    for _ in range(4):  # Search current dir and 3 parents
        if not current_dir.exists():
            # Go to the next parent if the current one doesn't exist
            if current_dir.parent == current_dir:
                break  # Reached root
            current_dir = current_dir.parent
            continue

        # Collect all TTTR files in this base folder
        files: list[pathlib.Path] = []
        for ext in _TTTR_EXTENSIONS:
            files.extend(current_dir.glob(f"*{ext}"))

        if files:
            # Score and select best match in this directory
            scored = [(_score(p), p) for p in files]
            matched = [(s, p) for s, p in scored if s[0] < 9]
            if matched:
                # Sort by score, then by secondary metric (longer stem preferred via negative length), then by filename length
                matched.sort(key=lambda sp: (sp[0][0], sp[0][1], len(sp[1].name)))
                return matched[0][1]

        # Move to the parent directory for the next iteration
        if current_dir.parent == current_dir:
            break  # Reached the root of the filesystem
        current_dir = current_dir.parent

    return None


def _load_tttr(tttr_path: pathlib.Path) -> tttrlib.TTTR:
    if tttrlib is None:
        raise RuntimeError("tttrlib is not available; cannot load TTTR files")
    ext = tttr_path.suffix.lower()
    if ext not in _TTTR_EXTENSIONS:
        raise ValueError(f"Unsupported TTTR file extension: {ext}")
    # Through the shared seam, which detects the container and applies staging
    # and any channel LUTs.
    from chisurf.plugins.core.formats.staging import open_tttr

    return open_tttr(tttr_path)


def _default_windows_detectors(tttr: tttrlib.TTTR) -> tuple[dict, dict]:
    """Create simple default windows and detectors covering the full range.

    - windows: one window 'All' covering full micro-time range
    - detectors: one entry per routing channel, full micro-time range
    """
    micro = tttr.micro_times
    rout = tttr.routing_channel
    max_micro = int(micro.max()) if len(micro) else 0
    # Half-open intervals [start, end) used in generate_burst_dataframe
    windows = {"All": (0, max_micro + 1)}

    unique_chs = np.unique(rout) if len(rout) else np.array([0], dtype=int)
    detectors = {}
    for ch in unique_chs.tolist():
        detectors[f"ch{int(ch)}"] = {
            "chs": [int(ch)],
            "micro_time_ranges": [(0, max_micro + 1)],
        }
    return windows, detectors


def _read_bid_start_stop(bid_path: pathlib.Path) -> list[tuple[int, int]]:
    """Read BID file assumed to contain two integer columns: start stop (inclusive or exclusive stop).

    The file is interpreted as start and stop indices. If stop <= start, the row is ignored later.
    """
    arr = np.loadtxt(str(bid_path), dtype=np.int64)
    if arr.ndim == 1 and arr.size >= 2:
        arr = arr.reshape(1, -1)
    if arr.size == 0:
        return []
    # Normalize to list of tuples
    start_stop = [(int(s), int(e)) for s, e in arr[:, :2]]
    return start_stop


def _infer_windows_detectors(
    tttr: tttrlib.TTTR, windows: dict | None, detectors: dict | None
) -> tuple[dict, dict]:
    if windows is None or detectors is None:
        w, d = _default_windows_detectors(tttr)
        if windows is None:
            windows = w
        if detectors is None:
            detectors = d
    return windows, detectors


def window_warning(
    tttr,
    name: str,
    windows: dict | None,
    detectors: dict | None,
    micro_time_resolution_ps: float | None = None,
) -> str | None:
    """The shared excitation-window pre-flight on the measurement a selection indexes into.

    Only windows the caller gave are checked (the default single window over the whole micro
    time claims no PIE scheme), and they are checked as raw channels of the measurement -- the
    way the burst table applies them. A mismatch is reported, never corrected here; a
    donor-only measurement gives a note instead.

    Returns
    -------
    str or None
        ``"<name>: <message>"``, or ``None`` when there is nothing to say.
    """
    if not windows:
        return None
    from chisurf.core.fluorescence.burst.streams import gates_record
    from chisurf.core.fluorescence.excitation import windows_message, windows_preflight

    try:
        message = windows_message(
            windows_preflight(
                tttr,
                gates_record(detectors or {}, micro_time_resolution_ps, windows),
                detectors=detectors or None,
            )
        )
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        return None
    return f"{name}: {message}" if message else None


def convert_bid_file(
    bid_path: os.PathLike | str,
    *,
    tttr_path: os.PathLike | str | None = None,
    windows: dict | None = None,
    detectors: dict | None = None,
    micro_time_resolution_ps: float | None = None,
    bid_index: int = 1,
    container_dir: os.PathLike | str | None = None,
    warnings: list[str] | None = None,
) -> pathlib.Path:
    """Import one burst list into its measurement's container; the path of the container.

    Parameters
    ----------
    bid_path : path-like
        The burst list.
    tttr_path : path-like, optional
        Its photon file. Without it the photon file of the same name is looked for beside the
        list and in the folders above.
    windows, detectors : dict, optional
        The micro-time windows and detectors of the burst table. Without them one window over
        the whole micro time, and one detector per routing channel.
    micro_time_resolution_ps : float, optional
        The channel width the windows and gates are in, recorded with the table.
    bid_index : int
        Which list of a batch this is (the column ``BID Index``).
    container_dir : path-like, optional
        The folder of the container (a photon dataset's analysis container in the project, the
        photons linked). By default it is beside the photon file.
    warnings : list of str, optional
        Receives the line of the excitation-window check when the given windows do not hold the
        measurement's pulses; it is logged either way.

    Raises
    ------
    FileNotFoundError
        There is no such list, or no photon file for it.
    ValueError
        The list holds no burst of this measurement.
    """
    bid_path = pathlib.Path(bid_path)
    if not bid_path.exists():
        raise FileNotFoundError(bid_path)
    if tttr_path is None:
        tttr_path = _find_tttr_by_stem(bid_path.parent, bid_path.stem)
    if tttr_path is None:
        raise FileNotFoundError(f"No photon file found for {bid_path.name}")
    tttr_path = pathlib.Path(tttr_path)
    tttr = _load_tttr(tttr_path)

    warning = window_warning(tttr, tttr_path.name, windows, detectors, micro_time_resolution_ps)
    if warning:
        logging.warning(warning)
        if warnings is not None:
            warnings.append(warning)
    from chisurf.core.fluorescence.burst.streams import gates_record

    record = gates_record(detectors or {}, micro_time_resolution_ps, windows)
    source_detectors = dict(detectors or {})
    if windows or detectors:
        from chisurf.core.fluorescence.excitation import applied_windows

        applied = applied_windows(record, detectors or {}, tttr)
        windows, detectors = applied["windows"], applied["detectors"]
    windows, detectors = _infer_windows_detectors(tttr, windows, detectors)

    start_stop = _read_bid_start_stop(bid_path)
    df = generate_burst_dataframe(
        start_stop=start_stop,
        filename=str(tttr_path),
        tttr=tttr,
        windows=windows,
        detectors=detectors,
        include_interleaved_zeros=False,
    )
    if df is None or not row_count(df):
        raise ValueError(f"{bid_path.name} holds no burst of {tttr_path.name}")

    # Which list a burst came from.
    _set_constant(df, "BID File", bid_path.name)
    _set_constant(df, "BID Index", int(bid_index))

    return _write_container(
        tttr_path,
        bid_path,
        df,
        bid_index,
        container_dir=container_dir,
        windows_record=record,
        detectors=source_detectors,
    )


def _write_container(
    tttr_path: pathlib.Path,
    bid_path: pathlib.Path,
    df,
    bid_index: int,
    container_dir: os.PathLike | str | None = None,
    windows_record: dict | None = None,
    detectors: dict | None = None,
) -> pathlib.Path:
    """Write the imported bursts, and the `.bid` they were imported from; the container's path.

    A burst list is not a burst search: another program decided the burst
    boundaries and this reads them in. So the list goes into the container as a
    blob, and the burst table is derived from it.

    Parameters
    ----------
    tttr_path : pathlib.Path
        The instrument file the bursts index into.
    bid_path : pathlib.Path
        The burst-ID file that defined them.
    df : tttrlib.DataStore
        The burst table.
    bid_index : int
        Which list of a batch this is.
    """
    from chisurf.plugins.core.formats.fluorescence.burst_container import (
        container_for,
        open_measurement,
        units_for,
    )

    # Into the given folder with the photons linked (a project's analysis container), or
    # beside the TTTR.
    target: dict[str, Any] = (
        {"out_dir": container_dir, "raw_data": "sidecar"} if container_dir is not None else {}
    )
    with open_measurement(tttr_path, **target) as m:
        source = m.put_blob(
            bid_path.name,
            bid_path.read_bytes(),
            artifact_kind="burst_selection",
            data_format="bin",
        )
        m.put_table(
            "bursts",
            df,
            artifact_kind="burst_table",
            operation_type="import",
            row_grain="burst",
            parameters={
                "bid_file": bid_path.name,
                "bid_index": int(bid_index),
                "micro_time_windows": windows_record,
                "detectors": detectors,
            },
            derived_from=source,
            units=units_for(df),
        )
    return container_for(tttr_path, None if container_dir is None else pathlib.Path(container_dir))


def convert_many(bid_files: Iterable[os.PathLike | str], **options: Any) -> list[pathlib.Path]:
    """Import several burst lists; the containers written.

    *options* are those of :func:`convert_bid_file`. A list that cannot be imported is logged and
    left out.
    """
    converted: list[pathlib.Path] = []
    for index, bid in enumerate(bid_files, start=1):
        try:
            converted.append(convert_bid_file(bid, bid_index=index, **options))
        except Exception as exc:  # noqa: BLE001 - the other lists are imported all the same
            logging.error(f"Failed to convert {bid}: {exc}")
    return converted
