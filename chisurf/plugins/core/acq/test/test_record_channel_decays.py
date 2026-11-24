"""The Decays dock: every detector input as it is, named from the setup, over the time in ns.

A polarisation-resolved PIE setup (the timeharp PC's: G on inputs 3 and 0, R on 2 and 1, each
pair ``[parallel, perpendicular]``) gives the curves GVV, GVH, RVV and RVH; the excitation
windows stay vertical lines. The session keeps one micro-time histogram per routing channel.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel, decay_curves
from chisurf.plugins.core.acq.live import settings_file
from chisurf.plugins.core.acq.live.setups import Experiment, channel_names
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SIZE = (1500, 950)
SHOTS = Path(__file__).resolve().parents[5] / "test" / "native_emtk" / "screenshots"


def _timeharp_setup() -> dict:
    path = next(p for p, n in settings_file.shipped_profiles() if n.startswith("TimeHarp PC"))
    return settings_file.load(path)["experiment"]["setup"]


def test_channel_names_follow_the_setup():
    assert channel_names(_timeharp_setup()) == {3: "GVV", 0: "GVH", 2: "RVV", 1: "RVH"}
    assert channel_names({"detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}}}) == {0: "G", 1: "R"}
    assert channel_names({"detectors": {"G|G": {"chs": [3, 0]}}}) == {3: "G1", 0: "G2"}
    assert channel_names(None) == {}


def test_decay_curves_per_input_or_per_detector():
    snap = {"channel_decays": {0: np.ones(500), 1: np.ones(500), 2: np.ones(500), 3: np.ones(500),
                               5: np.ones(500)},
            "decays": {"G|G": np.ones(500), "R|G": np.ones(500), "prompt G|G": np.ones(500)}}
    exp = Experiment(_timeharp_setup(), "pie")
    names = [n for n, _, _ in decay_curves(snap, exp)]
    assert sorted(names) == ["GVH", "GVV", "RVH", "RVV", "input 5"]
    assert [n for n, _, _ in decay_curves(snap, exp, per_channel=False)] == ["G|G", "R|G"]
    # burst photons are kept per detector only
    snap["burst_decays"] = {"G|G": np.ones(500)}
    assert [n for n, _, _ in decay_curves(snap, exp, bursts_only=True)] == ["G|G"]


def test_a_run_keeps_every_input_s_decay_and_draws_it_in_ns(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.click("load_example")
        assert model.start(), model.status_detail
        end = time.monotonic() + 120
        while sum(int(np.sum(h)) for h in ((model.snapshot or {}).get("channel_decays") or {}).values()) < 2000:
            ui.draw(1)
            assert time.monotonic() < end, "no per-input decays arrived"
        chans = model.snapshot["channel_decays"]
        n_micro = model.session.source.info.n_micro
        assert set(chans) == {0, 1} and all(len(h) == n_micro for h in chans.values())
        app.focus_dock("plot_decays")
        ui.draw(3)
        strings = ui.strings()
        assert "time (ns)" in strings and "G" in strings and "R" in strings
        model.stop()
        end = time.monotonic() + 120
        while model.running and time.monotonic() < end:
            ui.draw(1)
        SHOTS.mkdir(parents=True, exist_ok=True)
        from emtk import testing

        painter = testing.PixelPainter(*SIZE)
        app.draw(painter, 0, 0, *SIZE)
        (SHOTS / "record_channel_decays.png").write_bytes(
            testing.png_encode(painter.width, painter.height, painter.px))
    finally:
        app.close()


def test_split_rates_give_every_split_of_the_photons():
    from chisurf.plugins.core.acq.live.setups import split_rates

    n = 500
    hists = {}
    for ch, (prompt, delayed) in {3: (300, 0), 0: (100, 0), 2: (60, 40), 1: (20, 20), 5: (7, 0)}.items():
        h = np.zeros(n)
        h[100], h[400] = prompt, delayed        # bin 100: prompt window, 400: delayed
        hists[ch] = h
    rows = dict(split_rates(hists, 2.0, _timeharp_setup()))
    assert rows["G"] == 200 and rows["GVV"] == 150 and rows["GVH"] == 50
    assert rows["R"] == 70 and rows["RVV"] == 50 and rows["RVH"] == 20
    assert rows["GG"] == 200 and rows["GG VV"] == 150 and rows["GG VH"] == 50
    assert rows["GR"] == 40 and rows["GR VV"] == 30 and rows["GR VH"] == 10
    assert rows["RG"] == 0 and rows["RR"] == 30 and rows["RR VV"] == 20 and rows["RR VH"] == 10
    assert rows["input 5"] == 3.5
    names = [k for k, _ in split_rates(hists, 2.0, _timeharp_setup())]
    assert names[:6] == ["G", "GVV", "GVH", "R", "RVV", "RVH"]
    assert split_rates(hists, 0.0, _timeharp_setup()) == []


def test_a_run_s_count_rates_split_the_photons(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.click("load_example")
        assert model.start(), model.status_detail
        end = time.monotonic() + 120
        while not (model.snapshot or {}).get("channel_rate_hists"):
            ui.draw(1)
            assert time.monotonic() < end
        names = [r["channel"] for r in model.count_rate_rows()]
        # the simulator's PIE setup: G on 0, R on 1, prompt and delayed
        for name in ("G", "R", "GG", "GR", "RG", "RR"):
            assert name in names, names
        model.stop()
        while model.running and time.monotonic() < end:
            ui.draw(1)
    finally:
        app.close()
