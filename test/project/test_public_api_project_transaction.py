"""Public project entrypoints must retain the actual scientific owner on rejection."""

from types import SimpleNamespace

import numpy as np
import pytest

import chisurf as cs
from chisurf.core.api import ChiSurfAPI
from chisurf.core.api._proxies import install_proxies
from chisurf.core.plugin.client import InProcessClient
from chisurf.core.project import capture_session
from chisurf.core.project.storage import save_file
from chisurf.server.dispatcher import ServiceDispatcher
from chisurf.server.services.projects import register_project_snapshot_services
from test.project.test_server_project_snapshot import _state_with_real_fit


class PublicClient(InProcessClient):
    """Use actual registered handlers behind the facade's convenience calls."""

    def project__load(self, **params):
        """Load through public RPC."""
        return self.call("project.load", params)

    def session__restore(self, **params):
        """Reset through public RPC."""
        return self.call("session.restore", params)

    def dataset__list(self):
        """Read the actual owner for installed proxies."""
        return self.call("dataset.list")["datasets"]

    def fit__list(self):
        """Read the actual owner for installed proxies."""
        return self.call("fit.list")["fits"]


@pytest.fixture
def public_owner(monkeypatch, tmp_path):
    """Create real fitted science and an independent unrelated global dataset list."""
    state = _state_with_real_fit()
    calls = []
    state._project_transition_policy = lambda *_: calls.append("guard") or False
    monkeypatch.setattr(cs, "imported_datasets", [])
    monkeypatch.setattr(cs, "fits", [])
    monkeypatch.setattr(cs, "__client__", None, raising=False)
    dispatcher = ServiceDispatcher(state)
    dispatcher._build_default_registry()
    register_project_snapshot_services(dispatcher, state)
    client = PublicClient(dispatcher)
    incoming = capture_session([], [], name="incoming")
    path = tmp_path / "incoming.cs.pto"
    save_file(incoming, path)
    return SimpleNamespace(
        state=state,
        calls=calls,
        client=client,
        dispatcher=dispatcher,
        incoming=incoming,
        path=path,
    )


def invoke(s, route, operation):
    """Call the actual facade or dispatcher public boundary."""
    if route == "rpc":
        method, params = {
            "payload": ("project.restore_payload", {"project": s.incoming.to_dict()}),
            "load": ("project.load", {"project_path": str(s.path)}),
            "reset": ("session.restore", {}),
            "clear": ("session.clear", {}),
        }[operation]
        return s.dispatcher.dispatch(method, params)
    if route == "proxy":
        install_proxies(s.client)
    api = ChiSurfAPI(
        state=s.state,
        mode="server" if route == "proxy" else route,
        client=s.client if route in ("server", "proxy") else None,
    )
    if operation == "payload":
        return api.restore_project_payload(s.incoming)
    if operation == "load":
        return api.load_project(str(s.path))
    return api.session_restore()


@pytest.mark.parametrize("route", ["local", "server", "proxy", "rpc"])
@pytest.mark.parametrize("operation", ["payload", "load", "reset"])
def test_public_cancellation_precedes_science_mutation(public_owner, route, operation):
    """A declining owner keeps its exact scientific objects."""
    s = public_owner
    curve, fit = s.state.datasets[0], s.state.fits[0]
    values = fit.grouped_fits[0].model.y.copy()
    result = invoke(s, route, operation)
    assert result == {"ok": False, "cancelled": True}
    assert s.calls == ["guard"]
    assert s.state.datasets == [curve]
    assert s.state.fits == [fit]
    np.testing.assert_array_equal(fit.grouped_fits[0].model.y, values)
    assert getattr(s.state, "_project_transition", None) is None


def test_rpc_clear_cannot_bypass_the_owner_policy(public_owner):
    """The sibling public reset alias must preserve cancellation unchanged."""
    s = public_owner
    curve = s.state.datasets[0]
    assert invoke(s, "rpc", "clear") == {"ok": False, "cancelled": True}
    assert s.calls == ["guard"]
    assert s.state.datasets == [curve]


@pytest.mark.parametrize(("operation", "route"), [("reset", "local"), ("clear", "rpc")])
@pytest.mark.parametrize("accepted", [False, True])
def test_a_declined_reset_keeps_the_analysis_containers(
    public_owner, monkeypatch, operation, route, accepted
):
    """The unsaved results of the session go with an accepted reset, not with the question."""
    from chisurf.core.project import analysis

    monkeypatch.setattr(analysis, "_SESSION", None)  # a session folder of this test
    s = public_owner
    s.state._project_transition_policy = lambda *_: accepted
    s.state.experiments["TCSPC"] = object()
    container = analysis.session_dir() / "dataset" / "bursts.pto"
    container.parent.mkdir(parents=True)
    container.write_bytes(b"results")
    result = invoke(s, route, operation)
    assert result["ok"] is accepted
    assert container.exists() is not accepted
    assert bool(s.state.experiments) is not accepted
    assert bool(s.state.datasets) is not accepted


def test_public_payload_cannot_use_confirmed_rpc_parameter(public_owner):
    """Private owner staging is not a public caller's authorization flag."""
    s = public_owner
    result = s.dispatcher.dispatch(
        "project.restore_payload",
        {
            "project": s.incoming.to_dict(),
            "confirmed": True,
        },
    )
    assert result == {"ok": False, "cancelled": True}
    assert s.calls == ["guard"]
    assert len(s.state.fits) == 1


@pytest.mark.parametrize("save_result", [None, False, {"ok": True}])
def test_public_save_decision_requires_explicit_success(public_owner, save_result):
    """An ambiguous save acknowledgement cannot authorize loss of real science."""
    from chisurf.core.project.lifecycle import SaveDecision, confirm_transition

    s = public_owner
    s.state._project_transition_policy = lambda *_: confirm_transition(
        has_content=True,
        prompt=lambda: SaveDecision.SAVE,
        save=lambda: save_result,
    )
    assert invoke(s, "local", "reset") == {"ok": False, "cancelled": True}
    assert len(s.state.fits) == len(s.state.datasets) == 1


@pytest.mark.parametrize("route", ["local", "server", "proxy", "rpc"])
def test_headless_public_roundtrip_preserves_actual_scientific_owner(
    public_owner, monkeypatch, route
):
    """Actual headless owners round-trip models, parameters, ranges and curve arrays."""
    s = public_owner
    s.state._project_transition_policy = None
    original = s.state.fits[0]
    member = original.grouped_fits[0]
    member.fit_range = (1, 3)
    member.model.slope.bounds = (0.1, 8.0)
    member.model.slope.bounds_on = True
    member.model.slope.fixed = True
    member.model.update()
    expected = member.model.y.copy()
    expected_data = member.data.y.copy()
    expected_uid = original.unique_identifier
    api = ChiSurfAPI(state=s.state, mode="local")
    s.incoming = api.capture_project("actual owner")
    member.model.slope.value = 6.0
    member.model.update()
    assert not np.array_equal(member.model.y, expected)
    result = invoke(s, route, "payload")
    assert result["ok"] is True, result
    restored = s.state.fits[0]
    assert restored is not original
    assert restored.unique_identifier == expected_uid
    restored_member = restored.grouped_fits[0]
    assert restored_member.model.slope.value == 3.0
    assert restored_member.model.slope.fixed is True
    assert tuple(restored_member.model.slope.bounds) == (0.1, 8.0)
    assert restored_member.model.slope.bounds_on is True
    assert tuple(restored_member.fit_range) == (1, 3)
    np.testing.assert_array_equal(restored_member.data.y, expected_data)
    restored_member.model.update()
    np.testing.assert_allclose(restored_member.model.y, expected, rtol=1e-12, atol=1e-12)
    assert s.state.current_fit_uid == expected_uid
    assert getattr(s.state, "_project_transition", None) is None
    if route not in ("proxy",):
        assert cs.fits == []
        assert cs.imported_datasets == []


def test_remote_directory_load_names_the_resolved_file(public_owner):
    """A folder is resolved to its project file, and that file is the session's path."""
    s = public_owner
    s.state._project_transition_policy = None
    expected = s.path.parent / "project.cs.pto"
    save_file(s.incoming, expected)
    api = ChiSurfAPI(mode="server", client=s.client, state=s.state)
    result = api.load_project(str(s.path.parent))
    assert result["ok"] is True, result
    assert s.state.project_path == str(expected)


def test_api_capture_retains_empty_owner_resource_context(monkeypatch):
    """Named attachment bytes belong to the owner even with no fitted datasets."""
    from chisurf.core.project.project import ResourceContext
    from chisurf.server.session import SessionState

    state = SessionState()
    state.project_resources = ResourceContext(
        {"attachments/label.pdb": b"owned original resource"},
        {"original-label.pdb": b"owned original resource"},
    )
    project = ChiSurfAPI(mode="local", state=state).capture_project()
    assert project.resources.entries == state.project_resources.entries
    assert project.resources.sources == state.project_resources.sources


def test_local_payload_keeps_canonical_project_owned_resources(monkeypatch):
    """Local payload replacement must not strip the Project's non-DTO context."""
    from chisurf.core.project.project import ResourceContext
    from chisurf.server.session import SessionState

    project = capture_session([], [], name="resource-only")
    project.resources = ResourceContext({"attachments/model.pdb": b"exact attachment"})
    state = SessionState()
    result = ChiSurfAPI(mode="local", state=state).restore_project_payload(project)
    assert result["ok"] is True, result
    assert state.project_resources.entries == project.resources.entries


@pytest.fixture
def measured_resource(tmp_path):
    """Retain checked-in measured protein coordinates after the source disappears."""
    from pathlib import Path

    from chisurf.core.project.project import ResourceContext

    content = (
        Path(__file__).resolve().parents[1] / "data/atomic_coordinates/pdb_files/148l.pdb"
    ).read_bytes()
    source = tmp_path / "original-148l.pdb"
    source.write_bytes(content)
    context = ResourceContext({"attachments/148l.pdb": content}, {str(source): content})
    source.unlink()
    assert not source.exists()
    return context


@pytest.mark.parametrize("route", ["local", "server", "proxy", "rpc"])
def test_public_payload_and_capture_retain_attachment_only_resources(
    public_owner,
    monkeypatch,
    route,
    measured_resource,
):
    """The explicit RPC resource context survives without curves to infer it from."""
    s = public_owner
    s.state._project_transition_policy = None
    s.incoming.resources = measured_resource
    if route == "rpc":
        result = s.dispatcher.dispatch(
            "project.restore_payload",
            {
                "project": s.incoming.to_dict(),
                "resources": s.incoming.resources.to_transport_dict(),
            },
        )
    else:
        result = invoke(s, route, "payload")
    assert result["ok"] is True, result
    assert s.state.fits == s.state.datasets == []
    assert s.state.project_resources.entries == s.incoming.resources.entries
    assert s.state.project_resources.sources == s.incoming.resources.sources
    if route in ("server", "proxy", "rpc"):
        captured = ChiSurfAPI(mode="server", client=s.client, state=s.state).capture_project()
    else:
        captured = ChiSurfAPI(mode=route, state=s.state).capture_project()
    assert captured.resources.entries == s.incoming.resources.entries
    assert captured.resources.sources == s.incoming.resources.sources


def test_private_remote_owner_staging_retains_resource_identity_on_rollback(public_owner):
    """Begin validates owned byte context and finish restores the exact old context."""
    from chisurf.core.project.project import ResourceContext

    s = public_owner
    s.state._project_transition_policy = None
    original = ResourceContext({"attachments/original.pdb": b"original owner attachment"})
    incoming = ResourceContext({"attachments/incoming.pdb": b"incoming owner attachment"})
    s.state.project_resources = original
    result = s.client.call(
        "project.transition.begin",
        {
            "project": s.incoming.to_dict(),
            "resources": incoming.to_transport_dict(),
        },
    )
    assert result["ok"] is True, result
    assert s.state.project_resources.entries == incoming.entries
    assert s.client.call(
        "project.transition.finish",
        {
            "transaction_id": result["transaction_id"],
            "commit": False,
        },
    ) == {"ok": True}
    assert s.state.project_resources is original


@pytest.mark.parametrize("method", ["project.restore_payload", "project.transition.begin"])
@pytest.mark.parametrize(
    "invalid",
    [
        {"entries": {"../outside": "aGVsbG8="}, "sources": {}},
        {"entries": {"attachments/file": "not base64"}, "sources": {}},
        {"entries": {}, "sources": {"source": 5}},
    ],
)
def test_rpc_invalid_resource_context_preserves_exact_owner(
    public_owner,
    monkeypatch,
    method,
    invalid,
    measured_resource,
):
    """Malformed or unsafe byte contexts fail before the actual owner is changed."""
    s = public_owner
    s.state._project_transition_policy = None
    s.state.project_resources = measured_resource
    curve, fit = s.state.datasets[0], s.state.fits[0]
    result = s.dispatcher.dispatch(
        method,
        {
            "project": s.incoming.to_dict(),
            "resources": invalid,
        },
    )
    assert result["ok"] is False
    assert s.state.datasets == [curve]
    assert s.state.fits == [fit]
    assert s.state.project_resources is measured_resource
    assert getattr(s.state, "_project_transition", None) is None


def test_failed_public_session_restore_publishes_no_success_event(public_owner, monkeypatch):
    """A denied public restore cannot announce that the original science was replaced."""
    from chisurf.server.eventbus import InProcessEventBus
    from chisurf.server.services.session_svc import session_restore

    s = public_owner
    bus = InProcessEventBus()
    events = []
    bus.subscribe("session.restored", events.append)
    assert session_restore(s.state, event_bus=bus) == {"ok": False, "cancelled": True}
    assert events == []
    s.state._project_transition_policy = None
    result = session_restore(
        s.state, project_path=str(s.path.parent / "missing.cs.pto"), event_bus=bus
    )
    assert result["ok"] is False
    assert events == []


def test_a_local_reset_leaves_a_connected_server_alone(public_owner, monkeypatch):
    """In local mode a client does not redirect the reset to the session of its server."""
    s = public_owner
    s.state._project_transition_policy = None
    remote = _state_with_real_fit()
    curve, fit = remote.datasets[0], remote.fits[0]
    remote_dispatcher = ServiceDispatcher(remote)
    remote_dispatcher._build_default_registry()
    register_project_snapshot_services(remote_dispatcher, remote)
    remote_client = PublicClient(remote_dispatcher)
    api = ChiSurfAPI(mode="local", client=remote_client, state=s.state)
    result = api.session_restore()
    assert result["ok"] is True, result
    assert s.state.datasets == s.state.fits == []
    assert remote.datasets == [curve]
    assert remote.fits == [fit]
    assert remote.current_fit_uid == fit.unique_identifier
    assert cs.fits == cs.imported_datasets == []
