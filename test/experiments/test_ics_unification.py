"""RICS, STICS, TICS and iMSD are readings of one correlation carpet.

These tests pin the claim the ICS subsystem is built on: there is a single
object :math:`G(\\xi, \\psi, \\Delta)`, and the four named methods are ways of
slicing it plus the lag time the scanner assigns to each slice. If any of these
identities breaks, the subsystem has quietly become four methods again.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

from chisurf.core.experiments.ics.data import IcsSettings, IcsTiming, lag_time
from chisurf.core.experiments.ics.ics_core import compute_ics_carpet, frame_pairs
from chisurf.core.models.ics.models import image_correlation, mean_square_displacement


# --- the lag-time identity -------------------------------------------------
def test_lag_time_is_additive_over_the_three_axes():
    """Tau = |xi*tp + psi*tl - Delta*tf| holds term by term and jointly."""
    kw = dict(pixel_duration_us=10.0, line_duration_ms=3.0, frame_duration_ms=600.0)
    assert lag_time(1, 0, 0, **kw) == pytest.approx(1e-5)
    assert lag_time(0, 1, 0, **kw) == pytest.approx(3e-3)
    assert lag_time(0, 0, 1, **kw) == pytest.approx(0.6)
    assert lag_time(2, 3, 4, **kw) == pytest.approx(4 * 0.6 - 2 * 1e-5 - 3 * 3e-3)
    assert lag_time(2, 3, 4, signed=True, **kw) == pytest.approx(2 * 1e-5 + 3 * 3e-3 - 4 * 0.6)


@pytest.mark.parametrize("n_frames", [1, 2, 3])
def test_the_carpet_error_is_the_standard_error_over_the_frames(n_frames):
    """The deviation is divided by n - 1; for two frames the error is half their difference.

    Division by n made it 29 % too small for two frame pairs and 18 % for three.
    """
    stack = np.random.default_rng(3).poisson(5.0, (n_frames, 7, 8)).astype(float)
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0,)))
    fluctuation = stack - stack.mean(axis=(1, 2), keepdims=True)
    # G(xi, psi = 0) of every frame over the pixels that have a partner, written out
    single = np.array(
        [
            [np.mean(f[:, abs(xi) :] * f[:, : 8 - abs(xi)]) for xi in range(-2, 3)]
            for f in fluctuation
        ]
    )
    single /= stack.mean() ** 2
    centre = slice(8 // 2 - 2, 8 // 2 + 3)
    np.testing.assert_allclose(carpet.correlation[0, 7 // 2, centre], single.mean(axis=0))
    if n_frames == 1:
        expected = np.zeros(5)
    elif n_frames == 2:
        expected = np.abs(single[0] - single[1]) / 2
    else:
        deviation = single - single.mean(axis=0)
        expected = np.sqrt((deviation**2).sum(axis=0) / (3 - 1) / 3)
    np.testing.assert_allclose(carpet.error[0, 7 // 2, centre], expected, atol=1e-12)


def test_a_carpet_element_pairs_the_displaced_pixel_with_the_later_frame():
    """Element (xi, psi, Delta) holds I_i(r + lag) I_{i+Delta}(r), written out on noise.

    This is what gives the frame term of the lag time the sign opposite to the
    pixel and line terms.
    """
    stack = np.random.default_rng(0).poisson(5.0, (6, 7, 8)).astype(float)
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0, 1, 2)))
    fluctuation = stack - stack.mean(axis=(1, 2), keepdims=True)
    for k, delta in enumerate(carpet.frame_lags):
        for xi, psi, value in zip(
            carpet.pixel_shift.ravel(), carpet.line_shift.ravel(), carpet.correlation[k].ravel()
        ):
            # the pixels r for which r + lag is a pixel of the image too
            rows, cols = np.mgrid[0:7, 0:8]
            inside = (0 <= rows + psi) & (rows + psi < 7) & (0 <= cols + xi) & (cols + xi < 8)
            r = rows[inside], cols[inside]
            moved = r[0] + int(psi), r[1] + int(xi)
            pairs = [
                fluctuation[i][moved] * fluctuation[i + delta][r] for i in range(len(stack) - delta)
            ]
            assert value * stack.mean() ** 2 == pytest.approx(np.mean(pairs))


def test_lag_time_spans_six_decades_within_one_frame():
    """One RICS map alone covers µs to ms, which is why it sees diffusion."""
    fast = float(lag_time(1, 0, 0, pixel_duration_us=10.0, line_duration_ms=3.0))
    slow = float(lag_time(0, 100, 0, pixel_duration_us=10.0, line_duration_ms=3.0))
    assert slow / fast == pytest.approx(3e4)


def test_frame_pairs_shrink_with_lag():
    """A stack of n frames realises n - Delta pairs at lag Delta."""
    assert frame_pairs(5, 0) == [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4)]
    assert frame_pairs(5, 2) == [(0, 2), (1, 3), (2, 4)]
    assert frame_pairs(5, 5) == []


# --- the carpet is one object ---------------------------------------------
@pytest.fixture(scope="module")
def stack() -> np.ndarray:
    """Return a small synthetic image stack with spatial correlation."""
    rng = np.random.default_rng(20260725)
    base = rng.poisson(20.0, size=(12, 32, 32)).astype(float)
    # Smooth each frame so neighbouring pixels correlate.
    for k in range(base.shape[0]):
        base[k] = (base[k] + np.roll(base[k], 1, axis=0) + np.roll(base[k], 1, axis=1)) / 3.0
    return base


def test_rics_map_is_the_zero_frame_lag_slice(stack):
    """Correlating only lag 0 gives exactly the lag-0 slice of a bigger carpet."""
    rics_only = compute_ics_carpet(stack, IcsSettings(frame_lags=(0,)))
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0, 1, 2)))

    assert rics_only.shape[0] == 1
    assert carpet.shape[0] == 3
    np.testing.assert_allclose(carpet.rics_map(), rics_only.rics_map())


def test_stics_slices_are_addressable_by_lag(stack):
    """stics_map(d) selects the slice whose frame lag is d."""
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0, 1, 3)))
    np.testing.assert_array_equal(carpet.frame_lags, [0, 1, 3])
    for k, d in enumerate(carpet.frame_lags):
        np.testing.assert_allclose(carpet.stics_map(int(d)), carpet.correlation[k])
    # An unavailable lag resolves to the nearest one rather than failing.
    np.testing.assert_allclose(carpet.stics_map(2), carpet.correlation[1])


def test_tics_curve_is_the_zero_spatial_lag_column(stack):
    """TICS is the carpet read down the Delta axis at xi = psi = 0."""
    timing = IcsTiming(
        pixel_duration_us=5.0, line_duration_ms=1.0, frame_duration_ms=50.0, pixel_size_nm=50.0
    )
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0, 1, 2, 3), timing=timing))
    tau, g = carpet.tics_curve()

    iy, ix = carpet.zero_lag_index()
    assert carpet.pixel_shift[iy, ix] == 0.0
    assert carpet.line_shift[iy, ix] == 0.0
    np.testing.assert_allclose(g, carpet.correlation[:, iy, ix])
    np.testing.assert_allclose(tau, np.array([0.0, 0.05, 0.10, 0.15]))


def test_carpet_ravel_matches_the_flattened_correlation(stack):
    """The fit vector is the carpet in C order, so a fit sees every lag."""
    carpet = compute_ics_carpet(stack, IcsSettings(frame_lags=(0, 1)))
    flat = carpet.ravel()
    assert flat.size == np.prod(carpet.shape)
    np.testing.assert_allclose(flat.reshape(carpet.shape), carpet.correlation)


def test_more_lags_than_frames_is_rejected_not_silently_truncated():
    """A stack too short for any requested lag raises rather than guessing."""
    tiny = np.ones((2, 8, 8), dtype=float)
    with pytest.raises(ValueError):
        compute_ics_carpet(tiny, IcsSettings(frame_lags=(5, 6)))


def test_lag_grids_follow_the_map_order(stack):
    """Declining the fftshift moves the maps *and* their lag grids together.

    The grids are the coordinates of the carpet: every consumer pairs a map
    element with the lag at the same index. If the maps stay in FFT order while
    the grids describe a centred map, ``zero_lag_index`` points at a lag that is
    not zero and the TICS decay is read off the wrong carpet column.
    """
    settings = IcsSettings(frame_lags=(0, 1))
    shifted = compute_ics_carpet(stack, settings, use_fftshift=True)
    unshifted = compute_ics_carpet(stack, settings, use_fftshift=False)

    # Unshifted: the zero lag sits at [0, 0] and the grids say so.
    assert unshifted.zero_lag_index() == (0, 0)
    assert unshifted.pixel_shift[0, 0] == 0.0
    assert unshifted.line_shift[0, 0] == 0.0
    # Shifted: the zero lag sits at the centre and the grids say so.
    iy, ix = shifted.zero_lag_index()
    assert (iy, ix) == (shifted.shape[1] // 2, shifted.shape[2] // 2)

    # Same carpet either way: the value at the zero lag, and the whole map up to
    # the shift, agree.
    np.testing.assert_allclose(unshifted.correlation[:, 0, 0], shifted.correlation[:, iy, ix])
    np.testing.assert_allclose(
        np.fft.fftshift(unshifted.correlation, axes=(1, 2)), shifted.correlation
    )
    np.testing.assert_allclose(np.fft.fftshift(unshifted.pixel_shift), shifted.pixel_shift)
    np.testing.assert_allclose(np.fft.fftshift(unshifted.line_shift), shifted.line_shift)
    # ... and so do the two readings that consume the grids.
    np.testing.assert_allclose(unshifted.tics_curve()[1], shifted.tics_curve()[1])
    np.testing.assert_allclose(
        np.fft.fftshift(unshifted.lag_time_grid(), axes=(1, 2)),
        shifted.lag_time_grid(),
    )


def test_non_contiguous_roi_slice_is_handled(stack):
    """An ROI view of a larger stack correlates without corrupting memory."""
    view = stack[:, 4:20, 4:20]
    assert not view.flags["C_CONTIGUOUS"]
    carpet = compute_ics_carpet(view, IcsSettings(frame_lags=(0, 2)))
    assert np.isfinite(carpet.correlation).all()


# --- the model spans the same three axes ----------------------------------
def test_model_zero_frame_lag_reproduces_a_rics_surface():
    """Evaluating the model at Delta = 0 is a RICS model, term for term."""
    xi, psi = np.meshgrid(np.arange(-6, 7, dtype=float), np.arange(-6, 7, dtype=float))
    kw = dict(
        n=2.0,
        diffusion_coefficient=1.5,
        w_r=0.25,
        w_z=1.0,
        pixel_duration=11.1,
        line_duration=3.33,
        pixel_size=50.0,
    )

    rics = image_correlation(xi, psi, 0.0, **kw)
    carpet = image_correlation(xi[None], psi[None], np.zeros((1, 1, 1)), **kw)
    np.testing.assert_allclose(carpet[0], rics)


def test_model_amplitude_is_gamma_over_n_at_zero_lag():
    """G(0,0,0) = gamma/N, with gamma set by the detection geometry."""
    g3d = float(image_correlation(0.0, 0.0, 0.0, n=4.0, w_r=0.25))
    assert g3d == pytest.approx(2.0**-1.5 / 4.0)
    g2d = float(image_correlation(0.0, 0.0, 0.0, n=4.0, w_r=0.25, two_d=True))
    assert g2d == pytest.approx(0.5 / 4.0)


def test_model_slice_width_is_the_imsd():
    """The Gaussian width of slice Delta is w_r^2 + MSD(tau): that is iMSD.

    With the pixel and line times set to zero the lag time within a slice is a
    constant ``Delta * t_frame``, so each slice is a pure Gaussian and its width
    can be read exactly. Recovering ``4*D*tau`` from the width is precisely what
    an iMSD analysis does, one slice at a time.
    """
    d_coeff, w_r, frame_ms, pixel_nm = 3.0, 0.30, 20.0, 60.0
    xi = np.array([0.0, 4.0])
    psi = np.zeros_like(xi)

    for delta in (1.0, 2.0, 5.0):
        g = image_correlation(
            xi,
            psi,
            delta,
            n=1.0,
            diffusion_coefficient=d_coeff,
            pixel_duration=0.0,
            line_duration=0.0,
            frame_duration=frame_ms,
            pixel_size=pixel_nm,
            w_r=w_r,
            w_z=1e6,
        )
        # width W from the Gaussian ratio: g(d)/g(0) = exp(-d^2 / W)
        distance_um = xi[1] * pixel_nm * 1e-3
        width = -(distance_um**2) / np.log(g[1] / g[0])

        tau = delta * frame_ms * 1e-3
        assert width - w_r**2 == pytest.approx(
            float(mean_square_displacement(tau, d_coeff)), rel=1e-9
        )
        assert width - w_r**2 == pytest.approx(4.0 * d_coeff * tau, rel=1e-9)


def test_anomalous_exponent_bends_the_msd():
    """Alpha = 1 is normal diffusion; alpha != 1 is the anomalous/iMSD case."""
    tau = np.array([0.1, 0.4, 1.6])
    np.testing.assert_allclose(mean_square_displacement(tau, 2.0, 1.0), 8.0 * tau)
    sub = mean_square_displacement(tau, 2.0, 0.5)
    np.testing.assert_allclose(sub, 8.0 * np.sqrt(tau))
    # Subdiffusion falls below normal diffusion at long lags.
    assert sub[-1] < float(mean_square_displacement(tau, 2.0, 1.0)[-1])


def test_neutral_values_switch_optional_terms_off():
    """Blinking, immobile and flow terms vanish at their neutral values."""
    xi, psi = np.meshgrid(np.arange(-4, 5, dtype=float), np.arange(-4, 5, dtype=float))
    base = image_correlation(xi, psi, 0.0, n=3.0, diffusion_coefficient=2.0)
    for extra in (
        {"a_triplet": 0.0},
        {"n_immobile": 0.0},
        {"v_x": 0.0, "v_y": 0.0},
        {"alpha": 1.0},
    ):
        np.testing.assert_allclose(
            image_correlation(xi, psi, 0.0, n=3.0, diffusion_coefficient=2.0, **extra),
            base,
        )


def test_flow_displaces_the_peak_along_the_scan_axis():
    """Flow shifts the peak, against the flow as in the carpet (see its velocity())."""
    xi = np.arange(-10, 11, dtype=float)
    psi = np.zeros_like(xi)
    kw = dict(
        n=1.0,
        diffusion_coefficient=0.01,
        w_r=0.3,
        w_z=1e6,
        pixel_duration=0.0,
        line_duration=0.0,
        frame_duration=100.0,
        pixel_size=100.0,
    )

    still = image_correlation(xi, psi, 2.0, v_x=0.0, **kw)
    flowing = image_correlation(xi, psi, 2.0, v_x=2.0, **kw)
    assert int(np.argmax(still)) == 10  # centred on zero lag
    assert int(np.argmax(flowing)) == 10 - 4  # 2 um/s for 0.2 s, in pixels of 0.1 um


def raster_scan(velocity, diffusion, n_frames, seed, n=48, pixel_um=0.05, waist=0.2):
    """Expected intensity of drifting and diffusing particles, read pixel by pixel."""
    rng = np.random.default_rng(seed)
    pixel_time, line_time, box = 10e-6, 2e-3, 5.0
    grid = 1.0 + np.arange(n) * pixel_um
    r = rng.uniform(0.0, box, (150, 2))
    stack = np.zeros((n_frames, n, n))
    for frame in range(n_frames):
        for line in range(n):
            x = (r[:, 0] + velocity[0] * pixel_time * np.arange(n)[:, None]) % box
            across = np.exp(-2.0 * (r[:, 1] - grid[line]) ** 2 / waist**2)
            stack[frame, line] = np.exp(-2.0 * (x - grid[:, None]) ** 2 / waist**2) @ across
            step = rng.normal(0.0, np.sqrt(2.0 * diffusion * line_time), r.shape)
            r = (r + np.asarray(velocity) * line_time + step) % box
    return stack


@pytest.mark.parametrize("frame_lag, velocity", [(0, (15.0, 6.0)), (1, (2.0, -1.0))])
def test_a_fit_returns_the_velocity_of_the_sample(frame_lag, velocity):
    """Known truth: a simulated raster scan of particles with flow.

    At Delta = 1 the fitted velocity had the wrong sign (Flow Maps gave the right
    one). In a RICS map the flow term used the unsigned lag time, which fits only
    half of the map, and the fit gave no flow at all.
    """
    from scipy.optimize import least_squares

    carpet = compute_ics_carpet(
        raster_scan(velocity, 0.15, 100, seed=1), IcsSettings(frame_lags=(0, 1))
    )
    near = (np.abs(carpet.pixel_shift) <= 12) & (np.abs(carpet.line_shift) <= 12)
    data = carpet.correlation[frame_lag][near]

    def residuals(p):
        curve = image_correlation(
            carpet.pixel_shift[near],
            carpet.line_shift[near],
            frame_lag,
            n=1.0,
            diffusion_coefficient=abs(p[1]),
            pixel_duration=10.0,
            line_duration=2.0,
            frame_duration=96.0,
            pixel_size=50.0,
            w_r=0.2,
            v_x=p[2],
            v_y=p[3],
            two_d=True,
        )
        return p[0] * curve + p[4] - data

    fits = [
        least_squares(residuals, [2.0 * data.max(), 0.3, sx, sy, 0.0], x_scale=[1, 0.1, 1, 1, 1])
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
    ]
    best = min(fits, key=lambda fit: fit.cost)
    np.testing.assert_allclose(best.x[2:4], velocity, rtol=0.25)


# --- regions must not change the amplitude ---------------------------------
def _g_zero(carpet) -> float:
    """Return G at zero spatial lag of the first frame-lag slice."""
    m = carpet.correlation[0]
    ny, nx = m.shape
    return float(m[ny // 2, nx // 2])


def test_a_region_does_not_change_the_particle_number(stack):
    """The same sample must report the same G(0) however much of it is analysed.

    ``G(0)`` scales as ``1/N_particles``, so an amplitude that moves with the
    size of the region is a wrong concentration. Two things used to break this:
    the normalisation took ``<I>`` and ``N`` over the enclosing rectangle rather
    than the selected pixels, and the region was applied by *zeroing* pixels,
    which leaves them in the correlator's sum and in its frame-average
    subtraction. Before the fix a half-frame region reported 1.66x the
    full-frame amplitude.
    """
    from chisurf.core.roi import RectangleROI

    settings = IcsSettings(frame_lags=(0,))
    full = _g_zero(compute_ics_carpet(stack, settings))
    ny, nx = stack.shape[1], stack.shape[2]

    for name, roi in (
        ("upper half", RectangleROI(-0.5, -0.5, nx - 0.5, ny / 2 - 0.5)),
        ("left half", RectangleROI(-0.5, -0.5, nx / 2 - 0.5, ny - 0.5)),
        ("quadrant", RectangleROI(-0.5, -0.5, nx / 2 - 0.5, ny / 2 - 0.5)),
    ):
        got = _g_zero(compute_ics_carpet(stack, settings, mask=roi))
        assert got == pytest.approx(full, rel=0.10), (
            f"{name} region moved G(0) from {full:.4f} to {got:.4f}"
        )


@pytest.mark.parametrize("mean, size", [(0.01, 64), (0.02, 64), (0.05, 16), (3.0, 32)])
@pytest.mark.parametrize("subtract_average", ["frame", "stack", ""])
def test_the_amplitude_does_not_depend_on_the_brightness(mean, size, subtract_average):
    """Counts without any structure: G is 1 / <counts> at the zero lag and 0 everywhere else.

    The map was divided by <I>^2 only when its median exceeded 1. Dim or small images did not reach
    that: 83 instead of 50 at 0.02 counts per pixel, 40 instead of 100 at 0.01.
    """
    n_frames = 400
    counts = np.random.default_rng(1).poisson(mean, (n_frames, size, size)).astype(float)
    carpet = compute_ics_carpet(counts, IcsSettings(subtract_average=subtract_average))
    iy, ix = carpet.zero_lag_index()
    assert carpet.correlation[0, iy, ix] == pytest.approx(1.0 / counts.mean(), rel=0.03)
    others = np.delete(carpet.correlation[0].ravel(), iy * size + ix)
    error = np.delete(carpet.error[0].ravel(), iy * size + ix)
    assert abs(np.average(others, weights=error**-2)) < 0.01 / mean  # no pedestal
    assert (others / error).std() == pytest.approx(1.0, abs=0.1)


def test_no_pixel_is_paired_with_the_opposite_edge():
    """A bright left and a bright right edge are far apart, not neighbours."""
    rng = np.random.default_rng(2)
    stack = np.ones((200, 32, 32))
    edge = rng.poisson(5.0, (200, 32)).astype(float)
    stack[:, :, 0] += edge
    stack[:, :, -1] += edge  # the same fluctuation on both sides
    options = IcsSettings(subtract_average="stack")
    linear = compute_ics_carpet(stack, options)
    periodic = compute_ics_carpet(stack, options, periodic=True)
    row = linear.zero_lag_index()[0]
    one = (np.abs(linear.pixel_shift[row]) == 1.0).nonzero()[0]
    top = linear.correlation[0].max()
    assert np.abs(linear.correlation[0, row, one]).max() < 0.02 * top
    assert periodic.correlation[0, row, one].min() > 0.3 * periodic.correlation[0].max()


def test_the_shape_of_a_region_does_not_change_the_map(stack):
    """A disc gives the map of the full field: its pixels are paired with each other only.

    The corners of the disc's box used to take part as pixels without light.
    """
    ny, nx = stack.shape[1:]
    rows, cols = np.mgrid[0:ny, 0:nx]
    disc = (rows - 15.5) ** 2 + (cols - 15.5) ** 2 < 12.0**2
    many = np.concatenate([np.roll(stack, k, axis=2) for k in range(0, 32, 4)])
    settings = IcsSettings(frame_lags=(0,))
    full = compute_ics_carpet(many, settings)
    part = compute_ics_carpet(many, settings, mask=disc)
    for xi, psi in ((0, 0), (1, 0), (0, 1), (1, -1), (3, 2)):
        a, b = (
            float(c.correlation[0][(c.pixel_shift == xi) & (c.line_shift == psi)][0])
            for c in (full, part)
        )
        assert b == pytest.approx(a, abs=0.05 * full.correlation[0].max()), (xi, psi)
    # no two pixels of a diagonal line are neighbours in a row: no value there, and no weight
    line = compute_ics_carpet(many, settings, mask=np.eye(32, dtype=bool))
    beside = (line.pixel_shift == 1) & (line.line_shift == 0)
    assert line.correlation[0][beside] == 0.0 and np.isinf(line.error[0][beside])


def test_the_frame_time_of_a_region_is_that_of_the_whole_image(stack):
    """The scanner reads all lines, however few of them the region holds."""
    from chisurf.core.roi import RectangleROI

    timing = IcsTiming(line_duration_ms=2.0)
    region = RectangleROI(-0.5, -0.5, 31.5, 7.5)
    for kw in ({"mask": region}, {}):
        settings = IcsSettings(timing=timing, y_range=None if kw else (4, 12))
        assert compute_ics_carpet(stack, settings, **kw).timing.frame_duration_ms == 32 * 2.0


def test_the_reader_leaves_the_shot_noise_out_of_the_fit(stack, tmp_path):
    """At the zero lag of one frame every photon meets itself: that point has no weight."""
    from chisurf.core.experiments.ics import NO_WEIGHT, ICSReader

    reader = ICSReader(reading_routine=None, max_frame_lag=2)
    reader._load_images = lambda *args: stack
    path = tmp_path / "stack.tif"
    path.touch()
    curve = reader.read(str(path))[0]
    error = np.asarray(curve.ey).reshape(3, 32, 32)
    assert error[0, 16, 16] == NO_WEIGHT
    assert np.count_nonzero(error == NO_WEIGHT) == 1  # frame lags have no shot noise
    assert error[error != NO_WEIGHT].max() < 1.0


def test_a_rectangular_region_is_cropped_not_zeroed(stack):
    """A region shrinks the correlated field, rather than blanking part of it.

    The distinction is not cosmetic: a zeroed pixel still contributes to the
    correlation sum and to the mean that is subtracted from every other pixel.
    """
    from chisurf.core.roi import RectangleROI

    settings = IcsSettings(frame_lags=(0,))
    ny, nx = stack.shape[1], stack.shape[2]
    carpet = compute_ics_carpet(
        stack, settings, mask=RectangleROI(-0.5, -0.5, nx / 2 - 0.5, ny / 2 - 0.5)
    )
    assert carpet.correlation.shape[1:] == (ny // 2, nx // 2)


def test_an_empty_region_is_rejected(stack):
    """A region that selects nothing is an error, not an empty correlation."""
    from chisurf.core.roi import ThresholdROI

    with pytest.raises(ValueError, match="no pixels"):
        compute_ics_carpet(
            stack,
            IcsSettings(frame_lags=(0,)),
            mask=ThresholdROI(low=float(stack.max()) + 1.0),
        )


# --- a configured dwell time is the user's, not the file's ------------------
_CLSM_HT3 = pathlib.Path(__file__).parents[1] / "data" / "clsm" / "PQ_Olympus_MFIS.ht3"


def _timing(**reader_kwargs):
    """The scan times of the curve read from the shipped scan: µs, ms, ms; and its warnings."""
    from chisurf.core.experiments.ics import ICSReader

    reader = ICSReader(reading_routine="HT3", **reader_kwargs)
    for _ in range(2):  # the second read takes the images from the cache
        meta = reader.read(str(_CLSM_HT3))[0].meta_data
    ics = meta["ics"]
    keys = ("pixel_duration_us", "line_duration_ms", "frame_duration_ms")
    return tuple(ics[k] for k in keys), meta["warnings"]


@pytest.mark.skipif(not _CLSM_HT3.exists(), reason="CLSM test file not available")
def test_unset_scan_times_are_measured_from_the_markers():
    """20 µs per pixel, a line every 6.24 ms, a frame every 1.66 s: the times of the scanner.

    The header of this file says one clock per pixel, 0.03 µs, which was taken for the dwell time.
    """
    times, warnings = _timing()
    assert times == pytest.approx((20.0, 6.24, 1659.84), rel=1e-3)
    assert not warnings


@pytest.mark.skipif(not _CLSM_HT3.exists(), reason="CLSM test file not available")
def test_a_configured_scan_time_wins_over_the_file():
    """The fields correct the times, on this read and the next."""
    assert _timing(pixel_duration=7.0)[0] == pytest.approx((7.0, 6.24, 1659.84), rel=1e-3)
    # a frame lasts as long as its 256 lines
    assert _timing(line_duration=2.0)[0] == pytest.approx((20.0, 2.0, 512.0), rel=1e-3)
    assert _timing(frame_duration=900.0)[0] == pytest.approx((20.0, 6.24, 900.0), rel=1e-3)


def test_an_image_without_scan_times_says_what_is_assumed(stack, tmp_path):
    """A TIFF stack has no markers: the defaults apply, and the curve carries the warning."""
    from chisurf.core.experiments.ics import ICSReader

    assert ICSReader()._effective_timing() == (11.1, 3.33, 0.0)
    path = tmp_path / "stack.tif"
    path.touch()

    def warnings(**settings):
        reader = ICSReader(reading_routine=None, **settings)
        reader._load_images = lambda *args: stack
        return reader.read(str(path))[0].meta_data["warnings"]

    (warning,) = warnings()
    assert "11.1 µs per pixel and 3.33 ms per line assumed" in warning
    assert "per pixel" not in warnings(pixel_duration=5.0)[0]
    assert warnings(pixel_duration=5.0, line_duration=1.0) == []


@pytest.mark.skipif(not _CLSM_HT3.exists(), reason="CLSM test file not available")
def test_the_form_names_the_source_of_each_scan_time():
    """Measured from the markers, entered, or the lines of a frame times the line time."""
    from chisurf.core.experiments.ics import ICSReader

    reader = ICSReader(reading_routine="HT3", pixel_size_nm=40.0)
    assert reader.scan_times_quiet and reader.scan_times_text() == ""
    reader.read(str(_CLSM_HT3))
    assert not reader.scan_times_quiet
    text = reader.scan_times_text()
    assert text.startswith(
        f"{_CLSM_HT3.name}: 20 µs per pixel (measured), 6.24 ms per line (measured), "
        "1660 ms per frame (measured)."
    )
    assert "assumed" not in text and "no scan times" not in text
    reader.line_duration_ms = 2.0
    reader.read(str(_CLSM_HT3))
    assert (
        "2 ms per line (entered), 512 ms per frame (256 × line time)." in reader.scan_times_text()
    )
    assert "_scan_times_used" not in reader._reader_settings_dict()
