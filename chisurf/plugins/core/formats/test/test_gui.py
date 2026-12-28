"""The formats window, curve import dock: files dropped, a setup read from an info file, rows mapped in
the table, the decay set written and read back; every section draws."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")
from emtk.testing import RecordingPainter  # noqa: E402

from chisurf.plugins.core.formats.curve_set import read_curves_container  # noqa: E402
from chisurf.plugins.core.formats.gui.app import create_app, receive_curves  # noqa: E402

INFO = (
    "\toutput setup\tTAC cal.:\t64.00000000E-3\n\toutput setup\tgreen ch#.[0]:\t1\n"
    "\toutput setup\tgreen ch#.[1]:\t0\n\toutput setup\tred ch#.[0]:\t3\n\toutput setup\tred ch#.[1]:\t2\n"
)


@pytest.fixture(autouse=True)
def hermetic(tmp_path, monkeypatch):
    monkeypatch.setenv("CHISURF_SETTINGS_DIR", str(tmp_path / "settings"))


def draw(app, frames=2):
    for _ in range(frames):
        painter = RecordingPainter()
        app.draw(painter, 0, 0, 1250, 820)
    return painter


def test_drop_map_write(tmp_path):
    info = tmp_path / "info.txt"
    info.write_text(INFO, encoding="latin-1")
    rng = np.random.default_rng(5)
    vv, vh = rng.poisson(80, 256), rng.poisson(50, 256)
    f = tmp_path / "D0.dat"
    np.savetxt(f, np.concatenate([vv, vh]), fmt="%d")

    app = create_app()
    draw(app)
    m = app.model
    assert not any(m.enabled(name) for name in ("write", "recut", "clear", "read_info_file"))
    m.info_path = str(info)
    m.read_info_file()
    assert m.setup["detectors"]["G|G"]["chs"] == [1, 0]
    assert [c["label"] for c in m.channel_choices()][1:3] == ["G|G · ch 1 · VV", "G|G · ch 0 · VH"]
    m.layout, m.dx = "halves", 0.064
    assert app.add_paths([str(f)]) and [r["stated"] for r in m.rows] == ["VV", "VH"]
    assert m.enabled("write") and m.enabled("read_info_file")
    draw(app)
    m.edited(m.rows[0], "channel", "G|G/0")
    assert m.rows[0]["check"] == "stated VV, but the channel's position in the detector makes it VH"
    m.edited(m.rows[0], "channel", "G|G/1")
    m.edited(m.rows[1], "channel", "G|G/0")
    for r in m.rows:
        m.edited(r, "role", "donor_only")
        m.edited(r, "sample", "D0")
    assert [r["check"] for r in m.rows] == ["ok VV", "ok VH"]
    m.select(m.rows[1])
    assert len(m.preview_series()) == 1
    m.output_path = str(tmp_path / "out.pto")
    assert m.write() is not None, m.status_text
    back = read_curves_container(tmp_path / "out.pto")
    assert np.array_equal(back.curves[0].y, vv) and np.array_equal(back.curves[1].y, vh)
    assert [(d.detector, d.routing_channel, d.polarization) for d in back.curves] == [
        ("G|G", 1, "VV"),
        ("G|G", 0, "VH"),
    ]
    assert m.write() is None and "exists" in m.status_text  # never replaced
    draw(app)


def test_a_wrong_mapping_is_not_written(tmp_path):
    info = tmp_path / "info.txt"
    info.write_text(INFO, encoding="latin-1")
    f = tmp_path / "x.dat"
    np.savetxt(f, np.arange(64.0))
    app = create_app()
    m = app.model
    m.info_path = str(info)
    m.read_info_file()
    m.layout, m.dx = "halves", 0.1
    m.add_paths([str(f)])
    m.edited(m.rows[0], "channel", "R|G/2")  # first half is VV, ch 2 is VH
    m.output_path = str(tmp_path / "bad.pto")
    assert (
        m.write() is None and "makes it VH" in m.status_text and not (tmp_path / "bad.pto").exists()
    )


def test_workspace_hand_off_adds_files(tmp_path):
    f = tmp_path / "two.csv"
    np.savetxt(f, np.column_stack([np.arange(50) * 0.05, np.arange(50.0)]), delimiter=",")
    app = create_app()
    receive_curves(app, {"curves": [str(f)]})
    assert len(app.model.rows) == 1 and app.model.slices[0].dt_ns == pytest.approx(0.05)
    with pytest.raises(ValueError):
        receive_curves(app, {"curves": [str(tmp_path / "missing.dat")]})


def test_a_hand_off_without_files_opens_the_curve_dock_empty():
    """A tool that needs a curve set (UCFRET's Import curves…) opens the dock to map files there."""
    app = create_app()
    receive_curves(app, {"curves": []})
    assert app.model.rows == []


def test_dropped_setup_and_written_set_go_back(tmp_path):
    info = tmp_path / "info.txt"
    info.write_text(INFO, encoding="latin-1")
    f = tmp_path / "D0.dat"
    np.savetxt(f, np.arange(128.0))
    app = create_app()
    receive_curves(app, {"curves": [str(f)], "setups": [str(info)]})
    m = app.model
    assert m.setup["detectors"]["R|G"]["chs"] == [3, 2] and len(m.rows) == 1
    written = []
    m.on_written = written.append
    m.layout, m.dx = "halves", 0.064
    m.recut()
    m.edited(m.rows[0], "channel", "G|G/1")
    m.edited(m.rows[1], "channel", "G|G/0")
    m.output_path = str(tmp_path / "x.curves.pto")
    assert m.write() is not None and written == [tmp_path / "x.curves.pto"]


def test_the_example_is_assigned_and_written_without_replacing_an_older_one():
    from chisurf.plugins.core.formats import example

    app = create_app()
    m = app.model
    written = []
    m.on_written = written.append
    for _ in range(2):
        app.load_example()
        draw(app)
        assert [r["check"] for r in m.rows] == ["ok VV", "ok VH"]
        vv, vh = (s.counts for s in m.slices)
        # one scale for both polarisations: VV starts higher, the tails agree
        assert vv.sum() > 1.05 * vh.sum()
        assert vv[-128:].sum() == pytest.approx(vh[-128:].sum(), rel=0.05)
        assert m.write() is not None, m.status_text
    assert len(set(written)) == 2, "the second press wrote over the first curve set"
    curves = read_curves_container(written[0]).curves
    assert [c.channels[0]["polarization"] for c in curves] == ["VV", "VH"]
    assert float(m.dx) == example.CHANNEL_WIDTH
