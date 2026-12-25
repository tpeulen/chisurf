"""The seam between the Record model and its mixins: what they are typed against exists."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from chisurf.plugins.core.acq.gui import record_host
from chisurf.plugins.core.acq.gui.record_app import RecordModel


def _declared() -> set[str]:
    tree = ast.parse(Path(record_host.__file__).read_text(encoding="utf-8"))
    host = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef))
    names = set()
    for node in host.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.FunctionDef):
            names.add(node.name)
    return names


def test_the_host_adds_nothing_at_runtime() -> None:
    assert record_host.RecordHost is object


def test_the_model_has_everything_its_mixins_are_typed_against(tmp_path) -> None:
    model = RecordModel(output_dir=tmp_path, realtime=False)
    missing = {n for n in _declared() if not hasattr(model, n)}
    assert not missing


def test_an_authorized_guided_start_has_its_stage(tmp_path) -> None:
    """The stage and limits a guided start reads exist (they were read, never set)."""
    model = RecordModel(output_dir=tmp_path, realtime=False)
    model.duration_s, model.stop_after = 0.5, True
    model._guided_start_authorized = True
    try:
        assert model.start(), model.status_detail
        session: Any = model.session
        assert session.stage == ""
    finally:
        model.stop()
        if model.session is not None:
            model.session.wait(10.0)
        model.close()
