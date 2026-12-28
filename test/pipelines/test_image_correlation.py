"""Image series to a fitted correlation: known density, focus and diffusion, and honest error bars."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")

from chisurf.core.experiments.ics import ICSReader
from chisurf.plugins.microscopy.img_drift.core import write_stack_tiff
from test.pipelines.program import Program

PIXEL, N = 0.05, 64  # um; pixels per line and lines per frame
WAIST, DENSITY = 0.25, 2.0  # 1/e^2 radius in um; molecules per um^2


def _still_molecules(seed, frames=40):
    """Frames of molecules at random places, new in every frame, on a surface without edges."""
    rng = np.random.default_rng(seed)
    k = 2.0 * np.pi * np.fft.fftfreq(N, PIXEL)
    focus = np.exp(-(k[:, None] ** 2 + k[None, :] ** 2) * WAIST**2 / 8.0)  # exp(-2 r^2 / w^2)
    stack = []
    for _ in range(frames):
        hits = np.zeros((N, N))
        m = rng.poisson(DENSITY * (N * PIXEL) ** 2)
        np.add.at(hits, (rng.integers(0, N, m), rng.integers(0, N, m)), 1.0)
        light = np.fft.ifft2(np.fft.fft2(hits) * focus).real
        stack.append(rng.poisson(1200.0 * np.maximum(light, 0.0)))
    return np.array(stack, np.uint16)


def _read(folder, stack, name="series", max_frame_lag=0, pixel=10.0, line=1.0, frame=100.0):
    path = folder / f"{name}.tif"
    write_stack_tiff(stack, str(path))
    reader = ICSReader(
        pixel_duration=pixel,
        line_duration=line,
        frame_duration=frame,
        pixel_size_nm=1e3 * PIXEL,
        max_frame_lag=max_frame_lag,
    )
    return reader.read(filename=str(path))


def _fit_still(program, data):
    fit = program.fit(program.add_read(data), "ICS 2D Gaussian (2 sigma + angle)")
    program.parameters(fit)["angle"].fixed = True  # the focus is round
    return fit, program.run(fit)


def test_density_and_focus_with_errors_that_cover_them(tmp_path):
    """A lag has the photons of its neighbours: the errors were a tenth of the scatter."""
    program, found, stated = Program(), [], []
    names = ("A0", "sigma1", "sigma2")
    for seed in range(16):
        fit, info = _fit_still(program, _read(tmp_path, _still_molecules(seed)))
        p = program.parameters(fit)
        found.append([p[n].value for n in names])
        stated.append([p[n].error_estimate for n in names])
    found, stated = np.array(found), np.array(stated)
    truth = np.array([1.0 / (DENSITY * np.pi * WAIST**2), 1e3 * WAIST, 1e3 * WAIST])
    scatter = found.std(axis=0, ddof=1)
    assert np.all(np.abs(found.mean(axis=0) - truth) < 4.0 * scatter / 4.0)  # 4 errors of the mean
    # 40 series: 0.111 stated for a scatter of 0.112; 8.0 and 8.0 nm for 5.9 and 8.9 nm
    assert np.all(stated.mean(axis=0) / scatter > 0.6)
    assert np.all(stated.mean(axis=0) / scatter < 1.7)
    assert "between 40 parts of the image series" in " ".join(info["notes"])


def test_too_few_frames_for_error_bars_are_named(tmp_path):
    program = Program()
    _, info = _fit_still(program, _read(tmp_path, _still_molecules(1, frames=4)))
    assert "error bars are too small" in " ".join(info["notes"])


def test_the_parts_of_a_series_average_to_its_correlation(tmp_path):
    data = _read(tmp_path, _still_molecules(1, frames=60), max_frame_lag=2)[0]
    parts = data.meta_data["repeats"]
    assert parts.shape == (29, 3 * N * N)  # 58 pairs at the longest lag, two in each part
    first = N * N  # the lag within a frame: 60 frames in 29 parts, two of them with one more
    np.testing.assert_allclose(parts.mean(axis=0)[:first], data.y[:first], atol=0.05)
    np.testing.assert_allclose(parts.mean(axis=0)[2 * first :], data.y[2 * first :], atol=1e-5)


@pytest.mark.slow
def test_diffusion_from_a_raster_scan(tmp_path):
    from chisurf.core.fluorescence.imaging import have_simulator, simulate_clsm_diffusion

    if not have_simulator():
        pytest.skip("tttrlib was built without the photon simulator")
    scan = simulate_clsm_diffusion(2.0, n_pixel=N, n_frames=60, n_molecules=400, seed=21)
    line = 1e3 * scan.line_time
    data = _read(
        tmp_path,
        scan.images.astype(np.uint16),
        pixel=1e6 * scan.pixel_time,
        line=line,
        frame=N * line,
    )
    program = Program()
    fit = program.fit(program.add_read(data), "Image correlation (RICS/STICS/TICS/iMSD)")
    p = program.parameters(fit)
    p["w_r"].value, p["w_z"].value = scan.w_r, scan.w_z
    # Near lags only: over the whole map 16 scans give 1.65 +- 0.44, over these 1.97 +- 0.16.
    y, x = np.indices((N, N)) - N // 2
    near = (np.abs(x) <= 10) & (np.abs(y) <= 10) & ((x != 0) | (y != 0))
    program.group(fit).grouped_fits[0].mask = near.astype(float).ravel()
    program.run(fit)
    d = program.parameters(fit)["D"]
    assert 0.08 < d.error_estimate < 0.25
    assert d.value == pytest.approx(2.0, abs=3.0 * d.error_estimate)
