"""The selected fit window normalizes both signal and background."""

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.mle.decay_mle import DecayMLE, DecayMLEModel, DecayMLESettings


@pytest.mark.skipif(
    not tttrlib.decay_fit_is_registered("photonmle"), reason="PhotonMLE unavailable"
)
def test_photon_fit_recovers_lifetime_and_model_across_windows():
    n, dt = 512, 0.032
    prompt = np.exp(-0.5 * ((np.arange(n) - 40) / 3) ** 2)
    prompt /= prompt.sum()
    irf = np.tile(prompt, 2)
    background = np.ones(2 * n) / (2 * n)
    setup = tttrlib.setup_vector("fit23", dt=dt, period=n * dt, g_factor=1)
    forward = tttrlib.DecayFit2("fit23", setup, irf.tolist())
    problem = tttrlib.DecayFitProblem(2, n, dt)
    problem.irf = tttrlib.VectorDouble(irf.tolist())
    problem.background = tttrlib.VectorDouble(background.tolist())
    expected = np.asarray(forward.model_curve([3.0, 0.15, 0.38, 4.2], problem))
    data = np.random.default_rng(2).poisson(1_000_000 * expected / expected.sum())
    for stop in (295, 364, 443):
        settings = DecayMLESettings(
            dt=dt, period=n * dt, irf=irf, background=background, fit_window=(32, stop)
        )
        fit = DecayMLE(settings, model=DecayMLEModel.PHOTONMLE)
        result = fit.fit(data, [3.0, 0.1, 0.38, 4.2], fixed=[0, 0, 1, 1], include_model=True)
        assert result.x[0] == pytest.approx(3.0, rel=0.015)
        observed = np.r_[data[32:stop], data[n + 32 : n + stop]]
        predicted = np.r_[result.model_curve[32:stop], result.model_curve[n + 32 : n + stop]]
        assert predicted.sum() == pytest.approx(observed.sum(), rel=1e-6)
        assert np.mean((observed - predicted) ** 2 / np.maximum(predicted, 1)) < 1.2


CASES = {
    # true values, start, fixed, places that are compared and their tolerance
    DecayMLEModel.FIT23: ([3.0, 0.0, 0.38, 4.2], [2.0, 0.0, 0.38, 4.2], [0, 1, 1, 1], {0: 0.005}),
    DecayMLEModel.PHOTONMLE: (
        [3.0, 0.0, 0.38, 4.2],
        [2.0, 0.0, 0.38, 4.2],
        [0, 1, 1, 1],
        {0: 0.005},
    ),
    DecayMLEModel.FIT24: (
        [1.0, 0.0, 4.0, 0.4, 0.0],
        [0.7, 0.0, 3.0, 0.5, 0.0],
        [0, 1, 0, 0, 1],
        {0: 0.02, 2: 0.02},
    ),
}


@pytest.mark.parametrize("model", CASES)
def test_the_start_of_the_window_is_no_observation_of_darkness(model):
    """A window that starts behind the pulse. The bins before it were handed to fit23, fit24
    and fit25 as bins without a photon, and the lifetime grew to explain them."""
    if not tttrlib.decay_fit_is_registered(model.value):
        pytest.skip(f"{model.value} unavailable")
    n, dt, start = 512, 0.032, 60
    prompt = np.exp(-0.5 * ((np.arange(n) - 40) / 3) ** 2)
    irf = np.tile(prompt / prompt.sum(), 2)
    truth, guess, fixed, compared = CASES[model]
    name = "fit23" if model == DecayMLEModel.PHOTONMLE else model.value
    forward = tttrlib.DecayFit2(
        name, tttrlib.setup_vector(name, dt=dt, period=n * dt, g_factor=1), irf.tolist()
    )
    problem = tttrlib.DecayFitProblem(2, n, dt)
    problem.irf = tttrlib.VectorDouble(irf.tolist())
    background = np.ones(2 * n) / (2 * n)
    problem.background = tttrlib.VectorDouble(background.tolist())
    expected = np.asarray(forward.model_curve(truth, problem))
    data = np.round(1e7 * expected / expected.sum())
    scattered = data + np.round(5e6 * irf * (np.arange(2 * n) % n < start))
    settings = DecayMLESettings(
        dt=dt, period=n * dt, irf=irf, background=background, fit_window=(start, n)
    )
    result = DecayMLE(settings, model=model).fit(scattered, guess, fixed=fixed, include_model=True)
    for place, tolerance in compared.items():
        assert result.x[place] == pytest.approx(truth[place], rel=tolerance)
    curves, light = result.model_curve.reshape(2, n), scattered.reshape(2, n)
    assert not curves[:, :start].any()
    assert curves[:, start:].sum() == pytest.approx(light[:, start:].sum(), rel=1e-3)
