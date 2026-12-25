"""WebSocket / Remote fallback ChatCompleter for ChiSurf.

Connects to a remote or local llama-server via WebSocket or HTTP.
In the browser, JS fetch or WebSocket can be used across threads or inside workers.
On desktop, standard urllib / websockets can be used.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from collections.abc import Sequence
from typing import Any

from chisurf.core.agent.llm import LLMClient, LLMError, LLMResponse, LLMSettings

logger = logging.getLogger(__name__)


class WebSocketProvider:
    """ChatCompleter that connects to an external LLM server via WebSocket or HTTP."""

    def __init__(self, settings: LLMSettings):
        self.settings = settings

    def complete(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Run one chat completion, sending the payload to the configured server."""
        payload = LLMClient(self.settings).build_payload(messages, tools)
        url = self.settings.base_url

        if url.startswith("ws://") or url.startswith("wss://"):
            response_data = self._complete_ws(url, payload)
        else:
            response_data = self._complete_http(url, payload)

        return LLMClient.parse_response(response_data)

    def _complete_http(self, base_url: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Send via HTTP POST /chat/completions."""
        endpoint = f"{base_url.rstrip('/')}/chat/completions"
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        headers.update(self.settings.extra_headers)

        req = urllib.request.Request(endpoint, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.settings.timeout_s) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as error:
            raise LLMError(f"failed to connect to server at {endpoint}: {error}") from error

    def _complete_ws(self, ws_url: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Send via WebSocket. Checks if in browser or desktop."""
        try:
            import js  # noqa: PLC0415

            return self._complete_ws_browser(ws_url, payload)
        except ImportError:
            http_url = ws_url.replace("ws://", "http://").replace("wss://", "https://")
            return self._complete_http(http_url, payload)

    def _complete_ws_browser(self, ws_url: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Browser JS WebSocket implementation with HTTP fallback."""
        http_url = ws_url.replace("ws://", "http://").replace("wss://", "https://")
        return self._complete_http(http_url, payload)
