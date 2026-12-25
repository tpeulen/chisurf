"""Curve import (formats plugin): files become curve sets with exactly the file's numbers; the setup
of a Paris/Margarita info file is read, not typed; an unmapped slice or a contradiction is refused."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

from chisurf.plugins.core.formats.core.curves import (  # noqa: E402
    cut,
    import_curves,
    read_paris_info,
    sniff_layout,
)
from chisurf.plugins.core.formats.curve_set import (  # noqa: E402
    CurveSetError,
    read_curves_container,
    write_curves_container,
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
    assert d["G|G"]["g_factor"] == pytest.approx(1.07203263) and d["R|R"][
        "g_factor"
    ] == pytest.approx(1.10563465)
    assert (d["G|G"]["l1"], d["G|G"]["l2"]) == (0.0175, 0.0526)
    assert s["tttr_reading"]["micro_time_resolution"] == pytest.approx(0.064)


def test_halves_import_exactly_and_round_trip(tmp_path, setup):
    rng = np.random.default_rng(3)
    vv, vh = rng.poisson(100, 512), rng.poisson(60, 512)
    f = tmp_path / "D0_1-0.dat"
    np.savetxt(f, np.concatenate([vv, vh]), fmt="%d")
    assert sniff_layout(f) == "columns"  # one column says nothing about halves
    s = cut(f, "halves")
    ds = import_curves(
        s,
        [
            dict(sample="D0", role="donor_only", detector="G|G", routing_channel=1),
            dict(sample="D0", role="donor_only", detector="G|G", routing_channel=0),
        ],
        *setup,
        {"D0": "donor only"},
        dx=0.064,
    )
    back = read_curves_container(write_curves_container(tmp_path / "set.pto", ds))
    assert np.array_equal(back.curves[0].y, vv) and np.array_equal(back.curves[1].y, vh)
    assert [d.polarization for d in back.curves] == ["VV", "VH"]
    assert back.curves[0].source["layout"] == "halves" and back.setup == setup[1]


def test_time_columns_give_the_bin_width_and_a_contradiction_is_refused(tmp_path, setup):
    t = np.arange(200) * 0.032
    a, b = np.arange(200.0), np.arange(200.0)[::-1]
    f = tmp_path / "two.csv"
    np.savetxt(f, np.column_stack([t, a, b]), delimiter=",", header="time_ns,vv,vh", comments="")
    s = cut(f)
    assert [x.dt_ns for x in s] == [pytest.approx(0.032)] * 2 and np.array_equal(s[1].counts, b)
    m = [dict(sample="x", role="sample", detector="R|G", routing_channel=3), None]
    assert len(import_curves(s, m, *setup, {"x": ""}).curves) == 1  # None leaves a slice out
    with pytest.raises(CurveSetError, match="bin width 0.032 is not 0.064"):
        import_curves(s, m, *setup, {"x": ""}, dx=0.064)


def test_unmapped_and_contradicting_slices_are_refused(tmp_path, setup):
    f = tmp_path / "one.dat"
    np.savetxt(f, np.arange(64.0))
    s = cut(f, "halves")
    with pytest.raises(CurveSetError, match="names 1 setup channel"):
        import_curves(s, [dict(sample="x", role="sample"), None], *setup, {"x": ""}, dx=0.1)
    with pytest.raises(CurveSetError, match="makes it VH"):  # first half is VV, channel 0 is VH
        import_curves(
            s,
            [dict(sample="x", role="sample", detector="G|G", routing_channel=0), None],
            *setup,
            {"x": ""},
            dx=0.1,
        )
    with pytest.raises(CurveSetError, match="no bin width"):
        import_curves(
            s,
            [dict(sample="x", role="sample", detector="G|G", routing_channel=1), None],
            *setup,
            {"x": ""},
        )


def test_a_chisurf_vv_vh_file_names_its_channels(tmp_path, setup):
    from chisurf.plugins.core.formats.vv_vh import write_vv_vh

    f = tmp_path / "vvvh.txt"
    write_vv_vh(f, vv=np.arange(50.0), vh=np.arange(50.0) * 2)
    assert sniff_layout(f) == "chisurf_vv_vh"
    s = cut(f)
    assert [x.polarization for x in s] == ["VV", "VH"] and np.array_equal(
        s[1].counts, np.arange(50.0) * 2
    )


def test_an_fcs_cross_correlation_keeps_its_lag_axis_and_both_channels(tmp_path, setup):
    lag = np.geomspace(1e-3, 1e3, 70)
    g = 1 + 0.5 / (1 + lag / 0.2)
    f = tmp_path / "cross.cor"
    np.savetxt(f, np.column_stack([lag, g]))
    (s,) = cut(f)
    assert s.dt_ns is None and np.array_equal(s.x, lag)
    cs = import_curves(
        [s],
        [
            dict(
                kind="fcs_correlation",
                sample="x",
                role="sample",
                channels=[
                    {"detector": "G|G", "routing_channel": 1},
                    {"detector": "R|G", "routing_channel": 3},
                ],
            )
        ],
        *setup,
        {"x": ""},
    )
    back = read_curves_container(write_curves_container(tmp_path / "c.curves.pto", cs))
    (c,) = back.curves
    assert np.allclose(c.axis(), lag) and np.array_equal(c.y, g) and c.x_units == "milliseconds"
    assert [ch["polarization"] for ch in c.channels] == ["VV", "VV"]
