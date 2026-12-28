"""What a burst run stores, read back the way every tool reads it."""

from __future__ import annotations

import numpy as np


def bursts(run) -> int:
    """How many bursts *run* has."""
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    return len(np.asarray(read_burst_analysis(run, "auto")[0]["First Photon"]))


def results(run) -> set[str]:
    """The names of the tables stored in *run* (``bva``, ``2cde fret`` ...)."""
    from chisurf.plugins.core.formats.analysis_path import split_container_path
    from chisurf.plugins.core.formats.pto import Measurement

    container, name = split_container_path(run)
    with Measurement.open(container) as measurement:
        names = [str(a.name) for a in measurement.artifacts()]
    return {n[len(name) + 1 :] for n in names if n.startswith(name + "/")}
