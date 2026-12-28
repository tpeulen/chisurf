"""Persist pipeline definitions and runs.

A pipeline is a *saveable, shareable document*: the graph a user built is what
another user opens and re-runs, so it is stored as data, not rebuilt by code. Its
graph structure is stored in the dictionary-declared ``mmfdb_pipeline`` /
``mmfdb_pipeline_node`` / ``mmfdb_pipeline_edge`` tables (structured, not a blob — only
the per-node parameter bag is JSON). A *run* groups the recorded operation chain via
``mmfdb_pipeline_run`` / ``mmfdb_pipeline_run_operation`` so an execution is queryable
as a unit.

These are thin free functions over an MMFDB handle (``db.conn`` + ``db.transaction``),
keeping pipeline persistence in the pipeline package rather than the repository.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from chisurf.core.pipeline.model import Pipeline, PipelineEdge, PipelineNode
from chisurf.core.pipeline.runner import PipelineRun


def _now() -> str:
    from mmfdb.schema._sqlutil import _utc_now

    return _utc_now()


def _default_user() -> str | None:
    from mmfdb.security.session import configured_default_user_id

    return configured_default_user_id()


def _ensure_user(db: Any, user_id: str | None) -> None:
    """Seed the owning user row before stamping ownership.

    A configured ``default_user_id`` that was never seeded would otherwise fail the
    ``created_by_user_id`` foreign key and roll the whole save back — the same guard
    the result registry applies on its write path.
    """
    ensure_user = getattr(db, "ensure_user", None)
    if user_id and callable(ensure_user):
        ensure_user(user_id)


def _next_id(db: Any, table: str, column: str) -> int:
    """Next free integer PK for ``table.column`` (globally unique, MAX+1)."""
    return db.conn.execute(f"SELECT COALESCE(MAX({column}), 0) FROM {table}").fetchone()[0] + 1


def save_pipeline(
    db: Any,
    pipeline: Pipeline,
    *,
    is_public: bool | None = None,
    description: str | None = None,
    created_by_user_id: str | None = None,
    pipeline_id: str | None = None,
) -> str:
    """Persist a pipeline definition (header + node/edge graph); return its id.

    Saving with an existing ``pipeline_id`` replaces its nodes and edges, so the stored
    graph always matches ``pipeline``. Its date of creation stays, and so do the
    description, the visibility and the owner unless they are given.
    """
    pid = pipeline_id or str(uuid.uuid4())
    now = _now()
    stored = db.conn.execute(
        "SELECT description, is_public, created_by_user_id, created_at FROM mmfdb_pipeline "
        "WHERE pipeline_id = ?",
        (pid,),
    ).fetchone()
    before = tuple(stored) if stored is not None else (None, 0, None, now)
    if description is None:
        description = before[0]
    if is_public is None:
        is_public = bool(before[1])
    if created_by_user_id is None:
        created_by_user_id = before[2] or _default_user()
    _ensure_user(db, created_by_user_id)
    with db.transaction():
        db.conn.execute("DELETE FROM mmfdb_pipeline_node WHERE pipeline_id = ?", (pid,))
        db.conn.execute("DELETE FROM mmfdb_pipeline_edge WHERE pipeline_id = ?", (pid,))
        db.conn.execute("DELETE FROM mmfdb_pipeline WHERE pipeline_id = ?", (pid,))
        db.conn.execute(
            "INSERT INTO mmfdb_pipeline (pipeline_id, name, version, description, "
            "created_by_user_id, is_public, created_at, updated_at, deleted_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                pid,
                pipeline.name,
                pipeline.version,
                description or None,
                created_by_user_id,
                1 if is_public else 0,
                before[3],
                now,
                None,
            ),
        )
        node_base = _next_id(db, "mmfdb_pipeline_node", "node_row_id")
        for i, node in enumerate(pipeline.nodes):
            db.conn.execute(
                "INSERT INTO mmfdb_pipeline_node (node_row_id, pipeline_id, node_name, "
                "operation_type, parameters_json, created_at, updated_at, deleted_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    node_base + i,
                    pid,
                    node.name,
                    node.operation_type,
                    json.dumps(node.parameters or {}),
                    now,
                    now,
                    None,
                ),
            )
        edge_base = _next_id(db, "mmfdb_pipeline_edge", "edge_row_id")
        for j, edge in enumerate(pipeline.edges):
            db.conn.execute(
                "INSERT INTO mmfdb_pipeline_edge (edge_row_id, pipeline_id, source_node, "
                "source_port, target_node, target_port, created_at, updated_at, "
                "deleted_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    edge_base + j,
                    pid,
                    edge.source,
                    edge.source_port,
                    edge.target,
                    edge.target_port,
                    now,
                    now,
                    None,
                ),
            )
    return pid


def get_pipeline(db: Any, pipeline_id: str) -> Pipeline | None:
    """Reconstruct a stored :class:`Pipeline` by id, or ``None`` if absent."""
    head = db.conn.execute(
        "SELECT name, version FROM mmfdb_pipeline WHERE pipeline_id = ? AND deleted_at IS NULL",
        (pipeline_id,),
    ).fetchone()
    if head is None:
        return None
    node_rows = db.conn.execute(
        "SELECT node_name, operation_type, parameters_json FROM mmfdb_pipeline_node "
        "WHERE pipeline_id = ? AND deleted_at IS NULL ORDER BY node_row_id",
        (pipeline_id,),
    ).fetchall()
    edge_rows = db.conn.execute(
        "SELECT source_node, source_port, target_node, target_port "
        "FROM mmfdb_pipeline_edge WHERE pipeline_id = ? AND deleted_at IS NULL "
        "ORDER BY edge_row_id",
        (pipeline_id,),
    ).fetchall()
    nodes = tuple(PipelineNode(r[0], r[1], json.loads(r[2]) if r[2] else {}) for r in node_rows)
    edges = tuple(PipelineEdge(r[0], r[1], r[2], r[3]) for r in edge_rows)
    return Pipeline(name=head[0], nodes=nodes, edges=edges, version=head[1] or "1.0")


def list_pipelines(
    db: Any, scope: str = "all", owner_id: str | None = None
) -> list[dict[str, Any]]:
    """List stored pipelines scoped ``mine``/``own`` | ``public`` | ``all``."""
    if owner_id is None and scope in ("mine", "own", "all"):
        owner_id = _default_user()
    where = ["deleted_at IS NULL"]
    params: list[Any] = []
    if scope in ("mine", "own"):
        where.append("created_by_user_id = ?")
        params.append(owner_id)
    elif scope == "public":
        where.append("is_public = 1")
    else:
        where.append("(is_public = 1 OR created_by_user_id = ?)")
        params.append(owner_id)
    rows = db.conn.execute(
        f"SELECT * FROM mmfdb_pipeline WHERE {' AND '.join(where)} ORDER BY name",
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def record_pipeline_run(
    db: Any,
    run: PipelineRun,
    *,
    pipeline_id: str | None = None,
    status: str = "succeeded",
    name: str | None = None,
    created_by_user_id: str | None = None,
) -> str:
    """Persist a run, grouping its operation chain; return the ``pipeline_run_id``.

    Also stamps ``run.pipeline_run_id`` so the in-memory result carries its handle.
    """
    if created_by_user_id is None:
        created_by_user_id = _default_user()
    run_id = str(uuid.uuid4())
    now = _now()
    _ensure_user(db, created_by_user_id)
    with db.transaction():
        db.conn.execute(
            "INSERT INTO mmfdb_pipeline_run (pipeline_run_id, pipeline_id, name, status, "
            "created_by_user_id, is_public, created_at, updated_at, deleted_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                pipeline_id,
                name or run.pipeline_name,
                status,
                created_by_user_id,
                0,
                now,
                now,
                None,
            ),
        )
        row_base = _next_id(db, "mmfdb_pipeline_run_operation", "row_id")
        for ordinal, operation_id in enumerate(run.operation_ids):
            db.conn.execute(
                "INSERT INTO mmfdb_pipeline_run_operation (row_id, pipeline_run_id, "
                "operation_id, ordinal, created_at, updated_at, deleted_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (row_base + ordinal, run_id, operation_id, ordinal, now, now, None),
            )
    run.pipeline_run_id = run_id
    return run_id


def get_pipeline_run(db: Any, pipeline_run_id: str) -> dict[str, Any] | None:
    """Return a run row plus its ordered ``operation_ids``, or ``None``."""
    row = db.conn.execute(
        "SELECT * FROM mmfdb_pipeline_run WHERE pipeline_run_id = ? AND deleted_at IS NULL",
        (pipeline_run_id,),
    ).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["operation_ids"] = [
        r[0]
        for r in db.conn.execute(
            "SELECT operation_id FROM mmfdb_pipeline_run_operation "
            "WHERE pipeline_run_id = ? AND deleted_at IS NULL ORDER BY ordinal",
            (pipeline_run_id,),
        ).fetchall()
    ]
    return result


def list_pipeline_runs(db: Any, pipeline_id: str | None = None) -> list[dict[str, Any]]:
    """List pipeline runs (newest first), each with its operation count.

    Filtered to one ``pipeline_id`` when given, else all runs.
    """
    where = ["r.deleted_at IS NULL"]
    params: list[Any] = []
    if pipeline_id is not None:
        where.append("r.pipeline_id = ?")
        params.append(pipeline_id)
    rows = db.conn.execute(
        "SELECT r.pipeline_run_id, r.pipeline_id, r.name, r.status, r.created_at, "
        "(SELECT COUNT(*) FROM mmfdb_pipeline_run_operation o "
        " WHERE o.pipeline_run_id = r.pipeline_run_id AND o.deleted_at IS NULL) "
        "AS operation_count "
        f"FROM mmfdb_pipeline_run r WHERE {' AND '.join(where)} "
        "ORDER BY r.created_at DESC, r.rowid DESC",
        params,
    ).fetchall()
    return [dict(r) for r in rows]
