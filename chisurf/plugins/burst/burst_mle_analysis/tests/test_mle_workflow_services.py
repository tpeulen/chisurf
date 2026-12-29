"""Tests for Burst MLE workflow RPC preparation."""

from __future__ import annotations


def test_mle_prepare_takes_the_burst_run_of_the_context(tmp_path) -> None:
    """Without burst runs of its own, prepare takes the run of the workflow context."""
    from chisurf.plugins.burst.burst_mle_analysis.backend.services import prepare_workflow_handler

    run = str(tmp_path / "a.pto" / "count_rate")
    response = prepare_workflow_handler(
        workflow_context={
            "burst_folder": run,
            "raw_files": [str(tmp_path / "a.spc")],
            "channel_settings": {"detectors": {"G|G": {"chs": [8]}}},
            "mmfdb_artifacts": {"container_artifacts": {"a.spc": "artifact-1"}},
        }
    )

    assert response["ok"] is True
    result = response["result"]
    assert result["bur_files"] == [run]
    given = prepare_workflow_handler({"burst_folder": run}, bur_files=["b.pto/lee"])
    assert given["result"]["bur_files"] == ["b.pto/lee"]
    assert result["raw_files"] == [str(tmp_path / "a.spc")]
    assert result["channel_settings"]["detectors"]["G|G"]["chs"] == [8]
    assert result["mmfdb_artifacts"]["container_artifacts"]["a.spc"] == "artifact-1"


def test_mle_services_register_workflow_prepare() -> None:
    """MLE register_services exposes workflow prepare RPC."""
    from chisurf.plugins.burst.burst_mle_analysis.backend.services import (
        METHOD_PREPARE_WORKFLOW,
        register_services,
    )

    calls: dict[str, object] = {}

    class Dispatcher:
        def register(self, name, handler):
            calls[name] = handler

    register_services(Dispatcher())
    assert METHOD_PREPARE_WORKFLOW in calls
