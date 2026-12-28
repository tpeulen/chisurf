"""Replay executor for the ``burst_selection`` operation.

Mirrors ``tttr_microtime_shifter/api/replay.py`` for burst selection: it materializes
the source artifact's stored TTTR file, reconstructs an :class:`AnalysisRequest` from the
compute spec's parameters (``settings_from_parameters`` is the inverse of
``extract_burst_parameters``), re-runs the pure ``analyze_request``, and registers the
outputs through :class:`BurstMMFDBPipeline` so the replay lands in the same shape as a
normal run (a burst-table artifact derived from the source plus its sidecars).

The compute spec holds the search that ran with all of its settings, the windows and the
detectors (``search_settings``). A record from before that is completed from the metadata of its
operation, which already named the search; failing that it is replayed as the count-rate search
of that time, and the log says so.

Importing this module self-registers the executor (the same idiom as ``api/transformer``).
"""

from __future__ import annotations

import json
import tempfile
from typing import Any

from mmfdb.provenance.compute_spec import ComputeSpec, register_replay_executor

from chisurf.plugins.burst.burst_selection.api.mmfdb import BurstMMFDBPipeline
from chisurf.plugins.burst.burst_selection.api.models import AnalysisRequest, MMFDBContext
from chisurf.plugins.burst.burst_selection.api.selection import analyze_request
from chisurf.plugins.burst.burst_selection.api.transformer import (
    OPERATION_TYPE,
    recorded_context,
    settings_from_parameters,
)


def _recorded_parameters(spec: ComputeSpec, db: Any) -> dict[str, Any]:
    """The parameters of *spec*, an older record's completed from its operation's metadata."""
    parameters = dict(spec.parameters)
    if parameters.get("search") or parameters.get("search_settings"):
        return parameters
    operation = db.get_operation(spec.recorded_operation_id) if spec.recorded_operation_id else None
    metadata = json.loads((operation or {}).get("metadata_json") or "{}")
    if (metadata.get("photon_filter") or {}).get("used_filter"):
        names = ("photon_filter", "burst_detection", "gmm", "filetype", "windows", "detectors")
        parameters["search_settings"] = json.dumps({k: metadata[k] for k in names if k in metadata})
    return parameters


def burst_selection_replay_executor(spec: ComputeSpec, db: Any) -> str:
    """Re-run a ``burst_selection`` from its compute spec; return the new artifact id.

    Returns the new burst-table artifact id (burst selection has a single TTTR
    source). Raises if the run produced no burst table.
    """
    if not spec.source_artifact_ids:
        raise ValueError("burst_selection replay needs a source artifact")
    source_id = spec.source_artifact_ids[0]

    # The outputs are copied into the database when they are registered. A reader may still hold a file
    # on Windows; the replay does not fail for a folder that cannot be removed.
    with tempfile.TemporaryDirectory(
        prefix="mmfdb_replay_burst_", ignore_cleanup_errors=True
    ) as work_dir:
        src_path = db.materialize_artifact_file(source_id, into=work_dir)

        parameters = _recorded_parameters(spec, db)
        request = AnalysisRequest(
            files=[src_path],
            settings=settings_from_parameters(
                parameters, f"the operation {spec.recorded_operation_id or 'to replay'}"
            ),
            output_dir=work_dir,
            **recorded_context(parameters),
            mmfdb=MMFDBContext(
                enabled=True,
                register_missing_inputs=False,
                # Link the replayed burst table to the original source artifact rather
                # than re-registering the materialized temp copy as a new raw input.
                source_artifact_ids={src_path: source_id},
            ),
        )
        result = analyze_request(request)
        # ``recompute`` currently supplies only the database object, so its
        # composition root must bind the already-authenticated session explicitly.
        registration = BurstMMFDBPipeline(
            db=db,
            session=getattr(db, "session_context", None),
        ).register_run(request, result)

    if not registration.burst_table_artifacts:
        raise RuntimeError(
            "burst_selection replay produced no burst table"
            + (f": {registration.warnings}" if registration.warnings else "")
        )
    return next(iter(registration.burst_table_artifacts.values()))


#: Self-register on import (idempotent), mirroring ``api/transformer.py``.
register_replay_executor(OPERATION_TYPE, burst_selection_replay_executor)
