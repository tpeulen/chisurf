"""The Start page of the workspace: what to do first, said by the state of the session.

The page is a view spec (``views/start.view.json``); this module is its model. It names the one next
step (:meth:`StartModel.next_step`) from what the session holds: nothing yet, data without a fit, or
fits. The buttons lead to the docks and tools that do the work; the page itself does none.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from emtk.i18n import tr

from chisurf.core.data_kinds import is_fittable

#: How many recent projects the page lists (the File menu has them all).
MAX_RECENT = 5


class StartModel:
    """What the Start page shows and does.

    Parameters
    ----------
    shell : EmtkShellApp
        The main window: its data docks, its project and its tools.
    """

    def __init__(self, shell: Any) -> None:
        self.shell = shell

    # -- what the page says --------------------------------------------------------- #
    def headline(self) -> str:
        """The program's name and what it is for, in one line."""
        return tr(
            "ChiSurf analyses fluorescence measurements: decays, correlation curves, single-molecule "
            "photon streams and images."
        )

    def _data_rows(self) -> list[dict]:
        """The datasets the user added (the Global Dataset every session starts with left out)."""
        return [
            row
            for row in self.shell.data.datasets.datasets
            if row.get("experiment") != "Global" and not row.get("parent")
        ]

    def _has_curves(self) -> bool:
        """Whether a fit can take any of the data."""
        return any(is_fittable(str(row.get("kind") or "") or None) for row in self._data_rows())

    def next_step(self) -> str:
        """The one thing to do now, from what the session holds."""
        data = self.shell.data
        if data.session is None:
            return data.session_status()
        if data.datasets.fits:
            return tr(
                "Next: press Fit in the Analysis dock. The parameters are listed there, the curves "
                "are in the fit's window."
            )
        if not self._data_rows():
            return tr(
                "Next: drop files anywhere on this window, or press Add data… to choose them. "
                "They are listed in the Datasets dock on the left."
            )
        if self._has_curves():
            return tr(
                "Next: select the data in the Datasets dock, choose a model there and press Add fit."
            )
        return tr(
            "Next: open the tool for your measurement below. It offers the loaded files under Input."
        )

    # -- what the page does ------------------------------------------------------------ #
    def enabled(self, name: str) -> bool:
        """A button that needs the session waits for it."""
        if name in ("add_data", "load_example", "open_project"):
            return self.shell.data.session is not None and not self.shell.data.busy
        return True

    def add_role(self) -> str:
        """*Add data…* is the button to press while there is no data."""
        return "" if self._data_rows() else "primary"

    def fit_role(self) -> str:
        """*Curve Fitting* is the button to press once there is a curve without a fit."""
        return "primary" if self._has_curves() and not self.shell.data.datasets.fits else ""

    def add_data(self) -> None:
        """*Add data…*: the file dialog of the Read data dock."""
        self.shell.data.read.browse()

    def load_example(self) -> None:
        """*Load example*: the example curve of the Read data dock."""
        self.shell.data.read.use_demo()

    def open_project(self) -> None:
        """*Open Project…*, as in the File menu."""
        self.shell.project.open_project()

    def fit_curve(self) -> None:
        """Bring the dock forward the next step of a fit is in."""
        from chisurf.emtk.fit_docks import ANALYSIS_KEY, DATASETS_KEY, READ_KEY

        docks = self.shell.docks
        if self.shell.data.datasets.fits:
            docks.show(ANALYSIS_KEY)
            docks.focus(ANALYSIS_KEY)
        key = DATASETS_KEY if self._has_curves() else READ_KEY
        docks.show(key)
        docks.focus(key)
        self.shell.request_frame()

    def _open(self, plugin_id: str) -> None:
        self.shell.open_plugin(plugin_id)
        self.shell.request_frame()

    def open_bursts(self) -> None:
        """Open the Burst Analysis workflow."""
        self._open("burst_analysis")

    def open_fcs(self) -> None:
        """Open the FCS workflow."""
        self._open("fcs_correlator")

    def open_images(self) -> None:
        """Open the Image Tools."""
        self._open("imaging_tools")

    @property
    def has_bursts(self) -> bool:
        """Whether this installation has the burst workflow."""
        return "burst_analysis" in self.shell.by_id

    @property
    def has_fcs(self) -> bool:
        """Whether this installation has the FCS workflow."""
        return "fcs_correlator" in self.shell.by_id

    @property
    def has_images(self) -> bool:
        """Whether this installation has the image tools."""
        return "imaging_tools" in self.shell.by_id

    # -- recent projects ----------------------------------------------------------------- #
    def recent_rows(self) -> list[dict]:
        """The projects opened last: file name and folder."""
        return [
            {"path": str(path), "name": Path(path).name, "folder": str(Path(path).parent)}
            for path in self.shell.project.recent[:MAX_RECENT]
        ]

    @property
    def has_recent(self) -> bool:
        """Whether there is a recent project to list."""
        return bool(self.shell.project.recent)

    def open_recent(self, row: Any) -> None:
        """A row double-clicked: open that project (after the question about unsaved work)."""
        if isinstance(row, dict) and row.get("path"):
            self.shell.project.open_recent(row["path"])


__all__ = ["MAX_RECENT", "StartModel"]
