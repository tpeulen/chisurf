"""The G factor of a fast-rotating reference dye on a slow-rising decay.

A measured Rh110 reference (80 ps bins) rose from bin 14 and peaked at bin 36. The background
window ended 1 ns before the peak, so it took the rise for background (3270 instead of 160
counts per bin); the mean of the per-bin VV/VH ratios over the over-subtracted tail then gave
G = 2.30 instead of the 1.61 of the summed counts, and every burst's scatter-corrected
anisotropy fell by about 0.1, to negative values.
"""

from __future__ import annotations

import math

import numpy as np

from chisurf.plugins.burst.burst_analysis import samples
from chisurf.plugins.vv_vh_g_factor.core.calculations import calculate_g_factor_core

G, N, DT = 1.6, 250, 0.08


def _reference(seed=0):
    """Poisson VV / VH decays of a depolarised dye (tau 4 ns) behind a broad, slow IRF that
    starts rising ~1.7 ns before the decay's maximum, on a flat background."""
    rng = np.random.default_rng(seed)
    t = np.arange(N) * DT
    irf = np.exp(-0.5 * ((t - 3.0) / 0.45) ** 2)
    decay = np.convolve(irf, np.exp(-t / 4.0))[:N]
    decay *= 6e4 / decay.max()
    vh = rng.poisson(decay / (1 + G) + 80).astype(float)
    vv = rng.poisson(decay * G / (1 + G) + 150).astype(float)
    return vv, vh


def test_the_background_window_ends_before_the_rise():
    vv, vh = _reference()
    _region, background = samples._tail_region(vv, (0, N), DT, 1.5, vh)
    assert background is not None
    stop = int(background[1])
    # no fluorescence in the background: its mean is the flat floor, not the rise
    assert np.mean(vv[:stop]) < 150 + 5 * math.sqrt(150), np.mean(vv[:stop])


def test_the_reference_g_is_the_ratio_of_the_tail_counts():
    vv, vh = _reference()
    region, background = samples._tail_region(vv, (0, N), DT, 1.5, vh)
    result = calculate_g_factor_core(vv, vh, region, use_bg=True, bg_region_bounds=background)
    assert abs(result["g_factor"] - G) < 0.03, result["g_factor"]


def test_noisy_tail_bins_do_not_bias_the_g_factor():
    # deep in the tail VH holds a few photons per bin: the mean of per-bin ratios runs high
    rng = np.random.default_rng(1)
    vh = rng.poisson(np.full(400, 3.0)).astype(float)
    vv = rng.poisson(np.full(400, 3.0 * G)).astype(float)
    result = calculate_g_factor_core(vv, vh, [0, 399])
    assert abs(result["g_factor"] - G) < 0.1, result["g_factor"]


def test_a_sparse_reference_keeps_its_background_before_the_peak_and_reports_its_error():
    # 1 % of the photons: the rise test alone passed bins up to the peak, the tail ended after
    # five bins at the first noisy low bin, and G came out 12 with no warning
    vv, vh = _reference()
    rng = np.random.default_rng(2)
    full = samples._g_poisson_error(vv, vh, *samples._tail_region(vv, (0, N), DT, 1.5, vh))
    values, errors = [], []
    for _ in range(30):
        a = rng.binomial(vv.astype(int), 0.01).astype(float)
        b = rng.binomial(vh.astype(int), 0.01).astype(float)
        region, background = samples._tail_region(a, (0, N), DT, 1.5, b)
        peak = int(np.argmax(a))
        assert background is None or background[1] < peak - 1.0 / DT
        assert region[1] - region[0] > 10
        g = calculate_g_factor_core(
            a, b, region, use_bg=background is not None, bg_region_bounds=background
        )["g_factor"]
        values.append(g if g is not None else np.nan)
        errors.append(samples._g_poisson_error(a, b, region, background))
    assert abs(np.nanmedian(values) - G) < 0.15, np.nanmedian(values)
    # the reported error grows with the sparser data and covers the scatter of the estimates
    assert np.median(errors) > 5 * full
    assert np.nanstd(values) < 3 * np.median(errors)


def _rotating_reference(rng, tau, rho, r0, photons, g=2.0, dt=0.064, n=250):
    """Poisson VV / VH decays of a dye whose anisotropy falls from *r0* with *rho*."""
    fine = 8
    t = (np.arange(n * fine) + 0.5) * dt / fine
    irf = np.exp(-0.5 * ((t - 2.5) / 0.15) ** 2)
    decay, r = np.exp(-t / tau), r0 * np.exp(-t / rho)
    parts = [
        np.convolve(irf, decay * k)[: n * fine].reshape(n, fine).sum(axis=1)
        for k in (1 + 2 * r, (1 - r) / g)
    ]
    scale = photons / (parts[0].sum() + parts[1].sum())
    return [rng.poisson(p * scale + 3).astype(float) for p in parts]


def _g_values(tau, rho, r0, photons):
    """G of 20 simulated references, and how many bins later than 1.5 ns after the peak it starts."""
    rng = np.random.default_rng(3)
    info, setup = {"chs": [0, 1], "micro_time_ranges": [[0, 250]]}, {}
    values, later = [], []
    for _ in range(20):
        vv, vh = _rotating_reference(rng, tau, rho, r0, photons)
        result = samples._g_of(vv, vh, 0.064, info, setup, 1.5, calculate_g_factor_core)
        values.append(result["g"])
        fixed, _background = samples._tail_region(vv, (0, 250), 0.064, 1.5, vh)
        later.append(result["region"][0] - fixed[0])
    return np.array(values), np.array(later)


def test_the_tail_starts_when_the_dye_has_depolarised():
    """Alexa 647, rotation 1 ns: from 1.5 ns after the peak on, G came out 7 % too large."""
    g, later = _g_values(1.15, 1.0, 0.25, 3e6)
    assert abs(np.mean(g) / 2.0 - 1) < 0.03, np.mean(g)
    assert np.all(later > 0)


def test_a_dye_that_has_depolarised_keeps_its_tail():
    g, later = _g_values(4.0, 0.2, 0.38, 3e5)
    assert abs(np.mean(g) / 2.0 - 1) < 0.004
    assert np.count_nonzero(later) <= 3  # two standard errors are passed by chance now and then
