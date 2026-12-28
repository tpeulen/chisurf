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
    # 40 series: 0.112 stated for a scatter of 0.111; 8.2 and 8.2 nm for 5.6 and 9.2 nm
    assert np.all(stated.mean(axis=0) / scatter > 0.6)
    assert np.all(stated.mean(axis=0) / scatter < 1.7)
    assert "between 40 parts of the image series" in " ".join(info["notes"])


@pytest.mark.parametrize(
    "frames, said",
    [(1, "a single image has no errors"), (4, "error bars are too small"), (5, "between 5 parts")],
)
def test_a_short_series_says_what_its_error_bars_are_worth(tmp_path, frames, said):
    program = Program()
    _, info = _fit_still(program, _read(tmp_path, _still_molecules(1, frames=frames)))
    assert said in " ".join(info["notes"])


def test_the_parts_of_a_series_average_to_its_correlation(tmp_path):
    data = _read(tmp_path, _still_molecules(1, frames=60), max_frame_lag=2)[0]
    parts = data.meta_data["repeats"]
    # 58 pairs at the longest lag, 2 frames; a part is longer than that, so three pairs or four
    assert parts.shape == (19, 3 * N * N)
    first = N * N
    np.testing.assert_allclose(parts.mean(axis=0)[:first], data.y[:first], atol=0.05)
    np.testing.assert_allclose(parts.mean(axis=0)[2 * first :], data.y[2 * first :], atol=0.05)


@pytest.mark.slow
@pytest.mark.parametrize(
    "diffusion, max_frame_lag, near, stated",
    [
        # Over the whole map 16 scans give 1.97 +- 0.46, over lags to 10 pixels 1.98 +- 0.14.
        (2.0, 0, 10, (0.08, 0.25)),
        # Too slow for one frame (0.13 +- 0.18); with three frame lags 10 scans give 0.0503 +- 0.0016.
        (0.05, 3, 8, (0.001, 0.004)),
    ],
)
def test_diffusion_from_a_raster_scan(tmp_path, diffusion, max_frame_lag, near, stated):
    from chisurf.core.fluorescence.imaging import have_simulator, simulate_clsm_diffusion

    if not have_simulator():
        pytest.skip("tttrlib was built without the photon simulator")
    frames = 60 if max_frame_lag == 0 else 100
    scan = simulate_clsm_diffusion(diffusion, n_pixel=N, n_frames=frames, n_molecules=400, seed=21)
    data = _read(
        tmp_path,
        scan.images.astype(np.uint16),
        max_frame_lag=max_frame_lag,
        pixel=1e6 * scan.pixel_time,
        line=1e3 * scan.line_time,
        frame=N * 1e3 * scan.line_time,
    )
    program = Program()
    fit = program.fit(program.add_read(data), "Image correlation (RICS/STICS/TICS/iMSD)")
    p = program.parameters(fit)
    p["w_r"].value, p["w_z"].value = scan.w_r, scan.w_z
    first, last = N // 2 - near, N // 2 + near
    assert program.api.set_fit_grid_range(first, last, first, last, fit_uid=fit)["ok"]
    program.run(fit)
    d = program.parameters(fit)["D"]
    assert stated[0] < d.error_estimate < stated[1]
    assert d.value == pytest.approx(diffusion, abs=3.0 * d.error_estimate)
