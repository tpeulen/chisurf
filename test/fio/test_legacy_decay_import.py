"""PRD-158 step 2: legacy decay files become decay sets with exactly the file's numbers; the setup
of a Paris/Margarita info file is read, not typed; an unmapped slice or a contradiction is refused."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.core.fio.fluorescence.decay_set import DecaySetError, read_decay_set, write_decay_set  # noqa: E402
from chisurf.core.fio.fluorescence.legacy_decay_import import (  # noqa: E402
    cut, import_decays, read_paris_info, sniff_layout,
)

INFO = """\tParis main\tExperiment:\t6 channels
\toutput setup\tTAC cal.:\t64.00000000E-3
\toutput setup\tMacro Time cal.:\t31.24922561E+0
\toutput setup\tgreen ch#.[0]:\t1
\toutput setup\tgreen ch#.[1]:\t0
\toutput setup\tred ch#.[0]:\t3
\toutput setup\tred ch#.[1]:\t2
\toutput setup\tyellow ch#.[0]:\t3
\toutput setup\tyellow ch#.[1]:\t2
\toutput setup\tJapan. corr. factors.[0]:\t17.50000000E-3
\toutput setup\tJapan. corr. factors.[1]:\t52.60000000E-3
\toutput setup\tG-factor channels.[0]:\t60
\toutput setup\tG-factor channels.[1]:\t180
\t:\tGreen fit parameters
\tcolour fit parameters\tG-factor:\t1.07203263E+0
\t:\tRed fit parameters
\tcolour fit parameters\tG-factor:\t1.10563465E+0
"""


@pytest.fixture
def setup(tmp_path):
    p = tmp_path / "lab info.txt"
    p.write_text(INFO, encoding="latin-1")
    return read_paris_info(p)


def test_the_paris_info_file_is_the_setup(setup):
    name, s = setup
    d = s["detectors"]
    assert name == "lab info" and list(d) == ["G|G", "R|G", "R|R"]
    assert d["G|G"]["chs"] == [1, 0] and d["R|G"]["chs"] == [3, 2] and d["R|R"]["chs"] == [3, 2]
    assert d["G|G"]["g_factor"] == pytest.approx(1.07203263) and d["R|R"]["g_factor"] == pytest.approx(1.10563465)
    assert (d["G|G"]["l1"], d["G|G"]["l2"]) == (0.0175, 0.0526)
    assert s["tttr_reading"]["micro_time_resolution"] == pytest.approx(0.064)


def test_halves_import_exactly_and_round_trip(tmp_path, setup):
    rng = np.random.default_rng(3)
    vv, vh = rng.poisson(100, 512), rng.poisson(60, 512)
    f = tmp_path / "D0_1-0.dat"
    np.savetxt(f, np.concatenate([vv, vh]), fmt="%d")
    assert sniff_layout(f) == "columns"                     # one column says nothing about halves
    s = cut(f, "halves")
    ds = import_decays(s, [dict(sample="D0", role="donor_only", detector="G|G", routing_channel=1),
                           dict(sample="D0", role="donor_only", detector="G|G", routing_channel=0)],
                       *setup, {"D0": "donor only"}, dt_ns=0.064)
    back = read_decay_set(write_decay_set(tmp_path / "set.pto", ds))
    assert np.array_equal(back.decays[0].counts, vv) and np.array_equal(back.decays[1].counts, vh)
    assert [d.polarization for d in back.decays] == ["VV", "VH"]
    assert back.decays[0].source["layout"] == "halves" and back.setup == setup[1]


def test_time_columns_give_the_bin_width_and_a_contradiction_is_refused(tmp_path, setup):
    t = np.arange(200) * 0.032
    a, b = np.arange(200.0), np.arange(200.0)[::-1]
    f = tmp_path / "two.csv"
    np.savetxt(f, np.column_stack([t, a, b]), delimiter=",", header="time_ns,vv,vh", comments="")
    s = cut(f)
    assert [x.dt_ns for x in s] == [pytest.approx(0.032)] * 2 and np.array_equal(s[1].counts, b)
    m = [dict(sample="x", role="sample", detector="R|G", routing_channel=3), None]
    assert len(import_decays(s, m, *setup, {"x": ""}).decays) == 1    # None leaves a slice out
    with pytest.raises(DecaySetError, match="bin width 0.032 ns is not 0.064"):
        import_decays(s, m, *setup, {"x": ""}, dt_ns=0.064)


def test_unmapped_and_contradicting_slices_are_refused(tmp_path, setup):
    f = tmp_path / "one.dat"
    np.savetxt(f, np.arange(64.0))
    s = cut(f, "halves")
    with pytest.raises(DecaySetError, match="no detector, routing_channel"):
        import_decays(s, [dict(sample="x", role="sample"), None], *setup, {"x": ""}, dt_ns=0.1)
    with pytest.raises(DecaySetError, match="makes it VH"):        # first half is VV, channel 0 is VH
        import_decays(s, [dict(sample="x", role="sample", detector="G|G", routing_channel=0), None],
                      *setup, {"x": ""}, dt_ns=0.1)
    with pytest.raises(DecaySetError, match="no bin width"):
        import_decays(s, [dict(sample="x", role="sample", detector="G|G", routing_channel=1), None], *setup, {"x": ""})


def test_a_chisurf_vv_vh_file_names_its_channels(tmp_path, setup):
    from chisurf.core.fio.vv_vh import write_vv_vh
    f = tmp_path / "vvvh.txt"
    write_vv_vh(f, vv=np.arange(50.0), vh=np.arange(50.0) * 2)
    assert sniff_layout(f) == "chisurf_vv_vh"
    s = cut(f)
    assert [x.polarization for x in s] == ["VV", "VH"] and np.array_equal(s[1].counts, np.arange(50.0) * 2)
