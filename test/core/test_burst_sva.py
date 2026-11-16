"""Stoichiometry variance analysis (``chisurf.core.fluorescence.burst.sva``) and the burst cleanup.

Synthetic µs-ALEX bursts: photons arrive at a constant rate, the alternation (period P) decides
whether a photon is donor- or acceptor-excited, and the molecule's brightness under each laser
decides whether it is emitted. Bursts of one molecule with constant stoichiometry give a flat
p-value histogram; a burst that turns from donor-only into acceptor-only half-way is flagged.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.burst import cleanup, sva

PERIOD = 8000  # macro-time ticks of the alternation (100 µs at 12.5 ns)


def _burst(rng, t0, duration, rate_green, rate_red, switch=None):
    """Photon macro times and excitation of one burst (``True``: donor excitation).

    *rate_green* / *rate_red* are the emission rates (photons per tick) under each laser; with
    *switch* the molecule is donor-only before ``switch * duration`` and acceptor-only after.
    """
    top = max(rate_green, rate_red) * (2 if switch is not None else 1)
    t = np.sort(rng.uniform(0, duration, rng.poisson(top * duration))).astype(np.int64)
    green_half = (t % PERIOD) < PERIOD // 2
    rg, rr = np.full(t.size, rate_green), np.full(t.size, rate_red)
    if switch is not None:
        late = t >= switch * duration
        rg = np.where(late, 0.0, rate_green + rate_red)
        rr = np.where(late, rate_green + rate_red, 0.0)
    emitted = rng.random(t.size) < np.where(green_half, rg, rr) / top
    return t[emitted] + t0, green_half[emitted]


def _bursts(rng, n_bursts, s=0.5, switch_every=0, duration=40 * PERIOD, total=400.0):
    """Concatenated photon stream of *n_bursts*, and the first/last photon indices."""
    rate = total / duration  # photons per tick, averaged over the two half-periods
    times, green, first, last = [], [], [], []
    t0, index = 0, 0
    for b in range(n_bursts):
        switch = 0.5 if switch_every and b % switch_every == 0 else None
        t, g = _burst(rng, t0, duration, 2 * s * rate, 2 * (1 - s) * rate, switch)
        times.append(t)
        green.append(g)
        first.append(index)
        last.append(index + t.size - 1)
        index += t.size
        t0 = int(t[-1]) + 50 * PERIOD
    return np.concatenate(times), np.concatenate(green), np.asarray(first), np.asarray(last)


def test_constant_stoichiometry_gives_a_flat_p_value_histogram():
    rng = np.random.default_rng(7)
    macro, green, first, last = _bursts(rng, 3000)
    counts = sva.sva_from_photons(macro, green, ~green, first, last, 2 * PERIOD, n_min=5)
    p, phi0 = sva.quasi_binomial_p(counts["chi2"], counts["dof"])
    tested = np.isfinite(p)
    assert tested.mean() > 0.95
    assert phi0 == pytest.approx(1.0, abs=0.1), "a pure binomial population has no excess dispersion"
    hist, _ = np.histogram(p[tested], bins=10, range=(0, 1))
    expected = tested.sum() / 10
    assert np.all(np.abs(hist - expected) < 5 * np.sqrt(expected)), hist
    assert np.mean(p[tested] < 0.01) < 0.025
    assert np.nanmedian(counts["s"]) == pytest.approx(0.5, abs=0.02)
    # the window-S scatter is the shot noise of the window photon number
    expected_sd = sva.shot_noise_sd(0.5, np.nanmedian(counts["n_window"]))
    assert np.nanmedian(counts["s_sd"]) == pytest.approx(float(expected_sd), rel=0.15)


def test_a_burst_that_turns_from_donor_only_into_acceptor_only_is_flagged():
    rng = np.random.default_rng(11)
    macro, green, first, last = _bursts(rng, 1000, switch_every=50)
    counts = sva.sva_from_photons(macro, green, ~green, first, last, 2 * PERIOD, n_min=5)
    p, _phi0 = sva.quasi_binomial_p(counts["chi2"], counts["dof"])
    switched = np.arange(first.size) % 50 == 0
    assert np.all(p[switched] < 1e-6), p[switched]
    assert np.mean(p[~switched] < 0.01) < 0.03


def test_quasi_binomial_null_absorbs_the_dispersion_the_population_shares():
    """chi2 inflated by a common factor (focus mismatch, background): binomial over-flags, quasi does not."""
    from scipy import stats

    rng = np.random.default_rng(3)
    dof = rng.integers(3, 30, 5000)
    chi2 = 1.6 * rng.chisquare(dof)
    plain = stats.chi2.sf(chi2, dof)
    p, phi0 = sva.quasi_binomial_p(chi2, dof)
    assert phi0 == pytest.approx(1.6, rel=0.05)
    assert np.mean(plain < 0.01) > 0.1
    assert np.mean(p < 0.01) == pytest.approx(0.01, abs=0.006)


def test_untestable_bursts_keep_their_row():
    macro = np.arange(0, 10 * PERIOD, PERIOD // 10, dtype=np.int64)
    green = np.ones(macro.size, bool)
    green[::2] = False
    first, last = np.array([0, 5]), np.array([4, macro.size - 1])  # the first is shorter than 2 windows
    counts = sva.sva_from_photons(macro, green, ~green, first, last, 2 * PERIOD, n_min=5)
    assert counts["chi2"].shape == (2,)
    assert np.isnan(counts["chi2"][0]) and counts["dof"][0] == 0
    assert counts["dof"][1] >= 1


def test_window_is_whole_periods_under_alex_and_a_time_under_pie():
    class Header:
        macro_time_resolution = 12.5e-9
        micro_time_resolution = 12.5e-9
        number_of_micro_time_channels = PERIOD

    assert sva.window_ticks(Header(), periods=2) == (2 * PERIOD, pytest.approx(200e-6))
    assert sva.window_ticks(Header(), window_ms=0.25)[0] == 3 * PERIOD  # rounded up to whole periods

    class Pie:
        macro_time_resolution = 25e-9
        micro_time_resolution = 6.1e-12
        number_of_micro_time_channels = 4096

    ticks, seconds = sva.window_ticks(Pie())
    assert seconds == pytest.approx(sva.PIE_WINDOW_S)
    assert sva.window_ticks(Pie(), window_ms=0.5)[1] == pytest.approx(0.5e-3)


def test_tukey_fences_remove_the_bright_tail_and_the_sva_flags():
    rng = np.random.default_rng(5)
    n = 2000
    photons = np.exp(rng.normal(np.log(120), 0.4, n))
    photons[:40] *= 20  # aggregates
    values = {
        "photons": photons,
        "duration": rng.gamma(4.0, 0.5, n),
        "tgx_trr": np.abs(rng.normal(0, 0.05, n)),
        "alex_2cde": rng.gamma(3.0, 4.0, n),
        "sva_static": (rng.random(n) > 0.02).astype(float),
    }
    selected = np.ones(n, bool)
    keep, thresholds, removed = cleanup.cleanup_mask(values, selected)
    assert not keep[:40].any(), "every aggregate is above the fence on log N"
    assert set(thresholds) == {"|TGX-TRR| (ms)", "ALEX-2CDE", "Number of Photons", "Duration (ms)", "SVA"}
    assert thresholds["Number of Photons"] > 120
    assert removed["SVA"] == int((values["sva_static"] < 0.5).sum())
    assert 0.8 < keep.mean() < 0.97
    # FRET-2CDE is declared but not cut
    assert any(c["source"] == "fret_2cde" and not c["cut"] for c in cleanup.CUTS)


def test_declared_columns_match_the_result_attributes():
    assert all(hasattr(sva.SvaResult, c["source"]) or c["source"] in sva.SvaResult.__dataclass_fields__ for c in sva.COLUMNS)
    assert {c["column"] for c in cleanup.COLUMNS} >= {"Cleanup keep", "Cleanup selected"}


def test_static_region_flags_the_switching_burst_and_keeps_static_ones():
    """The keep rule: window-S SD above the burst's simulated 99 % static bound."""
    rng = np.random.default_rng(11)
    macro, green, first, last = _bursts(rng, 1000, switch_every=50)
    counts = sva.sva_from_photons(macro, green, ~green, first, last, 2 * PERIOD, n_min=5)
    _p, phi0 = sva.quasi_binomial_p(counts["chi2"], counts["dof"])
    bound = sva.static_bound(counts["window_n"], counts["window_owner"], counts["s"], phi0)
    outside = np.isfinite(bound) & (counts["s_sd"] > bound)
    switched = np.arange(first.size) % 50 == 0
    assert outside[switched].all()
    assert outside[~switched].mean() < 0.03
