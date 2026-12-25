"""A burst table whose raw file is gone is refused with the path, by every reader.

tttrlib opens a file that does not exist as a stream without photons. A burst analysis on it
returned numbers for nothing, or left the bursts of that file out without a word.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chisurf.core.datastore import store_from_arrays

SPC = Path(__file__).resolve().parents[1] / "data" / "tttr" / "BH" / "132" / "BH_SPC132.spc"

pytestmark = pytest.mark.skipif(not SPC.exists(), reason="no BH SPC test data")


@pytest.fixture
def run(tmp_path) -> Path:
    """An analysis folder whose table names two raw files, the second of them deleted."""
    (tmp_path / "m000.spc").write_bytes(SPC.read_bytes())
    bur = tmp_path / "analysis" / "bi4_bur" / "m000.bur"
    bur.parent.mkdir(parents=True)
    rows = ["First File\tFirst Photon\tLast Photon", "0\t0\t0", "m000.spc\t10\t90"]
    bur.write_text("\n".join([*rows, "0\t0\t0", "m001.spc\t5\t70"]) + "\n")
    return bur.parent.parent


def test_read_burst_analysis_names_the_missing_file(run):
    from chisurf.plugins.core.formats.fluorescence.burst import read_burst_analysis

    with pytest.raises(FileNotFoundError, match=r"m001\.spc"):
        read_burst_analysis(run, "SPC-130", pattern="bi4_bur")


def test_bva_names_the_missing_file(run):
    from chisurf.plugins.burst.burst_bva.core.computation import read_burst_analysis

    with pytest.raises(FileNotFoundError, match=r"m001\.spc"):
        read_burst_analysis(run, "SPC-130", pattern="bi4_bur")


def test_h2mm_names_the_missing_file(run):
    from chisurf.plugins.burst.burst_h2mm.backend.services import _load_tttrs

    table = store_from_arrays({"First File": ["0", "m000.spc", "m001.spc"]})
    with pytest.raises(FileNotFoundError, match=r"m001\.spc"):
        _load_tttrs(table, run / "bi4_bur", "SPC-130")


def test_every_reader_opens_the_run_once_the_file_is_back(run):
    from chisurf.plugins.burst.burst_bva.core import computation
    from chisurf.plugins.burst.burst_h2mm.backend.services import _load_tttrs
    from chisurf.plugins.core.formats.fluorescence import burst

    (run.parent / "m001.spc").write_bytes(SPC.read_bytes())
    for reader in (burst.read_burst_analysis, computation.read_burst_analysis):
        table, streams = reader(run, "SPC-130", pattern="bi4_bur")
        assert sorted(streams) == ["m000.spc", "m001.spc"] and all(map(len, streams.values()))
    assert all(map(len, _load_tttrs(table, run / "bi4_bur", "SPC-130").values()))


def test_the_shared_opener_refuses_a_missing_file(tmp_path):
    from chisurf.plugins.core.formats.staging import open_tttr

    with pytest.raises(FileNotFoundError, match=r"gone\.ptu"):
        open_tttr(tmp_path / "gone.ptu")
