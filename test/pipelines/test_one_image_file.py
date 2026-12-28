"""One FLIM file and every path to the lifetime in it: 1.5 ns in the left half, 3.5 ns in the right.

Maximum likelihood per pixel, the phasor per pixel, the decay of a region taken into the program
as a TCSPC dataset, and the decay of the whole file read by the TCSPC reader must agree with the
simulation and with each other.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")
pytest.importorskip("tttrlib")

import chisurf
from chisurf.core.data import DataCurve
from test.pipelines.program import Program

TAU = (1.5, 3.5)
CHANNELS = (0, 2)


@pytest.fixture(scope="module")
def image(tmp_path_factory):
    from chisurf.plugins.microscopy.img_pixel_mle.demo import DEMO
    from chisurf.plugins.microscopy.img_pixel_mle.gui.model import PixelMleModel

    model = PixelMleModel()
    model.example_folder = tmp_path_factory.mktemp("flim")
    model.load_example()
    model.run()
    assert (DEMO["tau_left_ns"], DEMO["tau_right_ns"]) == TAU
    period = DEMO["n_micro"] * DEMO["micro_resolution_ns"]
    return str(model.files[0]), str(model.irf_files[0]), np.asarray(model.results[0].tau), period


def _halves(columns):
    return slice(0, columns // 2), slice(columns // 2, None)


def test_the_lifetime_of_every_pixel(image):
    *_, tau, _ = image
    for half, truth in zip(_halves(tau.shape[-1]), TAU):
        assert np.nanmedian(tau[..., half]) == pytest.approx(truth, rel=0.03)


def test_the_phasor_of_both_halves(image):
    from chisurf.core.fluorescence.imaging.pixel_maps import compute_windows

    path, irf, _, period = image
    maps = compute_windows(path, {"all": {"chs": list(CHANNELS)}}, "phasor", {"irf": irf})["all"]
    photons = maps["n_photons"]
    for half, truth in zip(_halves(photons.shape[-1]), TAU):
        g, s = (np.average(maps[k][:, half], weights=photons[:, half]) for k in "gs")
        wt = 2.0 * np.pi / period * truth
        assert (g, s) == pytest.approx((1.0 / (1.0 + wt**2), wt / (1.0 + wt**2)), abs=0.006)


def _reader():
    from chisurf.core.experiments.bootstrap import ensure_experiments_registered

    ensure_experiments_registered()
    reader = next(r for r in chisurf.experiment["TCSPC"].readers if str(r.name) == "TTTR-file")
    reader.reading_routine, reader.channel_numbers = "PTU", list(CHANNELS)
    reader.micro_time_coarsening = 1
    return reader


def test_the_decays_of_the_regions_and_of_the_file(image):
    from chisurf.core.fluorescence.imaging.pixel_maps import build_clsm, get_tttr
    from chisurf.plugins.microscopy.clsm.core import imaging

    path, irf_path, _, period = image
    program = Program()
    irf = program.add_read(_reader().read(irf_path))
    whole = _reader().read(path)
    assert whole[0].meta_data["excitation_period_ns"] == pytest.approx(period, rel=1e-6)

    stream = get_tttr(path)
    scan = build_clsm(stream, channels=CHANNELS)
    total = np.zeros(len(whole[0].y))
    for half, truth in zip(_halves(scan.n_pixel), TAU):
        mask = np.zeros((scan.n_lines, scan.n_pixel), np.uint8)
        mask[:, half] = 1
        x, y, _ = imaging.decay_of_selection(scan, stream, mask)
        y = np.asarray(y, dtype=float)
        total[: y.size] += y
        region = DataCurve(x=np.asarray(x), y=y, ey=np.sqrt(np.maximum(y, 1.0)), name="region")
        region.meta_data["excitation_period_ns"] = period
        fit = program.fit(program.add("TCSPC", region), "Lifetime")
        program.group(fit).grouped_fits[0].fit_range = (0, y.size)
        program.api.model_curve_set("convolve.irf", irf, fit_uid=fit)
        info = program.run(fit)
        tau = program.parameters(fit)["t0"]
        assert abs(tau.value - truth) < 4.0 * tau.error_estimate + 0.005 * truth
        assert info["chi2r"] < 1.3
    # The regions are the image, and the file holds a little more: photons between the lines.
    assert 0.9 * whole[0].y.sum() < total.sum() <= whole[0].y.sum()

    fit = program.fit(program.add_read(whole), "Lifetime")
    program.api.model_curve_set("convolve.irf", irf, fit_uid=fit)
    program.model(fit).lifetimes.append()
    info = program.run(fit)
    p = program.parameters(fit)
    for name, truth in zip(("t0", "t1"), sorted(TAU)):
        found = min((p["t0"], p["t1"]), key=lambda q: abs(q.value - truth))
        assert abs(found.value - truth) < 4.0 * found.error_estimate, name
    assert info["chi2r"] < 1.3
