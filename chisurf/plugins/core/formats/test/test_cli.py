"""``chisurf-formats``: list, slices, setup and decays give what the API gives."""
from __future__ import annotations

import numpy as np
import pytest
from click.testing import CliRunner

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.core.fio.fluorescence.decay_set import read_decay_set  # noqa: E402
from chisurf.plugins.core.formats.cli import cli  # noqa: E402

INFO = "\toutput setup\tTAC cal.:\t64.00000000E-3\n\toutput setup\tgreen ch#.[0]:\t1\n\toutput setup\tgreen ch#.[1]:\t0\n"


def test_cli_maps_halves_onto_the_setup(tmp_path):
    info, data = tmp_path / "info.txt", tmp_path / "d0.dat"
    info.write_text(INFO, encoding="latin-1")
    counts = np.arange(128.0)
    np.savetxt(data, counts)
    run = CliRunner().invoke
    assert "halves" in run(cli, ["list"]).output
    out = run(cli, ["slices", str(data), "--layout", "halves"]).output.splitlines()
    assert [ln.split("\t")[3] for ln in out] == ["VV", "VH"]
    assert '"chs": [\n    1,\n    0\n   ]' in run(cli, ["setup", str(info)]).output
    res = run(cli, ["decays", str(data), "--layout", "halves", "--setup", str(info), "--dt", "0.064",
                    "--map", "D0:donor_only:G|G:1", "--map", "D0:donor_only:G|G:0", "-o", str(tmp_path / "s.pto")])
    assert res.exit_code == 0, res.output
    ds = read_decay_set(tmp_path / "s.pto")
    assert np.array_equal(ds.decays[1].counts, counts[64:]) and ds.decays[1].polarization == "VH"
    bad = run(cli, ["decays", str(data), "--layout", "halves", "--setup", str(info), "--dt", "0.064",
                    "--map", "D0:donor_only:G|G:0", "--map", "-", "-o", str(tmp_path / "b.pto")])
    assert bad.exit_code != 0 and "makes it VH" in str(bad.exception)
