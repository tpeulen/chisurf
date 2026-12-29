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

from chisurf.emtk.idle import at_work

logger = logging.getLogger(__name__)


def _clean_html_text(text: str) -> str:
    """Convert common HTML formatting like <br/> and <b> to plain text.

    Entities are decoded after the tags are gone: a tour written for Qt's rich text spells ``&`` as
    ``&amp;``, and drawn verbatim it read "Docking &amp; Screening".
    """
    s = re.sub(r"<\s*br\s*/?>|<\s*p\s*/?>", "\n", text, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def literal_asterisks(text: str) -> str:
    r"""Return a Markdown line with ``\*`` as the sign it stands for (``2I\*``), outside code.

    The reader of emtk knows no backslash escapes: it showed the backslash, and inside italics the
    asterisk ended them. The sign put in is the asterisk operator, which is no markup.
    """
    parts = re.split(r"(`[^`]*`)", text)
    parts[::2] = [part.replace(r"\*", "\u2217") for part in parts[::2]]
    return "".join(parts)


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
        """Split the page at its first- and second-level headings, one filter button each.

        Deeper headings stay in the text of their section, and a ``#`` inside a code block is code.
        """
        lines = raw_text.splitlines()
        curr_heading = "Overview"
        curr_lines: list[str] = []
        parsed: list[tuple[str, list[str]]] = []
        fence = ""

        for line in lines:
            stripped = line.strip()
            mark = stripped[:3] if stripped[:3] in ("```", "~~~") else ""
            if mark and not fence:
                fence = mark
            elif mark and mark == fence:
                fence = ""
            if not fence and not mark and re.match(r"#{1,2}\s", stripped):
                if any(text.strip() for text in curr_lines):
                    parsed.append((curr_heading, curr_lines))
                curr_lines = []
                curr_heading = stripped.lstrip("#").strip()
            else:
                curr_lines.append(line if fence else literal_asterisks(line))

        if curr_lines or not parsed:
            parsed.append((curr_heading, curr_lines))

        self.sections = parsed

    def _open_link(self, url: str) -> None:
        """Open a link from the help text: a documentation page in the docs browser, a URL outside."""
        from chisurf.emtk.doc_links import open_link

        if open_link(url, base=self.base_dir, origin=self.owner) and url.startswith("chisurf:"):
            self.hide()  # what the link shows lies under this window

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
                im.text_colored(heading, _style.HEADING_1)
            im.separator()

            # The section body is Markdown: emphasis, inline code, lists and links are rendered,
            # not shown as raw ``**`` / backticks; a link opens the documentation browser or the
            # system browser (``chisurf.emtk.doc_links.open_link``). Sizes come from emtk's
            # type scale (:mod:`emtk.type_scale`), like the documentation browser's.
            im.markdown("\n".join(lines), on_link=self._open_link)

        im.end_child()

        self.dlg.end()

        if ctx.io.key == KEY_ESCAPE:
            pressed = "close"
            ctx.io.key = 0  # this key closed the help, not the tour behind it as well
        if pressed == "close":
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
            reveal = getattr(getattr(self, "tour", None), "reveal", None)
            if callable(reveal):
                reveal(name, r)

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


class _OldPlace(tuple):
    """Where a control was drawn before the step of the tour that points at it."""


class EmTkGuidedTour:
    """An interactive step-by-step Guided Tour rendered 100% inside EMTK."""

    #: The table of the shared Input section and the buttons that belong to it, by control name.
    INPUT_ROWS = "workspace_input_rows"
    INPUT_BUTTONS = ("workspace_input_use", "workspace_input_example", "load_example")
    #: Width of the card and the margin of its text, in points.
    CARD_WIDTH = 480.0
    CARD_MARGIN = 14.0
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
        #: Dock windows still to be tried for the step's control; ``None`` before the search.
        self._trials: list[tuple[Any, str]] | None = None
        #: The step's control has not been scrolled to yet (:meth:`reveal`).
        self._to_reveal = False
        self._trial_frames = 0
        self._tabs_before: list[tuple[Any, dict]] = []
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
        self.overflow = 0.0
        #: What the measured height lacked, for the step and width it was seen at.
        self._lacking: tuple[tuple, float] = ((), 0.0)
        #: The tour of the window this tool is a step of: it may point at this tool's controls.
        self.parent: EmTkGuidedTour | None = None
        #: Folder relative links of the steps resolve against (the guide's own folder).
        self.base_dir: Path | None = None
        #: One step is shown on its own, because a link pointed at its control (:meth:`point_at`).
        self.pointing = False
        self.steps: list[dict[str, Any]] = []

        if isinstance(steps, (str, Path)):
            resolved = resolve_resource_file(steps, owner)
            if resolved and resolved.is_file():
                self.base_dir = resolved.parent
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
        self.pointing = False
        self._step_used = self._refused = False
        self._missing_frames = 0
        self.step_idx = max(0, min(step, len(self.steps) - 1))
        self._notify_change()
        _safe_request_frame()

    def point_at(self, name: str) -> bool:
        """Show the step about the control *name* alone, with the control marked.

        This is what a link of the documentation to a control does. ``False`` when no step of the
        tour is about that control.
        """
        found = next(
            (
                index
                for index, step in enumerate(self.steps)
                if self._target_key(step.get("target")) == name
            ),
            None,
        )
        if found is None:
            return False
        self.start(found)
        self.pointing = True
        return True

    def covers(self, x: float, y: float) -> bool:
        """Whether the card is open and drawn at (x, y): a press there belongs to it."""
        if not self.active or self.card_rect is None:
            return False
        cx, cy, w, h = self.card_rect
        return cx <= x < cx + w and cy <= y < cy + h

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

    def reveal(self, name: str, rect: tuple[float, float, float, float]) -> None:
        """Scroll the window that draws the control *name* to it, once per step.

        For what is no item of its own, such as a plot below the visible part of a page: called
        while it is drawn. The guide scrolls to every other control by itself (:meth:`draw`).
        """
        if not self.active or not self._to_reveal:
            return
        if name != self._target_key(self.steps[self.step_idx].get("target")):
            return
        (left, top), (width, height) = im.get_window_pos(), im.get_window_size()
        if not left <= rect[0] + rect[2] / 2.0 <= left + width:
            return  # a place of another window: a form keeps those of all its pages
        self._to_reveal = False
        if im.get_scroll_max_y() <= 0.0 or (top <= rect[1] and rect[1] + rect[3] <= top + height):
            return
        above = max(0.0, (height - rect[3]) / 2.0)
        im.set_scroll_y(max(0.0, im.get_scroll_y() + rect[1] - top - above))
        _safe_request_frame()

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
            and not self.pointing
            and self.steps[self.step_idx].get("await")
            and not self._step_used
            and not self._refused
            and self._missing_frames < self.MISSING_FRAMES
        )

    def notify_used(self, name: str) -> None:
        """Receive FormState.on_used or a real action notification from the host."""
        if self.parent is not None:
            self.parent.notify_used(name)
        if not self.active:
            return
        if self._step_used:
            return  # a tool may report an outcome in every frame; once is enough to draw it
        if name == self._target_key(self.steps[self.step_idx].get("target")):
            self._step_used = True
            _safe_request_frame()

    next_step = next
    prev_step = prev

    def _open_link(self, link: dict[str, Any]) -> bool:
        """Open a step's link: a documentation page, a paper, a source file or a program link."""
        from chisurf.emtk.doc_links import open_link

        target = link.get("doc") or link.get("url") or link.get("src")
        if not target and link.get("cite"):
            target = f"cite:{link['cite']}"
        return open_link(str(target or ""), base=self.base_dir, origin=self.owner)

    def _dock_windows(self) -> list[tuple[Any, str, str]]:
        """Every dock window of the owner: ``(its manager, key, title)``."""
        found, seen = [], set()
        for holder in (self.owner, getattr(self.owner, "gui", None)):
            layouts = getattr(holder, "native_layouts", None)
            managers = [getattr(holder, "docks", None)]
            managers += list(layouts.values()) if isinstance(layouts, dict) else []
            for manager in managers:
                windows = getattr(manager, "windows", None)
                if id(manager) in seen or not isinstance(windows, dict):
                    continue
                seen.add(id(manager))
                found += [
                    (manager, key, str(getattr(window, "title", "") or key))
                    for key, window in windows.items()
                ]
        return found

    def _dock_window(self, name: Any) -> tuple[Any, str] | None:
        """The dock window *name* spells, by its key or its title."""
        wanted = str(name or "").casefold()
        if not wanted:
            return None
        return next(
            (
                (manager, key)
                for manager, key, title in self._dock_windows()
                if wanted in (key.casefold(), title.casefold(), tr(title).casefold())
            ),
            None,
        )

    def _forms(self) -> list[Any]:
        """The state of every form the owner draws (:class:`emtk.view_form.FormState`)."""
        found = []
        for holder in (self.owner, getattr(self.owner, "gui", None)):
            for form in list(getattr(holder, "__dict__", {}).values()):
                if (
                    isinstance(getattr(form, "folds", None), dict)
                    and isinstance(getattr(form, "rects", None), dict)
                    and form not in found
                ):
                    found.append(form)
        return found

    def _unfold(self, title: Any) -> None:
        """Open the folded section *title* in every form of the owner that draws one of that name."""
        if title:
            for form in self._forms():
                form.folds[str(title)] = True

    def _bring_forward(self, step: dict[str, Any]) -> None:
        """Raise the tab a step is about, so the control it points at is on screen.

        A step names it (``"tab"`` or ``"window"``); a step whose target is itself a tab shows it,
        unless clicking that tab is what the step waits for.
        """
        self._unfold(step.get("open"))
        names = [step.get("tab"), step.get("window")]
        if not step.get("await"):
            names.append(self._target_key(step.get("target")))
        for name in names:
            found = self._dock_window(name)
            if found is not None:
                found[0].focus(found[1])

    def target_rect(self) -> tuple[float, float, float, float] | None:
        """Where the control the current step points at is drawn; ``None`` when it is not."""
        step = self.steps[self.step_idx]
        key = self._target_key(step.get("target"))
        if not key:
            return None
        # a place from before this step does not count, but others may still read it
        old = [p for p in self._places() if isinstance(p.get(key), _OldPlace)]
        kept = [places.pop(key) for places in old]
        try:
            rect = self.get_target_rect(key) if callable(self.get_target_rect) else None
        finally:
            for places, place in zip(old, kept):
                places[key] = place
        if rect is not None and key == self.INPUT_ROWS:
            return self._with_input_buttons(rect)
        return rect if rect is not None else self._dock_rect(step, key)

    def _with_input_buttons(self, rect: Any) -> tuple[float, float, float, float]:
        """The Input table together with its buttons: a step that asks to press one of them must
        neither leave it unmarked nor put the card on it."""
        x0, y0, w, h = rect
        x1, y1 = x0 + w, y0 + h
        for form in self._forms():
            for name in self.INPUT_BUTTONS:
                button = form.rects.get(name)
                if button and form.rects.get(self.INPUT_ROWS) and abs(button[1] - y1) < 100.0:
                    x0, y0 = min(x0, button[0]), min(y0, button[1])
                    x1, y1 = max(x1, button[0] + button[2]), max(y1, button[1] + button[3])
        return (x0, y0, x1 - x0, y1 - y0)

    def _dock_rect(self, step: dict[str, Any], key: str):
        """A target that is a dock window: its tab when the step asks for a click, else all of it."""
        found = self._dock_window(key)
        if found is None:
            return None
        manager, name = found
        if step.get("await"):
            if manager.is_shown(name):
                self.notify_used(key)
            return manager.tab_rect(name)
        window = manager.windows[name]
        return getattr(window, "frame", None) or manager.tab_rect(name)

    def _forget_old_place(self, step: dict[str, Any]) -> None:
        """Mark the place a step's control was drawn at before this step as old.

        A tool keeps the places of what it drew last; a control behind another tab has not been
        drawn since, and its old place would mark something else. Drawing it again replaces it.
        """
        key = self._target_key(step.get("target"))
        for places in self._places():
            if places.get(key) is not None:
                places[key] = _OldPlace(places[key])

    def _places(self) -> list[dict]:
        """Where the tool remembers the places of its controls, each dictionary once."""
        holders = (self.owner, getattr(self.owner, "gui", None))
        found = [getattr(holder, "item_rects", None) for holder in holders]
        found += [form.rects for form in self._forms()]
        return list({id(p): p for p in found if isinstance(p, dict)}.values())

    def _look_behind_tabs(self, shown: bool) -> bool:
        """Bring the tab forward that holds the step's control; ``True`` while still looking.

        The user may have left any tab in front. A control that is not drawn is looked for behind
        the others, one after the other; where none has it, the tabs go back to where they were.
        Once per step: a tab the user picks later stays.
        """
        if shown:
            if self._trials:  # found behind the tab tried last: only its region changes
                manager, key = self._trials[0]
                self._tabs_back(keep=(manager, manager.region_of(key)))
            self._trials = []
            return False
        if self._trials is None:
            if self._missing_frames < 2 or at_work(self.owner):
                return False
            hidden = [
                (manager, key)
                for manager, key, _title in self._dock_windows()
                if manager.region_of(key) is not None
                and manager.windows[key].visible
                and not manager.is_shown(key)
            ]
            self._tabs_before = [
                (m, dict(m.selected)) for m in {id(m): m for m, _key in hidden}.values()
            ]
            self._trials, self._trial_frames = hidden, 0
        elif self._trials:
            self._trial_frames += 1
            if self._trial_frames < 2:
                return True
            self._tabs_back()
            self._trials, self._trial_frames = self._trials[1:], 0
        if not self._trials:
            return False
        manager, key = self._trials[0]
        manager.focus(key)
        _safe_request_frame()
        return True

    def _tabs_back(self, keep: tuple[Any, Any] = (None, None)) -> None:
        """Put the tabs in front that were before the search, except in the region *keep*."""
        for manager, selected in self._tabs_before:
            for region in {*selected, *manager.selected}:
                if (manager, region) == keep:
                    continue
                if region in selected:
                    manager.selected[region] = selected[region]
                else:
                    manager.selected.pop(region, None)

    def _notify_change(self) -> None:
        self._trials = None
        self._to_reveal = True
        if 0 <= self.step_idx < len(self.steps):
            self._forget_old_place(self.steps[self.step_idx])
            self._bring_forward(self.steps[self.step_idx])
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
            target_rect = self.target_rect()
            if self._to_reveal and target_rect is not None:
                # Once per step: a control below the visible part of a form is scrolled to, and the
                # user can scroll away from it. Regions in regions take a frame each.
                self._to_reveal = im.scroll_to_rect(target_rect)
        # An awaited control that the tool does not show in its present state (another page, an
        # example hidden while a device is connected) cannot be used: Next must not wait for it.
        shown = not target or target_rect is not None or not callable(self.get_target_rect)
        looking = self._look_behind_tabs(shown)
        self._missing_frames = 0 if shown else self._missing_frames + (not looking)
        # Nor for one that is greyed because its input is missing: pressed, no item takes the press.
        # One that is greyed while the tool calculates comes back by itself; the card says so.
        if self.awaiting and target_rect and ctx.io.mouse_clicked[0] and not at_work(self.owner):
            (tx, ty, tw, th), (mx, my) = target_rect, ctx.io.mouse_pos
            if tx <= mx < tx + tw and ty <= my < ty + th and not im.is_any_item_active():
                self._refused = True
                _safe_request_frame()

        # The card is as tall as its text, measured at the width it is drawn at, up to 60 % of the
        # window; a longer text scrolls. An estimate from the number of characters cut the last lines
        # of every step that ran past it, which read as a step written that way.
        card_w = min(self.CARD_WIDTH, width - 40.0)
        text_w = card_w - 2 * self.CARD_MARGIN
        body = _clean_html_text(tr(str(step.get("text", ""))))
        hint = step.get("hint") or (
            step.get("await", {}).get("hint") if isinstance(step.get("await"), dict) else None
        )
        hint = tr("💡 {hint}").format(hint=_clean_html_text(tr(str(hint)))) if hint else None
        # The step before started a calculation: its result appears here when it is done.
        started = self.step_idx > 0 and bool(self.steps[self.step_idx - 1].get("await"))
        if started and at_work(self.owner):
            hint = tr("⏳ Still calculating: the result appears here when it is ready.")
        if self._refused and not self._step_used:
            hint = tr("💡 {hint}").format(
                hint=tr(
                    "The highlighted control takes no click now. Its tooltip says what it needs; "
                    "you can also go on without it."
                )
            )
        links = [
            link
            for link in step.get("links") or ()
            if isinstance(link, dict) and any(link.get(k) for k in ("url", "doc", "cite", "src"))
        ]
        title_text = tr(str(step.get("title", "")))
        if not self.pointing:
            title_text = tr("Step {step} of {total}: {title}").format(
                step=self.step_idx + 1, total=len(self.steps), title=title_text
            )
        elif not shown:
            hint = tr("💡 {hint}").format(
                hint=tr("This control appears once the tool has data: load the example first.")
            )
        gap = im.get_style().item_spacing[1]
        blocks = [title_text, body, *([hint] if hint else [])]
        text_h = sum(im.calc_text_size(block, wrap_width=text_w)[1] for block in blocks)
        text_h += 3.0 * gap * len(blocks) + len(links) * (ctx.p.line_height() + gap)
        # Drawn, the text can need a line more than measured: a scroll bar that is there once takes
        # width from the text, and the text then needs the scroll bar.
        measured_for = (self.step_idx, text_w, hint)
        if self._lacking[0] == measured_for:
            text_h += self._lacking[1]
        chrome = 26.0 + 10.0 + 38.0  # grip strip, its gap, the row of buttons
        card_h = max(150.0, min(chrome + text_h, max(220.0, 0.6 * height), height - 16.0))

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

        # 4. The step's text: wrapped, and scrolling where the window is too low for it.
        content = (cx + self.CARD_MARGIN, cy + 36.0, text_w, card_h - 74.0)
        im.begin_child(content, child_id=("tour_text", self.step_idx), clip=True)
        im.push_style_color(Col.TEXT, _style.HEADING_1)
        im.text_wrapped(title_text)
        im.pop_style_color()
        im.spacing()
        im.text_wrapped(body)
        if hint:
            im.spacing()
            im.push_style_color(Col.TEXT, _style.HEADING_2)
            im.text_wrapped(hint)
            im.pop_style_color()
        for number, link in enumerate(links):
            if im.text_link(f"{tr(str(link.get('text') or 'Read more'))}##tour_link_{number}"):
                self._open_link(link)
            im.set_item_tooltip(tr("Open this page of the documentation."))
        #: Pixels of the text below the lower edge of the card; it scrolls when positive.
        self.overflow = max(0.0, ctx.layout.content_height() - content[3])
        if self.overflow > 0.0 and self._lacking[0] != measured_for:
            shortfall = card_h - chrome - text_h  # the least height of a card may hold more
            self._lacking = (measured_for, self.overflow + max(0.0, shortfall))
        im.end_child()

        # 5. Tour Controls at Bottom of Card
        btn_y = cy + card_h - 34.0
        im.set_cursor_screen_pos((cx + 14.0, btn_y))
        close = tr("Close") if self.pointing else tr("Close Tour")
        if im.button(close + "##tour_close"):
            self.stop()
        im.set_item_tooltip(tr("Close the guided tour and return to the tool."))
        if not self.pointing:
            self._draw_steps_buttons(cx, card_w, btn_y)
        im.end()

        # Escape closes tour
        if ctx.io.key == KEY_ESCAPE:
            ctx.io.key = 0
            self.stop()

    def _draw_steps_buttons(self, cx: float, card_w: float, btn_y: float) -> None:
        """*Prev* and *Next* at the right of the card."""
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


def tour_for(app: Any) -> Any:
    """The guided tour of the tool *app*, wherever the tool keeps it; ``None`` without one."""
    owners = [app]
    for name in ("header_gui", "help_window", "help", "guide_owner"):
        owner = getattr(app, name, None)
        if owner is not None:
            owners.append(owner)
    # Calculator ImApps compose a stored phasor_gui/fcs_gui/etc. renderer.
    owners.extend(
        owner
        for name, owner in getattr(app, "__dict__", {}).items()
        if name.endswith("_gui") and owner not in owners
    )
    for owner in owners:
        for name in ("tour", "guide"):
            tour = getattr(owner, name, None)
            if all(callable(getattr(tour, method, None)) for method in ("start", "next", "stop")):
                return tour
    return None
