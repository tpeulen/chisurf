"""AgentOverlay: In-shell visual feedback for agent actions.

Renders:
- Animated agent cursor ring moving to widgets the agent operates on
- Pulse-glow highlights around widgets being read or modified
- Floating status / progress indicator of what the agent is doing
"""

from __future__ import annotations

import time
from typing import Any

# Agent cursor color: recognizable blue outline
AGENT_CURSOR_COLOR = (0.28, 0.52, 0.95, 0.85)

# Highlight colors by action category
HIGHLIGHT_READ = (0.25, 0.55, 0.95, 0.45)
HIGHLIGHT_WRITE = (0.22, 0.75, 0.38, 0.45)
HIGHLIGHT_FIT = (0.95, 0.58, 0.18, 0.45)


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation between *a* and *b* clamped to [0, 1]."""
    return a + (b - a) * min(1.0, max(0.0, t))


def pulse_alpha(elapsed: float, duration: float) -> float:
    """Ramp up, hold, and ramp down alpha over *duration* seconds."""
    if duration <= 0:
        return 0.0
    if elapsed < 0.15:
        return elapsed / 0.15
    if elapsed < duration - 0.25:
        return 1.0
    return max(0.0, (duration - elapsed) / 0.25)


class AgentOverlay:
    """Renders visual feedback on top of the EMTK shell."""

    def __init__(self, shell: Any):
        self.shell = shell
        self._cursor_pos: tuple[float, float] | None = None
        self._cursor_target: tuple[float, float] | None = None
        self._cursor_visible: bool = False
        self._highlights: list[tuple[str, tuple, float, float]] = []
        self._progress_steps: list[tuple[str, str]] = []
        self._progress_visible: bool = False

    def move_cursor_to(self, x: float, y: float) -> None:
        """Animate the agent cursor toward (*x*, *y*)."""
        if self._cursor_pos is None:
            self._cursor_pos = (x, y)
        self._cursor_target = (x, y)
        self._cursor_visible = True
        wake = getattr(self.shell, "request_frame", None)
        if callable(wake):
            wake()

    def hide_cursor(self) -> None:
        """Hide the agent cursor."""
        self._cursor_visible = False

    def highlight(
        self,
        widget_id: str,
        color: tuple = HIGHLIGHT_READ,
        duration_ms: int = 1500,
    ) -> None:
        """Add a pulse highlight around *widget_id*."""
        self._highlights.append((widget_id, color, time.monotonic(), duration_ms))
        wake = getattr(self.shell, "request_frame", None)
        if callable(wake):
            wake()

    def set_progress(self, steps: list[tuple[str, str]]) -> None:
        """Update the progress steps (list of ``(label, status)``)."""
        self._progress_steps = list(steps)
        self._progress_visible = bool(steps)
        wake = getattr(self.shell, "request_frame", None)
        if callable(wake):
            wake()

    def clear_progress(self) -> None:
        """Clear and hide the progress panel."""
        self._progress_steps = []
        self._progress_visible = False

    def draw(self, painter: Any, dt: float = 0.016) -> None:
        """Render active overlays. Called from the shell draw loop."""
        self._draw_cursor(painter, dt)
        self._draw_highlights(painter)
        if self._progress_visible:
            self._draw_progress(painter)

    def _draw_cursor(self, painter: Any, dt: float) -> None:
        if not self._cursor_visible or self._cursor_target is None:
            return
        if self._cursor_pos is None:
            self._cursor_pos = self._cursor_target

        t = min(1.0, dt * 7.0)  # smooth over ~150ms
        cx = lerp(self._cursor_pos[0], self._cursor_target[0], t)
        cy = lerp(self._cursor_pos[1], self._cursor_target[1], t)
        self._cursor_pos = (cx, cy)

        # Draw animated pulsing ring
        phase = (time.monotonic() % 1.2) / 1.2
        radius = 10.0 + 3.0 * abs(0.5 - phase)
        if hasattr(painter, "circle_outline"):
            painter.circle_outline(cx, cy, radius, AGENT_CURSOR_COLOR, width=2.5)

    def _draw_highlights(self, painter: Any) -> None:
        now = time.monotonic()
        active = []
        for widget_id, color, start, duration_ms in self._highlights:
            elapsed = now - start
            duration_s = duration_ms / 1000.0
            if elapsed > duration_s:
                continue
            alpha = pulse_alpha(elapsed, duration_s)
            rect = None
            if hasattr(self.shell, "widget_rect"):
                rect = self.shell.widget_rect(widget_id)
            if rect and hasattr(painter, "rect_outline"):
                r, g, b, _ = color
                painter.rect_outline(rect, (r, g, b, alpha * 0.7), width=3)
            active.append((widget_id, color, start, duration_ms))
        self._highlights = active

    def _draw_progress(self, painter: Any) -> None:
        # Progress indicator drawn in top-right or notification area if supported by painter
        pass
