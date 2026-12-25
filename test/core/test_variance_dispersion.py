"""A ratio's dispersion over time windows (what the declared ``sva`` analysis computes, on the
generic engine of ``chisurf.core.fluorescence.burst.variance``) and the burst cleanup.

Synthetic µs-ALEX bursts: photons arrive at a constant rate, the alternation (period P) decides
whether a photon is donor- or acceptor-excited, and the molecule's brightness under each laser
decides whether it is emitted. Bursts of one molecule with constant stoichiometry give a flat
p-value histogram; a burst that turns from donor-only into acceptor-only half-way is flagged.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.burst import cleanup, variance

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


def _windows(macro, green, first, last, width=2 * PERIOD, n_min=5):
    """Windows of *width* ticks, the donor-excitation fraction per window (the NumPy engine)."""
    return variance.burst_variance(
        first,
        last,
        green,
        ~green,
        time_axis=macro,
        mode="time",
        window_ticks=float(width),
        min_photons=n_min,
        ddof=1,
        native=False,
    )


def test_constant_stoichiometry_gives_a_flat_p_value_histogram():
    rng = np.random.default_rng(7)
    macro, green, first, last = _bursts(rng, 3000)
    r = _windows(macro, green, first, last)
    p, phi0 = variance.quasi_binomial(r.chi2, r.dof)
    tested = np.isfinite(p)
    assert tested.mean() > 0.95
    assert phi0 == pytest.approx(1.0, abs=0.1), (
        "a pure binomial population has no excess dispersion"
    )
    hist, _ = np.histogram(p[tested], bins=10, range=(0, 1))
    expected = tested.sum() / 10
    assert np.all(np.abs(hist - expected) < 5 * np.sqrt(expected)), hist
    assert np.mean(p[tested] < 0.01) < 0.025
    assert np.nanmedian(r.ratio) == pytest.approx(0.5, abs=0.02)
    # the window-S scatter is the shot noise of the window photon number
    expected_sd = variance.shot_noise_sd(0.5, np.nanmedian(r.mean_slice_photons))
    assert np.nanmedian(r.sd) == pytest.approx(float(expected_sd), rel=0.15)


def test_a_burst_that_turns_from_donor_only_into_acceptor_only_is_flagged():
    rng = np.random.default_rng(11)
    macro, green, first, last = _bursts(rng, 1000, switch_every=50)
    r = _windows(macro, green, first, last)
    p, _phi0 = variance.quasi_binomial(r.chi2, r.dof)
    switched = np.arange(first.size) % 50 == 0
    assert np.all(p[switched] < 1e-6), p[switched]
    assert np.mean(p[~switched] < 0.01) < 0.03


def test_quasi_binomial_null_absorbs_the_dispersion_the_population_shares():
    """chi2 inflated by a common factor (focus mismatch, background): binomial over-flags, quasi does not."""
    from chisurf.core.math import special as stats

    rng = np.random.default_rng(3)
    dof = rng.integers(3, 30, 5000)
    chi2 = 1.6 * rng.chisquare(dof)
    plain = stats.chi2.sf(chi2, dof)
    p, phi0 = variance.quasi_binomial(chi2, dof)
    assert phi0 == pytest.approx(1.6, rel=0.05)
    assert np.mean(plain < 0.01) > 0.1
    assert np.mean(p < 0.01) == pytest.approx(0.01, abs=0.006)


def test_untestable_bursts_keep_their_row():
    macro = np.arange(0, 10 * PERIOD, PERIOD // 10, dtype=np.int64)
    green = np.ones(macro.size, bool)
    green[::2] = False
    first, last = (
        np.array([0, 5]),
        np.array([4, macro.size - 1]),
    )  # the first is shorter than 2 windows
    r = _windows(macro, green, first, last)
    assert r.chi2.shape == (2,)
    assert np.isnan(r.chi2[0]) and r.dof[0] == 0
    assert r.dof[1] >= 1


def test_the_declared_analyses_are_complete():
    """Every declared analysis names its streams, statistic, slicing and run; its settings carry
    the declared defaults (overrides win)."""
    for name, spec in variance.ANALYSES.items():
        assert {"label", "statistic", "a", "b", "slices", "run", "operation"} <= set(spec), name
        assert spec["statistic"] in ("ratio", "anisotropy"), name
        settings = variance._settings(name, {"quantile": 0.9})
        assert settings["quantile"] == 0.9 and settings["mode"] in ("photons", "time"), name
        assert variance.columns_of(name, variance.detectors_of(name)[0]), name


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
        "sva_quantile": 0.95,
    }
    selected = np.ones(n, bool)
    keep, thresholds, removed = cleanup.cleanup_mask(values, selected)
    assert not keep[:40].any(), "every aggregate is above the fence on log N"
    assert set(thresholds) == {
        "|TGX-TRR| (ms)",
        "ALEX-2CDE",
        "Number of Photons",
        "Duration (ms)",
        "SVA",
    }
    assert thresholds["Number of Photons"] > 120
    assert removed["SVA"] == int((values["sva_static"] < 0.5).sum())
    assert 0.8 < keep.mean() < 0.97
    # FRET-2CDE is declared but not cut
    assert any(c["source"] == "fret_2cde" and not c["cut"] for c in cleanup.CUTS)


def test_declared_columns_match_the_result_attributes():
    fields = variance.AnalysisResult.__dataclass_fields__
    assert all(c["source"] in fields for c in variance.COLUMNS)
    assert {c["column"] for c in cleanup.COLUMNS} >= {"Cleanup keep", "Cleanup selected"}


def test_static_region_flags_the_switching_burst_and_keeps_static_ones():
    """The keep rule: window-S SD above the burst's simulated 99 % static bound."""
    rng = np.random.default_rng(11)
    macro, green, first, last = _bursts(rng, 1000, switch_every=50)
    r = _windows(macro, green, first, last)
    _p, phi0 = variance.quasi_binomial(r.chi2, r.dof)
    bound = variance.static_bound(r, quantile=0.99, dispersion=phi0)
    outside = np.isfinite(bound) & (r.sd > bound)
    switched = np.arange(first.size) % 50 == 0
    assert outside[switched].all()
    assert outside[~switched].mean() < 0.03
