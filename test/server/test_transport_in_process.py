"""The session services without a socket: the requests and replies of the socket, in one process."""

from __future__ import annotations

import numpy as np
import pytest

import chisurf
from chisurf.core.api import ChiSurfAPI
from chisurf.core.api._client import ChisurfClient, RemoteError
from chisurf.core.data import DataCurve
from chisurf.server.dispatcher import ServiceDispatcher
from chisurf.server.session import SessionState
from chisurf.server.transport.zmq import in_server_dispatch


def _client(state: SessionState) -> ChisurfClient:
    dispatcher = ServiceDispatcher(state)
    dispatcher._build_default_registry()
    return ChisurfClient.in_process(dispatcher.dispatch)


def test_a_call_reaches_the_service_and_brings_plain_values_back():
    seen = {}

    def handler(method, params):
        seen.update(method=method, params=params, inside=in_server_dispatch())
        return {"ok": True, "values": np.arange(3), "one": np.float64(0.1)}

    client = ChisurfClient.in_process(handler)
    reply = client.call("any.method", {"x": np.arange(2.0), "n": np.int64(4)})
    assert seen == {"method": "any.method", "params": {"x": [0.0, 1.0], "n": 4}, "inside": True}
    assert not in_server_dispatch()
    assert reply == {"ok": True, "values": [0, 1, 2], "one": 0.1}


def test_a_refusal_and_a_failure_raise_as_over_the_socket():
    def refuse(method, params):
        return {"ok": False, "error": "used by a fit", "error_code": "INVALID_STATE"}

    with pytest.raises(RemoteError, match="used by a fit") as refused:
        ChisurfClient.in_process(refuse).call("dataset.remove")
    assert refused.value.error_code == "INVALID_STATE"

    def fail(method, params):
        raise ValueError("no such thing")

    with pytest.raises(RemoteError, match="no such thing"):
        ChisurfClient.in_process(fail).call("dataset.remove")


def test_data_sets_are_loaded_listed_and_removed():
    state = SessionState()
    api = ChiSurfAPI(client=_client(state), mode="server", state=state)
    curve = DataCurve(x=np.arange(4.0), y=np.arange(4.0) / 3.0, name="a curve")
    assert api.load_dataset(dataset=curve)["ok"]
    (row,) = api.list_datasets()
    assert row["name"] == "a curve"
    assert np.array_equal(state.datasets[0].y, curve.y), "a value changed on the way"
    assert api.remove_datasets(dataset_uids=[state.datasets[0].unique_identifier])["ok"]
    assert api.list_datasets() == []


def test_removing_a_data_set_keeps_the_list_the_session_holds(monkeypatch):
    """The local API's macro bound a new list to ``chisurf.imported_datasets``; the session, which
    holds the old one, went on listing the removed data set."""
    curves = [DataCurve(x=np.arange(3.0), y=np.ones(3), name=n) for n in ("kept", "gone")]
    live = list(curves)
    monkeypatch.setattr(chisurf, "imported_datasets", live)
    monkeypatch.setattr(chisurf, "fits", [])
    api = ChiSurfAPI(mode="local", state=SessionState(datasets=live, fits=chisurf.fits))
    assert api.remove_datasets(dataset_uids=[curves[1].unique_identifier])["ok"]
    assert chisurf.imported_datasets is live
    assert [d["name"] for d in api.list_datasets()] == ["kept"]


def test_a_subscriber_hears_the_events_when_the_client_is_drained():
    from chisurf.server.eventbus import InProcessEventBus
    from chisurf.web import BusEventSubscriber

    bus, heard = InProcessEventBus(), []
    client = ChisurfClient.in_process(lambda method, params: {}, BusEventSubscriber(bus))
    client.subscribe("fit.", heard.append)
    bus.publish("fit.updated", {"fit_uid": "u1"})
    bus.publish("dataset.added", {})
    assert heard == []
    client.drain()
    assert [event["fit_uid"] for event in heard] == ["u1"]
    client.unsubscribe("fit.", heard.append)
    client.close()
    client.drain()

    silent = ChisurfClient.in_process(lambda method, params: {})
    silent.subscribe("fit.", heard.append)
    silent.drain()
    silent.close()
