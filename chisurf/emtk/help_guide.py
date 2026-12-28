"""Reusable in-EMTK Help Window and Guided Tour.

Provides rich, responsive Help and Step-by-Step Guided Tours completely inside
the EMTK immediate-mode canvas. Zero external Qt dialogs, zero modal event loops,
and zero separate windows that could cause OpenGL context lockups or hangs.
"""

from __future__ import annotations

import html
import json
import logging
import re
from pathlib import Path
from typing import Any, Callable

from emtk import im
from emtk import style as _style
from emtk.dialog_window import DialogWindow
from emtk.i18n import tr
from emtk.im_core import Col
from emtk.keys import KEY_ESCAPE
from emtk.type_scale import text_style

from chisurf.emtk.plot_ink import readable_text

logger = logging.getLogger(__name__)


def _clean_html_text(text: str) -> str:
    """Convert common HTML formatting like <br/> and <b> to plain text.

    Entities are decoded after the tags are gone: a tour written for Qt's rich text spells ``&`` as
    ``&amp;``, and drawn verbatim it read "Docking &amp; Screening".
    """
    s = re.sub(r"<\s*br\s*/?>|<\s*p\s*/?>", "\n", text, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


#: The tour's spotlight rims (a step's target, an awaited one) and the card's grip strip:
#: accents, readable on either theme. Text and the card itself come from emtk.style.
BORDER_BLUE = (70, 140, 240, 255)
BORDER_GREEN = (56, 210, 80, 255)
GRIP_STRIP = (60, 90, 160, 200)
#: The shade behind a help dialog and behind the tour: a shadow, dark on either theme.
SHADE_DIALOG = (0, 0, 0, 110)
SHADE_TOUR = (0, 0, 0, 95)


def resolve_resource_file(resource: str | Path, owner: Any = None) -> Path | None:
    """Resolve a help.md or guide.json resource path."""
    if not resource:
        return None
    path = Path(resource)
    if path.is_file():
        return path
    if path.is_absolute():
        return None

    bases: list[Path] = []
    if owner is not None:
        view_json = getattr(owner, "_view_json", None)
        if view_json:
            bases.append(Path(view_json).parent)
        mod_name = getattr(type(owner), "__module__", "")
        if mod_name:
            import sys

            mod = sys.modules.get(mod_name)
            module_file = getattr(mod, "__file__", None)
            if module_file:
                bases.append(Path(module_file).parent)
    bases.append(Path.cwd())

    for base in bases:
        cand = base / path
        if cand.is_file():
            return cand
    return None


def _safe_request_frame() -> None:
    """Request an EMTK frame if a context is active."""
    try:
        ctx = im.get_current_context()
        if ctx:
            ctx.request_frame()
    except Exception:
        pass


class EmTkHelpWindow:
    """A floating, movable Help Window rendered 100% inside EMTK."""

    def __init__(
        self,
        title: str = "Help & Reference",
        resource: str | Path | None = None,
        text: str = "",
        owner: Any = None,
        on_start_guide: Callable[[], None] | None = None,
        size: tuple[float, float] = (720.0, 540.0),
        categories: list[tuple[str, list[str]]] | None = None,
    ) -> None:
        self.title = title
        self.resource = resource
        self.owner = owner
        self.on_start_guide = on_start_guide
        self.size = size
        self.open = False
        self.active_category = "All"
        self.dlg = DialogWindow(title, size=size, key=f"help_{title}")

        # Parsed help content: list of (heading, content_lines)
        self.sections: list[tuple[str, list[str]]] = []
        #: Folder relative help links resolve against (the help file's own folder).
        self.base_dir = None
        if categories:
            self.sections = list(categories)
        else:
            raw_text = text
            if not raw_text and resource:
                resolved = resolve_resource_file(resource, owner)
                if resolved and resolved.is_file():
                    self.base_dir = resolved.parent
                    try:
                        raw_text = resolved.read_text(encoding="utf-8")
                    except Exception as exc:
                        logger.warning("Could not read help resource %s: %s", resolved, exc)
            self._parse_markdown(raw_text or "No documentation available.")

    def _parse_markdown(self, raw_text: str) -> None:
        """Parse raw markdown into major sections."""
        lines = raw_text.splitlines()
        curr_heading = "Overview"
        curr_lines: list[str] = []
        parsed: list[tuple[str, list[str]]] = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("#"):
                # Heading
                if curr_lines:
                    parsed.append((curr_heading, curr_lines))
                    curr_lines = []
                curr_heading = stripped.lstrip("#").strip()
            else:
                curr_lines.append(line)

        if curr_lines or not parsed:
            parsed.append((curr_heading, curr_lines))

        self.sections = parsed

    def _open_link(self, url: str) -> None:
        """Open a link from the help text: a documentation page in the docs browser, a URL outside."""
        from chisurf.emtk.doc_links import open_link

        open_link(url, base=self.base_dir)

    def show(self) -> None:
        """Show the help window inside the EMTK canvas."""
        self.open = True
        self.active_category = "All"
        self.dlg.show()
        _safe_request_frame()

    def hide(self) -> None:
        """Hide the help window."""
        self.open = False
        self.dlg.hide()
        _safe_request_frame()

    def close(self) -> None:
        """Alias for hide()."""
        self.hide()

    def toggle(self) -> None:
        """Toggle help window visibility."""
        if self.open:
            self.hide()
        else:
            self.show()

    def draw(self, frame: tuple[float, float, float, float]) -> None:
        """Render the help window over the given frame rect (0, 0, w, h)."""
        if not self.open:
            return

        ctx = im.get_current_context()
        fx, fy, fw, fh = frame

        # Translucent backdrop to dim the background behind the dialog
        ctx.draw.add_rect_filled((fx, fy), (fx + fw, fy + fh), SHADE_DIALOG)

        pressed = self.dlg.begin(frame)

        # Header controls
        row_width = ctx.layout.avail()[0]
        spacing = im.get_style().item_spacing[0]
        im.align_text_to_frame_padding()
        im.push_text_wrap_pos(0.0)
        im.text_colored(self.title, _style.HEADING_1)
        im.pop_text_wrap_pos()
        used_width = im.get_item_rect()[2]

        def place_button(label: str) -> None:
            """Keep header actions on the row when they fit, otherwise start a new one."""
            nonlocal used_width
            width = im.calc_text_size(tr(label))[0] + 2 * im.get_style().frame_padding[0]
            if used_width and used_width + spacing + width <= row_width:
                im.same_line()
                used_width += spacing + width
            else:
                used_width = width

        if callable(self.on_start_guide):
            place_button("Start Guided Tour")
            if im.button(tr("Start Guided Tour") + "##help", role="primary"):
                self.hide()
                self.on_start_guide()
            im.set_item_tooltip(tr("Walk through the tool controls and workflow step by step."))

        im.separator()

        # Category pills / filters if more than 1 section
        if len(self.sections) > 1:
            cats = ["All"] + [h for h, _ in self.sections]
            used_width = 0.0
            for c in cats:
                # "All" is the window's own pill and is translated; the others are the
                # headings of the help text, which is English content.
                shown = tr("All") if c == "All" else c
                place_button(f" {shown} ")
                is_sel = c == self.active_category
                # the selected filter in the accent, readable on either theme
                if im.button(f" {shown} ##filter_{c}", role="primary" if is_sel else None):
                    self.active_category = c
                im.set_item_tooltip(
                    tr("Show all help sections.")
                    if c == "All"
                    else tr("Show the {section} help section.").format(section=c)
                )
            im.separator()

        # Content scrolling area: the rest of the window. The header's ✕ Close is
        # the window's one close control (Escape closes too); there is no footer.
        avail_w, avail_h = ctx.layout.avail()
        im.begin_child(
            (*im.get_cursor_screen_pos(), max(1.0, avail_w), max(1.0, avail_h)),
            child_id=(self.dlg.key, self.active_category, "body"),
            clip=True,
        )

        for heading, lines in self.sections:
            if self.active_category != "All" and heading != self.active_category:
                continue

            im.spacing()
            with text_style("h2"):
                im.text_colored(heading, readable_text((0.4, 0.8, 1.0, 1.0)))
            im.separator()

            # The section body is Markdown: emphasis, inline code, lists and links are rendered,
            # not shown as raw ``**`` / backticks; a link opens the documentation browser or the
            # system browser (``chisurf.emtk.doc_links.open_link``). Sizes come from emtk's
            # type scale (:mod:`emtk.type_scale`), like the documentation browser's.
            im.markdown("\n".join(lines), on_link=self._open_link)

        im.end_child()

        self.dlg.end()

        if pressed == "close" or (ctx.io.key == KEY_ESCAPE):
            self.hide()


class TourTarget:
    """Mixin: stores item rectangles for :class:`EmTkGuidedTour` targeting.

    Every tool window defines the same three lines — an ``item_rects`` dict
    and a ``remember()`` that snapshots the last item's frame. This class is
    that pattern, so a GUI class inherits the tour-targeting plumbing instead
    of re-implementing it. Provide ``tour`` (an :class:`EmTkGuidedTour` whose
    ``get_target_rect`` reads back ``self.item_rects``) and the tour finds
    the marked controls.
    """

    item_rects: dict[str, tuple[float, float, float, float]]

    def remember(self, name: str, rect: tuple[float, float, float, float] | None = None) -> None:
        """Store the last item's frame under *name*, or an explicit *rect*."""
        r = rect if rect is not None else self._current_item_rect()
        if r is not None:
            self.item_rects[name] = tuple(r)

    def _current_item_rect(self):
        import emtk.im as _im

        return _im.get_item_rect()


def place_tour_card(
    target_rect, width: float, height: float, card_w: float, card_h: float, margin: float = 14.0
) -> tuple[float, float]:
    """Choose where the tour card goes so that it does not cover the control it points at.

    Candidates (right of, below, above, left of the target, then the four corners) are tried in
    order and the first whose card box does not touch the target box (plus ``margin``) wins; with no
    target the card sits in the bottom-right corner instead of the middle, where it hid whatever the
    user was about to touch. The user can still drag the card away from the result.
    """

    def clamp(x, y):
        return (max(8.0, min(x, width - card_w - 8.0)), max(8.0, min(y, height - card_h - 8.0)))

    if not target_rect:
        return clamp(width - card_w - 16.0, height - card_h - 16.0)
    tx, ty, tw, th = target_rect
    box = (tx - margin, ty - margin, tx + tw + margin, ty + th + margin)
    cands = [
        (tx + tw + margin + 2.0, ty),
        (tx, ty + th + margin + 2.0),
        (tx, ty - card_h - margin - 2.0),
        (tx - card_w - margin - 2.0, ty),
        (width - card_w - 16.0, height - card_h - 16.0),
        (16.0, height - card_h - 16.0),
        (width - card_w - 16.0, 40.0),
        (16.0, 40.0),
    ]
    for x, y in cands:
        cx, cy = clamp(x, y)
        if cx + card_w <= box[0] or cx >= box[2] or cy + card_h <= box[1] or cy >= box[3]:
            return cx, cy
    return clamp(*cands[4])


class EmTkGuidedTour:
    """An interactive step-by-step Guided Tour rendered 100% inside EMTK."""

    #: Frames an awaited control may be absent (a page being opened) before the step can be passed.
    MISSING_FRAMES = 10

    def __init__(
        self,
        steps: list[dict[str, Any]] | str | Path,
        get_target_rect: Callable[[str], tuple[float, float, float, float] | None] | None = None,
        on_step_change: Callable[[int, dict[str, Any]], None] | None = None,
        owner: Any = None,
        wait_for_controls: bool = False,
    ) -> None:
        self.wait_for_controls = wait_for_controls
        self.owner = owner
        self._missing_frames = 0
        self._step_used = False
        #: The highlighted control was pressed and is greyed: the step can be passed without it.
        self._refused = False
        self.get_target_rect = get_target_rect
        self.on_step_change = on_step_change
        self.active = False
        self.step_idx = 0
        #: Where the user dragged the card to, relative to the automatic placement.
        self.card_offset = (0.0, 0.0)
        #: Where the card was drawn last ``(x, y, w, h)``; what lies under it takes no input.
        self.card_rect: tuple[float, float, float, float] | None = None
        self._card_drag = False
        self.steps: list[dict[str, Any]] = []

        if isinstance(steps, (str, Path)):
            resolved = resolve_resource_file(steps, owner)
            if resolved and resolved.is_file():
                try:
                    data = json.loads(resolved.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        self.steps = data
                    elif isinstance(data, dict) and "steps" in data:
                        self.steps = data["steps"]
                except Exception as exc:
                    logger.warning("Could not read guide steps from %s: %s", resolved, exc)
        elif isinstance(steps, list):
            self.steps = list(steps)

    def start(self, step: int = 0) -> None:
        """Start the guided tour at the specified step."""
        if not self.steps:
            return
        self.active = True
        self._step_used = self._refused = False
        self._missing_frames = 0
        self.step_idx = max(0, min(step, len(self.steps) - 1))
        self._notify_change()
        _safe_request_frame()

    def stop(self) -> None:
        """Stop/close the guided tour."""
        self.active = False
        _safe_request_frame()

    def next(self) -> None:
        """Advance to the next step, or finish if on the last step."""
        if self.awaiting:
            return
        self._step_used = self._refused = False
        self._missing_frames = 0
        if self.step_idx >= len(self.steps) - 1:
            self.stop()
        else:
            self.step_idx += 1
            self._notify_change()

    def prev(self) -> None:
        """Go back to previous step."""
        if self.step_idx > 0:
            self._step_used = self._refused = False
            self._missing_frames = 0
            self.step_idx -= 1
            self._notify_change()

    @staticmethod
    def _target_key(target: Any) -> str:
        if isinstance(target, str):
            return target
        if isinstance(target, dict):
            return next(
                (
                    str(target[key])
                    for key in ("name", "action", "key", "attr", "tab", "title", "panel")
                    if target.get(key)
                ),
                "",
            )
        return ""

    @property
    def awaiting(self) -> bool:
        """Whether an opted-in tour is waiting for its actual target control."""
        return bool(
            self.wait_for_controls
            and self.active
            and self.steps[self.step_idx].get("await")
            and not self._step_used
            and not self._refused
            and self._missing_frames < self.MISSING_FRAMES
        )

    def notify_used(self, name: str) -> None:
        """Receive FormState.on_used or a real action notification from the host."""
        if not self.active:
            return
        if name == self._target_key(self.steps[self.step_idx].get("target")):
            self._step_used = True
            _safe_request_frame()

    next_step = next
    prev_step = prev

    def _notify_change(self) -> None:
        if callable(self.on_step_change) and 0 <= self.step_idx < len(self.steps):
            self.on_step_change(self.step_idx, self.steps[self.step_idx])
        _safe_request_frame()

    def draw(self, width: float, height: float) -> None:
        """Render the tour spotlight and floating card over the EMTK viewport."""
        if not self.active or not (0 <= self.step_idx < len(self.steps)):
            self.active = False
            return
        if getattr(self.owner, "blocked", False):
            return

        step = self.steps[self.step_idx]
        ctx = im.get_current_context()

        # 1. Dimmed backdrop
        ctx.draw.add_rect_filled((0.0, 0.0), (width, height), SHADE_TOUR)

        # 2. Target Spotlight
        target = step.get("target")
        target_rect = None
        if target:
            target_key = self._target_key(target)
            if callable(self.get_target_rect):
                target_rect = self.get_target_rect(str(target_key))
        # An awaited control that the tool does not show in its present state (another page, an
        # example hidden while a device is connected) cannot be used: Next must not wait for it.
        shown = not target or target_rect is not None or not callable(self.get_target_rect)
        self._missing_frames = 0 if shown else self._missing_frames + 1
        # Nor for one that is greyed because its input is missing: pressed, no item takes the press.
        if self.awaiting and target_rect and ctx.io.mouse_clicked[0]:
            (tx, ty, tw, th), (mx, my) = target_rect, ctx.io.mouse_pos
            if tx <= mx < tx + tw and ty <= my < ty + th and not im.is_any_item_active():
                self._refused = True
                _safe_request_frame()

        card_w = min(480.0, width - 40.0)
        # Height follows the text, so the card covers as little of the tool as it can.
        per_line = max(20.0, (card_w - 28.0) / 7.4)
        body = _clean_html_text(tr(str(step.get("text", ""))))
        lines = sum(max(1, int(len(part) / per_line) + 1) for part in body.split("\n"))
        hint = step.get("hint") or (
            step.get("await", {}).get("hint") if isinstance(step.get("await"), dict) else None
        )
        hint = tr(str(hint)) if hint else None
        if self._refused and not self._step_used:
            hint = tr(
                "The highlighted control takes no click now. Its tooltip says what it needs; you can "
                "also go on without it."
            )
        lines += (int(len(str(hint)) / per_line) + 2) if hint else 0
        title_text = tr("Step {step} of {total}: {title}").format(
            step=self.step_idx + 1, total=len(self.steps), title=tr(str(step.get("title", "")))
        )
        title_lines = max(1, int(len(title_text) / per_line) + 1)
        header_height = 26.0
        card_h = (
            header_height + 16.0 * (title_lines - 1) + max(120.0, min(260.0, 78.0 + 16.0 * lines))
        )

        if target_rect:
            tx, ty, tw, th = target_rect
            # Spotlight border around the active target control
            ctx.draw.add_rect(
                (tx - 3.0, ty - 3.0),
                (tx + tw + 3.0, ty + th + 3.0),
                BORDER_GREEN,
                rounding=4.0,
                thickness=2.5,
            )

        auto_x, auto_y = place_tour_card(target_rect, width, height, card_w, card_h)
        # The user can move the card: drag its title strip; the move is kept for the whole tour.
        io = ctx.io
        cx = max(0.0, min(auto_x + self.card_offset[0], width - card_w))
        cy = max(0.0, min(auto_y + self.card_offset[1], height - card_h))
        mx, my = io.mouse_pos
        if io.mouse_clicked[0] and cx <= mx <= cx + card_w and cy <= my <= cy + 26.0:
            self._card_drag = True
        if self._card_drag:
            if io.mouse_down[0]:
                cx = max(0.0, min(cx + io.mouse_delta[0], width - card_w))
                cy = max(0.0, min(cy + io.mouse_delta[1], height - card_h))
            else:
                self._card_drag = False
        self.card_offset = (cx - auto_x, cy - auto_y)
        self.card_rect = (cx, cy, card_w, card_h)

        # 3. Floating Tour Card Body
        # The tour is rendered after its owner, so it needs its own window to
        # be topmost for both painting and hit testing.  A bounded window
        # keeps the highlighted control outside this rectangle interactive.
        im.begin(tr("Guided Tour") + "##tour_card", (cx, cy, card_w, card_h))
        ctx.draw.add_rect_filled(
            (cx, cy),
            (cx + card_w, cy + card_h),
            _style.CARD_BG,
            rounding=8.0,
        )
        ctx.draw.add_rect(
            (cx, cy),
            (cx + card_w, cy + card_h),
            BORDER_BLUE,
            rounding=8.0,
            thickness=1.5,
        )

        ctx.draw.add_rect_filled(
            (cx + 1.0, cy + 1.0), (cx + card_w - 1.0, cy + 7.0), GRIP_STRIP, rounding=3.0
        )
        ctx.draw.add_text((cx + card_w - 128.0, cy + 8.0), _style.DIM, tr("drag here to move"))

        # 4. Content Area with Native Word Wrapping
        content_margin = 14.0
        im.begin_child(
            (
                cx + content_margin,
                cy + header_height + 10.0,
                card_w - 2 * content_margin,
                card_h - header_height - 48.0,
            ),
            clip=True,
        )
        im.push_style_color(Col.TEXT, _style.HEADING_1)
        im.text_wrapped(title_text)
        im.pop_style_color()
        im.spacing()
        im.text_wrapped(body)

        if hint:
            im.spacing()
            clean_hint = _clean_html_text(str(hint))
            im.text_colored(
                tr("💡 {hint}").format(hint=clean_hint), readable_text((0.5, 0.9, 0.5, 1.0))
            )
        im.end_child()

        # 5. Tour Controls at Bottom of Card
        btn_y = cy + card_h - 34.0
        im.set_cursor_screen_pos((cx + 14.0, btn_y))
        if im.button(tr("Close Tour") + "##tour_close"):
            self.stop()
        im.set_item_tooltip(tr("Close the guided tour and return to the tool."))

        im.set_cursor_screen_pos((cx + card_w - 170.0, btn_y))
        if self.step_idx > 0:
            if im.button(tr("◄ Prev") + "##tour_prev"):
                self.prev()
        else:
            im.begin_disabled()
            im.button(tr("◄ Prev") + "##tour_prev")
            im.end_disabled()
        im.set_item_tooltip(
            tr("Go to the previous tour step.")
            if self.step_idx > 0
            else tr("This is the first tour step.")
        )

        im.same_line()
        is_last = self.step_idx == len(self.steps) - 1
        next_label = (tr("Finish ✓") if is_last else tr("Next ►")) + "##tour_next"
        im.begin_disabled(self.awaiting)
        if im.button(next_label, role="primary"):
            self.next()
        im.set_item_tooltip(
            tr("Use the highlighted control to continue.")
            if self.awaiting
            else (tr("Finish the guided tour.") if is_last else tr("Go to the next tour step."))
        )
        im.end_disabled()

        im.end()

        # Escape closes tour
        if ctx.io.key == KEY_ESCAPE:
            self.stop()
