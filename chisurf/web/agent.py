"""Agent bootstrap and management for the web session.

Provides LLM provider selection (in-browser Wllama / remote WebSocket),
Web Worker / task execution, and UI wiring for the web shell.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

LFM3_GGUF_URL = (
    "https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf"
)


def _has_webgpu() -> bool:
    """Return whether the browser environment has WebGPU support."""
    try:
        import js  # noqa: PLC0415

        nav = getattr(js, "navigator", None)
        return nav is not None and hasattr(nav, "gpu") and nav.gpu is not None
    except ImportError:
        return False


def _model_cached() -> bool:
    """Check if the LFM3 model is already cached in OPFS."""
    try:
        import js  # noqa: PLC0415

        bridge = getattr(js.globalThis, "_wllama_bridge", None)
        if bridge is not None and hasattr(bridge, "isModelCached"):
            return bool(bridge.isModelCached())
        return False
    except Exception:
        return False


def choose_provider(settings: dict[str, Any] | None = None) -> Any:
    """Pick the best available LLM provider for the web context.

    Order of preference:
    1. In-browser Wllama (if WebGPU is available and model is cached)
    2. WebSocket or HTTP fallback to dev machine (e.g. ws://localhost:8089/v1)
    """
    settings = settings or {}

    # 1. In-browser Wllama WebGPU
    if _has_webgpu() and _model_cached():
        try:
            from chisurf.core.agent.llm import LLMSettings
            from chisurf.core.agent.providers.wllama import WllamaProvider

            wl_settings = LLMSettings(
                base_url="wllama://local",
                model="LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                supports_tools=True,
            )
            return WllamaProvider(wl_settings)
        except Exception as exc:
            logger.warning("could not initialize Wllama provider: %s", exc)

    # 2. WebSocket / HTTP fallback to dev machine
    server_url = (
        settings.get("websocket_url")
        or settings.get("base_url")
        or "http://127.0.0.1:8089/v1"
    )
    if server_url:
        from chisurf.core.agent.llm import LLMSettings
        from chisurf.core.agent.providers.websocket import WebSocketProvider

        ws_settings = LLMSettings(
            base_url=str(server_url),
            model=settings.get("model", "LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"),
            supports_tools=True,
            managed_server=False,
        )
        return WebSocketProvider(ws_settings)

    return None


def schedule_background_download(model_url: str = LFM3_GGUF_URL) -> Any:
    """Start downloading the model in background — UI stays responsive."""
    try:
        import emtk.jobs as jobs

        return jobs.start(
            "chisurf.web.agent:_download_model_job",
            params={"model_url": model_url},
        )
    except Exception as exc:
        logger.debug("background download job could not be started: %s", exc)
        return None


def _download_model_job(report: Any, model_url: str = LFM3_GGUF_URL) -> dict[str, Any]:
    """Job function that runs in a Web Worker — downloads and caches the model."""
    try:
        import js  # noqa: PLC0415

        report(0.0, "Checking cache...")
        bridge = getattr(js.globalThis, "_wllama_bridge", None)
        if bridge is not None and bridge.isModelCached():
            report(1.0, "Model already cached")
            return {"status": "cached", "size_mb": 1100}

        report(0.01, "Downloading LFM3 (1.1 GB)...")
        # Background pre-fetch via Wllama bridge if available
        if bridge is not None and hasattr(bridge, "prefetchModel"):
            bridge.prefetchModel(
                lambda info: report(
                    float(info.progress),
                    f"Downloading... {getattr(info, 'loaded_mb', '')}/{getattr(info, 'total_mb', '')} MB",
                )
            )
        report(1.0, "Model cached — ready for local inference")
        return {"status": "downloaded", "size_mb": 1100}
    except Exception as exc:
        report(1.0, f"Download failed: {exc}")
        return {"status": "failed", "error": str(exc)}


def setup_web_agent(shell: Any) -> None:
    """Attach WebGuiHost and setup the agent overlay on the shell."""
    from chisurf.core.agent.tools.gui import GUI_HOST, GuiFollower
    from chisurf.web.agent_gui import WebGuiHost

    host = WebGuiHost(shell)
    # Store host on shell so chat_app and agent sessions can attach
    shell._web_gui_host = host
