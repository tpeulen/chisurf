"""WebGuiHost: GuiHost implementation for the browser."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class WebGuiHost:
    """GuiHost that bridges the agent to the browser EMTK shell.

    Supports either a direct shell reference (in single-process Pyodide)
    or a postMessage proxy (when running in a Web Worker).
    """

    def __init__(self, shell_or_proxy: Any):
        self._target = shell_or_proxy

    @property
    def _is_proxy(self) -> bool:
        return hasattr(self._target, "call_sync") and not hasattr(self._target, "hosted")

    def windows(self) -> list[dict[str, Any]]:
        target = self._target
        if self._is_proxy:
            return target.call_sync("windows")
        rows = [
            {"id": hosted.instance_id, "title": str(hosted.title())}
            for hosted in list(getattr(target, "hosted", {}).values())
        ]
        data = getattr(target, "data", None)
        for uid in list(getattr(data, "windows", {}) or {}):
            rows.append({"id": f"fit:{uid}", "title": "fit window"})
        return rows

    def tools(self) -> list[dict[str, Any]]:
        target = self._target
        if self._is_proxy:
            return target.call_sync("tools")
        entries = list(getattr(target, "by_id", {}).values())
        return [
            {
                "id": entry.plugin_id,
                "label": entry.label,
                "description": entry.description,
                "menu": " › ".join(entry.path[:-1]),
            }
            for entry in entries
            if not getattr(entry, "cli_only", False)
        ]

    def open_tool(self, tool_id: str) -> dict[str, Any]:
        target = self._target
        if self._is_proxy:
            return target.call_sync("open_tool", tool_id)
        hosted = target.open_plugin(tool_id, focus=True)
        if hosted is None:
            return {"ran": True}
        return {"window": hosted.instance_id}

    def show_fit(self, uid: str) -> dict[str, Any]:
        target = self._target
        if self._is_proxy:
            return target.call_sync("show_fit", uid)
        data = getattr(target, "data", None)
        if data is not None:
            data.show_fit(uid)
            return {"shown": uid in getattr(data, "windows", {})}
        return {"shown": False}

    def open_file(self, path: str, line: int = 0) -> dict[str, Any]:
        target = self._target
        if self._is_proxy:
            return target.call_sync("open_file", path, line)
        payload: dict[str, Any] = {"path": path}
        if line:
            payload["line"] = int(line)
        target.hand_off("code_editor", "open_file", payload)
        return {"editor": "code_editor"}

    def sync(self) -> None:
        target = self._target
        if self._is_proxy:
            target.call_sync("sync")
            return
        data = getattr(target, "data", None)
        if data is not None:
            data.refresh()

    def highlight_widget(self, widget_id: str, duration_ms: int = 1500) -> None:
        target = self._target
        if hasattr(target, "fire") and not hasattr(target, "hosted"):
            target.fire("highlight", widget_id, duration_ms)
            return
        overlay = getattr(target, "_agent_overlay", None)
        if overlay is not None:
            overlay.highlight(widget_id, duration_ms=duration_ms)

    def show_agent_cursor(self, x: float, y: float) -> None:
        target = self._target
        if hasattr(target, "fire") and not hasattr(target, "hosted"):
            target.fire("agent_cursor", x, y)
            return
        overlay = getattr(target, "_agent_overlay", None)
        if overlay is not None:
            overlay.move_cursor_to(x, y)

    def show_progress(self, tool_name: str, step: int, total: int) -> None:
        target = self._target
        if hasattr(target, "fire") and not hasattr(target, "hosted"):
            target.fire("progress", tool_name, step, total)
            return
        overlay = getattr(target, "_agent_overlay", None)
        if overlay is not None:
            overlay.set_progress(
                [
                    (tool_name, "running"),
                    (f"Step {step}/{total}", "pending"),
                ]
            )
