"""Hermetic settings for every test of this plugin, and a guard on the user's real ``~/.chisurf``.

* ``CHISURF_SETTINGS_DIR``, ``MMFDB_SETTINGS_DIR``, ``MMFDB_DATABASE_PATH`` and ``HOME`` point into the test's temp
  folder, so no test reads or writes the user's settings, keyring or database.
* A module-scoped guard lists the real ``~/.chisurf`` (the home found in the password database, not ``$HOME``)
  before the first test of a module and after the last one: any file added, removed or changed fails the module.
  ``~/.chisurf/logs`` and ``~/.chisurf/cache`` (bytecode) are ignored.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chisurf.plugins.emtk_hermetic import real_chisurf_untouched  # noqa: F401  (autouse fixture)


@pytest.fixture(autouse=True)
def hermetic_settings(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))
    monkeypatch.setenv("MMFDB_SETTINGS_DIR", str(tmp_path / "mmfdb"))
    monkeypatch.setenv("MMFDB_DATABASE_PATH", str(tmp_path / "mmfdb.sqlite"))
    yield


# --------------------------------------------------------------------------------------------------------------------
# The in-repository real data (BH SPC-132 smFRET DNA, burst_selection/tests/data).
# Real photons and a real fit: no invented or externally downloaded fixture. The engine writes into the containers
# of the photon files, so everything runs on a temporary copy.
# --------------------------------------------------------------------------------------------------------------------
REPO_DATA = (
    Path(__file__).resolve().parents[2] / "burst_selection" / "tests" / "data" / "bh_spc132_sm_dna"
)
BURST_TABLE = Path("burstwise_All 0.1000#15") / "bi4_bur" / "m000.bur"
#: BH SPC-132 dual-colour polarisation routing: green 0/1, red 8/9 (the detector page's definition).
CHANNEL_SETTINGS = {
    "detectors": {
        "G|G": {
            "chs": [0, 1],
            "micro_time_ranges": [],
            "g_factor": 1.0,
            "l1": 0.0308,
            "l2": 0.0368,
        },
        "R|G": {
            "chs": [8, 9],
            "micro_time_ranges": [],
            "g_factor": 1.0,
            "l1": 0.0308,
            "l2": 0.0368,
        },
    },
    "windows": {},
    "file_type": "SPC-130",
}


@pytest.fixture(scope="module")
def hermetic_env(tmp_path_factory):
    """Settings, MMFDB and HOME in a temp folder for the whole module.

    Module-scoped fixtures outlive the per-test environment above: without this they wrote into the real
    ``~/.chisurf``. Every module fixture below depends on this one, so it is still set when they are torn down.
    """
    root = tmp_path_factory.mktemp("module_env")
    patch = pytest.MonkeyPatch()
    for name in ("home", "settings", "mmfdb"):
        (root / name).mkdir()
    patch.setenv("HOME", str(root / "home"))
    patch.setenv("CHISURF_SETTINGS_DIR", str(root / "settings"))
    patch.setenv("MMFDB_SETTINGS_DIR", str(root / "mmfdb"))
    patch.setenv("MMFDB_DATABASE_PATH", str(root / "mmfdb.sqlite"))
    yield root
    patch.undo()


@pytest.fixture(scope="module")
def sample_copy(tmp_path_factory, hermetic_env):
    """A temporary copy of the in-repo sample folder."""
    import shutil

    target = tmp_path_factory.mktemp("bh_spc132_sm_dna") / "data"
    shutil.copytree(REPO_DATA, target, ignore=shutil.ignore_patterns(".DS_Store"))
    return target


#: The burst run of the tests' containers: one ``.pto`` per measurement (its photons
#: embedded), each with its part of the burst search: 2980 bursts in all.
PTO_RUN = "runBursts#1"


def pack_bursts(folder: Path) -> list[Path]:
    """One ``.pto`` per measurement of *folder*, a copy of the sample, with its burst table as a run."""
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.core.formats.fluorescence.burst import read_bur_file

    return [
        Path(write_container(raw, read_bur_file(bur), parameters={"run": 1}, run=PTO_RUN))
        for bur in sorted((folder / BURST_TABLE).parent.glob("*.bur"))
        if (raw := folder / f"{bur.stem}.spc").is_file()
    ]


@pytest.fixture(scope="module")
def pto_bursts(sample_copy):
    """:func:`pack_bursts` of the module's copy of the sample; returns the folder."""
    pack_bursts(sample_copy)
    return sample_copy
