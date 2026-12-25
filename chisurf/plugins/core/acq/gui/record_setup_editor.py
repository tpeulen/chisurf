"""The Record tool's *Detector setup*: a page of the Settings, the detector-setup editor on the
setup the run reads.

The editor is ChiSurf's own (:class:`chisurf.emtk.channel_definition.ChannelDefinitionWidget`,
the one the micro-time histogram and the Settings hub host): detectors and their routing
channels, polarisation pairs, the PIE windows. It is a page of the Settings (*Detector setup*,
beside Burst search and Correlation), not a window of its own; the *Detector setup…* buttons
(Acquisition, Burst search) open that page. Every edit becomes the Record tool's setup at once
(:data:`~chisurf.plugins.core.acq.gui.record_settings.SETTINGS_SETUP`), so the next run and
*Save as…* use it; the editor's own *Save* keeps it in the detector-setup library, where the
Experiment setup lists it as "Setup: <name>" and Burst Analysis finds it.

The page shows the setup in use (from the loaded settings, or the library row chosen); when
that changes outside the editor (another settings file loaded), the editor follows.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_settings import SETTINGS_SETUP

if TYPE_CHECKING:
    from chisurf.emtk.channel_definition import ChannelDefinitionWidget


def _text(setup: dict | None) -> str:
    return json.dumps(setup, sort_keys=True, default=str)


class SetupEditorWindow:
    """The *Detector setup* page of a Record app's Settings (opened by its model's
    ``edit_setup``; drawn by the Settings panel through :meth:`draw_page`)."""

    #: the Settings page it is drawn on
    CATEGORY = "setup"

    def __init__(self, app: Any) -> None:
        self.app = app
        self.editor: ChannelDefinitionWidget | None = None
        #: the setup last loaded into, or sent by, the editor (as JSON): an outside change differs
        self._seen: str | None = None
        self._loading = False
        self._frame: tuple | None = None
        #: drawn this frame / the frame before (the page is showing)
        self._drawn = self._was_drawn = False

    @property
    def is_open(self) -> bool:
        """The page is showing (drawn in the last frame)."""
        return self._drawn or self._was_drawn

    def current_setup(self) -> dict | None:
        """The setup the Record tool reads now; ``None`` for the type's default."""
        m = self.app.model
        address = str(getattr(m, "setup_address", "") or "")
        if address == SETTINGS_SETUP and getattr(m, "settings_setup", None):
            return dict(m.settings_setup)
        prefix = getattr(m, "LIBRARY_PREFIX", "library:")
        if address.startswith(prefix):
            return dict(m.library_setups().get(address[len(prefix) :]) or {}) or None
        return None

    def show(self) -> None:
        """Open the Settings on the Detector setup page."""
        self.app.open_settings()
        panel = getattr(self.app, "settings_panel", None)
        if panel is not None:
            panel.category = self.CATEGORY
            panel.source_mode = False
        self._follow(force=True)

    def _follow(self, force: bool = False) -> None:
        setup = self.current_setup()
        text = _text(setup)
        if self.editor is None:
            from chisurf.emtk.channel_definition import ChannelDefinitionWidget

            self._loading = True
            try:
                self.editor = ChannelDefinitionWidget(
                    settings=setup, on_changed=self._edited, host_app=self.app
                )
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

    def draw_page(self) -> None:
        """The editor, in the Settings' content pane (the Detector setup page)."""
        self._follow()
        assert self.editor is not None  # made by _follow
        self.editor.draw()
        self._drawn = True

    def draw(self, frame: tuple) -> None:
        """Every frame, after the docks: open the page on request, and the editor's dialogs
        (file choosers, confirmations) over the whole window while the page shows."""
        m = self.app.model
        self._frame = frame
        if getattr(m, "setup_editor_requested", False):
            m.setup_editor_requested = False
            self.show()
        if self._drawn and self.editor is not None:
            self.editor.draw_dialogs(frame)
        self._was_drawn, self._drawn = self._drawn, False
