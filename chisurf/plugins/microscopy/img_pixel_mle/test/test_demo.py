"""The shipped demo has a known answer: two lifetime plateaus."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.plugins.microscopy.img_pixel_mle.demo import DEMO, irf_path, make_demo

tttrlib = pytest.importorskip("tttrlib")


def test_demo_is_cached_and_regenerated_on_damage(tmp_path):
    image = make_demo(tmp_path)
    stamp = image.stat().st_mtime_ns
    assert make_demo(tmp_path) == image and image.stat().st_mtime_ns == stamp
    assert irf_path(tmp_path).is_file()
    image.with_suffix(".json").write_text("{}")
    make_demo(tmp_path)
    assert "sha256" in image.with_suffix(".json").read_text()


def test_load_example_then_run_recovers_both_lifetimes(tmp_path):
    from chisurf.plugins.microscopy.img_pixel_mle.gui.model import PixelMleModel

    model = PixelMleModel()
    model.example_folder = tmp_path
    model.load_example()
    assert model.can_run() == (True, "")
    model.run()
    tau = np.asarray(model.results[0].tau)
    half = tau.shape[-1] // 2
    assert np.nanmedian(tau[..., :half]) == pytest.approx(DEMO["tau_left_ns"], rel=0.05)
    assert np.nanmedian(tau[..., half:]) == pytest.approx(DEMO["tau_right_ns"], rel=0.05)


@pytest.mark.parametrize("r0", [0.0, 0.38])
def test_the_rotation_does_not_change_the_simulated_lifetime(monkeypatch, r0):
    """VV + 2 VH is the fluorescence decay for any anisotropy, and each photon asked for is drawn."""
    from chisurf.plugins.microscopy.img_pixel_mle import demo

    monkeypatch.setitem(DEMO, "r0", r0)
    tau, n = 1.5, 1_000_000
    micro, channel = demo._micro_and_channel(np.random.default_rng(5), np.full(n, tau))
    assert micro.size == channel.size == n
    vv = channel == DEMO["parallel_channel"]
    weight = np.where(vv, 1.0, 2.0)
    delay = (micro + 0.5) * DEMO["micro_resolution_ns"] - DEMO["irf_center_ns"]
    # the period of 12.8 ns folds the photons after it back to its start
    period = DEMO["n_micro"] * DEMO["micro_resolution_ns"]
    folded = tau - period * np.exp(-(period - DEMO["irf_center_ns"]) / tau) / (
        1 - np.exp(-period / tau)
    )
    assert np.average(delay, weights=weight) == pytest.approx(folded, abs=0.01)
    r = r0 / (1 + tau / DEMO["rho_ns"])
    a, b = np.count_nonzero(vv), np.count_nonzero(~vv)
    assert (a - b) / (a + 2 * b) == pytest.approx(r, abs=0.005)


def test_load_example_releases_the_tour_step(tmp_path):
    from chisurf.plugins.microscopy.img_pixel_mle.gui.app import PixelMleApp

    app = PixelMleApp()
    try:
        app.model.example_folder = tmp_path
        app.tour.start(1)
        assert app.tour.awaiting
        app.model.load_example()
        assert not app.tour.awaiting
        assert app.model.files and app.model.irf_files
    finally:
        app.close()


def test_the_phasors_of_the_example_lie_on_the_semicircle(tmp_path):
    """The macro clock ticks once per laser pulse: the phasor tool reads the frequency from it."""
    header = tttrlib.TTTR(str(make_demo(tmp_path))).header
    period = DEMO["n_micro"] * DEMO["micro_resolution_ns"] * 1e-9
    assert header.macro_time_resolution == pytest.approx(period, rel=1e-3)


def test_the_single_pixel_tools_show_the_same_scan():
    """Their tours name its lifetimes: 1.5 ns in the left half of the image, 3.5 ns in the right."""
    pixel_demo = pytest.importorskip("chisurf.plugins.microscopy.imaging_emtk.pixel_demo")

    assert isinstance(pixel_demo.SCAN, dict), "another scan than the tours describe"
    assert (pixel_demo.SCAN["tau_left_ns"], pixel_demo.SCAN["tau_right_ns"]) == (1.5, 3.5)
