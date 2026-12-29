"""Selection write-back for the artifact identity returned by the native picker.

Artifacts and legacy processed-data products are different MMFDB identities.
Use authenticated canonical artifact/operation services here; do not invent a
processed-data ID or fall back to another client/database.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import uuid4


def _burst_parent_ids(handle, run):
    """Find the burst table that owns a recorded run within an open PTO."""
    from chisurf.plugins.core.formats.analysis_path import split_artifact_name

    parents = []
    for obj in handle.objects():
        owner, leaf = split_artifact_name(str(obj.name))
        if owner == run and (str(obj.name).endswith(".bur") or leaf == "bursts"):
            parents.append(int(obj.uid))
    return parents


def persist_burst_selection(
    app,
    *,
    source=None,
    selections=None,
    source_address=None,
    gates=None,
    names=None,
    keep_mask=None,
):
    """Store the exact selected burst intervals and their gate in the source PTO.

    Called for an explicit downstream handoff, never during plotting. Returns the
    artifact identity, or None for inputs which are not PTO measurements. Write
    errors are propagated so a caller can tell the user that persistence failed.
    """
    import numpy as np
    import tttrlib
    from ndxplorer.analysis.burst_bridge import selection_to_burst_slices
    from ndxplorer.app.session_state import gate_state
    from ndxplorer.io.container import open_container, software
    from ndxplorer.io.session_io import _jsonable, table_identity

    from chisurf.plugins.core.formats.address import canonical_address, join_address
    from chisurf.plugins.core.formats.analysis_path import split_container_path

    model = app.model
    source_address = canonical_address(
        source_address if source_address is not None else getattr(model, "path", "") or ""
    )
    container, run = split_container_path(source_address)
    if container is None or not Path(container).exists():
        return None
    source = source if source is not None else model.source
    provenance = getattr(source, "provenance", None) or {}
    if container is not None and not run and provenance.get("run"):
        source_address = join_address(container, str(provenance["run"]))
        container, run = split_container_path(source_address)
    if not run:
        raise ValueError("A specific burst run is required to save this selection")
    roots = {
        str(Path(root).resolve())
        for root in getattr(source, "source_paths", ()) or ()
        if Path(root).suffix.lower() == ".pto"
    }
    selections = selections if selections is not None else model.gates.selections()
    mask = (
        np.asarray(keep_mask, dtype=bool).copy()
        if keep_mask is not None
        else np.asarray(source.selection_mask(selections), dtype=bool)
        if selections
        else np.ones(source.size, dtype=bool)
    )
    if mask.shape != (source.size,):
        raise ValueError("The displayed selection mask does not match the burst table")
    names = list(names if names is not None else model.parameter_names)
    if gates is None:
        gates = [state for row in model.gates if (state := gate_state(row, names)) is not None]
    if len(roots) > 1:
        origins = getattr(source, "row_source_paths", None)
        runs = getattr(source, "source_runs", {}) or {}
        if origins is None or np.asarray(origins).shape != (source.size,):
            raise ValueError(
                "A selection across containers needs a measurement identity for every row"
            )
        origins = np.asarray(origins, dtype=object)
        selected_roots = list(dict.fromkeys(str(value) for value in origins[mask]))
        if not selected_roots:
            raise ValueError("The selection contains no bursts to save")
        if any(root not in roots or not runs.get(root) for root in selected_roots):
            raise ValueError("A selected burst has no uniquely identified source run")
        # Validate every source before writing any artifact.
        plans = []
        for root in selected_roots:
            run_container, run_name = split_container_path(runs[root])
            if run_container is None or str(Path(run_container).resolve()) != root or not run_name:
                raise ValueError(f"The burst run does not belong to its measurement: {runs[root]}")
            with open_container(run_container) as handle:
                if not _burst_parent_ids(handle, run_name):
                    raise ValueError(
                        f"The burst table for this selection could not be resolved: {runs[root]}"
                    )
            positions = np.flatnonzero(origins == root)
            subset = source.take(positions)
            subset.source_paths = [root]
            selected = mask[positions]
            if not selection_to_burst_slices(subset, selections, keep_mask=selected):
                raise ValueError(f"The selection contains no resolvable bursts in {root}")
            plans.append((root, subset, selected))
        artifacts = []
        for root, subset, selected in plans:
            artifacts.append(
                persist_burst_selection(
                    app,
                    source=subset,
                    selections=selections,
                    source_address=runs[root],
                    gates=gates,
                    names=names,
                    keep_mask=selected,
                )
            )
        return {"artifacts": artifacts}
    slices = selection_to_burst_slices(source, selections, keep_mask=mask)
    if not slices:
        raise ValueError("The selection contains no bursts to save")
    doc = {
        "format": "ndx.burst_selection",
        "schema_version": 1,
        "source": source_address,
        "table": table_identity(names, source.size),
        "columns": names,
        "gates": gates,
        "mask": mask.tolist(),
        "burst_slices": {
            path: np.asarray(ranges, dtype=np.int64).reshape(-1, 2).tolist()
            for path, ranges in slices.items()
        },
    }
    state_fn = getattr(model, "mask_state", None)
    if callable(state_fn) and source is model.source:
        state = state_fn()
        doc["display_filter"] = {
            name: getattr(state, name, None)
            for name in (
                "axis_indices",
                "mask_inf",
                "mask_nan",
                "z_range",
                "cluster_label",
                "slice_key",
            )
        }
    data = json.dumps(doc, sort_keys=True, separators=(",", ":"), default=_jsonable).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    name = f"ndx_selection/{digest}"
    with open_container(container, writable=True) as handle:
        existing = next((obj for obj in handle.objects() if obj.name == name), None)
        if existing is not None:
            uid = int(existing.uid)
        else:
            parents = _burst_parent_ids(handle, run)
            if not parents:
                raise ValueError(
                    "The burst table for this selection could not be resolved in its container"
                )
            uid = int(
                tttrlib.pto_add_blob(
                    handle,
                    "selection_mask",
                    "json",
                    name,
                    data,
                    operation_type="analysis",
                    algorithm="ndxplorer_selection",
                    parameters={"source": source_address, "sha256": digest},
                    derived_from=parents,
                    mime_type="application/json",
                    software=software(),
                )
            )
    return {"container": str(container), "name": name, "uid": uid, "sha256": digest}


#: The last selections read, by ``(container, name)``. A selection is named by its SHA-256, so the
#: same name always holds the same content: the export, the Datasets row, the tooltip, the details
#: and the receiving tool read it once, not each (a million-burst selection is a 23 MB document).
_READ: dict = {}
_READ_KEEP = 2


def read_burst_selection(container, name):
    """Read a persisted ndX population, including its source and photon intervals.

    The returned document is shared between callers (cached): read it, do not change it.
    """
    key = (str(Path(str(container)).resolve()), str(name))
    cached = _READ.get(key)
    if cached is not None:
        return cached
    doc = _read_burst_selection(container, name)
    _READ[key] = doc
    while len(_READ) > _READ_KEEP:
        _READ.pop(next(iter(_READ)))
    return doc


def _read_burst_selection(container, name):
    import tttrlib
    from ndxplorer.io.container import open_container

    from chisurf.plugins.core.formats.address import canonical_address

    with open_container(container) as handle:
        obj = next((entry for entry in handle.objects() if entry.name == name), None)
        if obj is None:
            raise KeyError(f"No burst selection named {name!r} in {container}")
        doc = json.loads(tttrlib.pto_read_blob(handle, int(obj.uid)))
    if doc.get("format") != "ndx.burst_selection" or doc.get("schema_version") != 1:
        raise ValueError("Unsupported burst selection format")
    if doc.get("source"):  # stored on Windows it may have a backslash before the run
        doc["source"] = canonical_address(doc["source"])
    return doc


BURST_IDS_FOLDER = "Burst IDs"


def _gate_text(gate: dict) -> str:
    """One ndX gate in words: ``S 0.3 .. 0.75``, ``2-D Gaussian 2σ on E × S``, ... (``not`` when
    inverted, ``(off)`` when disabled)."""
    kind = str(gate.get("kind") or gate.get("type") or "")
    columns = " × ".join(str(c) for c in gate.get("columns") or [])
    if kind == "Interval" or "lower" in gate:

        def fmt(v):
            return f"{v:.4g}" if isinstance(v, (int, float)) else str(v)

        text = f"{gate.get('column') or gate.get('name') or 'column'} {fmt(gate.get('lower'))} .. {fmt(gate.get('upper'))}"
    elif kind == "G2D":
        text = f"2-D Gaussian {float(gate.get('sigma') or 1.0):g}σ on {columns}"
    elif kind == "Mask":
        text = f"drawn mask on {columns}"
    elif kind == "Region":
        text = f"{(gate.get('roi') or {}).get('type', 'region')} on {columns}"
    else:
        text = f"{kind or 'gate'} {columns}".strip()
    name = str(gate.get("name") or "")
    if name and name not in text:
        text = f"{name}: {text}"
    if gate.get("invert"):
        text = "not " + text
    if gate.get("enabled") is False:
        text += " (off)"
    return text


def burst_selection_details(address, bursts: bool = True) -> dict:
    """What an exported Burst IDs object is: its selection and its provenance, for a person.

    Parameters
    ----------
    address : str
        ``<container>.pto/ndx_selection/<sha256>`` (a Burst IDs dataset's address).
    bursts : bool
        Also list every burst (``False`` for the summary only: a tooltip of a million-burst
        selection should not build a million tuples).

    Returns
    -------
    dict
        ``summary``: ``[(field, value), ...]`` (source run, bursts selected of the table, bursts per
        file, every gate, the display filter, how and with what it was made, its parents);
        ``files``: the photon files' names; ``bursts``: ``{"file", "first", "last"}`` arrays, one
        entry per burst (``file`` indexes ``files``), or ``None`` with ``bursts=False``.
    """
    from chisurf.plugins.core.formats.address import container_of
    from chisurf.plugins.core.formats.pto import Measurement

    address = str(address)
    container = str(container_of(address))
    name = address[len(container) :].lstrip("/\\")
    doc = read_burst_selection(container, name)
    mask = doc.get("mask") or []
    slices = doc.get("burst_slices") or {}
    n_selected = sum(len(v) for v in slices.values())
    summary = [
        ("Source burst run", _short_run(doc.get("source", ""), container)),
        (
            "Bursts selected",
            f"{n_selected} of {len(mask) or '?'} in the burst table"
            + (f" ({100.0 * n_selected / len(mask):.1f} %)" if mask else ""),
        ),
    ]
    for path, pairs in slices.items():
        summary.append(("Bursts in file", f"{len(pairs)} in {Path(str(path)).name}"))
    gates = doc.get("gates") or []
    for gate in gates:
        summary.append(("Gate", _gate_text(gate) if isinstance(gate, dict) else str(gate)))
    if not gates:
        summary.append(("Gate", "none: every displayed burst"))
    summary += _display_filter_lines(doc)
    table = doc.get("table") or {}
    digest = str(table.get("columns_sha256", ""))
    summary.append(
        (
            "Columns of the burst table",
            str(len(doc.get("columns") or []))
            + (f" (column-set SHA-256 {digest[:12]}…)" if digest else ""),
        )
    )
    try:
        with Measurement.open(container, writable=False) as m:
            uid = m._f.find(name)
            if uid:
                prov = m.provenance(uid)
                summary.append(
                    (
                        "Operation",
                        f"{prov.get('operation') or ''} "
                        f"({(prov.get('settings') or {}).get('algorithm', 'ndxplorer_selection')})".strip(),
                    )
                )
                if prov.get("software"):
                    summary.append(("Software", str(prov["software"])))
                for parent in prov.get("parents") or []:
                    try:
                        summary.append(("Derived from", str(m._f.object(int(parent)).name)))
                    except Exception:  # noqa: BLE001 - a parent that cannot be named is still a parent
                        summary.append(("Derived from", f"object {parent}"))
                for step in m.lineage(uid)[1:]:
                    summary.append(
                        (
                            "Lineage",
                            f"{step.get('name')} — {step.get('operation') or step.get('kind')}",
                        )
                    )
    except Exception:  # noqa: BLE001 - the selection itself was read; provenance is extra
        pass
    summary += [("Container", container), ("Object", name), ("SHA-256", name.rsplit("/", 1)[-1])]
    files, index, first, last = [], [], [], []
    if bursts:
        import numpy as np

        for number, (path, pairs) in enumerate(slices.items()):
            files.append(Path(str(path)).name)  # once per file, not per burst
            pairs = np.asarray(pairs, dtype=np.int64).reshape(-1, 2)
            index.append(np.full(len(pairs), number, dtype=np.int32))
            first.append(pairs[:, 0])
            last.append(pairs[:, 1])
        joined = {
            "file": np.concatenate(index) if index else np.zeros(0, np.int32),
            "first": np.concatenate(first) if first else np.zeros(0, np.int64),
            "last": np.concatenate(last) if last else np.zeros(0, np.int64),
        }
    else:
        joined = None
    return {"summary": summary, "files": files, "bursts": joined}


def burst_selection_name(address) -> str:
    """``Burst IDs: <its gates>`` for a selection saved without a caller's label."""
    from chisurf.plugins.core.formats.address import container_of

    address = str(address)
    container = str(container_of(address))
    try:
        gates = (
            read_burst_selection(container, address[len(container) :].lstrip("/\\")).get("gates")
            or []
        )
        label = ", ".join(
            _gate_text(g) for g in gates if isinstance(g, dict) and g.get("enabled", True)
        )
    except Exception:  # noqa: BLE001 - an unnamed export is still listed
        label = ""
    return f"Burst IDs: {label}" if label else "Burst IDs"


def _short_run(source: str, container: str) -> str:
    """``m.pto / run`` instead of the absolute path of a burst run inside *container*."""
    source = str(source)
    if container and source.startswith(container):
        return f"{Path(container).name} / {source[len(container) :].lstrip('/')}"
    return source


_TOOLTIPS: dict = {}


def _display_filter_lines(doc: dict) -> list[tuple[str, str]]:
    """The stored display filter of a selection in words, for the columns it names."""
    state = doc.get("display_filter") or {}
    columns = list(doc.get("columns") or [])

    def name(index) -> str:
        known = isinstance(index, int) and 0 <= index < len(columns)
        return str(columns[index]) if known else f"column {index}"

    lines = []
    axes = [name(index) for index in state.get("axis_indices") or []]
    kinds = [
        text for key, text in (("mask_inf", "infinite"), ("mask_nan", "missing")) if state.get(key)
    ]
    if kinds:
        of = f" in {', '.join(axes[:2])}" if axes else ""
        lines.append(("Display filter", f"without bursts of {' or '.join(kinds)} values{of}"))
    if state.get("z_range"):
        low, high = state["z_range"]
        lines.append(("Display filter", f"{axes[2] if len(axes) > 2 else 'z'} {low:g} .. {high:g}"))
    if state.get("cluster_label") is not None:
        lines.append(("Display filter", f"cluster {state['cluster_label']}"))
    if state.get("slice_key") is not None:
        lines.append(("Display filter", f"playback slice {json.dumps(state['slice_key'])}"))
    return lines


def burst_selection_tooltip(address) -> str:
    """A few lines on a Burst IDs dataset for the Datasets table's tooltip.

    Cached per address: the selection object is named by its SHA-256, so a given address always holds
    the same selection, and writes of other objects to the container do not invalidate it.
    """
    address = str(address)
    cached = _TOOLTIPS.get(address)
    if cached is not None:
        return cached
    try:
        summary = burst_selection_details(address, bursts=False)["summary"]
    except Exception as exc:  # noqa: BLE001 - a tooltip says why, never raises into the frame
        return f"{address}\nCould not read the selection: {exc}"
    wanted = ("Source burst run", "Display filter", "Operation", "Software")
    lines = [f"{field}: {value}" for field, value in summary if field.startswith(wanted)]
    # First a one-line digest (count and gates): the Datasets panel also shows the selected row's
    # text on one line, so what matters most comes first.
    selected = str(dict(summary).get("Bursts selected", ""))
    count, _, share = selected.partition(" in the burst table")
    gates = "; ".join(str(v) for f, v in summary if f == "Gate")
    lines.insert(0, f"{count} bursts{share}" + (f" · {gates}" if gates else ""))
    lines.append("Double-click: details and provenance")
    text = "\n".join(lines)
    _TOOLTIPS[address] = text
    return text


def register_burst_selection(artifact, source_address, label=""):
    """Expose a saved selection as a *Burst IDs* dataset in the subfolder of its burst run.

    The dataset is the exported burst identifiers (kind ``burst_ids``: the photon intervals of
    each burst, stored in the measurement container). It sits in a ``Burst IDs`` group that is
    a child of the burst run, so the burst processing shows its exports together; a PDA, FCS or
    TCSPC processor takes the dataset and the user sets that analysis up there.
    """
    if not artifact:
        return None
    from chisurf.core.plugin.workspace_input import register_result, resolve_dataset
    from chisurf.plugins.core.formats.address import join_address

    source = resolve_dataset(str(source_address))
    if source is None and not str(source_address).startswith("@"):
        # Workspace records may use /var while the loader normalised the same
        # path to /private/var, or a symlink to the original measurement.
        from chisurf.core.api import dataset_objects

        wanted = Path(str(source_address)).resolve()
        for candidate in dataset_objects():
            address = str(getattr(candidate, "address", "") or "")
            if address and not address.startswith("@") and Path(address).resolve() == wanted:
                source = candidate
                break
    parent = str(getattr(source, "unique_identifier", "") or "")
    address = join_address(artifact["container"], artifact["name"])
    name = f"Burst IDs: {label}" if label else burst_selection_name(address)
    dataset = register_result(address, kind="burst_ids", result_of=parent, name=name)
    _file_in_burst_ids_folder(dataset, parent)
    return dataset


def _file_in_burst_ids_folder(dataset, parent_uid):
    """Move *dataset* into the ``Burst IDs`` group under the burst run *parent_uid*.

    The group is made on the first export and reused after; without a parent run the dataset
    stays where it was added. A failure leaves the dataset listed on its own, never lost.
    """
    if not parent_uid:
        return
    import logging

    from chisurf.core.api import dataset_objects
    from chisurf.core.data import DataGroup
    from chisurf.core.plugin.workspace_input import _api

    uid = str(getattr(dataset, "unique_identifier", "") or "")
    try:
        listed = dataset_objects()
        folder = next(
            (
                d
                for d in listed
                if isinstance(d, DataGroup)
                and getattr(d, "name", "") == BURST_IDS_FOLDER
                and str(getattr(d, "result_of", "") or "") == parent_uid
            ),
            None,
        )
        api = _api()
        if folder is None:
            index = next(i for i, d in enumerate(listed) if str(d.unique_identifier) == uid)
            api.group_datasets(dataset_indices=[index], group_name=BURST_IDS_FOLDER)
            folder = next(
                d
                for d in dataset_objects()
                if isinstance(d, DataGroup)
                and getattr(d, "name", "") == BURST_IDS_FOLDER
                and not getattr(d, "result_of", "")
            )
            folder.result_of = parent_uid
        else:
            api.remove_datasets(dataset_uids=[uid])
            folder.append(dataset)
    except Exception:  # noqa: BLE001 - the export stays listed on its own
        logging.getLogger(__name__).exception("filing the burst IDs in their folder failed")


def _ndx_version() -> str:
    """ndX's version, for a recorded processing run."""
    try:
        from importlib.metadata import version

        return version("ndxplorer")
    except Exception:  # noqa: BLE001 - not installed as a distribution
        return str(getattr(__import__("ndxplorer"), "__version__", "") or "unknown")


def record_product_selection(
    client, processed_data_id: str, experiment_id: str | None, record: dict
) -> str:
    """Record a saved burst selection against the MMFDB processed product it was taken on.

    One ``mmfdb.analysis.record`` call: an ``ndxplorer_selection``
    processing run with the gate, and a ``selection_mask`` product, linked to
    *processed_data_id*. What the MMFDB admin's *Open in ndX* arranges for
    Save > Burst IDs (see :func:`record_burst_ids_against_product`).

    Parameters
    ----------
    client : object
        An MMFDB client with ``call(method, params)``.
    processed_data_id : str
        The product the table came from.
    experiment_id : str, optional
        Its experiment; the run is recorded under it (``exp_1`` when unknown).
    record : dict
        What ndX's ``burst_ids_recorder`` hook passes: ``gate``, ``folder``,
        ``files``, ``n_rows``, ``n_selected``, ``mask``.

    Returns
    -------
    str
        The status line ndX shows.
    """
    reply = client.call(
        "mmfdb.analysis.record",
        {
            "experiment_id": experiment_id or "exp_1",
            "input_processed_data_ids": [str(processed_data_id)],
            "analysis_type": "selection",
            "settings": {
                "gate": record["gate"],
                "folder": record["folder"],
                "files": record["files"],
                "n_rows": record["n_rows"],
                "n_selected": record["n_selected"],
            },
            "products": [
                {
                    "product_type": "selection_mask",
                    "storage_mode": "embedded_json",
                    "data": {"mask": record["mask"]},
                    "validation_status": "valid",
                }
            ],
            "software_version": _ndx_version(),
        },
    )
    run = (reply or {}).get("processing_run") or {}
    return (
        f"Recorded the selection ({record['n_selected']} of {record['n_rows']} bursts) "
        f"in MMFDB as {run.get('processing_id', 'a processing run')}"
    )


def record_burst_ids_against_product(
    app, processed_data_id: str, experiment_id: str | None = None, client=None
) -> None:
    """Make Save > Burst IDs of *app* record the selection against an MMFDB product.

    Set after the product's table is open in *app* (opening other data clears
    the hook). The client is ChiSurf's MMFDB session client (the one File >
    Import > From MMFDB uses) when omitted, looked up when a save happens.

    Parameters
    ----------
    app : ndxplorer.app.frame.NdxApp
        The ndX app showing the product.
    processed_data_id : str
        The product the table came from.
    experiment_id : str, optional
        Its experiment.
    client : object, optional
        An MMFDB client with ``call(method, params)``.
    """

    def recorder(record: dict) -> str:
        nonlocal client
        if client is None:
            from chisurf.emtk.dataset_picker import session_client

            client = session_client()
        if client is None:
            raise RuntimeError("the MMFDB session client could not be started")
        return record_product_selection(client, processed_data_id, experiment_id, record)

    app.burst_ids_recorder = recorder


def record_artifact_selection(client, artifact_id: str, record: dict) -> str:
    """Archive a saved mask and link its analysis to an existing input artifact.

    The output and operation are created together. Link the existing input
    separately rather than re-registering it (which would require write access
    and could overwrite its metadata). A partially linked operation is failed,
    never announced as successful; the caller retains the already written BIDs.
    """
    source = client.call("mmfdb.v1.artifacts.get", {"artifact_id": artifact_id}).get("artifact")
    if not source:
        raise RuntimeError(f"MMFDB source artifact is unavailable: {artifact_id}")
    operation_id, mask_id = str(uuid4()), str(uuid4())
    settings = {key: record[key] for key in ("gate", "folder", "files", "n_rows", "n_selected")}
    settings.update(source_artifact_id=artifact_id, analysis_type="ndxplorer_selection")
    from importlib.metadata import PackageNotFoundError, version

    try:
        software_version = version("ndxplorer")
    except PackageNotFoundError:
        software_version = None

    reply = client.call(
        "mmfdb.v1.operations.record_with_artifacts",
        {
            "operation_id": operation_id,
            "operation_type": "analysis",
            "status": "running",
            "settings": settings,
            "software_package": "ndxplorer",
            "software_module": "selection",
            "software_version": software_version,
            "input_artifacts": [],
            "output_artifacts": [
                {
                    "artifact_id": mask_id,
                    "artifact_kind": "selection_mask",
                    "role": "selection_mask",
                    "storage_mode": "embedded_json",
                    "data_format": "json",
                    "data_json": json.dumps({"mask": record["mask"]}),
                    "row_count": record["n_rows"],
                    "validation_status": "valid",
                    "metadata": {"source_artifact_id": artifact_id, "folder": record["folder"]},
                }
            ],
        },
    )
    if not reply.get("ok") or reply.get("operation_id") != operation_id:
        raise RuntimeError("MMFDB did not create the selection operation")
    try:
        linked = client.call(
            "mmfdb.v1.operations.link_artifact",
            {
                "operation_id": operation_id,
                "artifact_id": artifact_id,
                "direction": "input",
                "role": "burst_selection",
                "checksum_snapshot": source.get("checksum"),
            },
        )
        if not linked.get("ok"):
            raise RuntimeError("MMFDB did not link the input artifact")
        client.call(
            "mmfdb.v1.operations.transition_status",
            {
                "operation_id": operation_id,
                "status": "succeeded",
            },
        )
    except Exception as exc:
        try:
            client.call(
                "mmfdb.v1.operations.transition_status",
                {
                    "operation_id": operation_id,
                    "status": "failed",
                    "error_message": str(exc),
                },
            )
        except Exception:
            pass  # The caller reports the original error; BIDs are already saved.
        raise
    saved = client.call("mmfdb.v1.operations.get", {"operation_id": operation_id}).get("operation")
    if not saved or saved.get("status") != "succeeded":
        raise RuntimeError("MMFDB did not confirm the saved selection operation")
    return (
        f"Recorded the selection ({record['n_selected']} of {record['n_rows']} bursts) "
        f"in MMFDB as {operation_id}"
    )
