"""What a burst run stores, read back the way every tool reads it."""

from __future__ import annotations

import numpy as np


def bursts(run) -> int:
    """How many bursts *run* has."""
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    return len(np.asarray(read_burst_analysis(run, "auto")[0]["First Photon"]))


def stored(run) -> set[str]:
    """The names of everything stored in the container of *run*."""
    from chisurf.plugins.core.formats.analysis_path import split_container_path
    from chisurf.plugins.core.formats.pto import Measurement

    with Measurement.open(split_container_path(run)[0]) as measurement:
        return {str(a.name) for a in measurement.artifacts()}


def results(run) -> set[str]:
    """The names of the tables stored in *run* (``bva``, ``2cde fret`` ...)."""
    from chisurf.plugins.core.formats.analysis_path import split_container_path

    _container, name = split_container_path(run)
    return {n[len(name) + 1 :] for n in stored(run) if n.startswith(name + "/")}
