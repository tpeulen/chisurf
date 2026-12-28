"""A workspace of its own for every pipeline test, and the measurements they share."""

from __future__ import annotations

import shutil
import time

import numpy as np
import pytest

from chisurf.plugins.core.formats.address import canonical_address

from .truth import Truth, simulate


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    """Settings, databases, analysis containers and dataset list of this test alone."""
    from chisurf.core.api import dataset_container
    from chisurf.core.project import analysis

    for name in ("settings", "mmfdb", "data"):
        (tmp_path / name).mkdir()
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    monkeypatch.setenv("CHISURF_ANALYSIS_DIR", str(tmp_path / "analysis"))
    monkeypatch.setattr(analysis, "_SESSION", None)
    held = dataset_container()
    before = list(held)
    held[:] = []
    yield tmp_path
    held[:] = before


@pytest.fixture(scope="session")
def pie():
    """Two static FRET states, donor-only and acceptor-only molecules under PIE (30 s)."""
    return simulate(Truth(excitation="pie", seconds=30.0, molecules=2.0, seed=3))


@pytest.fixture(scope="session")
def alex():
    """The states under us-ALEX, recorded on the macro clock only (120 s), with more single-label
    molecules: each laser is on for half of the time, so fewer of them pass the burst search, and
    alpha and delta need about 20 bursts of their kind each."""
    return simulate(
        Truth(
            excitation="alex",
            seconds=120.0,
            molecules=2.0,
            donor_only=0.3,
            acceptor_only=0.5,
            seed=3,
        )
    )


@pytest.fixture(scope="session")
def pie_container(pie, tmp_path_factory):
    """The PIE measurement searched once: its container (photons inside) and the run's name."""
    folder = tmp_path_factory.mktemp("searched")
    (run,) = search([pie.write(folder / "m.ptu")], pie.truth.setup("probe"))
    container, name = run.split(".pto/")
    return f"{container}.pto", name


@pytest.fixture
def run(pie_container, workspace):
    """A copy of the searched container somewhere else, without the original file: the run in it."""
    container, name = pie_container
    folder = workspace / "another computer"
    folder.mkdir()
    shutil.copy(container, folder / "moved.pto")
    return f"{folder / 'moved.pto'}/{name}"


def search(files, setup, filetype: str | None = None, **settings) -> list[str]:
    """The burst runs of *files* through the Python interface (the hub's own search request)."""
    from tttrlib import setup_micro_time_windows

    from chisurf.plugins.burst.burst_selection.api import (
        analysis_request_from_payload,
        analyze_request,
    )

    result = analyze_request(
        analysis_request_from_payload(
            {
                "files": [str(f) for f in files],
                "windows": setup_micro_time_windows(setup),
                "detectors": setup["detectors"],
                "channel_settings": setup,
                "settings": settings,
                "filetype": filetype,
            }
        )
    )
    return [str(v["output_folder"]) for v in result.output_paths_by_file.values()]


def split(photons, folder, parts: int, kind: str = ".ptu") -> list:
    """The measurement as *parts* files, each with its own clock, as an instrument splits it."""
    edges = np.linspace(0, photons.macro.size, parts + 1).astype(int)
    return [
        photons.write(folder / f"m{i}{kind}", None, edges[i], edges[i + 1]) for i in range(parts)
    ]


class Hub:
    """The Burst Analysis window, driven with real clicks, and what its steps hold."""

    def __init__(self, truth: Truth, advanced: bool) -> None:
        from chisurf.plugins.burst.burst_analysis.gui.native import create_app
        from chisurf.plugins.burst.burst_selection.gui.model import save_setup
        from chisurf.plugins.emtk_test_input import Driver

        save_setup("probe", truth.setup("probe"))
        self.app = create_app()
        self.driver = Driver(self.app, (1300, 850))
        self.app.set_advanced(advanced)
        self.driver.draw(3)
        self.app.children["setup"].select_setup("probe")
        self.driver.draw(2)

    def __getitem__(self, role):
        return self.app.children[role]

    def next(self) -> None:
        self.driver.click(self.app.item_rects["next"])
        self.settle()

    def settle(self, timeout: float = 240.0) -> None:
        """Draw until no step computes any more (a busy test server needs several times as long)."""
        end = time.monotonic() + timeout
        self.driver.draw(3)
        while time.monotonic() < end:
            if not (self.app._finish_busy() or self.app._pending_next or self._mle_pending()):
                self.driver.draw(2)
                if not self.app._finish_busy():
                    return
            time.sleep(0.02)
            self.driver.draw(1)
        raise AssertionError(f"still computing after {timeout} s: {self._busy()}")

    def _busy(self) -> dict:
        """What still computes, by step (the message of a :meth:`settle` that ran out of time)."""
        app, busy = self.app, {}
        for role, child in app.children.items():
            for part in ("", "job", "controller", "model"):
                target = getattr(child, part, None) if part else child
                for flag in ("pending", "running", "busy"):
                    if getattr(target, flag, False) is True:
                        busy.setdefault(role, []).append(f"{part}.{flag}")
        busy["hub"] = {
            "next": app._pending_next,
            "waiting": sorted(app._waiting),
            "resync": sorted(app._resync),
            "threads": [t.name for t in app._background_threads if t.is_alive()],
            "status": app.status,
        }
        return busy

    def _mle_pending(self) -> bool:
        return bool(getattr(self.app.children.get("mle"), "pending", False))

    def open(self, role: str):
        self.app.select(role)
        self.settle()
        return self.app.children[role]

    def search(self, files=None, **settings) -> list[str]:
        """Hand *files* over (or keep those there), set the search and press Next on it."""
        from chisurf.plugins.burst.burst_analysis.gui.native import receive_photons

        if files is not None:
            self.app.select("data")
            receive_photons(self.app, {"files": [str(f) for f in files]})
            self.driver.draw(2)
        self.app.select("selection")
        self.driver.draw(2)
        for name, value in settings.items():
            setattr(self["selection"].model, name, value)
        self.driver.draw(2)
        self.next()
        return self.runs

    @property
    def runs(self) -> list[str]:
        return [canonical_address(p) for p in self.app.context.bur_files]


@pytest.fixture
def hub():
    """``hub(truth, advanced=False)``: an open Burst Analysis window (closed after the test)."""
    opened = []

    def make(truth: Truth, advanced: bool = False) -> Hub:
        opened.append(Hub(truth, advanced))
        return opened[-1]

    yield make
    for window in opened:
        window.app.close()
