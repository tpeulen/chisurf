"""Regressions for the concrete project presentation/storage review findings."""

from types import SimpleNamespace

import pytest

from chisurf.core.project import capture_session, storage
from chisurf.core.project.lifecycle import ProjectDocument
from chisurf.plugins.core.project_browser.gui.model import OpenProject, ProjectBrowserModel


def test_browser_configured_auth_failure_uses_exact_storage_transport(monkeypatch):
    """Browser discovery must use the adapter that cannot bootstrap a local token."""
    calls = []
    monkeypatch.setattr(storage, "select_backend", lambda: "mmfdb")

    def denied(settings):
        calls.append(settings)
        raise storage.ProjectStorageError("no authenticated runtime token")

    monkeypatch.setattr(storage, "_real_client", denied)
    # Detect the competing bare browser client before it can auto-auth locally.
    monkeypatch.setattr(
        "chisurf.plugins.core.project_browser.gui.client.ProjectBrowserClient",
        lambda **kwargs: None,
    )
    with pytest.raises(storage.ProjectStorageError, match="authenticated runtime token"):
        ProjectBrowserModel(session=OpenProject()).client
    assert len(calls) == 1


@pytest.mark.parametrize("field, actual", [("version_id", "v1"), ("project_id", "other")])
def test_database_save_rejects_wrong_readback_identity(field, actual):
    """Identical science does not make a different project/version acceptable."""
    project = capture_session([], [], name="live")
    result = {"ok": True, "project_id": "p1", "version_id": "v2", "version_number": 2}
    readback = {**result, "project_payload": project.to_dict(), field: actual}
    client = SimpleNamespace(
        save_project=lambda **kwargs: result,
        restore_project=lambda version: readback,
    )
    with pytest.raises(storage.ProjectStorageError, match="readback mismatch"):
        storage.save_database(
            project,
            project_id="p1",
            client=client,
            mmfdb_settings={"client": {"mode": "remote"}},
        )


@pytest.mark.parametrize("field, actual", [("version_id", "v1"), ("project_id", "other")])
def test_browser_rejects_wrong_requested_identity_before_loading(field, actual):
    """The selected identity is checked at fetch and before publication."""
    project = capture_session([], [], name="incoming")
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "v2",
        "project_payload": project.to_dict(),
        field: actual,
    }
    document = ProjectDocument(project_id="old", version_id="old-v", backend="mmfdb")
    session = OpenProject(document)
    session.replace = lambda *args: pytest.fail("another version was opened")
    model = ProjectBrowserModel(
        session=session,
        client=SimpleNamespace(restore_project=lambda **kwargs: result),
    )
    model.projects = [{"project_id": "p1", "versions": [{"version_id": "v2", "project_id": "p1"}]}]
    model.selected_id = "v2"
    with pytest.raises(ValueError, match="identity"):
        model.fetch_restore({"version_id": "v2", "project_id": "p1"})
    with pytest.raises(ValueError, match="identity"):
        model.apply_restore(result, "v2")
    assert document.project_id == "old"
    assert document.version_id == "old-v"


@pytest.fixture
def active_session(monkeypatch):
    """Install real science/history with identity and a selected fit."""
    import chisurf as cs
    from chisurf.core.data import DataCurve
    from chisurf.core.fitting.fit import FitGroup
    from chisurf.core.models.description import tcspc_lifetime
    from chisurf.history.core import OperationHistory

    curve = DataCurve(x=[0.0, 1.0, 2.0], y=[5.0, 3.0, 1.0], name="old curve")
    fit = FitGroup(data=[curve], model_class=tcspc_lifetime)
    history = OperationHistory()
    # A real recorded event: hand-built dicts are refused by history validation.
    history.record("old", "old", {"value": 7}, persist=False)
    document = ProjectDocument(project_id="old", version_id="old-v", backend="mmfdb", name="old")
    for name, value in (
        ("imported_datasets", [curve]),
        ("fits", [fit]),
        ("current_fit", fit),
        ("current_fit_idx", 0),
        ("history", history),
        ("__client__", None),
    ):
        monkeypatch.setattr(cs, name, value, raising=False)
    return curve, fit, history, document


def _recorded_events(action_type):
    """Valid history events, as a saved project carries them."""
    from chisurf.history.core import OperationHistory

    history = OperationHistory()
    history.record(action_type, action_type, {}, persist=False)
    return history.list_events()


def _failing_adoption(document):
    """Reject the new identity once, after the incoming science was installed."""
    adopt, calls = document.adopt, []

    def fail_once(candidate):
        calls.append(candidate.project_id)
        adopt(candidate)
        if len(calls) == 1:
            raise RuntimeError("identity publication failed")

    document.adopt = fail_once
    return OpenProject(document)


def test_a_failed_restore_puts_local_history_and_selection_back(active_session):
    """The science, the history, the selection and the document are the old ones."""
    import chisurf as cs

    curve, fit, history, document = active_session
    old_events = history.list_events()
    project = capture_session([], [], name="incoming")
    project.extra["history_events"] = _recorded_events("incoming")
    model = ProjectBrowserModel(session=_failing_adoption(document))
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "v1",
        "project_payload": project.to_dict(),
    }
    with pytest.raises(RuntimeError, match="identity publication failed"):
        model.apply_restore(result, "v1")
    assert cs.imported_datasets == [curve]
    assert cs.fits == [fit]
    assert history.list_events() == old_events
    assert cs.current_fit is fit
    assert cs.current_fit_idx == 0
    assert (document.project_id, document.version_id) == ("old", "old-v")


def test_a_failed_restore_puts_the_server_owner_back(active_session, monkeypatch):
    """Rollback reaches SessionState without slicing real read-only proxies."""
    import chisurf as cs
    from chisurf.core.api._proxies import ProxyDatasetList, ProxyFitList, install_proxies
    from chisurf.core.plugin.client import InProcessClient
    from chisurf.server.dispatcher import ServiceDispatcher
    from chisurf.server.services.projects import register_project_snapshot_services
    from chisurf.server.session import SessionState

    curve, fit, history, document = active_session
    state = SessionState(datasets=[curve], fits=[fit], current_fit_uid=fit.unique_identifier)
    state.history = history
    state.project_metadata = {"origin": "old"}
    state.project_path = "/old.cs.pto"
    dispatcher = ServiceDispatcher(state)
    dispatcher._build_default_registry()
    register_project_snapshot_services(dispatcher, state)

    class Client(InProcessClient):
        def dataset__list(self):
            return self.call("dataset.list")["datasets"]

        def fit__list(self):
            return self.call("fit.list")["fits"]

    client = Client(dispatcher)
    install_proxies(client)
    old_proxies = cs.imported_datasets, cs.fits
    assert isinstance(old_proxies[0], ProxyDatasetList)
    assert isinstance(old_proxies[1], ProxyFitList)
    project = capture_session([], [], name="incoming")
    project.extra["history_events"] = _recorded_events("incoming")
    model = ProjectBrowserModel(session=_failing_adoption(document))
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "v1",
        "project_payload": project.to_dict(),
    }
    with pytest.raises(RuntimeError, match="identity publication failed"):
        model.apply_restore(result, "v1")
    assert (cs.imported_datasets, cs.fits) == old_proxies
    assert state.datasets == [curve]
    assert state.fits == [fit]
    assert state.current_fit_uid == fit.unique_identifier
    assert [(e["action_type"], e["payload"]) for e in state.history.list_events()] == [
        ("old", {"value": 7})
    ]
    assert state.project_metadata == {"origin": "old"}
    assert state.project_path == "/old.cs.pto"
    assert document.project_id == "old"


def test_browser_cancel_keeps_active_session(active_session, monkeypatch):
    """Direct browser replacement asks the owner's policy."""
    import chisurf as cs

    curve, fit, history, document = active_session
    monkeypatch.setattr(cs, "_project_transition_policy", lambda *_: False, raising=False)
    model = ProjectBrowserModel(session=OpenProject(document))
    result = {
        "ok": True,
        "project_id": "p1",
        "version_id": "v1",
        "project_payload": capture_session([], [], name="incoming").to_dict(),
    }
    model.apply_restore(result, "v1")
    assert "cancelled" in model.status
    assert cs.imported_datasets == [curve]
    assert cs.fits == [fit]
    assert cs.current_fit is fit
    assert document.project_id == "old"


def test_real_database_browser_restore_failure_keeps_active_science(
    active_session, monkeypatch, tmp_path
):
    """Drive exact-version fetch through an authenticated actual MMFDB service."""
    from mmfdb.repository import MFDatabase
    from mmfdb.security.auth import create_session

    import chisurf as cs
    from chisurf.core.data import DataCurve
    from chisurf.history.core import OperationHistory
    from chisurf.plugins.core.mmfdb_admin.gui.client import MMFDBClient
    from chisurf.plugins.core.project_browser.gui.client import ProjectBrowserClient

    curve, fit, history, document = active_session
    database_path = tmp_path / "real-browser.db"
    with MFDatabase(database_path) as database:
        database.ensure_user("browser-review")
        token = create_session(database.conn, "browser-review")["token"]
        database.conn.commit()
    monkeypatch.setattr(
        "chisurf.plugins.core.project_browser.backend.services.resolve_database_path",
        lambda: database_path,
    )
    monkeypatch.delenv("MMFDB_DATABASE_URL", raising=False)
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(database_path))
    from mmfdb.config import reset_runtime_config

    reset_runtime_config()
    base = MMFDBClient(inprocess=True)
    base.token = token
    client = ProjectBrowserClient(mmfdb_client=base)
    incoming = DataCurve(x=[0.0, 1.0, 2.0], y=[15.0, 9.0, 3.0], name="incoming curve")
    project = capture_session([incoming], [], name="incoming")
    incoming_history = OperationHistory()
    incoming_history.record("dataset.add", "incoming curve", persist=False)
    project.extra["history_events"] = incoming_history.list_events()
    saved = storage.save_database(
        project,
        client=client,
        mmfdb_settings={"client": {"mode": "remote"}},
    )
    model = ProjectBrowserModel(client=client, session=_failing_adoption(document))
    model.projects = [{"project_id": saved["project_id"], "versions": [saved]}]
    result = model.fetch_restore(saved)
    assert result["version_id"] == saved["version_id"]
    assert result["project_id"] == saved["project_id"]
    assert result["project_payload"] == project.to_dict()
    with pytest.raises(RuntimeError, match="identity publication failed"):
        model.apply_restore(result, saved["version_id"])
    assert cs.imported_datasets == [curve]
    assert cs.fits == [fit]
    assert cs.current_fit is fit
    assert [(e["action_type"], e["payload"]) for e in history.list_events()] == [
        ("old", {"value": 7})
    ]
    assert document.project_id == "old"
