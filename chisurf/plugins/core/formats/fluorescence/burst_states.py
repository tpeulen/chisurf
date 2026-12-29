"""The H2MM state of each photon of a measurement.

H2MM assigns every analysed photon a Viterbi state. Another analysis that works
*within* those states (one decay per state instead of one per burst) has to line
its own photons up with that assignment. The key is the photon's position in the
measurement's photon stream, the ``Photon`` column of the table the run stores;
``Burst`` counts only the bursts H2MM kept. This module lays the table out as one
flat array per measurement, indexed by photon, holding the state (or
:data:`UNASSIGNED`).
"""

from __future__ import annotations

import pathlib

import numpy as np

__all__ = ["UNASSIGNED", "container_state_array"]

#: Photon not assigned to any state — outside a burst, or dropped by H2MM's
#: stream definitions (an acceptor-excitation photon in a two-colour fit).
UNASSIGNED = -1


def container_state_array(container, n_photons: int) -> tuple[np.ndarray | None, int]:
    """The per-photon states of the H2MM run that belongs to a burst run.

    H2MM records the Viterbi state of every analysed photon as the ``h2mm states`` table of its
    run (``Photon``: the photon's position in the measurement, ``State``). This lays it out as
    one ``int8`` array of *n_photons*, :data:`UNASSIGNED` where no state was assigned.

    Only an H2MM run that was computed from the burst run counts: the states of another burst
    search belong to other photons. Of several, the newest is taken.

    Parameters
    ----------
    container : path-like
        The burst run (``m.pto/<run>``), or the ``.pto``: its newest burst search.
    n_photons : int
        Photons in the measurement (the array's length).

    Returns
    -------
    states : numpy.ndarray or None
        ``None`` when no H2MM run was computed from the burst run.
    n_states : int
    """
    from chisurf.plugins.core.formats.analysis_path import split_artifact_name, split_container_path
    from chisurf.plugins.core.formats.fluorescence.burst_container import burst_table_name
    from chisurf.plugins.core.formats.pto import Measurement, is_measurement

    path, run = split_container_path(container)
    path = pathlib.Path(path if path is not None else container)
    if not path.exists() or not is_measurement(path):
        return None, 0
    with Measurement.open(path, writable=False) as m:
        found, bursts = "", burst_table_name(m, run)
        for obj in m.artifacts():
            if m.tag(obj.uid, "_mmfdb_operation.operation_type") != "photon_hmm":
                continue
            if split_artifact_name(str(obj.name))[1] != "h2mm states":
                continue
            if any(step["name"] == bursts for step in m.lineage(obj.uid)[1:]):
                found = str(obj.name)  # the most recent run's
        if not found:
            return None, 0
        from chisurf.core.datastore import column_names, column_values

        store = m.get_store(found)
        names = column_names(store)
        photon = np.array(column_values(store, names.index("Photon")), dtype=np.int64)
        state = np.array(column_values(store, names.index("State")), dtype=np.int64)
    out = np.full(int(n_photons), UNASSIGNED, dtype=np.int8)
    ok = (photon >= 0) & (photon < out.size)
    out[photon[ok]] = state[ok].astype(np.int8)
    return out, int(state.max()) + 1 if state.size else 0
