"""Tests for the shared tttrlib MLE decay-model harness.

See :mod:`chisurf.core.fluorescence.mle.decay_mle`.
"""

import pathlib

import utils

TOPDIR = pathlib.Path(__file__).parent.parent
utils.set_search_paths(TOPDIR)

import numpy as np
import pytest

from chisurf.core.fluorescence.mle import (
    DecayMLE,
    DecayMLEModel,
    DecayMLESettings,
    assemble_vv_vh,
)
from chisurf.core.fluorescence.mle.decay_mle import HAVE_TTTRLIB, parameter_names_of


def test_assemble_vv_vh_stacks_channels():
    p = np.arange(4.0)
    s = np.arange(4.0) + 10.0
    j = assemble_vv_vh(p, s)
    assert j.shape == (8,)
    assert np.allclose(j[:4], p)
    assert np.allclose(j[4:], s)


def test_assemble_vv_vh_length_mismatch_raises():
    with pytest.raises(ValueError):
        assemble_vv_vh(np.zeros(4), np.zeros(5))


def test_settings_validates_irf_and_defaults_background():
    irf = assemble_vv_vh(np.zeros(8), np.zeros(8))
    s = DecayMLESettings(dt=0.032, period=32.0, irf=irf)
    assert s.n_channels == 8
    assert s.background.shape == irf.shape
    assert np.all(s.background == 0.0)
    with pytest.raises(ValueError):  # odd-length (non-VV/VH) IRF
        DecayMLESettings(dt=0.032, period=32.0, irf=np.zeros(7))


# The detector-setup parser is shared by every MLE consumer, not just the
# deprecated MLE harness; its tests live in test_mle_setup.py.


def test_settings_area_normalises_the_background():
    # gamma is the background *fraction*, so the model needs a unit-area
    # background. A raw photon histogram (sum >> 1) otherwise makes gamma an
    # enormous multiplier and a free-gamma fit diverges to gamma≈1. The facade
    # normalises so every consumer (burst batch + imaging pixel/molecule fits)
    # is protected in one place.
    irf = assemble_vv_vh(np.zeros(8), np.zeros(8))
    raw_bg = assemble_vv_vh(np.arange(1.0, 9.0), np.arange(1.0, 9.0))  # sums to 72
    s = DecayMLESettings(dt=0.032, period=32.0, irf=irf, background=raw_bg)
    assert s.background.sum() == pytest.approx(1.0)
    # shape preserved, relative pattern preserved
    np.testing.assert_allclose(s.background, raw_bg / raw_bg.sum())
    # an already-normalised background is left effectively unchanged
    s2 = DecayMLESettings(dt=0.032, period=32.0, irf=irf, background=raw_bg / raw_bg.sum())
    assert s2.background.sum() == pytest.approx(1.0)


def test_parameter_name_tables():
    assert parameter_names_of(DecayMLEModel.FIT23) == ("tau", "gamma", "r0", "rho")
    assert parameter_names_of(DecayMLEModel.FIT24)[0] == "tau1"
    assert parameter_names_of(DecayMLEModel.FIT25)[-1] == "gamma"


def _simulate_anisotropy_decay(n, dt, tau, rho, r0, n_photons, seed):
    t = np.arange(n) * dt
    intensity = np.exp(-t / tau)
    anis = r0 * np.exp(-t / rho)
    par = intensity * (1.0 + 2.0 * anis)
    per = intensity * (1.0 - anis)
    irf_1 = np.exp(-0.5 * ((np.arange(n) - 5) / 1.0) ** 2)
    par_c = np.convolve(par, irf_1)[:n]
    per_c = np.convolve(per, irf_1)[:n]
    vv_vh = assemble_vv_vh(par_c, per_c)
    vv_vh *= n_photons / vv_vh.sum()
    data = np.random.default_rng(seed).poisson(vv_vh).astype(float)
    irf = assemble_vv_vh(irf_1 / irf_1.sum(), irf_1 / irf_1.sum())
    return data, irf


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_fit23_recovers_lifetime():
    n, dt = 256, 0.032
    data, irf = _simulate_anisotropy_decay(
        n, dt, tau=3.2, rho=1.5, r0=0.38, n_photons=30000, seed=1
    )
    settings = DecayMLESettings(dt=dt, period=32.0, irf=irf, g_factor=1.0)
    fitter = DecayMLE(settings, model=DecayMLEModel.FIT23)
    assert fitter.n_channels == n
    assert fitter.parameter_names == ("tau", "gamma", "r0", "rho")

    res = fitter.fit(
        data,
        initial_values=[2.0, 0.0, 0.38, 1.0],
        fixed=[0, 1, 1, 0],
        include_model=True,
    )
    # Lifetime recovered within tolerance; goodness-of-fit near 1 per d.o.f.
    assert abs(res.tau - 3.2) < 0.4
    assert res.twoIstar < 5.0
    assert res.model_curve is not None and res.model_curve.shape == (2 * n,)
    d = res.as_dict()
    assert set(d) == {"tau", "gamma", "r0", "rho"}
    assert np.isfinite(res.r_scatter)


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_fit_many_is_general_and_matches_scalar_fits():
    # fit_many now has a native batch kernel for fit23/24/25 (was fit23-only).
    # The batch result must match fitting each row on its own.
    n, dt = 128, 0.032
    data, irf = _simulate_anisotropy_decay(
        n, dt, tau=3.0, rho=1.2, r0=0.38, n_photons=25000, seed=7
    )
    rows = np.vstack([data, data, data])  # 3 identical rows → identical fits
    settings = DecayMLESettings(dt=dt, period=32.0, irf=irf, g_factor=1.0)

    # fit23: shape (n_rows, 4 params + 2I*)
    f23 = DecayMLE(settings, model=DecayMLEModel.FIT23)
    batch23 = f23.fit_many(rows, [2.0, 0.0, 0.38, 1.0], fixed=[0, 1, 1, 0])
    b23 = batch23.stacked
    assert b23.shape == (3, 5)
    scalar = f23.fit(data, initial_values=[2.0, 0.0, 0.38, 1.0], fixed=[0, 1, 1, 0])
    assert b23[0, 0] == pytest.approx(scalar.tau, rel=1e-6)
    assert np.allclose(b23[0], b23[1]) and np.allclose(b23[0], b23[2])
    # The batch harvests the estimator's derived results too -- a batch that
    # returned only parameters silently blanked r_scatter/r_experimental for
    # every caller that switched to it.
    assert batch23.row(0).r_scatter == pytest.approx(scalar.r_scatter, rel=1e-9)
    assert batch23.row(0).r_experimental == pytest.approx(scalar.r_experimental, rel=1e-9)
    assert np.isfinite(batch23.result("r_scatter")).all()

    # fit24: previously raised NotImplementedError; now runs the native batch
    # kernel and returns 5 params + 2I*. (Convergence quality depends on the
    # data being bi-exponential; here we only pin that the batch path works and
    # is row-consistent — parity with the scalar fit is covered in tttrlib.)
    f24 = DecayMLE(settings, model=DecayMLEModel.FIT24)
    b24 = f24.fit_many(rows, [1.0, 0.0, 3.0, 0.5, 0.0], fixed=[0, 1, 0, 0, 1]).stacked
    assert b24.shape == (3, 6)
    assert np.allclose(b24[0], b24[1], equal_nan=True)
    assert np.allclose(b24[0], b24[2], equal_nan=True)


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_fitter_is_reusable_across_calls():
    n, dt = 256, 0.032
    data, irf = _simulate_anisotropy_decay(
        n, dt, tau=2.0, rho=1.0, r0=0.38, n_photons=20000, seed=2
    )
    settings = DecayMLESettings(dt=dt, period=32.0, irf=irf)
    fitter = DecayMLE(settings, model=DecayMLEModel.FIT23)
    r1 = fitter.fit(data, initial_values=[1.5, 0.0, 0.38, 1.0], fixed=[0, 1, 1, 0])
    r2 = fitter.fit(data, initial_values=[3.0, 0.0, 0.38, 1.0], fixed=[0, 1, 1, 0])
    # Same fitter object, consistent estimate regardless of the start value.
    assert abs(r1.tau - r2.tau) < 0.2


def _flat_irf_settings(n: int = 64, dt: float = 0.032) -> DecayMLESettings:
    """Instrument settings with a narrow Gaussian IRF, for parity fixtures."""
    t = np.arange(n) * dt
    pulse = np.exp(-0.5 * ((t - 0.4) / 0.08) ** 2)
    pulse = pulse / pulse.sum()
    return DecayMLESettings(dt=dt, period=n * dt, irf=assemble_vv_vh(pulse, pulse), g_factor=1.0)


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_batch_is_row_identical_to_the_per_row_loop_including_failures():
    """The claim every per-pixel / per-region map rests on.

    A batch entry point that dropped, reordered or silently re-derived a row
    would not fail — it would misalign one pixel's lifetime onto another's
    coordinates, or blank a column. The rows that matter are the ones the
    per-row loop does *not* fit cleanly: an empty histogram, a single photon, one
    polarisation missing, counts so large the objective goes non-finite. Those
    are where a batch kernel usually diverges, so they are what is compared —
    bit for bit, not approximately, and against ``fit()`` on the same row.
    """
    n, dt = 64, 0.032
    t = np.arange(n) * dt
    fitter = DecayMLE(_flat_irf_settings(n, dt), model=DecayMLEModel.FIT23)
    x0, fixed = [2.0, 0.01, 0.38, 1.0], [0, 0, 1, 1]

    decay = np.exp(-t / 3.0)
    good = assemble_vv_vh(
        np.random.default_rng(1).poisson(200 * decay, n),
        np.random.default_rng(2).poisson(60 * decay, n),
    )
    cases = {
        "well-behaved": good,
        # 2I* == -0.0, parameters returned unmoved from the start vector.
        "no photons at all": np.zeros(2 * n),
        # tau runs away to ~5e6 ns; r_scatter saturates at 1.
        "a single photon": np.eye(2 * n)[10] * 1.0,
        "parallel channel only": assemble_vv_vh(good[:n], np.zeros(n)),
        # tau ~4e8 ns and a negative anisotropy: nonsense, and it must be the
        # *same* nonsense in both paths, because it lands in a pixel of a map.
        "perpendicular channel only": assemble_vv_vh(np.zeros(n), good[n:]),
        # 2I* is NaN here — the sentinel most likely to be dropped by a batch.
        "counts large enough that 2I* is not finite": good * 1e9,
        "negative counts": -good,
        "a NaN in the histogram": np.where(np.arange(2 * n) == 5, np.nan, good),
    }
    names = list(cases)
    matrix = np.vstack([np.asarray(cases[k], dtype=float) for k in names])

    per_row = [fitter.fit(matrix[i], initial_values=x0, fixed=fixed) for i in range(len(names))]
    batch = fitter.fit_many(matrix, initial_values=x0, fixed=fixed)

    assert len(batch) == len(names), "the batch lost or invented rows"
    for i, name in enumerate(names):
        one, many = per_row[i], batch.row(i)
        np.testing.assert_array_equal(
            many.x, one.x, err_msg=f"{name}: parameters differ between the paths"
        )
        np.testing.assert_array_equal(many.results, one.results, err_msg=f"{name}: results differ")
        assert (many.twoIstar == one.twoIstar) or (
            np.isnan(many.twoIstar) and np.isnan(one.twoIstar)
        ), f"{name}: 2I* differs ({many.twoIstar} vs {one.twoIstar})"

    # At least one row must actually be a failure, or this test proves nothing
    # about failures.
    assert np.isnan(batch.twoIstar).any()
    assert np.isnan(batch.result("r_scatter")).any()


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_batch_accepts_one_start_vector_per_row():
    """Rows that differ only in where they start still belong in one batch.

    Without this a caller with a per-row start value — a burst fitted from its
    sub-population's pooled lifetime, say — has to fall back to the per-row loop
    for a reason that has nothing to do with the fit.
    """
    n, dt = 64, 0.032
    t = np.arange(n) * dt
    fitter = DecayMLE(_flat_irf_settings(n, dt), model=DecayMLEModel.FIT23)
    fixed = [0, 0, 1, 1]

    rows, starts = [], []
    for seed, tau in ((3, 1.5), (4, 3.5), (5, 0.7)):
        decay = np.exp(-t / tau)
        rng = np.random.default_rng(seed)
        rows.append(assemble_vv_vh(rng.poisson(300 * decay, n), rng.poisson(90 * decay, n)))
        starts.append([tau * 0.8, 0.01, 0.38, 1.0])
    matrix = np.vstack(rows)

    batch = fitter.fit_many(matrix, initial_values=np.asarray(starts), fixed=fixed)
    for i in range(3):
        one = fitter.fit(matrix[i], initial_values=starts[i], fixed=fixed)
        np.testing.assert_array_equal(batch.row(i).x, one.x)
        assert batch.row(i).twoIstar == one.twoIstar

    with pytest.raises(ValueError, match="per-row initial_values"):
        fitter.fit_many(matrix, initial_values=np.asarray(starts[:2]), fixed=fixed)


def _periodic_polarised_decay(n, dt, tau, rho, photons, seed):
    """Fit23's own model of a periodic polarised decay (period ``n * dt``, a Gaussian IRF, no
    background) with Poisson noise: the test is about the window, not the discretisation."""
    pulse = np.exp(-0.5 * ((np.arange(n) - 30) / 2.5) ** 2)
    irf = assemble_vv_vh(pulse / pulse.sum(), pulse / pulse.sum())
    import tttrlib

    setup = tttrlib.setup_vector("fit23", dt=dt, period=n * dt, g_factor=1.0, l1=0.0, l2=0.0,
                                 convolution_stop=n - 1)
    problem = tttrlib.DecayFitProblem(2, n, dt)
    problem.irf = tttrlib.VectorDouble(irf.tolist())
    problem.background = tttrlib.VectorDouble([0.0] * (2 * n))
    model = np.asarray(tttrlib.DecayFit2("fit23", setup, irf.tolist()).model_curve(
        [tau, 0.0, 0.38, rho], problem), dtype=float)
    model *= photons / model.sum()
    return np.random.default_rng(seed).poisson(model).astype(float), irf


@pytest.mark.skipif(not HAVE_TTTRLIB, reason="tttrlib not available")
def test_the_fit_window_is_a_window_not_zeros():
    """The MLE decay models normalise their model over every bin it is given: data merely zeroed past the window
    read as observed zeros, the model's tail is pushed into the window and the fit bends. With
    ``fit_window`` the model and the data share the window (a 4 ns decay cut at 18 ns of a 40 ns
    period: tau and a flat residual, chi2_r ~ 1)."""
    n, dt, lo, hi = 500, 0.08, 25, 225
    data, irf = _periodic_polarised_decay(n, dt, 4.0, 0.2, 2.0e6, seed=3)
    cut = np.zeros_like(data)
    for half in (0, n):
        cut[half + lo : half + hi] = data[half + lo : half + hi]
    x0, fixed = [3.0, 0.0, 0.38, 0.2], [0, 1, 1, 1]

    def fitted(window):
        settings = DecayMLESettings(dt=dt, period=n * dt, irf=irf, fit_window=window)
        res = DecayMLE(settings, model=DecayMLEModel.FIT23).fit(cut, x0, fixed, include_model=True)
        assert res.model_curve.shape == (2 * n,)
        inside = np.zeros(2 * n, dtype=bool)
        inside[lo:hi] = inside[n + lo : n + hi] = True
        m = res.model_curve[inside]
        return res.tau, float(np.sum((cut[inside] - m) ** 2 / m) / (inside.sum() - 1))

    tau_zeros, chi2_zeros = fitted(None)
    tau_window, chi2_window = fitted((lo, hi))
    assert tau_window == pytest.approx(4.0, abs=0.03)
    assert chi2_window < 1.3
    assert chi2_zeros > 2.0 * chi2_window  # what the zeros did
    assert abs(tau_zeros - 4.0) > abs(tau_window - 4.0)
