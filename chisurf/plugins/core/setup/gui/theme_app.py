"""Settings ▸ Theme: every theme as a card drawn in it; a click gives it to the whole window (emtk, Qt-free).

The form is ``theme.view.json`` drawn by :func:`emtk.view_form.draw_sections` over
:class:`~.theme_model.ThemeSettingsModel`. Only the cards are drawn here, by
:func:`emtk.theme_preview.theme_card`: controls in another theme are what a spec cannot express.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from emtk import im
from emtk.app import ImApp
from emtk.i18n import tr
from emtk.theme_preview import CARD_SIZE, card_size, theme_card
from emtk.view_form import FormState, draw_sections

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow
from chisurf.plugins.emtk_layout import tool_header, window_size

from .theme_model import ThemeSettingsModel

HERE = Path(__file__).parent
VIEW_JSON = HERE / "theme.view.json"

#: Room between two cards, for the frame of the chosen one.
CARD_GAP = 8.0
#: The widest a card gets, in widths of :data:`emtk.theme_preview.CARD_SIZE`.
CARD_STRETCH = 1.35


def card_grid(width: float, count: int) -> tuple[int, float]:
    """``(columns, card width)`` of *count* cards in *width*: as many as fit, then stretched to fill it."""
    base = CARD_SIZE[0]
    columns = max(1, min(count, int((width + CARD_GAP) // (base + CARD_GAP))))
    return columns, min(base * CARD_STRETCH, (width - (columns - 1) * CARD_GAP) / columns)


class ThemeSettingsApp(ImApp):
    """The Theme page of the Settings tool."""

    def __init__(self, model: ThemeSettingsModel | None = None) -> None:
        self.model = model or ThemeSettingsModel()
        self.spec = json.loads(VIEW_JSON.read_text(encoding="utf-8"))
        self.window_size = window_size(self.spec, (900, 620))
        self.form = FormState()
        self.form.custom["theme_cards"] = self._draw_cards
        self.item_rects: dict[str, tuple] = {}
        self.help_window = EmTkHelpWindow(
            title="Theme — Help", resource=HERE / "theme_help.md", owner=self
        )
        self.tour = EmTkGuidedTour(
            steps=HERE / "theme_guide.json",
            owner=self,
            wait_for_controls=True,
            get_target_rect=lambda key: self.item_rects.get(key) or self.form.rects.get(key),
        )
        self.form.on_used = self.tour.notify_used
        super().__init__(self.render)

    @property
    def open_destination(self) -> str:
        """The settings page a button of this one leads to; the Settings window opens it and clears it."""
        return self.model.destination

    @open_destination.setter
    def open_destination(self, key: str) -> None:
        self.model.destination = str(key)

    def render(self) -> None:
        """One frame: Help / Guide, the form, the help window and the tour."""
        vp = im.get_main_viewport()
        self.form.rects.clear()
        im.set_next_window_pos((0, 0), im.Cond.ALWAYS)
        im.set_next_window_size(vp.size, im.Cond.ALWAYS)
        if im.begin("Theme##theme_settings", flags=im.WindowFlags.NO_RESIZE):
            tool_header(self, separator=False)
            avail_w, avail_h = im.get_content_region_avail()
            im.begin_child("##theme_body", (float(avail_w), max(60.0, float(avail_h))))
            draw_sections(self.spec["sections"], self.model, self.form, titles=True)
            self.item_rects["theme_body"] = im.end_child()
        im.end()
        box = (*vp.pos, *vp.size)
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    def _draw_cards(
        self, section: dict, model: ThemeSettingsModel, state: FormState, width: float
    ) -> None:
        """The ``theme_cards`` section: one card per theme, the chosen one framed."""
        entries = model.entries()
        columns, card = card_grid(float(width) - 2.0 * CARD_GAP, len(entries))
        height = card_size()[1]
        current, chosen = model.current, ""
        im.dummy(1.0, CARD_GAP * 0.5)
        left, top = im.get_cursor_screen_pos()
        for index, entry in enumerate(entries):
            row, column = divmod(index, columns)
            im.set_cursor_screen_pos(
                (
                    left + CARD_GAP + column * (card + CARD_GAP),
                    top + row * (height + CARD_GAP),
                )
            )
            if theme_card(
                f"{entry.label}##theme_{entry.name}",
                entry.look,
                (card, height),
                selected=entry.name == current,
            ):
                chosen = entry.name
            rect = tuple(im.get_item_rect())
            state.rects[f"theme.{entry.name}"] = self.item_rects[f"theme.{entry.name}"] = rect
            im.set_item_tooltip(self._tooltip(entry, current))
        im.set_cursor_screen_pos(
            (left, top + math.ceil(len(entries) / columns) * (height + CARD_GAP))
        )
        # After the last card: the theme changes between two frames' worth of cards, never within one.
        if chosen:
            model.choose(chosen)
            self.tour.notify_used(f"theme.{chosen}")
            self.request_frame()

    @staticmethod
    def _tooltip(entry, current: str) -> str:
        """What a click on the card does, or that this is the theme in use."""
        text = (
            tr("{theme} is in use.")
            if entry.name == current
            else tr("Draw every window in {theme} and keep it for the next start.")
        ).format(theme=entry.label)
        return text + " " + tr("From your own style sheet.") if entry.own else text

    # -- persistence ------------------------------------------------------------------- #
    def export_settings(self) -> dict:
        """Which sections are folded (the theme itself lives in the settings file)."""
        return {"folds": dict(self.form.folds)}

    def restore_settings(self, settings: dict) -> None:
        """Restore :meth:`export_settings`."""
        folds = settings.get("folds", {}) if isinstance(settings, dict) else {}
        if isinstance(folds, dict):
            self.form.folds.update({str(k): bool(v) for k, v in folds.items()})

    def close(self) -> None:
        """Nothing to release."""


def make_app() -> ThemeSettingsApp:
    """Build the Theme page (the Settings hub's ``theme`` destination)."""
    return ThemeSettingsApp()


__all__ = ["ThemeSettingsApp", "make_app"]
