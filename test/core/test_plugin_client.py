"""Tests for PluginClient protocol and InProcessClient."""

from __future__ import annotations

from unittest.mock import MagicMock

from chisurf.core.plugin.client import InProcessClient


class TestInProcessClient:
    """InProcessClient wraps a ServiceDispatcher."""

    def test_call_returns_dispatcher_result(self):
        dispatcher = MagicMock()
        dispatcher.dispatch.return_value = {"ok": True, "result": "done"}

        client = InProcessClient(dispatcher)
        result = client.call("test.ping", {"key": "value"})

        assert result == {"ok": True, "result": "done"}
        dispatcher.dispatch.assert_called_once_with("test.ping", {"key": "value"})

    def test_call_default_params(self):
        dispatcher = MagicMock()
        dispatcher.dispatch.return_value = {"ok": True}

        client = InProcessClient(dispatcher)
        result = client.call("test.ping")

        assert result == {"ok": True}
        dispatcher.dispatch.assert_called_once_with("test.ping", None)

    def test_subscribe_and_unsubscribe(self):
        dispatcher = MagicMock()
        client = InProcessClient(dispatcher)

        callback = MagicMock()
        token = client.subscribe("test.topic", callback)
        assert token is not None

        # Unsubscribe should not raise
        client.unsubscribe(token)

    def test_events_of_the_services_arrive(self):
        """The client took the subscription and delivered nothing."""
        from chisurf.server.dispatcher import ServiceDispatcher
        from chisurf.server.eventbus import InProcessEventBus
        from chisurf.server.session import SessionState

        bus = InProcessEventBus()
        client = InProcessClient(ServiceDispatcher(SessionState(), event_bus=bus))
        seen = []
        token = client.subscribe("jobs.*", lambda event: seen.append(event["percent"]))
        bus.publish("jobs.progress", {"percent": 40})
        client.unsubscribe(token)
        bus.publish("jobs.progress", {"percent": 80})
        assert seen == [40]

    def test_is_connected(self):
        client = InProcessClient(MagicMock())
        assert client.is_connected is True
