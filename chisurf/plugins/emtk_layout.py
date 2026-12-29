"""Layout helpers the emtk tool windows share: capped field widths, one label column, wrapped button rows.

AutoForm's grid gives every row of a column the same width and one label column per run of fields, so a form
whose fields differ (a stride beside a file name beside a choice) stretches the short ones across the whole
window and starts each group's fields at its own x. The helpers here work on the spec *after* it is loaded:

- :func:`cap_widths` declares a ``width`` for number, text and choice fields;
- :func:`group_by_width` puts each run of same-kind fields in a grid of its own so those widths hold;
- :class:`LabelColumn` pads the captions of every field to the widest one, and gives the hand-drawn rows
  (file rows, matrices) the same label x;
- :func:`button_row` draws actions in one row that wraps instead of stacking one button per line;
- :func:`icon_label` sets a pictogram clear of its caption;
- :data:`ACTIONS`, :func:`action_button` and :func:`sound_toggle` are the one UI vocabulary for the actions
  every window shares (Help, Guide, Sound, Restart, Run, Save, Open, Browse, Export, Copy, Reset, Cancel,
  Close, Load example): one icon, one English source label, one tooltip and one widget kind each, so the
  same action looks the same in every app. Declared button rows take the same table through
  :func:`action_item`;
- :data:`PRIMARY_VERBS`, :data:`DANGER_VERBS` and :func:`verb_role` decide a button's colour (its emtk
  button role): a panel's one main action (Fit, Run, Compute) is ``primary``, a destructive one (Delete,
  Clear, Stop) ``danger``, the rest neutral. Declared rows spell it as the entry's ``role``. The vocabulary and its rationale: ``okf/subsystems/ui-vocabulary.md``; the guard
  that keeps hand-drawn variants out: ``test/test_ui_vocabulary.py``.
"""

from __future__ import annotations

#: Routing read by imaging app_base/pixel_app and TTTRImageBrowserApp: these
#: fields describe native host regions, not toolkit form controls.
LAYOUT_KEYS = frozenset({"name", "dock", "tab", "window", "page", "panels"})
#: Native plotting apps read their raw plot declarations before drawing them.
#: FCS saturation (_plot_sections/_plot) and FLC2D (_draw_series) share these.
APP_SECTION_KEYS = {
    "plot": frozenset(
        {"source", "title", "description", "x_label", "y_label", "log_x", "log_y", "legend"}
    ),
}

import re
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Sequence

from emtk import im, implot
from emtk.i18n import tr
from emtk.view_form import icon_caption

from chisurf.core.support.messages import short_address

#: Widest a number field / a choice / a free-text field is drawn (pixels): a stride is a few digits, not a window wide.
NUMBER_WIDTH = 110.0
CHOICE_WIDTH = 170.0
TEXT_WIDTH = 320.0
#: Between a colour pictogram and its caption (the glyph is drawn wider than the font measures it).
ICON_GAP = "  "


def window_size(spec: dict, default: tuple[int, int]) -> tuple[int, int]:
    """Read a bounded logical-pixel window declaration or the app family default.

    Parameters
    ----------
    spec : dict
        Loaded view specification, optionally declaring ``window``.
    default : tuple[int, int]
        Width and height used when the declaration is absent.

    Returns
    -------
    tuple[int, int]
        Initial host dimensions; saved user geometry takes precedence later.

    Raises
    ------
    ValueError
        The declaration is incomplete, misspelled, or outside 120–8192 pixels.
    """
    if "window" not in spec:
        return default
    declaration = spec["window"]
    if (
        not isinstance(declaration, dict)
        or set(declaration) != {"width", "height"}
        or any(
            type(declaration[key]) is not int or not 120 <= declaration[key] <= 8192
            for key in ("width", "height")
        )
    ):
        raise ValueError("window requires integer width and height between 120 and 8192")
    return declaration["width"], declaration["height"]


def icon_label(icon: str, text: str) -> str:
    """A button caption with its pictogram set clear of the text (``💾  Save``).

    A colour pictogram is drawn wider than the font measures it, so it takes two spaces; a plain geometric
    glyph (the ▶ of a run button) one. The same rule declared button rows apply to an entry's ``icon``
    (:func:`emtk.view_form.icon_caption`).
    """
    return icon_caption(icon, text)


@dataclass(frozen=True)
class Action:
    """One shared action: how it looks and what its tooltip says, wherever it is drawn.

    ``label`` and ``tooltip`` are English source text and go through ``tr()`` when drawn. ``kind`` is the
    widget: ``"button"`` or ``"toggle"`` (a button that stays pressed while on). ``fixed_tooltip`` actions
    mean the same thing in every window, so their tooltip cannot be replaced; the others name *what* is
    run/saved/opened in that tool, so a caller may pass a tool-specific tooltip instead of the default.
    ``role`` is the emtk button role it is drawn in (:data:`emtk.style.BUTTON_ROLES`): ``"primary"`` for
    the main action of a window (Run), ``None`` for the neutral button.
    """

    icon: str
    label: str
    tooltip: str
    kind: str = "button"
    fixed_tooltip: bool = False
    role: str | None = None


#: The shared action vocabulary. Keys are stable identifiers, not captions. The icons are the canonical
#: glyphs of :class:`chisurf.core.glyphs.Glyphs`, so every surface agrees; they are spelled
#: out so this module stays import-light, and ``test/test_ui_vocabulary.py`` pins them equal.
ACTIONS: dict[str, Action] = {
    "help": Action("❓", "Help", "Open the help for this window.", fixed_tooltip=True),
    "agent": Action(
        "🤖",
        "Agent",
        "Ask the AI agent: it runs the analysis tools of this session in plain words.",
        fixed_tooltip=True,
        role="primary",
    ),
    "guide": Action(
        "📖",
        "Guide",
        "Start a step-by-step tour that points at the real controls.",
        fixed_tooltip=True,
    ),
    # The same two for the open step of a workflow, whose rail has Help and Guide of its own.
    "step_help": Action("❓", "Step help", "Open the help for this step.", fixed_tooltip=True),
    "step_guide": Action(
        "📖",
        "Step guide",
        "Start a step-by-step tour of this step.",
        fixed_tooltip=True,
    ),
    "sound": Action(
        "🔊",
        "Sound",
        "Music and sound effects (off by default).",
        kind="toggle",
        fixed_tooltip=True,
    ),
    "restart": Action("🔁", "Restart", "Start over from the beginning."),
    "close": Action("✕", "Close", "Close this window."),
    "run": Action("▶\ufe0f", "Run", "Run with the current settings.", role="primary"),
    "cancel": Action("✕", "Cancel", "Stop or dismiss without applying the change."),
    "reset": Action("♻\ufe0f", "Reset", "Restore the default settings."),
    "save": Action("💾", "Save", "Save the result to a file."),
    "open": Action("📂", "Open…", "Open a file."),
    "browse": Action("📂", "Browse…", "Choose a file or folder."),
    "export": Action("📤", "Export…", "Export the result to a file."),
    "copy": Action("📋", "Copy", "Copy to the clipboard."),
    "example": Action("🧪", "Load example", "Load a built-in example to try this tool."),
}
#: Leading verbs of a window's main action: a button whose caption starts with one is drawn ``primary``
#: (the first such button of a panel only -- one primary per panel).
PRIMARY_VERBS = frozenset(
    {
        "run",
        "fit",
        "compute",
        "calculate",
        "simulate",
        "start",
        "search",
        "analyse",
        "analyze",
        "process",
        "optimise",
        "optimize",
    }
)
#: Leading verbs of a destructive action: a button whose caption starts with one is drawn ``danger``.
DANGER_VERBS = frozenset(
    {
        "delete",
        "remove",
        "clear",
        "stop",
        "abort",
        "discard",
        "purge",
        "erase",
        "wipe",
    }
)
#: Captions whose verb reads as a role but whose action is not one: framing a view ("Fit view"),
#: dropping a selection. A declared row spells the exception as ``"role": "default"``.
NEUTRAL_CAPTIONS = frozenset({"fit view", "clear selection"})


def caption_verb(label: str) -> str:
    """The first word of a button caption, without icon, ``##id`` or punctuation, case-folded."""
    text = str(label).split("##", 1)[0]
    words = re.findall(r"[^\W\d_]+", text)
    return words[0].casefold() if words else ""


def verb_role(label: str) -> str | None:
    """The button role the vocabulary gives a caption: ``"primary"``, ``"danger"`` or ``None``.

    ``"primary"`` is a candidate only: a panel has one primary action, so the caller (or the
    guard, for declared rows) gives it to the first candidate of the panel.
    """
    verb = caption_verb(label)
    words = " ".join(re.findall(r"[^\W\d_]+", str(label).split("##", 1)[0])).casefold()
    if words in NEUTRAL_CAPTIONS:
        return None
    if verb in DANGER_VERBS:
        return "danger"
    if verb in PRIMARY_VERBS:
        return "primary"
    return None


#: The muted state of the Sound toggle, and its tooltip when the window has no audio output.
SOUND_OFF_ICON = "🔇"
SOUND_UNAVAILABLE = "No sound here: this window has no audio output."
#: Appended to a tooltip that names its keyboard shortcut (``{key}`` is the key).
SHORTCUT = "Shortcut: {key}"


_catalogue_installed = False


def _install_catalogue() -> None:
    """Make the vocabulary's six-locale rows available, once, in apps that never install the shared ones."""
    global _catalogue_installed
    if not _catalogue_installed:
        from chisurf.emtk.shared_i18n import install_shared_translations

        install_shared_translations()
        _catalogue_installed = True


def action_caption(key: str, icon: str | None = None) -> str:
    """The drawn caption of action *key*: its icon, then its translated label (``"❓  Help"``)."""
    _install_catalogue()
    action = ACTIONS[key]
    return icon_label(action.icon if icon is None else icon, tr(action.label))


def help_close_caption() -> str:
    """The drawn close control of a help/guide window: the title-bar border glyph.

    Since emtk 9753aeb the :class:`~chisurf.emtk.help_guide.EmTkHelpWindow` closes via
    the dialog header's ``×`` (plus Escape); it no longer draws a ``"✕  Close"`` content
    button. Dialogs draw over everything else, so in a frame with the help window open
    the LAST ``×`` in the drawn texts is its close control.
    """
    return "×"


def action_tooltip(key: str, tooltip: str | None = None, shortcut: str | None = None) -> str:
    """The translated tooltip of action *key*: the canonical one, or *tooltip* where the action allows it.

    *tooltip* is already translated by the caller. *shortcut* appends ``Shortcut: <key>``.

    Raises
    ------
    ValueError
        *tooltip* was given for an action whose tooltip is the same in every window.
    """
    _install_catalogue()
    action = ACTIONS[key]
    if tooltip and action.fixed_tooltip:
        raise ValueError(f"the {key!r} tooltip is shared by every window and cannot be replaced")
    text = tooltip or tr(action.tooltip)
    if shortcut:
        text = f"{text} {tr(SHORTCUT).format(key=shortcut)}"
    return text


def shorten_middle(text: str, width: float) -> str:
    """*text* cut in the middle until it fits *width* pixels: file names of a run differ at the end."""
    if im.calc_text_size(text)[0] <= width + 0.5:
        return text
    for keep in range(len(text) - 1, 1, -1):
        tail = keep // 2
        short = f"{text[: keep - tail]}…{text[-tail:]}"
        if im.calc_text_size(short)[0] <= width + 0.5:
            return short
    return "…"


def action_button(
    key: str,
    *,
    tooltip: str | None = None,
    shortcut: str | None = None,
    id: str | None = None,
    size: tuple[float, float] | None = None,
    enabled: bool = True,
    role: str | None = None,
) -> bool:
    """Draw shared action *key* as its canonical button; True on the frame it is pressed.

    Parameters
    ----------
    key : str
        An :data:`ACTIONS` key (``"help"``, ``"guide"``, ``"save"`` …).
    tooltip : str, optional
        A translated, tool-specific tooltip for actions whose tooltip is not fixed.
    shortcut : str, optional
        The keyboard shortcut named at the end of the tooltip.
    id : str, optional
        The ImGui id suffix (default *key*); give one when the same action is drawn twice in a window.
    size : tuple of float, optional
        Explicit button size, as for ``im.button``.
    enabled : bool
        A disabled button is greyed and cannot be pressed.
    role : str, optional
        An emtk button role for this drawing (a Restart that is now the thing to press is
        ``"primary"``); default the action's own (:attr:`Action.role`).

    Returns
    -------
    bool
        Whether the button was pressed (never while disabled).
    """
    if ACTIONS[key].kind != "button":
        raise ValueError(f"{key!r} is a {ACTIONS[key].kind}, not a button")
    if not enabled:  # (begin_disabled(False) would re-enable inside a disabled parent)
        im.begin_disabled(True)
    pressed = im.button(
        f"{action_caption(key)}###{id or key}", size, role=role or ACTIONS[key].role
    )
    if not enabled:
        im.end_disabled()
    im.set_item_tooltip(action_tooltip(key, tooltip, shortcut))
    return pressed and enabled


def open_menu_below(name: str) -> None:
    """Open the menu *name* under the item drawn last, over everything else in the window.

    Draw it with ``im.begin_popup(name)`` and ``im.menu_item`` rows. ``im.open_popup`` is for a question
    that belongs in the page: its contents are laid out in place, and a bar one row high cuts them off.
    """
    left, top, _width, height = im.get_item_rect()
    im.get_current_context().open_context_popup(name, (left, top + height))


def sound_toggle(enabled: bool, *, available: bool = True, shortcut: str | None = None) -> bool:
    """Draw the shared Sound toggle; True on the frame it is clicked (the caller flips its own state).

    The icon shows the state (🔊 on, 🔇 off) and the button stays pressed while sound is on. Without an
    audio output (*available* False) it is greyed and says so: a switch that changes nothing must not look
    like one that works.
    """
    icon = ACTIONS["sound"].icon if enabled else SOUND_OFF_ICON
    if not available:
        im.begin_disabled(True)
    clicked, _ = im.toggle_button(f"{action_caption('sound', icon)}###sound", bool(enabled))
    if not available:
        im.end_disabled()
    im.set_item_tooltip(
        action_tooltip("sound", shortcut=shortcut) if available else tr(SOUND_UNAVAILABLE)
    )
    return clicked and available


def action_item(key: str, action: str, description: str | None = None) -> dict:
    """A declared ``button_row`` entry for shared action *key* calling model method *action*.

    The entry carries the canonical ``icon``, English ``label`` and ``description`` exactly as a
    ``*.view.json`` file must spell them (the guard compares the files against this).
    """
    entry = ACTIONS[key]
    if description and entry.fixed_tooltip:
        raise ValueError(f"the {key!r} tooltip is shared by every window and cannot be replaced")
    item = {
        "action": action,
        "label": entry.label,
        "icon": entry.icon,
        "description": description or entry.tooltip,
    }
    if entry.role:
        item["role"] = entry.role
    return item


def labelled(sections: Sequence[dict]) -> Iterator[dict]:
    """The field sections of a spec that carry a caption the form's grid aligns."""
    for section in sections:
        if section.get("type") in ("value", "choice") and section.get("label"):
            yield section
        yield from labelled(section.get("sections", []))


def _long_choice(section: dict) -> bool:
    """Whether a choice offers a sentence rather than a word: it then takes the rest of its line."""
    offered = section.get("labels") or section.get("options") or ()
    return any(len(str(text)) > 20 for text in offered)


def cap_widths(sections: Sequence[dict]) -> None:
    """Declare a width for number, text and choice fields that have none (paths stay as wide as the window)."""
    for section in sections:
        kind = section.get("type")
        if kind == "value" and not section.get("width") and not section.get("read_only"):
            if section.get("kind") in ("int", "float"):
                section["width"] = NUMBER_WIDTH
            elif section.get("kind") not in ("directory", "file"):
                section["width"] = TEXT_WIDTH
        elif (
            kind == "choice"
            and not section.get("width")
            and section.get("style") not in ("radio", "radio_list")
            and not _long_choice(section)
        ):
            section["width"] = CHOICE_WIDTH
        cap_widths(section.get("sections", []))


def _width_class(section: dict) -> str | None:
    kind = section.get("type")
    if kind == "value":
        if section.get("kind") in ("int", "float"):
            return "number"
        return "path" if section.get("kind") in ("directory", "file") else "text"
    if kind == "choice":
        return "choice"
    return None


def group_by_width(sections: list, toggles_join: bool = True) -> list:
    """Wrap each run of same-kind fields in an untitled panel, so each run is a grid of its own.

    A grid gives one width to a whole column, so a number field, a text field and a choice (each its own
    width) cannot sit in the same grid without all being the widest. A toggle takes no width of its own and
    joins the run it follows, so it stays indented under the fields' column like the others of its form
    (*toggles_join* false: a narrow panel keeps them at the left edge, where their caption has room).
    """
    sections = [
        dict(s, sections=group_by_width(s["sections"], toggles_join))
        if isinstance(s.get("sections"), list)
        else s
        for s in sections
    ]

    def width_class(section):
        if not toggles_join and section.get("type") in ("toggle", "toggle_row"):
            return "toggle"
        return _width_class(section)

    if len({c for c in map(width_class, sections) if c}) < 2:
        return sections
    out: list = []
    run: list = []
    run_class = None
    for section in sections + [None]:
        cls = width_class(section) if section else None
        joins = (
            toggles_join and section is not None and section.get("type") in ("toggle", "toggle_row")
        )
        if joins and run:
            run.append(section)
            continue
        if run and cls != run_class:
            out.append({"type": "panel", "title": "", "n_col": 1, "sections": run})
            run = []
        if cls:
            run.append(section)
            run_class = cls
        elif section:
            out.append(section)
    return out


def layout_spec(spec: dict) -> dict:
    """*spec* laid out as the tool windows are: capped widths, one grid per kind of field."""
    cap_widths(spec["sections"])
    spec["sections"] = group_by_width(spec["sections"])
    return spec


class LabelColumn:
    """One caption column for every field row of a window (needs a live emtk context to measure).

    The first :meth:`measure` takes the widest caption, and :meth:`pad` pads every field caption of a spec to
    it with trailing spaces (they measure as space), so the fields of separate grids start at the same x as
    the hand-drawn rows, which read :attr:`x` for theirs.
    """

    def __init__(self) -> None:
        self.text_w: float | None = None

    @property
    def ready(self) -> bool:
        return self.text_w is not None

    def measure(self, captions: Sequence[str]) -> None:
        # The column holds what is drawn: the translated captions, not their sources.
        self.text_w = max((im.calc_text_size(_shown(c))[0] for c in captions), default=0.0)

    @property
    def x(self) -> float:
        """Where the fields start, relative to the left edge: the widest caption and the gap the grid leaves.

        The gap is a full item spacing, as emtk's form grid leaves after its label column; with the inner
        spacing the hand-drawn rows started 4 px left of the grid fields they are meant to align with.
        """
        return (self.text_w or 0.0) + im.get_style().item_spacing[0]

    def pad(self, sections: Sequence[dict]) -> None:
        """Pad the field captions of *sections* to the column (idempotent)."""
        space = im.calc_text_size(" ")[0] or 1.0
        for section in labelled(sections):
            # The source stays the source (the form translates it, keeping the padding);
            # the padding is measured against the translation that is drawn.
            text = section["label"].rstrip()
            gap = (self.text_w or 0.0) - im.calc_text_size(_shown(text))[0]
            section["label"] = text + " " * max(int(gap // space), 0)
        self.text_w = max(
            [self.text_w or 0.0]
            + [im.calc_text_size(_shown(s["label"]))[0] for s in labelled(sections)]
        )


def path_line(path: Any, template: str = "{name}", empty: str = "") -> None:
    """Draw which file is used: its name, the whole path as tooltip; *empty* without a path.

    ``path_line(model.folder, tr("Burst run: {name}"), tr("Burst run: none picked"))``. A whole
    folder path wraps over several lines and hides the one part that tells two files apart.
    """
    if not path:
        if empty:
            im.text_wrapped(empty)
        return
    im.text_wrapped(template.format(name=short_address(path)))
    im.set_item_tooltip(str(path))


#: Caption column of hand-drawn fields: ``group -> (frame, widest this frame, widest last frame)``.
_CAPTION_COLUMNS: dict[str, tuple[int, float, float]] = {}


def captioned(draw: Callable[..., Any], label: str, *args: Any, group: str = "", **kwargs: Any):
    """Draw a hand-written field with its caption on the left, as the form specs do.

    ``captioned(im.combo, "Input format", index, options, group="splitter")`` instead of
    ``im.combo("Input format", index, options)``, which puts the caption on the right. The fields
    of one *group* start at the same x (the widest caption of the frame before). Tooltips set after
    the call belong to the field.
    """
    text = tr(label.split("##", 1)[0])
    frame = im.get_frame_count()
    seen, widest, column = _CAPTION_COLUMNS.get(group, (frame, 0.0, 0.0))
    if seen != frame:
        widest, column = 0.0, widest
    own = im.calc_text_size(text)[0]
    widest = max(widest, own)
    _CAPTION_COLUMNS[group] = (frame, widest, column)
    im.align_text_to_frame_padding()
    im.text_unformatted(text)
    im.same_line(0.0, max(column - own, 0.0) + im.get_style().item_spacing[0])
    im.set_next_item_width(max(60.0, im.get_content_region_avail()[0]))
    return draw(f"##{label}", *args, **kwargs)


def field_beside(draw: Callable[..., Any], label: str, *args: Any, width: float, **kwargs: Any):
    """:func:`captioned` for a tool bar: the field is *width* wide and stands behind the last item
    where the row has room for it, else on a new row."""
    text = tr(label.split("##", 1)[0])
    gap = im.get_style().item_spacing[0]
    im.same_line()
    if im.get_content_region_avail()[0] < im.calc_text_size(text)[0] + gap + width:
        im.new_line()
    im.align_text_to_frame_padding()
    im.text_unformatted(text)
    im.same_line()
    im.set_next_item_width(max(min(width, im.get_content_region_avail()[0]), 1.0))
    return draw(f"##{label}", *args, **kwargs)


def _shown(caption: str) -> str:
    """A field caption as the form draws it: its words translated, its padding kept."""
    text = str(caption)
    core = text.strip()
    if not core:
        return text
    return text[: len(text) - len(text.lstrip())] + tr(core) + text[len(text.rstrip()) :]


def button_width(label: str) -> float:
    """The width ``im.button(label)`` takes.

    ``im.button`` draws ``tr(label)``, so that is what is measured: measuring the English source let a row of
    longer translations ("Enregistrer les réglages" for "Save settings") run past the right edge of its dock.
    """
    shown = tr(str(label).split("##", 1)[0])
    return im.calc_text_size(shown)[0] + 2.0 * im.get_style().frame_padding[0]


def same_line_or_wrap(label: str) -> None:
    """Continue the current row for a button captioned *label*, or start a new row when it would not fit.

    An unwrapped ``im.same_line()`` pushes a trailing button past the right edge of a narrow dock,
    where it can be neither seen nor scrolled to.
    """
    im.same_line()
    if im.get_content_region_avail()[0] < button_width(label):
        im.new_line()


#: The margin of a plain window under a theme that gives windows none (:func:`window_margin`).
WINDOW_MARGIN = (6.0, 4.0)


def window_margin() -> tuple[float, float]:
    """The room between the edge of a plain window and its content, left and right, above and below:
    the theme's ``window_padding``, or :data:`WINDOW_MARGIN` where the theme has none."""
    side, top = im.get_style().window_padding
    return (float(side), float(top)) if side or top else WINDOW_MARGIN


def begin_with_margin(title: str, box: Any = None, flags: int = 0) -> bool:
    """``im.begin`` for a window that is no dock: its content keeps :func:`window_margin` from the
    frame, whatever the theme. Close it with ``im.end()`` as usual."""
    im.push_style_var("window_padding", window_margin())
    try:
        return (
            im.begin(title, box, flags=flags) if box is not None else im.begin(title, flags=flags)
        )
    finally:
        im.pop_style_var()


def strip_height() -> float:
    """The height of a window with one row of buttons: a hub's header, its bar with Back and Next."""
    return 2.0 * window_margin()[1] + im.get_frame_height()


def header_height(name: str, actions: list[str], text: str, width: float) -> float:
    """The height of a hub's header *width* wide: a row with the open tool's *name* and the buttons of
    *actions* (keys of :data:`ACTIONS`), and :func:`header_text` beside them, or below where there is
    no room for it."""
    gap, below = im.get_style().item_spacing
    room = width - 2.0 * window_margin()[0]
    before = im.calc_text_size(name)[0] + gap
    before += sum(button_width(action_caption(key)) + gap for key in actions)
    if not text or before + im.calc_text_size(text)[0] <= room:
        return strip_height()
    return strip_height() + below + im.calc_text_size(text, wrap_width=max(room, 1.0))[1]


def header_text(text: str, colour: Any = None) -> None:
    """What a hub's header says of the open tool: behind the buttons of the row, or wrapped below them."""
    im.same_line()
    if im.calc_text_size(text)[0] > im.get_content_region_avail()[0]:
        im.new_line()
    else:
        im.align_text_to_frame_padding()
    im.push_style_color(im.Col.TEXT, colour or im.get_style().color(im.Col.TEXT))
    im.text_wrapped(text)
    im.pop_style_color(1)


def tool_header(
    app: Any,
    *,
    example: Callable[[], object] | None = None,
    example_tip: str | None = None,
    enabled: bool = True,
    separator: bool = True,
) -> None:
    """The first row of a tool's window: Help, Guide and, with *example*, Load example.

    Every tool has them at the same place, before its input. A tool shown as a step of a workflow
    (``app.workflow_step``, set by the hub) draws nothing here: the workflow's header offers the
    step's help and guide, its rail the example.

    Parameters
    ----------
    app
        The tool's window. ``show_help()`` and ``start_guide()`` are called (else
        ``help_window.show()`` and ``tour.start()``), ``remember(name)`` gets the rectangles (else
        ``item_rects``) and ``track(name)`` the presses (else ``_used``,
        ``used`` or ``tour.notify_used``).
    example : callable, optional
        Loads the built-in example.
    example_tip : str, optional
        What the example is (already translated).
    enabled : bool
        Whether the example can be loaded now (not while a computation runs).
    separator : bool
        Draw the line that ends the header.
    """
    if getattr(app, "workflow_step", False):
        return
    remember = getattr(app, "remember", None)
    tour = getattr(app, "tour", None)
    track = (
        getattr(app, "track", None)
        or getattr(app, "_used", None)
        or getattr(app, "used", None)
        or getattr(tour, "notify_used", None)
    )
    show_help = (
        getattr(app, "show_help", None) or (getattr(app, "help_window", None) or app.help).show
    )
    start_guide = getattr(app, "start_guide", None) or getattr(tour, "start", None)

    def entry(
        key: str, name: str, call: Callable[[], object], tip: str | None = None, usable: bool = True
    ) -> None:
        pressed = action_button(key, id=name, tooltip=tip, enabled=usable)
        if callable(remember):
            remember(name)
        else:
            app.item_rects[name] = im.get_item_rect()
        if pressed:
            if callable(track):
                track(name)
            call()

    entry("help", "help", show_help)
    if callable(start_guide):
        same_line_or_wrap(action_caption("guide"))
        entry("guide", "guide", start_guide)
    if example is not None:
        same_line_or_wrap(action_caption("example"))

        def load() -> None:
            forget_workspace_input(app)
            example()
            example_in_use(app)

        entry("example", "load_example", load, example_tip, enabled)
    if separator:
        im.separator()


def plot_hint(text: str) -> None:
    """Write *text* (already translated) into the middle of the current plot: what an empty plot is for.

    Call it between ``implot.begin_plot`` and ``implot.end_plot``, after the axes are set up. A hint
    is not a data series: a legend entry has a colour mark and is cut at the plot's width.
    """
    x, y = implot.get_plot_pos()
    width, height = implot.get_plot_size()
    lines = [""]
    for word in str(text).split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and im.calc_text_size(longer)[0] > max(width - 24.0, 60.0):
            lines.append(word)
        else:
            lines[-1] = longer
    step = im.get_text_line_height_with_spacing()
    top = y + (height - step * len(lines)) / 2.0
    colour = implot.get_style_color_u32(implot.COL_INLAY_TEXT)
    draw = implot.get_plot_draw_list()
    for index, line in enumerate(lines):
        left = x + (width - im.calc_text_size(line)[0]) / 2.0
        draw.add_text((left, top + index * step), colour, line)


def _workspace_inputs(app: Any) -> list[Any]:
    """The Input sections of *app*: itself, its model, and what either of them holds by name."""
    sections: list[Any] = []
    for owner in (app, getattr(app, "model", None)):
        if not hasattr(owner, "__dict__"):
            continue
        sections.append(owner)
        for value in vars(owner).values():  # a tool with several inputs keeps them by name
            for held in value.values() if isinstance(value, dict) else [value]:
                # the model alone, or (model, spec, form)
                sections.append(held[0] if isinstance(held, tuple) and held else held)
    return [s for s in sections if s is not None and getattr(s, "workspace_input_plugin", "")]


def forget_workspace_input(app: Any) -> None:
    """The Input section no longer names a dataset as used: the tool works on something else now."""
    for section in _workspace_inputs(app):
        section.workspace_input_example_used = False
        if section.workspace_input_status:
            section.workspace_input_status = ""
            section.workspace_input_selection = []


def example_in_use(app: Any) -> None:
    """The Input section says that the tool works on its example, until data of the workspace is used."""
    for section in _workspace_inputs(app):
        section.workspace_input_example_used = True


def explain_greyed(spec: dict, model: Any) -> str:
    """Give each greyed button of *spec* its reason as tooltip; returns the first button's reason.

    ``model.disabled_reason(action)`` says what an action still needs, as an instruction ("Press Run
    first."), or ``""`` when it can be used. Call it before the form is drawn, every frame.

    Parameters
    ----------
    spec : dict
        A section, panel or form of a view spec; the ``description`` of its buttons is replaced
        while they are greyed.
    model : object
        The form's model, with ``disabled_reason(name) -> str``.

    Returns
    -------
    str
        The translated reason of the first button (a tool's main action), for the status line of an
        empty window; ``""`` when it can be pressed.
    """
    first = None
    stack = [spec]
    while stack:
        section = stack.pop()
        stack.extend(reversed(section.get("sections") or []))
        for button in section.get("buttons") or []:
            reason = model.disabled_reason(str(button.get("action", "")))
            usual = button.setdefault("usual_description", button.get("description", ""))
            button["description"] = tr(reason) if reason else usual
            first = reason if first is None else first
    return tr(first) if first else ""


def row_roles(buttons: Sequence[dict]) -> list[str | None]:
    """The button role of each entry of a row: its declared ``role``, else the vocabulary's.

    A declared ``role`` wins (``"default"`` keeps a button neutral). Undeclared entries take
    :func:`verb_role` of their ``label``; of those, only the first ``primary`` candidate is
    primary, and none when the row already declares one -- one main action per row.
    """
    declared = [button.get("role") for button in buttons]
    has_primary = "primary" in declared
    roles: list[str | None] = []
    for button, role in zip(buttons, declared):
        if role is None:
            role = verb_role(button.get("label", ""))
            if role == "primary":
                if has_primary:
                    role = None
                has_primary = True
        roles.append(None if role == "default" else role)
    return roles


def button_row(
    buttons: Sequence[dict],
    width: float | None = None,
    remember: Callable[[str], None] | None = None,
) -> str | None:
    """Draw actions in one row that wraps at *width* (default: the room left); the key of the one pressed.

    Each button is a dict: ``label``, ``key`` (what is returned and remembered; defaults to the label),
    ``tip``, ``enabled`` (default True; a disabled button is greyed and cannot be pressed), ``role``
    (an emtk button role; default: the vocabulary's :func:`verb_role` of the caption, the first
    ``primary`` candidate of the row only) and ``keys`` (more names to remember it under).
    """
    width = float(im.get_content_region_avail()[0] if width is None else width)
    spacing = im.get_style().item_spacing[0]
    pressed = None
    used = 0.0
    roles = row_roles(buttons)
    for i, button in enumerate(buttons):
        key = button.get("key", button["label"])
        # Measured and drawn translated, with the key as the id ("###"): the id no longer comes
        # from the caption, so two buttons whose captions translate alike stay two buttons, and
        # the row wraps at the width of the text that is drawn.
        text, _sep, ident = str(button["label"]).partition("##")
        label = f"{_shown(text)}###{ident.lstrip('#') or key}"
        w = button_width(label)
        if i and used + spacing + w <= width:
            im.same_line()
            used += spacing + w
        else:
            used = w
        enabled = button.get("enabled", True)
        if not enabled:  # (begin_disabled(False) would re-enable inside a disabled parent)
            im.begin_disabled(True)
        # a declared "default" is said to emtk: without a role the verb's colour would come back
        role = "default" if button.get("role") == "default" else roles[i]
        if im.button(label, role=role) and enabled:
            pressed = key
        if not enabled:
            im.end_disabled()
        if button.get("tip"):
            im.set_item_tooltip(button["tip"])
        if remember is not None:
            for name in (key, *button.get("keys", ())):
                remember(name)
    return pressed


__all__ = [
    "explain_greyed",
    "ACTIONS",
    "Action",
    "DANGER_VERBS",
    "NEUTRAL_CAPTIONS",
    "PRIMARY_VERBS",
    "CHOICE_WIDTH",
    "caption_verb",
    "row_roles",
    "verb_role",
    "ICON_GAP",
    "LabelColumn",
    "NUMBER_WIDTH",
    "TEXT_WIDTH",
    "action_button",
    "action_caption",
    "action_item",
    "action_tooltip",
    "button_row",
    "same_line_or_wrap",
    "button_width",
    "cap_widths",
    "field_beside",
    "group_by_width",
    "header_height",
    "header_text",
    "icon_label",
    "labelled",
    "open_menu_below",
    "layout_spec",
    "sound_toggle",
    "strip_height",
    "tool_header",
    "window_margin",
]
