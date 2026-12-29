"""The Decays dock: every detector input as it is, named from the setup, over the time in ns.

A polarisation-resolved PIE setup (the timeharp PC's: G on inputs 3 and 0, R on 2 and 1, each
pair ``[parallel, perpendicular]``) gives the curves GVV, GVH, RVV and RVH; the excitation
windows stay vertical lines. The session keeps one micro-time histogram per routing channel.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from chisurf.plugins.core.acq.gui.curve_colours import NAMED, hex_rgba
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
    assert channel_names({"detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}}}) == {
        0: "G",
        1: "R",
    }
    assert channel_names({"detectors": {"G|G": {"chs": [3, 0]}}}) == {3: "G1", 0: "G2"}
    assert channel_names(None) == {}


def test_decay_curves_per_input_or_per_detector():
    snap = {
        "channel_decays": {
            0: np.ones(500),
            1: np.ones(500),
            2: np.ones(500),
            3: np.ones(500),
            5: np.ones(500),
        },
        "decays": {"G|G": np.ones(500), "R|G": np.ones(500), "prompt G|G": np.ones(500)},
    }
    exp = Experiment(_timeharp_setup(), "pie")
    names = [n for n, _, _ in decay_curves(snap, exp)]
    # each curve names its detector inputs, 1-based as the device numbers them
    assert sorted(names) == ["GVH (1)", "GVV (4)", "RVH (2)", "RVV (3)", "input 6"]
    assert [n for n, _, _ in decay_curves(snap, exp, per_channel=False)] == [
        "G|G (4,1)",
        "R|G (3,2)",
    ]
    # burst photons are kept per detector only
    snap["burst_decays"] = {"G|G": np.ones(500)}
    assert [n for n, _, _ in decay_curves(snap, exp, bursts_only=True)] == ["G|G (4,1)"]


def test_a_run_keeps_every_input_s_decay_and_draws_it_in_ns(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        assert model.start(), model.status_detail
        end = time.monotonic() + 120
        while (
            sum(
                int(np.sum(h))
                for h in ((model.snapshot or {}).get("channel_decays") or {}).values()
            )
            < 2000
        ):
            ui.draw(1)
            assert time.monotonic() < end, "no per-input decays arrived"
        chans = model.snapshot["channel_decays"]
        n_micro = model.session.source.info.n_micro
        assert set(chans) == {0, 1} and all(len(h) == n_micro for h in chans.values())
        app.focus_dock("plot_decays")
        ui.draw(3)
        strings = ui.strings()
        assert "time (ns)" in strings and "G (1)" in strings and "R (2)" in strings
        # each in its detector's colour, not in that of a correlation of the same name
        green, red = (1.0, 2.0, 3.0, 1.0), (4.0, 5.0, 6.0, 1.0)
        assert app.model.chosen_colour("G (1)", green) == green
        assert app.model.chosen_colour("R (2)", red) == red
        app.model.set_curve_colour("G", "teal")
        assert app.model.chosen_colour("G (1)", green) == hex_rgba(NAMED["teal"])
        app.model.set_curve_colour("G", "")
        model.stop()
        end = time.monotonic() + 120
        while model.running and time.monotonic() < end:
            ui.draw(1)
        SHOTS.mkdir(parents=True, exist_ok=True)
        from emtk import testing

        painter = testing.PixelPainter(*SIZE)
        app.draw(painter, 0, 0, *SIZE)
        (SHOTS / "record_channel_decays.png").write_bytes(
            testing.png_encode(painter.width, painter.height, painter.px)
        )
    finally:
        app.close()


def test_split_rates_give_every_split_of_the_photons():
    from chisurf.plugins.core.acq.live.setups import split_rates

    n = 500
    hists = {}
    for ch, (prompt, delayed) in {
        3: (300, 0),
        0: (100, 0),
        2: (60, 40),
        1: (20, 20),
        5: (7, 0),
    }.items():
        h = np.zeros(n)
        h[100], h[400] = prompt, delayed  # bin 100: prompt window, 400: delayed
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
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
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


def test_polarisation_pairs_per_pie_channel_and_detector():
    from chisurf.plugins.core.acq.live.setups import polarisation_pairs

    hists = {c: np.arange(500, dtype=float) + c for c in (0, 1, 2, 3)}
    pairs = {n: (vv, vh) for n, vv, vh in polarisation_pairs(hists, _timeharp_setup())}
    assert list(pairs) == ["GG", "GR", "RG", "RR", "G", "R"]
    vv, vh = pairs["GG"]  # G: VV = input 3, VH = input 0
    assert vv[100] == 103 and vh[100] == 100 and vv[300] == 0 and vv[5] == 0
    vv, vh = pairs["RR"]  # R: VV = input 2, VH = input 1
    assert vv[400] == 402 and vh[400] == 401 and vv[100] == 0
    assert pairs["G"][0][5] == 8
    assert polarisation_pairs(hists, {"detectors": {"G|G": {"chs": [0]}}}) == []


def test_live_correlations_follow_the_setup():
    from chisurf.plugins.core.acq.live.fcs import LiveCorrelations

    rng = np.random.default_rng(1)
    macro = np.sort(rng.integers(0, 2_000_000, 40_000)).astype(np.uint64)
    channel = rng.choice([0, 1, 2, 3], macro.size)
    corr = LiveCorrelations(25e-9, _timeharp_setup())
    assert list(corr.defs) == ["all", "G", "R", "G × R", "GVV × GVH", "RVV × RVH"]
    corr.push_np(macro, channel)
    corr.flush()
    snap = corr.snapshot()
    assert snap["G"]["photons"] == int(np.isin(channel, [3, 0]).sum())
    assert all(len(v["g"]) > 0 for v in snap.values())


def test_a_smfret_run_has_correlations_and_settings_open_in_simple_mode(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, SIZE)
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        assert model.mode == "point" and model.start()
        end = time.monotonic() + 120
        while (
            len(((model.snapshot or {}).get("correlations") or {}).get("G", {}).get("g", [])) == 0
        ):
            ui.draw(1)
            assert time.monotonic() < end, "no correlation in an smFRET run"
        assert {"all", "G", "R", "G × R"} <= set(model.snapshot["correlations"])
        # Simple mode: the Settings button opens the Settings, closing it hides it again
        assert not model.advanced
        ui.click("bar_settings")
        ui.draw(3)
        assert app.docks.windows["settings"].visible
        assert any("TCSPC Hardware" in t for t in ui.strings())
        app.docks.hide("settings")
        ui.draw(3)
        assert not app.docks.windows["settings"].visible and not app._settings_wanted
        model.stop()
        while model.running and time.monotonic() < end:
            ui.draw(1)
    finally:
        app.close()


def test_the_count_rates_list_every_gated_channel_and_filter(tmp_path, monkeypatch):
    """The timeharp setup: detectors whole and per input, PIE channels whole and per
    polarisation, all listed (the table fills the dock); the filter line narrows them."""
    from types import SimpleNamespace

    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        hists = {}
        for ch, (prompt, delayed) in {3: (300, 0), 0: (100, 0), 2: (60, 40), 1: (20, 20)}.items():
            h = np.zeros(500)
            h[100], h[400] = prompt, delayed
            hists[ch] = h
        snap = {"channel_rate_hists": hists, "channel_rate_span_s": 1.0}
        model.snapshot = snap
        model.session = SimpleNamespace(
            experiment=Experiment(_timeharp_setup(), "pie"),
            running=False,
            result=None,
            paused=False,
            snapshot=lambda: snap,
            source=SimpleNamespace(
                info=SimpleNamespace(n_micro=500, micro_res_s=80e-12, macro_clock_s=40e-9),
                status=lambda: {},
            ),
        )
        model._registered = True
        model.device_rates_hz = [25e6, 0, 0, 0, 0]
        names = [r["channel"] for r in model.count_rate_rows()]
        for name in (
            "Sync",
            "G",
            "GVV",
            "GVH",
            "R",
            "RVV",
            "RVH",
            "GG",
            "GG VV",
            "GG VH",
            "GR",
            "GR VV",
            "GR VH",
            "RG",
            "RG VV",
            "RG VH",
            "RR",
            "RR VV",
            "RR VH",
        ):
            assert name in names, (name, names)
        app.focus_dock("rates")
        ui = Driver(app, SIZE)
        ui.draw(3)
        strings = ui.strings()
        assert "RR VH" in strings  # the last row is drawn, not cut off
        assert app.form.tables["count_rate_rows"].options["filter"]  # the table's own box
        SHOTS.mkdir(parents=True, exist_ok=True)
        from emtk import testing

        painter = testing.PixelPainter(*SIZE)
        app.draw(painter, 0, 0, *SIZE)
        (SHOTS / "record_count_rates_split.png").write_bytes(
            testing.png_encode(painter.width, painter.height, painter.px)
        )
    finally:
        model.session = None
        app.close()


def test_between_runs_the_unit_s_rates_are_named_from_the_setup(tmp_path):
    """No run: the device's own input rates, named by the setup in use (detectors whole and per
    input); an input no detector takes keeps its number."""
    from chisurf.plugins.core.acq.gui.record_settings import SETTINGS_SETUP

    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    try:
        model.settings_setup, model.setup_address = dict(_timeharp_setup()), SETTINGS_SETUP
        model.device_rates_hz = [25e6, 100.0, 200.0, 300.0, 400.0, 7.0]
        rows = {r["channel"]: (r["value"], r["unit"]) for r in model.count_rate_rows()}
        assert (
            rows["G"] == (500.0, "Hz")
            and rows["GVV"] == (400.0, "Hz")
            and rows["GVH"] == (100.0, "Hz")
        )
        assert (
            rows["R"] == (500.0, "Hz")
            and rows["RVV"] == (300.0, "Hz")
            and rows["RVH"] == (200.0, "Hz")
        )
        assert rows["Detector 4"] == (7.0, "Hz") and rows["Sync"] == (25.0, "MHz")
    finally:
        model.close()
