"""Live lifetime histograms of a PIE run: proximity ratio and anisotropy against the bursts'
mean arrival time, beside the run's own histograms."""

from __future__ import annotations

import time

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.live.lifetime import lifetime_analyzer
from chisurf.plugins.core.acq.live.setups import BurstParameters
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

POL_PIE = {
    "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
    "windows": {"prompt": [10, 250], "delayed": [250, 500]},
    "polarization_resolved": True,
}


def _names(a):
    return set(a.histograms())


def test_a_polarisation_resolved_pie_setup_gets_tau_and_anisotropy_histograms():
    a = lifetime_analyzer(
        POL_PIE,
        "pie",
        BurstParameters(20, 10, 5e-4),
        macro_clock_s=40e-9,
        micro_res_s=80e-12,
        donor="G|G",
        acceptor="R|G",
    )
    assert _names(a) == {"Proximity Ratio vs <t> G (ns)", "r G vs <t> G (ns)", "r R vs <t> R (ns)"}
    rng = np.random.default_rng(1)
    n = 20000
    macro = np.sort(rng.integers(0, 2_000_000, n)).astype(np.uint64)
    macro[:5000] = np.sort(rng.integers(1_000_000, 1_001_000, 5000))  # one dense burst region
    macro.sort()
    channel = rng.choice([0, 1, 2, 3], n).astype(np.int32)
    micro = np.where(channel % 2 == 0, rng.integers(20, 120, n), rng.integers(260, 400, n))
    a.push_np(macro, micro.astype(np.uint16), channel)
    a.flush()
    h = a.histograms()["Proximity Ratio vs <t> G (ns)"]
    assert h["counts"].sum() > 0


def test_without_windows_or_polarisation_there_is_less_to_add():
    plain = {
        "detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}},
        "windows": {"prompt": [0, 100], "delayed": [100, 200]},
    }
    a = lifetime_analyzer(
        plain,
        "pie",
        BurstParameters(20, 10, 5e-4),
        macro_clock_s=40e-9,
        micro_res_s=80e-12,
        donor="G|G",
        acceptor="R|G",
    )
    assert _names(a) == {"Proximity Ratio vs <t> G (ns)"}
    assert (
        lifetime_analyzer(
            {"detectors": {"G|G": {"chs": [0]}}},
            "two_color",
            BurstParameters(20, 10, 5e-4),
            macro_clock_s=40e-9,
            micro_res_s=80e-12,
            donor="G|G",
            acceptor="R|G",
        )
        is None
    )


def test_a_run_offers_proximity_ratio_vs_lifetime(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        ui.app.model.load_example()
        ui.draw(2)  # Advanced/Test only (Simple has no button)
        assert model.start(), model.status_detail
        end = time.monotonic() + 120
        while "Proximity Ratio vs <t> G (ns)" not in dict(model.plot_options()):
            ui.draw(1)
            model.poll(force=True)
            assert time.monotonic() < end
        model.plot_choice = "Proximity Ratio vs <t> G (ns)"
        app.focus_dock("plot_hist")
        ui.draw(3)
        model.stop()
        while model.running:
            ui.draw(1)
    finally:
        app.close()
