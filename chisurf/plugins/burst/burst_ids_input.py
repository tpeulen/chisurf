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
    runs, the exported intervals by container, the intervals by photon stream (``burst_slices``, a
    raw file the selection names matched to its container's stream by file name, :func:`match_streams`),
    the label and the stored selection. The IDs may come from several containers.
    """
    from chisurf.core.plugin.workspace_input import read_address
    from chisurf.plugins.core.formats.address import container_of, split_address
    from chisurf.plugins.ndxplorer.selection_provenance import read_burst_selection

    addresses = [read_address(str(a)) for a in ([ids] if isinstance(ids, str) else list(ids))]
    if not addresses:
        raise ValueError("No Burst IDs were given")
    runs: list[str] = []
    ranges: dict[str, list] = {}
    slices: dict[str, list] = {}
    artifacts = []
    for address in addresses:
        found, member = split_address(address)
        container, name = str(found or address), member or ""
        doc = read_burst_selection(container, name)
        run = str(doc.get("source") or container)
        if run not in runs:
            runs.append(run)
        stored = match_streams(doc.get("burst_slices") or {}, [container])
        for path, pairs in stored.items():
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


#: Object name prefix of the Burst IDs ndX stores in a measurement container.
SELECTION_PREFIX = "ndx_selection/"


def match_streams(slices: dict, containers) -> dict:
    """Key *slices* by the photon streams of *containers*, matched by file name.

    A burst table, and the Burst IDs cut from it, name a burst's photon file as it was when the
    bursts were searched: the raw file (``/data/m001.ptu``), often on another machine. Its photons
    are now a member of a measurement container. A key that is not a stream of a container is
    therefore matched to the member of the same file name (else the same stem, when unique) and
    re-keyed ``<container>/<member>``; a key that matches nothing is kept as stored.
    """
    from chisurf.core.experiments.pda2c.inputs import _member
    from chisurf.plugins.core.formats.address import join_address, split_address
    from chisurf.plugins.core.formats.pto import Measurement

    members = {}
    for container in containers:
        path = Path(str(container))
        if str(path) in members or not path.is_file():
            continue
        try:
            with Measurement.open(path, writable=False) as m:
                members[str(path)] = list(m.photon_member_names())
        except Exception:  # noqa: BLE001 - not a container: nothing to match against
            continue
    out: dict = {}
    for key, pairs in slices.items():
        key = str(key)
        container, member = split_address(key)
        if container is not None and member:
            key = join_address(container, member)
        else:
            for where, names in members.items():
                found = _member(key, names)
                if found is not None:
                    key = join_address(where, found)
                    break
        out.setdefault(key, []).extend(pairs)
    return out


def entry_slices(entry: dict) -> dict:
    """``{stream: [(first, stop), ...]}`` of one ``associated_bursts`` entry (Burst IDs or a run)."""
    from chisurf.core.experiments.pda2c.inputs import burst_run_slices
    from chisurf.plugins.core.formats.address import container_of

    if entry["kind"] == "burst_ids":
        return selection_payload([entry["address"]])["burst_slices"]
    container = container_of(entry["address"])
    run = str(entry["address"])[len(str(container)) :].lstrip("/\\")
    return burst_run_slices(Path(str(container)), run)


def associated_bursts(address: Any) -> list[dict]:
    """The burst processing a photon stream's measurement container records, newest first.

    A photon stream already in the workspace is a member of a ``.pto`` container; the burst runs
    searched on it and the Burst IDs exported from those runs (ndX) are stored beside it, each with
    a provenance edge to what it was made from. This lists them so a burst processor can take the
    bursts the user already chose instead of the whole stream.

    Parameters
    ----------
    address : str
        A photon stream (``m.pto/<member>``), a burst run or a Burst IDs address, or the container.

    Returns
    -------
    list of dict
        ``{"kind": "burst_ids" | "run", "address", "label", "tooltip"}``; Burst IDs first, then burst
        runs, each newest first. Empty for a plain file, or a container with neither.
    """
    from chisurf.plugins.core.formats.address import container_of, join_address
    from chisurf.plugins.core.formats.fluorescence.burst_tree import list_runs
    from chisurf.plugins.core.formats.pto import Measurement

    container = container_of(str(address))
    if container is None or not Path(str(container)).is_file():
        return []
    container = Path(str(container))
    choices: list[dict] = []
    try:
        with Measurement.open(container, writable=False) as m:
            names = [str(obj.name) for obj in m.artifacts()]
    except Exception:  # noqa: BLE001 - an unreadable container offers no processing
        return []
    for name in reversed([n for n in names if n.startswith(SELECTION_PREFIX)]):
        choice = join_address(container, name)
        try:
            from chisurf.plugins.ndxplorer.selection_provenance import burst_selection_tooltip

            tooltip = burst_selection_tooltip(choice)
        except Exception:  # noqa: BLE001 - listed without its summary
            tooltip = choice
        choices.append(
            {
                "kind": "burst_ids",
                "address": choice,
                "label": f"Burst IDs: {tooltip.splitlines()[0]}",
                "tooltip": tooltip,
            }
        )
    for run in reversed(list_runs(container) or []):
        choices.append(
            {
                "kind": "run",
                "address": join_address(container, run),
                "label": f"Burst run: {run}",
                "tooltip": f"Every burst of the burst run {run} in {container.name}.",
            }
        )
    return choices
