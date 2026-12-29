"""GUI-free state of the onboarding wizard drawn by :mod:`.app`.

``boarding.view.json`` declares the wizard as an AutoForm ``wizard`` section: seven steps in a
navigation list with a check mark for each completed step, a Back / Next bar and a Finish button
on the last step. This model is that stepper without a toolkit. It extends :class:`~.view_model.BoardingViewModel`, which
already holds the texts, the settings-folder actions (create missing files, restore defaults)
and the completion booleans; every file is read and written through
:mod:`.utils`.

On top of the view model:

* the actions that open another window (settings editor, Help, Plugin Manager) go through a
  ``host`` callable the embedding application supplies, and say where to find the window when
  there is none;
* *Restore defaults* asks before it replaces the user's settings;
* the completion of a step is computed when something may have changed and kept, so drawing a
  frame never queries the metadata store.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from chisurf.plugins.emtk_wizard import Step, Stepper

from . import utils
from .view_model import BoardingViewModel

logger = logging.getLogger(__name__)


#: The steps, in the order and with the titles and subtitles of ``boarding.view.json``.
STEPS: tuple[Step, ...] = (
    Step("welcome", "Welcome", "A quick guided setup for a new ChiSurf installation."),
    Step(
        "settings",
        "Settings",
        "Review your user settings files; open the editor when needed.",
        "settings_ok",
    ),
    Step(
        "fix",
        "Fix / Initialize",
        "Create missing settings files or restore packaged defaults.",
    ),
    Step(
        "dependencies",
        "Dependencies",
        "Check optional Python packages used by specific features.",
    ),
    Step(
        "detector",
        "Detector setup",
        "Configure PIE / channel windows for TTTR workflows.",
        "has_detector_setups",
    ),
    Step(
        "fcs",
        "FCS channels",
        "Define which channels/pairs to correlate for FCS workflows.",
        "has_fcs_setups",
    ),
    Step("finish", "Finish", "You are ready to start working.", optional=True),
)

#: What the buttons that open another window say when the embedding application has no host.
_WHERE = {
    "settings_editor": "Open the settings editor from the Settings entry of the ChiSurf main window.",
    "help": "Open Help from the Help menu of the ChiSurf main window.",
    "plugin_manager": "Open the Plugin Manager from the Help or Plugins menu of the ChiSurf main window.",
}

#: Prompt kinds of :attr:`BoardingModel.confirm`.
RESTORE = "restore"


class BoardingModel(Stepper, BoardingViewModel):
    """The onboarding wizard: current step, completion, confirmation and the host hook.

    Parameters
    ----------
    host : callable, optional
        ``host(kind) -> bool`` with ``kind`` one of ``"settings_editor"``, ``"help"``,
        ``"plugin_manager"``: opens that window of the embedding application and returns
        whether it did. Without one the action only says where the window is.
    """

    STEPS = STEPS

    def __init__(self, host: Callable[[str], bool] | None = None) -> None:
        super().__init__()
        self.host = host
        #: The open confirmation (``""`` or :data:`RESTORE`).
        self.confirm = ""
        #: A line under the navigation bar, e.g. what an unavailable window action says.
        self.notice = ""
        self._status_rows: list[dict] = []
        self._deps_rows: list[dict] = []
        self.init_steps()
        self.reload_tables()

    # ------------------------------------------------------------------ steps
    @property
    def steps(self) -> tuple[Step, ...]:
        """The steps of the wizard."""
        return STEPS

    def on_step(self, index: int) -> None:
        """A page was entered: what the last one said is over."""
        self.notice = ""

    def finish(self) -> None:
        """Finish: only on the last step; asks the application to close the wizard."""
        super().finish()
        if self.finished:
            self.notify("finish")

    def enabled(self, action: str) -> bool:
        """Whether the button *action* may be pressed now (the form greys it otherwise)."""
        if action == "go_back":
            return not self.is_first
        return True

    # ------------------------------------------------------------------ tables
    def reload_tables(self) -> None:
        """Read the settings-status and dependency tables again (the Refresh buttons)."""
        self._status_rows = utils.status_cells()
        self._deps_rows = utils.deps_cells()

    def status_rows(self) -> list[dict]:
        """Rows of the settings-status table: ``item``, ``status``, ``detail``."""
        return self._status_rows

    def deps_rows(self) -> list[dict]:
        """Rows of the optional-dependency table: ``module``, ``status``, ``purpose``."""
        return self._deps_rows

    def refresh(self) -> None:
        """Refresh button: re-check settings files, dependencies and the step marks."""
        self.reload_tables()
        self.refresh_completion()
        super().refresh()

    def _set_repair_status(self, ok: bool, msg: str) -> None:
        super()._set_repair_status(ok, msg)
        self.reload_tables()
        self.refresh_completion()

    # ------------------------------------------------------------ confirmation
    def restore_question(self) -> str:
        """The text of the confirmation Restore defaults asks."""
        return (
            "Replace your current settings files in the user settings folder with the packaged "
            "defaults? Settings you changed there are lost."
        )

    def request_restore(self) -> None:
        """Restore defaults: ask first, because it replaces the user's settings files."""
        self.confirm = RESTORE

    def confirm_yes(self) -> None:
        """Carry out the open confirmation."""
        kind, self.confirm = self.confirm, ""
        if kind == RESTORE:
            self.overwrite_defaults()

    def confirm_no(self) -> None:
        """Decline the open confirmation: nothing changes."""
        self.confirm = ""

    # ------------------------------------------------------- other windows
    def _open(self, kind: str) -> None:
        opened = False
        if callable(self.host):
            try:
                opened = bool(self.host(kind))
            except Exception:
                logger.warning("boarding: host could not open %s", kind, exc_info=True)
        self.notice = "" if opened else _WHERE[kind]

    def open_settings_editor(self) -> None:
        """Open the settings editor through the host, or say where it is."""
        self._open("settings_editor")

    def open_help(self) -> None:
        """Open the help browser through the host, or say where it is."""
        self._open("help")

    def open_plugin_manager(self) -> None:
        """Open the Plugin Manager through the host, or say where it is."""
        self._open("plugin_manager")

    # ------------------------------------------------------------ persistence
    export_settings = Stepper.export_step
    restore_settings = Stepper.restore_step


__all__ = ["BoardingModel", "Step", "STEPS", "RESTORE"]
