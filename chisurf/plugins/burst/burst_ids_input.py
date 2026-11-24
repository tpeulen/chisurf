"""Burst IDs datasets as the input of a burst processor (PDA, FCS correlator, micro-time histogram).

A *Burst IDs* dataset is the selection ndX exported into the burst run's ``Burst IDs`` folder: the
photon intervals of the chosen bursts, stored in the measurement container. A processor takes it
through its ``burst_ids`` hand-off and opens with the bursts loaded; the analysis settings are the
user's to set there.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def selection_payload(ids: Any) -> dict:
    """The hand-off fields of one or several Burst IDs addresses (``container.pto/ndx_selection/<sha>``).

    Returns ``{"runs", "ranges", "burst_slices", "selection", "selection_artifact"}``: the source burst
    runs, the exported intervals by container and (``burst_slices``) by photon stream as stored, the label and the stored selection. All IDs must come from
    the same measurement container and burst run.
    """
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.core.formats.address import container_of
    from chisurf.plugins.ndxplorer.selection_provenance import read_burst_selection

    addresses = [read_address(str(a)) for a in ([ids] if isinstance(ids, str) else list(ids))]
    if not addresses:
        raise ValueError("No Burst IDs were given")
    runs: list[str] = []
    ranges: dict[str, list] = {}
    slices: dict[str, list] = {}
    artifacts = []
    for address in addresses:
        container = str(container_of(address))
        name = str(address)[len(container):].lstrip("/\\")
        doc = read_burst_selection(container, name)
        run = str(doc.get("source") or container)
        if run not in runs:
            runs.append(run)
        for path, pairs in (doc.get("burst_slices") or {}).items():
            # The stored pairs are JSON integers already; copied without a per-burst conversion
            # (the stored document is shared, so the lists are copied, never handed on).
            slices.setdefault(str(path), []).extend(map(tuple, pairs))
            key = str(Path(container_of(str(path))).resolve())
            ranges.setdefault(key, []).extend(map(list, pairs))
        artifacts.append({"container": container, "name": name})
    label = ", ".join(Path(str(a)).name[:12] for a in addresses)
    return {
        "runs": runs,
        "ranges": ranges,
        "burst_slices": slices,
        "selection": f"Burst IDs {label}",
        "selection_artifact": artifacts[0] if len(artifacts) == 1 else {"artifacts": artifacts},
    }
