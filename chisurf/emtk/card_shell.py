"""The window shell several tool windows share: toolbar, status line, in-app dialogs, help window and guided tour.

A card (FPS JSON editor, FRET docking, pair selection, QuEst) is an ``ImApp`` that is a tool window of its own. Each
one needs the same few things, so they live here once: a file chooser dialog (:class:`emtk.file_dialog.FileDialog`
in an :class:`emtk.dialog_window.DialogWindow`), a yes/no question, a text prompt, a message, the Help window and the
guided tour wired to the controls the card remembers in :attr:`item_rects`, and the host's drop verb.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from emtk import im
from emtk import style as _style
from emtk.app import ImApp
from emtk.dialog_window import DialogWindow
from emtk.docking import DockManager, Region
from emtk.file_dialog import FileDialog
from emtk.i18n import tr

from chisurf.emtk.help_guide import EmTkGuidedTour, EmTkHelpWindow, TourTarget
from chisurf.plugins.emtk_layout import action_caption, action_tooltip, button_row


class Rows(list):
    """A table source: a list with a ``revision`` the table reads to notice that a rebuilt list changed."""

    revision = 0


class CardShell(TourTarget, ImApp):
    """Base of a card (a tool window built on this shell).

    Parameters
    ----------
    title : str
        Window caption (also the title of its Help window).
    folder : pathlib.Path
        Where ``help.md`` and ``guide.json`` live.
    key : str
        Distinguishes the card's dock window and dialogs from another card's.
    """

    def __init__(self, title: str, folder: Path, key: str) -> None:
        self.title = title
        self.folder = Path(folder)
        self.card_key = key  # not `key`: that name is the host's keyboard entry point (ImApp.key)
        self.item_rects: dict[str, tuple[float, float, float, float]] = {}
        self.status = ""
        self.status_error = False
        self.dialog: FileDialog | None = None
        self.dialog_window = DialogWindow("Choose a file", size=(640.0, 420.0), key=f"{key}-file")
        self._on_pick: Callable[[str], Any] | None = None
        self._on_cancel: Callable[[], Any] | None = None
        #: The open question / message / prompt, or None: ``{"kind", "title", "text", ...}``.
        self.modal: dict | None = None
        self.modal_window = DialogWindow("Question", size=(460.0, 190.0), key=f"{key}-modal")
        #: Database pickers (:class:`chisurf.emtk.dataset_picker.DatasetPicker`) the card opened; drawn over it.
        self.pickers: list = []
        self.docks = self.build_docks()
        self.native_layouts = {"main": self.docks}
        self.help_window = EmTkHelpWindow(
            title=f"{title} — Help",
            resource=self.folder / "help.md",
            owner=self,
            on_start_guide=self.start_guide,
            size=(680.0, 500.0),
        )
        self.tour = EmTkGuidedTour(
            steps=self.folder / "guide.json",
            get_target_rect=lambda k: self.item_rects.get(k),
            owner=self,
            wait_for_controls=True,
        )
        super().__init__(gui=self.render, continuous=False)

    def build_docks(self) -> DockManager:
        """The card's windows: one by default; a card with an input and a results side overrides this."""
        docks = DockManager(Region("main"))
        docks.add_window("main", self.title, self._draw_main, dock="main", closable=False)
        return docks

    # ── messages ──────────────────────────────────────────────────────────

    def say(self, text: str, error: bool = False) -> None:
        """The status line: what the last action did, or why it did not."""
        self.status, self.status_error = text, error
        self.request_frame()

    def used(self, name: str) -> None:
        """Tell the guided tour that the control *name* was used."""
        self.tour.notify_used(name)

    def start_guide(self) -> None:
        self.tour.start()

    def show_help(self) -> None:
        self.help_window.show()

    # ── dialogs ───────────────────────────────────────────────────────────

    def choose_file(
        self,
        dialog: FileDialog,
        on_pick: Callable[[str], Any],
        on_cancel: Callable[[], Any] | None = None,
    ) -> None:
        """Open *dialog* over the card; ``on_pick(path)`` gets the choice."""
        self.dialog, self._on_pick, self._on_cancel = dialog, on_pick, on_cancel
        self.dialog_window.title = dialog.title
        self.dialog_window.show()
        self.request_frame()

    def open_file(
        self,
        title: str,
        filters: str,
        on_pick: Callable[[str], Any],
        current: str = "",
        folder: bool = False,
    ) -> None:
        """Ask for an existing file (or folder), starting where *current* is."""
        start = (
            current if folder and os.path.isdir(current or "") else os.path.dirname(current or "")
        )
        self.choose_file(
            FileDialog(
                title, mode="folder" if folder else "open", filters=filters, directory=start or None
            ),
            on_pick,
        )

    def save_file(
        self,
        title: str,
        filters: str,
        on_pick: Callable[[str], Any],
        filename: str = "",
        directory: str = "",
    ) -> None:
        """Ask where to write (an existing file is only replaced after the dialog's own question)."""
        self.choose_file(
            FileDialog(
                title, mode="save", filters=filters, directory=directory or None, filename=filename
            ),
            on_pick,
        )

    def ask(
        self, title: str, text: str, on_yes: Callable[[], Any], yes: str = "Yes", no: str = "No"
    ) -> None:
        """A question with a default of *no*: nothing happens unless the user presses *yes*."""
        self.modal = {
            "kind": "ask",
            "title": title,
            "text": text,
            "yes": yes,
            "no": no,
            "on_yes": on_yes,
        }
        self.modal_window.title = title
        self.modal_window.show()
        self.request_frame()

    def notify(self, title: str, text: str) -> None:
        """A message the user closes."""
        self.modal = {"kind": "notify", "title": title, "text": text}
        self.modal_window.title = title
        self.modal_window.show()
        self.request_frame()

    def prompt(
        self, title: str, label: str, on_ok: Callable[[str], Any], initial: str = ""
    ) -> None:
        """A one-line text prompt; OK hands over the stripped text (an empty one is refused)."""
        self.modal = {
            "kind": "prompt",
            "title": title,
            "text": label,
            "value": initial,
            "on_ok": on_ok,
        }
        self.modal_window.title = title
        self.modal_window.show()
        self.request_frame()

    def open_database(
        self, kinds: Sequence[str], on_paths: Callable[[list[Path]], Any], client: Any = None
    ) -> Any:
        """Open the MMFDB dataset picker over the card, filtered to *kinds*; ``on_paths`` gets the local files.

        *client* is the database client (the session's own when None); a tool that hosts the card in a test passes a stub.
        """
        from chisurf.emtk.dataset_picker import DatasetPicker

        picker = DatasetPicker(client=client, kinds=list(kinds), on_paths=on_paths)
        self.pickers = [picker]
        picker.open()
        self.request_frame()
        return picker

    @property
    def blocked(self) -> bool:
        """Whether a dialog is over the card (the card behind it takes no input)."""
        return (
            self.dialog is not None
            or self.modal is not None
            or any(p.is_open for p in self.pickers)
        )

    # ── host ──────────────────────────────────────────────────────────────

    def on_files_dropped(self, paths: Sequence[str]) -> bool:
        """The host's drop verb: see :meth:`take_drop`. Always True, the status line has the answer."""
        if not self.blocked:
            self.take_drop([str(p) for p in paths])
        self.request_frame()
        return True

    def take_drop(self, paths: list[str]) -> bool:  # pragma: no cover - overridden
        return False

    # ── frame ─────────────────────────────────────────────────────────────

    def render(self) -> None:
        self.before_frame()
        vp = im.get_main_viewport()
        box = (*vp.pos, *vp.size)
        im.begin_disabled(self.blocked)
        top = float(self.toolbar_height())
        if top > 0:
            # A fixed strip above the windows (toolbar, status): the windows below can be rearranged by the user.
            im.set_next_window_pos((box[0], box[1]), im.Cond.ALWAYS)
            im.set_next_window_size((box[2], top), im.Cond.ALWAYS)
            if im.begin(
                f"##{self.card_key}-toolbar",
                flags=im.WindowFlags.NO_TITLE_BAR | im.WindowFlags.NO_RESIZE,
            ):
                im.set_cursor_pos((box[0] + 6.0, box[1] + 4.0))  # the dock windows' content padding
                im.indent(6.0)
                self.draw_toolbar((box[0], box[1], box[2], top))
                im.unindent(6.0)
            im.end()
        self.docks.draw((box[0], box[1] + top, box[2], max(box[3] - top, 1.0)))
        im.end_disabled()
        if self.dialog is not None:
            self._draw_file_dialog(box)
        if self.modal is not None:
            self._draw_modal(box)
        for picker in self.pickers:
            picker.render(box)
        self.pickers = [p for p in self.pickers if p.is_open]
        self.help_window.draw(box)
        self.tour.draw(*vp.size)

    def before_frame(self) -> None:
        """Called at the top of every frame (collect finished work)."""

    def toolbar_height(self) -> float:
        """Height of a fixed strip above the dock windows (0: none); a card with movable views draws its toolbar there."""
        return 0.0

    def draw_toolbar(self, box) -> None:  # pragma: no cover - drawn only when toolbar_height() > 0
        """The fixed strip above the windows."""

    def _draw_main(self, box) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def _draw_file_dialog(self, box) -> None:
        dialog = self.dialog
        if dialog is None:
            return
        pressed = self.dialog_window.begin(box)
        result = dialog.draw()
        self.dialog_window.end()
        if result:
            pick, self.dialog = self._on_pick, None
            if pick is not None:
                pick(result[0])
        elif result is False or pressed == "close":
            cancel, self.dialog = self._on_cancel, None
            if cancel is not None:
                cancel()

    def _draw_modal(self, box) -> None:
        modal = self.modal
        if modal is None:
            return
        pressed = self.modal_window.begin(box)
        im.text_wrapped(modal["text"])
        done = None
        entered = False
        if modal["kind"] == "prompt":
            im.set_next_item_width(-1)
            if not modal.get("focused"):  # typed into at once, as Qt's input dialog is
                im.set_keyboard_focus_here()
                modal["focused"] = True
            entered, value = im.input_text(
                f"##{self.card_key}-prompt",
                modal["value"],
                flags=im.InputTextFlags.ENTER_RETURNS_TRUE,
            )
            modal["value"] = value
            self.remember("prompt", im.get_item_rect())
            im.set_item_tooltip(tr("The name; press OK or Enter."))
            if modal.get("error"):
                im.text_wrapped(modal["error"])
        im.new_line()
        buttons = {
            "ask": [
                {"label": modal.get("yes", "Yes"), "key": "yes", "tip": "Do it."},
                {"label": modal.get("no", "No"), "key": "no", "tip": "Leave everything as it is."},
            ],
            "notify": [{"label": "OK", "key": "no", "tip": "Close this message."}],
            "prompt": [
                {"label": "OK", "key": "yes", "tip": "Accept the name."},
                {
                    "label": action_caption("cancel"),
                    "key": "no",
                    "tip": action_tooltip("cancel", "Close without adding anything."),
                },
            ],
        }[modal["kind"]]
        choice = button_row(buttons, remember=lambda name: self.remember(f"modal_{name}"))
        self.modal_window.end()
        if modal["kind"] == "prompt" and entered:
            choice = "yes"
        if pressed == "close":
            choice = "no"
        if choice == "yes":
            if modal["kind"] == "prompt":
                value = modal["value"].strip()
                if not value:
                    modal["error"] = "Enter a name first."
                    return
                done = lambda: modal["on_ok"](value)  # noqa: E731
            else:
                done = modal["on_yes"]
        if choice is not None:
            self.modal = None
            if done is not None:
                done()

    # ── helpers for the cards ─────────────────────────────────────────────

    def toolbar(self, buttons: Sequence[dict]) -> str | None:
        """A row of buttons that wraps; the key of the one pressed (remembered for the tour)."""
        return button_row(buttons, remember=self.remember)

    def tab_row(self, tabs: Sequence[str], current: str, tips: dict[str, str]) -> str | None:
        """The result tabs as a row of buttons that wraps; the tab pressed (each remembered as ``tab_<name>``).

        A tab drawn after its neighbour on one line ran off the right edge of a narrow dock (the *Project JSON*
        tab of QuEst could not be reached at 800 x 600); the row wraps onto a second line instead.
        """
        from emtk.im_core import Col

        selected = im.get_style().color(Col.TAB_SELECTED)
        pressed = button_row(
            [
                {
                    "label": tab,
                    "key": f"tab_{tab}",
                    "tip": tips.get(tab, ""),
                    **({"colours": (selected, selected, selected)} if tab == current else {}),
                }
                for tab in tabs
            ],
            remember=self.remember,
        )
        if pressed is None:
            return None
        self.used(str(pressed))
        return str(pressed)[len("tab_") :]

    def help_buttons(self) -> list[dict]:
        return [
            {"label": action_caption("guide"), "key": "guide", "tip": action_tooltip("guide")},
            {"label": action_caption("help"), "key": "help", "tip": action_tooltip("help")},
        ]

    def status_line(self) -> None:
        """The status line under the card's content: red when it reports a failure."""
        if not self.status:
            return
        if self.status_error:
            from emtk.im_core import Col

            im.push_style_color(Col.TEXT, _style.TEXT_DANGER)
        im.text_wrapped(self.status)
        if self.status_error:
            im.pop_style_color(1)
        self.remember("status")

    def animating(self) -> bool:
        return super().animating()

    def close(self) -> None:
        """Release what the card holds (subclasses stop their workers first)."""
