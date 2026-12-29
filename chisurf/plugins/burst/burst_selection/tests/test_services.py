"""Tests for Burst Selection service registration."""

from __future__ import annotations

from pathlib import Path

from mmfdb.repository import MFDatabase

from chisurf.plugins.burst.burst_selection.api.contract import (
    METHOD_ANALYZE_FILES,
    METHOD_DESCRIBE_CONTRACT,
    METHOD_FIT_GMM,
    METHOD_INSPECT_BUR,
    METHOD_LOAD_DIAGNOSTICS,
    METHOD_STORE_RESULTS,
)
from chisurf.plugins.burst.burst_selection.api.models import AnalysisResult
from chisurf.plugins.burst.burst_selection.backend import services as backend_services
from chisurf.plugins.burst.burst_selection.backend.services import (
    contract_handler,
    list_methods,
    register_services,
)
from chisurf.plugins.burst.burst_selection.backend.services import (
    list_methods as list_backend_methods,
)


def _authenticated_session(db: MFDatabase):
    from mmfdb.security.auth import create_session

    from chisurf.core.transform.mmfdb import session_from_auth

    db.ensure_user("burst-test-user")
    token = create_session(db.conn, "burst-test-user")["token"]
    db.conn.commit()
    return session_from_auth(db, {"token": token})


def test_register_services() -> None:
    """Burst Selection services should register with ServiceDispatcher."""

    class Dispatcher:
        """Minimal dispatcher double."""

        def __init__(self) -> None:
            self.names: list[str] = []

        def register(self, name: str, handler):
            self.names.append(name)

    dispatcher = Dispatcher()
    register_services(dispatcher)
    assert dispatcher.names == [
        METHOD_ANALYZE_FILES,
        METHOD_STORE_RESULTS,
        METHOD_INSPECT_BUR,
        METHOD_FIT_GMM,
        METHOD_LOAD_DIAGNOSTICS,
        METHOD_DESCRIBE_CONTRACT,
    ]


def test_list_methods() -> None:
    """The method catalogue should expose all Burst Selection RPC methods."""
    methods = list_methods()
    assert METHOD_ANALYZE_FILES in methods
    assert METHOD_INSPECT_BUR in methods
    assert METHOD_FIT_GMM in methods
    assert METHOD_DESCRIBE_CONTRACT in methods
    # All methods have descriptions
    for name, desc in methods.items():
        assert isinstance(desc, str) and len(desc) > 0


def test_backend_contract_handler_returns_service_result() -> None:
    """Workflow clients should be able to discover the contract through RPC."""
    result = contract_handler()
    assert result["ok"] is True
    assert result["result"]["plugin_id"] == "burst_selection"
    assert "burst_selection.jobs.analyze_files" in result["result"]["rpc_methods"]


def test_backend_method_catalogue_includes_contract_method() -> None:
    """The backend catalogue should publish the contract method."""
    methods = list_backend_methods()
    assert (
        methods["burst_selection.contract.describe"]
        == "Return the Burst Selection workflow contract."
    )


def test_service_registration_does_not_resolve_db_for_non_archival_requests(
    monkeypatch,
) -> None:
    """The injected provider is lazy and scoped to explicitly enabled requests."""

    class Dispatcher:
        def __init__(self):
            self.handlers = {}

        def register(self, name, handler):
            self.handlers[name] = handler

    calls = []
    dispatcher = Dispatcher()
    backend_services.register_services(
        dispatcher,
        mmfdb_db_provider=lambda: calls.append("db"),
        mmfdb_session_provider=lambda: calls.append("session"),
    )
    monkeypatch.setattr(
        backend_services,
        "analyze_request",
        lambda request: AnalysisResult(files=request.files),
    )

    response = dispatcher.handlers[METHOD_ANALYZE_FILES](
        {"files": ["missing.spc"], "mmfdb": {"enabled": False}}
    )

    assert response["ok"] is True
    assert calls == []


def test_analyze_files_handler_returns_mmfdb_artifacts(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """Service handler should append MMFDB artifact IDs when registration succeeds."""
    input_path = tmp_path / "m000.spc"
    input_path.write_bytes(b"fake photons")

    def fake_analyze_request(request):
        normalized = str(input_path.resolve())
        return AnalysisResult(
            files=[str(input_path)],
            dataframes={str(input_path): [{"First Photon": 0, "Last Photon": 1}]},
            output_paths_by_file={normalized: {}},
            metadata={"n_files": 1, "n_bursts": 1},
        )

    db = MFDatabase(tmp_path / "test.db")
    session = _authenticated_session(db)
    monkeypatch.setattr(backend_services, "analyze_request", fake_analyze_request)
    try:
        response = backend_services.analyze_files_handler(
            files=[str(input_path)],
            store=False,
            mmfdb={"enabled": True},
            mmfdb_db=db,
            mmfdb_session=session,
        )
    finally:
        db.close()

    assert response["ok"] is True
    artifacts = response["result"]["mmfdb_artifacts"]
    assert artifacts["input_artifacts"][str(input_path.resolve())]
    assert artifacts["burst_table_artifacts"][str(input_path.resolve())]


def test_analyze_files_accepts_and_preserves_channel_settings(monkeypatch):
    seen = []

    def analyze(request):
        seen.append(request.channel_settings)
        return AnalysisResult(files=[], dataframes={}, output_paths_by_file={}, metadata={})

    monkeypatch.setattr(backend_services, "analyze_request", analyze)
    settings = {"polarization_resolved": False, "tttr_reading": {"file_type": "PTU"}}
    response = backend_services.analyze_files_handler(files=["m.ptu"], channel_settings=settings)
    assert response["ok"] is True
    assert seen == [settings]


def test_store_ahead_results_preserves_current_channel_settings(monkeypatch):
    seen = []

    def store(request, result):
        seen.append(request.channel_settings)
        return {"output_paths": []}

    monkeypatch.setattr(backend_services, "store_results", store)
    settings = {"polarization_resolved": False, "tttr_reading": {"file_type": "PTU"}}
    response = backend_services.store_results_handler(
        files=["m.ptu"], result={}, channel_settings=settings
    )
    assert response["ok"] is True
    assert seen == [settings]


def test_a_run_of_several_files_registers_one_container_per_file(monkeypatch, tmp_path: Path):
    """The picker shows each container by its file name."""
    from chisurf.emtk.dataset_picker import _display_name

    files = [tmp_path / f"m00{i}.spc" for i in range(3)]
    for f in files:
        f.write_bytes(b"photons " + f.name.encode())
        f.with_suffix(".pto").write_bytes(b"container " + f.name.encode())

    def fake_analyze_request(request):
        return AnalysisResult(
            files=[str(f) for f in files],
            dataframes={str(f): [{"First Photon": 0, "Last Photon": 1}] for f in files},
            output_paths_by_file={
                str(f): {
                    "pto": str(f.with_suffix(".pto")),
                    "output_folder": str(f.with_suffix(".pto") / "run"),
                }
                for f in files
            },
            metadata={"n_files": len(files), "n_bursts": len(files)},
        )

    db = MFDatabase(tmp_path / "test.db")
    session = _authenticated_session(db)
    monkeypatch.setattr(backend_services, "analyze_request", fake_analyze_request)
    try:
        response = backend_services.analyze_files_handler(
            files=[str(f) for f in files],
            mmfdb={"enabled": True},
            mmfdb_db=db,
            mmfdb_session=session,
        )
        assert response["ok"] is True
        rows = db.conn.execute(
            "SELECT * FROM mmfdb_artifact WHERE data_format = 'pto' AND deleted_at IS NULL"
        ).fetchall()
        names = sorted(_display_name(dict(r)) for r in rows)
    finally:
        db.close()

    assert names == ["m000.pto", "m001.pto", "m002.pto"]
