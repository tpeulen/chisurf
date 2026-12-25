"""The Record tool's test mode: adjust the instrument on live data, nothing written.

Like SymPhoTime's *Test* tab: the photons are analysed as they come and never stored, the
decays show only the last *integration time* (:attr:`TestModeMixin.test_window_s`; 0 = the
whole run), and a device setting edited during the run -- a threshold, an edge, a channel
offset, the binning -- takes effect at once: the test run stops, the setting goes to the device
and the run starts again, so the plots show the new setting from a clean slate. A real
recording never takes an edit while it runs (its photons would mix two settings).
"""

from __future__ import annotations

from emtk.i18n import tr

from chisurf.plugins.core.acq.gui.record_host import RecordHost


class TestModeMixin(RecordHost):
    """Mixed into :class:`~chisurf.plugins.core.acq.gui.record_app.RecordModel`."""

    #: the test mode's integration time (s): the decays shown are the last this many seconds
    test_window_s: float = 1.0
    #: a device edit is waiting for the test run to stop, then the run starts again with it
    _test_restart: bool = False

    def test_live_edit(self) -> bool:
        """A device setting changed during a test run: restart the run with it."""
        if not (getattr(self, "test_mode", False) and self.running and self.session is not None):
            return False
        self._test_restart = True
        self.status_detail = tr("Test mode: the edit is applied, the test run restarts.")
        self.session.stop()
        return True

    def test_mode_poll(self) -> None:
        """Every frame: the session's decay window, and the restart after a live edit."""
        session = self.session
        if session is not None and hasattr(session, "decay_window_s"):
            session.decay_window_s = (
                float(self.test_window_s or 0.0) if getattr(self, "test_mode", False) else 0.0
            )
        if (
            self._test_restart
            and not self.running
            and (session is None or session.result is not None)
        ):
            self._test_restart = False
            self.start()
