"""The Record tool's *Detector setup* window: the detector-setup editor on the setup the run reads.

The editor is ChiSurf's own (:class:`chisurf.emtk.channel_definition.ChannelDefinitionWidget`,
the one the micro-time histogram and the Settings hub host): detectors and their routing
channels, polarisation pairs, the PIE windows. Every edit becomes the Record tool's setup at
once (:data:`~chisurf.plugins.core.acq.gui.record_settings.SETTINGS_SETUP`), so the next run and
*Save as…* use it; the editor's own *Save* keeps it in the detector-setup library, where the
Experiment setup lists it as "Setup: <name>" and Burst Analysis finds it.

The window opens with the setup in use (from the loaded settings, or the library row chosen);
when that changes outside the editor (another settings file loaded), the editor follows.
"""

from __future__ import annotations

import json
from typing import Any

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_settings import SETTINGS_SETUP


def _text(setup: dict | None) -> str:
    return json.dumps(setup, sort_keys=True, default=str)


class SetupEditorWindow:
    """The *Detector setup* window of a Record app (opened by its model's ``edit_setup``)."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self.window = None
        self.editor = None
        #: the setup last loaded into, or sent by, the editor (as JSON): an outside change differs
        self._seen: str | None = None
        self._loading = False

    @property
    def is_open(self) -> bool:
        return self.window is not None and self.window.open

    def current_setup(self) -> dict | None:
        """The setup the Record tool reads now; ``None`` for the type's default."""
        m = self.app.model
        address = str(getattr(m, "setup_address", "") or "")
        if address == SETTINGS_SETUP and getattr(m, "settings_setup", None):
            return dict(m.settings_setup)
        prefix = getattr(m, "LIBRARY_PREFIX", "library:")
        if address.startswith(prefix):
            return dict(m.library_setups().get(address[len(prefix):]) or {}) or None
        return None

    def show(self) -> None:
        from emtk.dialog_window import DialogWindow

        if self.window is None:
            self.window = DialogWindow(tr("Detector setup"), size=(980.0, 700.0),
                                       key="record_setup", modal=False)
        self._follow(force=True)
        self.window.show()

    def _follow(self, force: bool = False) -> None:
        setup = self.current_setup()
        text = _text(setup)
        if self.editor is None:
            from chisurf.emtk.channel_definition import ChannelDefinitionWidget

            self._loading = True
            try:
                self.editor = ChannelDefinitionWidget(settings=setup, on_changed=self._edited,
                                                      host_app=self.app)
            finally:
                self._loading = False
        elif (force or text != self._seen) and setup:
            self._loading = True
            try:
                self.editor.load_definition(setup)
            finally:
                self._loading = False
        self._seen = text

    def _edited(self, settings: dict) -> None:
        """An edit in the editor: it is the Record tool's setup from now on."""
        if self._loading or not settings:
            return
        m = self.app.model
        m.settings_setup = dict(settings)
        m.setup_address = SETTINGS_SETUP
        self._seen = _text(m.settings_setup)

    def draw(self, frame: tuple) -> None:
        """Open on request, and draw the window while it is open."""
        m = self.app.model
        if getattr(m, "setup_editor_requested", False):
            m.setup_editor_requested = False
            self.show()
        if not self.is_open:
            return
        self._follow()
        pressed = self.window.begin(frame)
        try:
            self.editor.draw()
        finally:
            self.window.end()
        self.editor.draw_dialogs(frame)
        if pressed == "close":
            self.window.hide()
