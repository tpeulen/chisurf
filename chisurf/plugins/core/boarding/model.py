"""GUI-free state of the onboarding wizard drawn by :mod:`.app`.

Seven steps in a navigation list with a check mark for each completed step, a Back / Next bar and a Finish button
on the last step; ``boarding.view.json`` holds one panel per step. The model holds the settings-folder actions (create
missing files, restore defaults) and what completes a step; every file is read and written through :mod:`.utils`.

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

logger = logging.getLogger(__name__)


#: The steps in their order; the panel of a step in ``boarding.view.json`` has its id as name.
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


_WELCOME_HTML = """
<h3>Welcome to ChiSurf</h3>
<p>This wizard helps you get ChiSurf ready for your data and workflows. It focuses
on the user settings folder (<code>~/.chisurf</code>) and a few key configuration
files.</p>
<p>What you can do here:</p>
<ol>
<li>Check whether your settings files exist and look sane.</li>
<li>Create or restore defaults if something is missing or broken.</li>
<li>Configure TTTR detector setups and (optionally) FCS channel presets.</li>
</ol>
<p>You can run this wizard any time from the Plugin Manager.</p>
"""

_FINISH_HTML = """
<h3>You are ready to start working</h3>
<p>Recommended next steps:</p>
<ol>
<li>Open Settings and verify paths/options (working directory, plugins, GUI preferences).</li>
<li>For TTTR data: define detector setups (PIE/windows) once per hardware configuration.</li>
<li>For burst-wise FCS: define at least one FCS channel preset.</li>
<li>Use Help to browse experiment-specific guides and built-in documentation.</li>
</ol>
<p>You can close this wizard now; it does not need to stay open.</p>
"""

_REPAIR_INTRO_HTML = """
<p>Use this page if ChiSurf reports missing settings, or to reset to a known-good
baseline. <b>Create missing files</b> only writes files that do not exist yet;
<b>Restore defaults</b> replaces your current user settings files with packaged
defaults.</p>
"""

#: Prompt kinds of :attr:`BoardingModel.confirm`.
RESTORE = "restore"


class BoardingModel(Stepper):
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
        self.host = host
        #: The outcome of the last create or restore action and whether it worked.
        self.repair_message = ""
        self.repair_ok = True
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

    # ------------------------------------------------------------ completion
    @property
    def settings_ok(self) -> bool:
        """Whether the user settings folder exists; the main settings file is optional overrides."""
        return utils.settings_paths()["user_settings_dir"].exists()

    @property
    def has_detector_setups(self) -> bool:
        """Whether any detector setup is stored."""
        return bool(utils.detector_setups_summary().get("count"))

    @property
    def has_fcs_setups(self) -> bool:
        """Whether any FCS channel setup is stored."""
        return bool(utils.fcs_setups_summary().get("count"))

    # ------------------------------------------------------- texts of the steps
    def welcome_html(self) -> str:
        """The introduction of the first step."""
        return _WELCOME_HTML

    def finish_html(self) -> str:
        """The next steps, on the last page."""
        return _FINISH_HTML

    # ------------------------------------------------------- settings folder
    def repair_intro_html(self) -> str:
        """What the Fix / Initialize step is for."""
        return _REPAIR_INTRO_HTML

    def open_settings_dir(self) -> None:
        """Open the user settings folder in the file manager."""
        utils.open_in_file_manager(utils.settings_paths()["user_settings_dir"])

    def create_missing(self) -> None:
        """Create the missing settings files; existing ones stay."""
        self._set_repair_status(*utils.copy_defaults(overwrite=False))

    def overwrite_defaults(self) -> None:
        """Replace the user's settings files by the packaged defaults."""
        self._set_repair_status(*utils.copy_defaults(overwrite=True))

    def _set_repair_status(self, ok: bool, msg: str) -> None:
        self.repair_message, self.repair_ok = str(msg), bool(ok)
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
