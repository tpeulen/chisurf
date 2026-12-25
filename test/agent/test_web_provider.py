"""Unit tests for web agent providers and WebGuiHost."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from chisurf.core.agent import LLMSettings
from chisurf.core.agent.providers.websocket import WebSocketProvider
from chisurf.web.agent import choose_provider
from chisurf.web.agent_gui import WebGuiHost


def test_choose_provider_defaults_to_websocket_fallback():
    provider = choose_provider({"websocket_url": "ws://localhost:8089/v1"})
    assert isinstance(provider, WebSocketProvider)
    assert provider.settings.base_url == "ws://localhost:8089/v1"


def test_websocket_provider_http_fallback(monkeypatch):
    """WebSocketProvider completes successfully against an HTTP endpoint."""
    settings = LLMSettings(
        base_url="http://127.0.0.1:8089/v1",
        model="LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
    )
    provider = WebSocketProvider(settings)

    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "Hello from web provider",
                            },
                            "finish_reason": "stop",
                        }
                    ]
                }
            ).encode("utf-8")

    import urllib.request

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: MockResponse())

    response = provider.complete([{"role": "user", "content": "hello"}])
    assert response.text == "Hello from web provider"


def test_web_gui_host_direct_shell():
    """WebGuiHost drives direct shell methods properly."""
    shell = MagicMock()
    hosted_plugin = MagicMock()
    hosted_plugin.instance_id = "fcs_1"
    hosted_plugin.title.return_value = "FCS Analysis"
    shell.hosted = {"fcs_1": hosted_plugin}
    shell.data.windows = {"fit_1": {}}

    host = WebGuiHost(shell)
    windows = host.windows()
    assert len(windows) == 2
    assert windows[0]["id"] == "fcs_1"
    assert windows[1]["id"] == "fit:fit_1"

    host.open_tool("fcs")
    shell.open_plugin.assert_called_with("fcs", focus=True)

    host.show_fit("fit_1")
    shell.data.show_fit.assert_called_with("fit_1")

    host.sync()
    shell.data.refresh.assert_called_once()


def test_web_gui_host_proxy():
    """WebGuiHost works over a proxy interface (postMessage bridge)."""
    proxy = MagicMock(spec=["call_sync", "fire"])
    proxy.call_sync.return_value = [{"id": "proxy_win", "title": "Proxy"}]

    host = WebGuiHost(proxy)
    windows = host.windows()
    proxy.call_sync.assert_called_with("windows")
    assert windows[0]["id"] == "proxy_win"

    host.open_tool("fcs")
    proxy.call_sync.assert_called_with("open_tool", "fcs")


def test_agent_overlay():
    from chisurf.emtk.agent_overlay import AgentOverlay

    shell = MagicMock()
    overlay = AgentOverlay(shell)
    overlay.move_cursor_to(100.0, 200.0)
    assert overlay._cursor_visible
    assert overlay._cursor_target == (100.0, 200.0)

    overlay.highlight("button_fit", duration_ms=1000)
    assert len(overlay._highlights) == 1
    assert overlay._highlights[0][0] == "button_fit"

    overlay.set_progress([("load_data", "running"), ("fit", "pending")])
    assert overlay._progress_visible
    assert len(overlay._progress_steps) == 2

    painter = MagicMock()
    overlay.draw(painter, dt=0.016)
    painter.circle_outline.assert_called_once()

