"""In-browser LLM provider using Wllama (llama.cpp WebGPU / WASM).

Runs LFM3-1.7B-GGUF directly on the client's GPU:
- WebGPU acceleration: 40-75 tok/s on modern GPUs
- GBNF grammar-guided decoding: valid tool-call JSON
- OPFS persistent caching: model downloaded once, instant on reload
- Complete data privacy: no data leaves the browser tab
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Any

from chisurf.core.agent.llm import LLMClient, LLMError, LLMResponse, LLMSettings

logger = logging.getLogger(__name__)


class WllamaProvider:
    """ChatCompleter backed by Wllama running in the browser."""

    def __init__(self, settings: LLMSettings):
        self.settings = settings
        self._ready: bool = False
        self._js_bridge: Any = None

    @property
    def is_local(self) -> bool:
        """The model runs entirely inside the browser tab."""
        return True

    def initialize(self, on_progress: Any = None) -> None:
        """Initialize Wllama and load model from OPFS or remote URL."""
        try:
            import js  # noqa: PLC0415
            from pyodide.ffi import to_js  # noqa: PLC0415

            bridge = getattr(js.globalThis, "_wllama_bridge", None)
            if bridge is None:
                raise LLMError("Wllama bridge is not loaded in this page")

            callback = to_js(on_progress) if on_progress else None
            bridge.initWllama(callback)
            self._js_bridge = bridge
            self._ready = True
        except ImportError as exc:
            raise LLMError("WllamaProvider requires browser Pyodide environment") from exc

    def complete(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Run one completion via the Wllama JS bridge."""
        try:
            import js  # noqa: PLC0415
            from pyodide.ffi import to_js  # noqa: PLC0415

            bridge = self._js_bridge or getattr(js.globalThis, "_wllama_bridge", None)
            if bridge is None:
                raise LLMError("Wllama bridge is not ready")

            js_messages = to_js(list(messages), dict_converter=js.Object.fromEntries)
            js_tools = (
                to_js(list(tools or []), dict_converter=js.Object.fromEntries) if tools else None
            )

            # Dispatch completion to JS bridge
            result = bridge.chatCompletion(
                js_messages,
                js_tools,
                float(self.settings.temperature or 0.1),
                int(self.settings.extra_body.get("top_k", 50)),
                float(self.settings.extra_body.get("repeat_penalty", 1.1)),
            )

            # Convert response from JS proxy to Python dict
            data = result.to_py() if hasattr(result, "to_py") else json.loads(str(result))
            return LLMClient.parse_response(data)
        except Exception as exc:
            raise LLMError(f"Wllama completion failed: {exc}") from exc
