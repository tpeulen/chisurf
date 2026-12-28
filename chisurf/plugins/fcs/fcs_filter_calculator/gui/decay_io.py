from __future__ import annotations

import pathlib
from typing import Any

import numpy as np

from chisurf.core.support.messages import plain_message


def _listed(channels) -> str:
    return ", ".join(str(int(c)) for c in channels)


def routing_channels(
    names: list[str], detector_settings: dict[str, Any] | None = None
) -> list[int]:
    """The routing channels of the detectors *names* (``routing_<n>`` is channel *n* itself).

    A detector the setup does not know, or knows without channels, is refused: read as "every
    channel" it gave the pattern of all detectors in place of one.
    """
    detectors = (detector_settings or {}).get("detectors") or {}
    found: set[int] = set()
    for name in names:
        if name.startswith("routing_"):
            found.add(int(name.split("_")[1]))
            continue
        if name not in detectors:
            raise ValueError(
                f"The detector setup has no detector {name}. Select one of: {', '.join(detectors)}."
            )
        entry = detectors[name] or {}
        # A setup lists its channels as 'chs' or 'channels', or names one 'channel'.
        channels = entry.get("chs") or entry.get("channels")
        if not channels and entry.get("channel") is not None:
            channels = [entry["channel"]]
        if not channels:
            raise ValueError(f"Detector {name} has no routing channel in the detector setup.")
        found.update(int(c) for c in channels)
    return sorted(found)


def no_photons_message(names: list[str], channels, present) -> str:
    """Why a photon file has no decay of the detectors *names*, and which channels it has."""
    named = [n for n in names if not n.startswith("routing_")]
    where = f"routing channel {_listed(channels)}"
    who = f"detector {', '.join(named)} ({where})" if named else where
    return f"no photon of {who}. The file has the routing channels {_listed(present)}."


def load_vector(
    path: pathlib.Path,
    chs: list[str] | None = None,
    detector_settings: dict[str, Any] | None = None,
) -> np.ndarray:
    ext = path.suffix.lower()

    if ext in (".spc", ".ptu", ".ht3", ".tttr"):
        try:
            from chisurf.plugins.core.formats.photon_views import photons_only
            from chisurf.plugins.core.formats.staging import open_tttr

            # SPC-130 only for a file that does not name its format itself
            routine = "SPC-130" if ext == ".spc" else None
            data = photons_only(open_tttr(str(path), routine, apply_lut=False))
            header = data.get_header()
            n_tac = header.number_of_micro_time_channels
            hist = np.zeros(n_tac, dtype=np.float64)

            # Get microtimes and routing channels
            microtimes = data.micro_times
            routing = data.routing_channels

            valid = (microtimes >= 0) & (microtimes < n_tac)
            if chs:
                channels = routing_channels(chs, detector_settings)
                chosen = np.isin(routing, channels)
                if not chosen.any():
                    raise ValueError(no_photons_message(chs, channels, np.unique(routing)))
                valid &= chosen

            np.add.at(hist, microtimes[valid], 1)
            return hist.ravel()
        except Exception as e:
            # Its bytes read as numbers would be a histogram of nonsense.
            raise ValueError(f"{path.name}: {plain_message(e)}") from e

    else:
        # Default text loading
        try:
            data = np.loadtxt(path)
            return data.ravel().astype(float)
        except (UnicodeDecodeError, ValueError) as e:
            # Counts saved as raw 64-bit numbers; anything else is no histogram.
            data = np.fromfile(path, dtype=np.float64).ravel()
            whole = data.size and path.stat().st_size == data.nbytes
            if not whole or not np.all(np.isfinite(data)) or np.any(data < 0.0):
                raise ValueError(
                    f"{path.name} holds no decay histogram: a text file with one number per line, "
                    "or a photon file, is expected."
                ) from e
            return data.astype(float)


def workspace_file(address: str) -> str:
    """A file :func:`load_vector` reads for the workspace row *address*.

    A photon stream or a curve file is read where it is (a linked dataset's local copy); a curve
    that lives only in the session is written as one column of counts (``load_vector`` reads a
    text file as a flat vector of counts) into the temporary folder.
    """
    import tempfile

    from chisurf.core.plugin.workspace_input import read_address, resolve_dataset

    dataset = resolve_dataset(address)
    if dataset is None:
        return read_address(address)
    for source in (getattr(dataset, "read_address", ""), getattr(dataset, "filename", "")):
        if source and pathlib.Path(str(source)).is_file():
            return str(source)
    if pathlib.Path(read_address(address)).is_file():
        return read_address(address)
    folder = pathlib.Path(tempfile.gettempdir()) / "chisurf-filter-inputs"
    folder.mkdir(parents=True, exist_ok=True)
    name = str(getattr(dataset, "name", "") or "curve").replace("/", "_")
    target = folder / f"{pathlib.Path(name).stem or 'curve'}_{abs(hash(address)) % 10**8}.txt"
    np.savetxt(target, np.asarray(dataset.y, dtype=float))
    return str(target)
