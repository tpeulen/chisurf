import numpy as np
import pytest
import tttrlib

from chisurf.plugins.pch.api.algorithms import (
    compute_p1,
    pch_mixture,
    pch_open_system,
    pch_single_species,
)


def _convolve_pch_reference(p1, n, length):
    """The deleted ``core.models.pch.pch.convolve_pch``, transcribed whole.

    An ``n``-fold self-convolution of a single-molecule distribution -- the
    *closed*-system photon-counting histogram of exactly ``n`` molecules, as
    opposed to :func:`pch_open_system`'s Poisson-averaged occupancy. tttrlib
    keeps its self-convolution file-static inside ``pch_open_system`` and
    exposes no entry point for the fixed-``n`` case, so this was never a
    duplicate of an engine call -- it is orphaned instead: nothing in
    production calls it (``pch_model.py`` and the plugin backend go through
    :func:`pch_open_system` / :func:`pch_mixture`). Kept here, named and
    frozen, as PDA/PCH-dedup institutional knowledge rather than deleted.

    Parameters
    ----------
    p1 : numpy.ndarray
        Single-molecule distribution ``p1(k)``.
    n : int
        Number of independent molecules in the volume (``0`` gives a delta at
        ``k = 0``).
    length : int
        Length of the photon-count axis; the convolution is truncated to it.

    Returns
    -------
    numpy.ndarray
        Photon-count distribution of exactly ``n`` molecules.
    """
    if n == 0:
        out = np.zeros(length, dtype=float)
        out[0] = 1.0
        return out
    single = np.asarray(p1, dtype=float)[:length]
    total = single.copy()
    for _ in range(1, n):
        total = np.convolve(total, single)[:length]
    return total


def test_compute_p1_basic():
    k_vals = np.arange(60, dtype=float)
    brightness = 5.0
    x_vals = np.linspace(0, 5, 500)
    dx = x_vals[1] - x_vals[0]
    p1 = compute_p1(k_vals, brightness, x_vals, dx)
    assert len(p1) == 60
    assert np.isclose(p1.sum(), 1.0, atol=1e-6)
    assert p1[0] <= 1


def test_pch_single_species():
    k_vals = np.arange(60, dtype=float)
    p = pch_single_species(k_vals, 3.0)
    assert len(p) == 60
    assert np.isclose(p.sum(), 1.0, atol=1e-6)


def test_convolve_pch():
    p1 = np.array([0.5, 0.3, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=float)
    result = _convolve_pch_reference(p1, 2, 10)
    assert len(result) == 10
    assert np.isclose(result.sum(), 1.0, atol=1e-6)


def test_convolve_n0():
    p1 = np.array([0.5, 0.3, 0.2, 0.0, 0.0], dtype=float)
    result = _convolve_pch_reference(p1, 0, 5)
    assert result[0] == 1.0
    assert result[1:].sum() == 0.0


def test_pch_open_system():
    k_vals = np.arange(60, dtype=float)
    p = pch_open_system(k_vals, 5.0, 2.0)
    assert len(p) == 60
    assert np.isclose(p.sum(), 1.0, atol=5e-3)


def test_pch_mixture():
    k_vals = np.arange(60, dtype=float)
    p = pch_mixture(k_vals, [3.0, 8.0], [2.0, 1.0])
    assert len(p) == 60
    assert np.isclose(p.sum(), 1.0, atol=5e-3)


def test_the_detection_volume_is_the_three_dimensional_gaussian():
    # Var/<k> - 1 == eps * gamma_2 for a compound-Poisson PCH, and gamma_2 is a
    # pure shape factor of the detection volume: 2**-1.5 for the 3-D Gaussian
    # that docs/concepts/pch_fida.md documents, 2**-0.5 if the radial volume
    # element x**2 is dropped and the integral degenerates to a 1-D Gaussian.
    # The identity is free of the eps/N normalisation convention, so it pins the
    # profile and nothing else.
    k_vals = np.arange(200, dtype=float)
    for brightness in (0.5, 1.0, 2.0):
        for avg_n in (0.5, 1.0):
            p = pch_open_system(k_vals, brightness, avg_n)
            mean = float((k_vals * p).sum())
            var = float((k_vals**2 * p).sum()) - mean**2
            gamma_2 = (var / mean - 1.0) / brightness
            assert np.isclose(gamma_2, 2.0**-1.5, rtol=1e-6)


def test_p1_stays_finite_and_non_zero_on_a_long_photon_count_axis():
    # lam**k / k! overflowed a double on both ends: k! passes DBL_MAX at k = 171,
    # so p1[k] was exactly 0 from there on at any brightness, and further out the
    # numerator overflowed too and inf/inf gave NaN, which p1[0] = 1 - p1[1:].sum()
    # then smeared over the whole array and handed to the optimiser.  A 300-long
    # k axis is ordinary at 1 ms binning.
    p1 = pch_single_species(np.arange(400, dtype=float), 100.0)
    assert np.isfinite(p1).all()
    assert p1[200] > 0.0
    assert (pch_single_species(np.arange(300, dtype=float), 10.0)[171:] > 0.0).any()


def test_the_log_space_poisson_term_reproduces_the_plain_ratio():
    # Below the overflow the closed form lam**k / k! * exp(-lam) is exact, so it
    # pins the log-space evaluation against an arithmetic slip.
    x_vals = np.linspace(0, 5, 500)
    dx = x_vals[1] - x_vals[0]
    k_vals = np.arange(150, dtype=float)
    brightness = 4.0
    p1 = compute_p1(k_vals, brightness, x_vals, dx)
    lam = brightness * np.exp(-2.0 * x_vals**2)
    for k in (1, 5, 20, 60, 149):
        fact = 1.0
        for j in range(1, k + 1):
            fact *= j
        ref = float((x_vals**2 * lam**k / fact * np.exp(-lam)).sum()) * dx
        assert np.isclose(p1[k], ref, rtol=1e-9, atol=0.0), k


def test_the_fitted_model_is_finite_where_the_optimiser_can_walk():
    # eps is bounded only from below in _fit_handler, so the optimiser reaches
    # large brightness on its own; a NaN there aborts the fit with "Residuals are
    # not finite in the initial point".
    k_vals = np.arange(300, dtype=float)
    for brightness in (5.0, 40.0, 100.0):
        assert np.isfinite(pch_mixture(k_vals, [brightness], [2.0])).all(), brightness


def test_brightness_matches_the_independent_three_dimensional_gaussian_route():
    # The FIDA generating function in chisurf.core.models.pch is a second, fully
    # independent 3DG implementation. Fitting a histogram it generates must give
    # back its brightness; before the volume element was restored this route
    # recovered ~0.3-0.4x the truth and could not reproduce the shape at all.
    from chisurf.core.models.pch.fida import fida_pch
    from chisurf.plugins.pch.backend.services import _fit_handler

    k_max = 60
    n_bins = 5_000_000
    k_vals = np.arange(k_max + 1, dtype=float)
    for q in (2.0, 5.0):
        p_true = fida_pch(k_max, [(q, 1.0)])
        result = _fit_handler(
            k_vals=k_vals.tolist(),
            p_exp=p_true.tolist(),
            hist_counts=np.round(p_true * n_bins).astype(int).tolist(),
            total_bins=n_bins,
            n_components=1,
            initial_epsilons=[1.0],
            initial_Ns=[1.0],
            fit_low=0,
            fit_high=k_max,
        )
        assert result["ok"] is True
        assert np.isclose(result["result"]["epsilons"][0], q, rtol=0.05)


def test_the_open_system_is_not_cut_at_thirty_molecules():
    """Mean and variance of a compound Poisson distribution are N<k>_1 and N<k^2>_1.

    The sum over occupancies ended at 30 molecules: at N = 30 the histogram summed
    to 0.55, and its mean was 13 % low after normalisation.
    """
    k_vals = np.arange(300, dtype=float)
    p1 = pch_single_species(k_vals, 1.0)
    for avg_n in (2.0, 20.0, 30.0, 100.0, 300.0):
        p = pch_open_system(k_vals, 1.0, avg_n)
        mean = (k_vals * p).sum()
        assert np.isclose(p.sum(), 1.0, rtol=1e-9)
        assert np.isclose(mean, avg_n * (k_vals * p1).sum(), rtol=1e-9)
        assert np.isclose(
            (k_vals**2 * p).sum() - mean**2, avg_n * (k_vals**2 * p1).sum(), rtol=1e-9
        )


def test_tttrlib_gives_the_same_mixture():
    """Both use the recursion of the compound Poisson distribution, here for 50 molecules."""
    k_vals = np.arange(300, dtype=float)
    theirs = np.asarray(tttrlib.pch_mixture(299, [1.0, 4.0], [50.0, 2.0]))
    if theirs.sum() < 0.9:
        pytest.skip("this tttrlib adds up at most 30 molecules per species")
    np.testing.assert_allclose(pch_mixture(k_vals, [1.0, 4.0], [50.0, 2.0]), theirs, atol=1e-12)


def test_the_open_system_is_the_poisson_sum_over_occupancies():
    k_vals = np.arange(40, dtype=float)
    p1 = pch_single_species(k_vals, 2.0)
    weight, total = np.exp(-6.0), np.zeros(40)
    for n in range(60):
        total += weight * _convolve_pch_reference(p1, n, 40)
        weight *= 6.0 / (n + 1)
    np.testing.assert_allclose(pch_open_system(k_vals, 2.0, 6.0), total, rtol=1e-10)


def test_a_mixture_is_the_convolution_of_its_species():
    k_vals = np.arange(80, dtype=float)
    one, two = pch_open_system(k_vals, 3.0, 25.0), pch_open_system(k_vals, 8.0, 1.0)
    mixture = pch_mixture(k_vals, [3.0, 8.0, 0.0, 2.0], [25.0, 1.0, 4.0, 0.0])
    np.testing.assert_allclose(mixture, np.convolve(one, two)[:80], rtol=1e-10)


def test_thousands_of_molecules_do_not_underflow():
    k_vals = np.arange(3000, dtype=float)
    p = pch_open_system(k_vals, 1.0, 12000.0)  # P(0) = exp(-1600)
    assert np.isclose(p.sum(), 1.0, rtol=1e-6)
    assert np.isclose((k_vals * p).sum(), 0.1566642 * 12000.0, rtol=1e-4)
