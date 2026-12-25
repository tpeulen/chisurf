"""The distance average of the FRET calculator against the integral."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.integrate import quad

from chisurf.plugins.calculator.fret_calculator.core.algorithms import (
    compute_fret_from_distance,
    distance_distribution,
)


@pytest.mark.parametrize("distance, sigma", [(50.0, 6.0), (70.0, 12.0), (30.0, 12.0), (80.0, 10.0)])
def test_the_gaussian_average_is_the_integral(distance, sigma):
    """<E> of a Gaussian cut at contact; it was cut at 1.5 sigma, a width of 0.74 sigma."""

    def weight(r):
        return np.exp(-((r - distance) ** 2) / (2.0 * sigma**2))

    norm = quad(weight, 0.0, 200.0, points=[distance])[0]
    mean = quad(lambda r: weight(r) / (1.0 + (r / 52.0) ** 6), 0.0, 200.0, points=[distance])[0]
    result = compute_fret_from_distance(distance, 52.0, 4.0, sigma=sigma)
    assert result["E"] == pytest.approx(mean / norm, abs=2e-3)


def test_the_gaussian_has_the_width_it_is_given():
    r, p = distance_distribution(50.0, 6.0)
    assert np.sum(p * r) == pytest.approx(50.0)
    assert np.sqrt(np.sum(p * (r - 50.0) ** 2)) == pytest.approx(6.0, rel=0.02)


@pytest.mark.parametrize("sigma", [3.0, 6.0])
def test_the_plotted_curves_are_probability_densities(sigma):
    """p(k) = p(R) |dR/dk| = p(R) R / (6 k) for k = 3/2 kappa2 (R0 / R)^6 / tau0.

    The plot showed the weight of each sampled distance over k, which puts the maximum at
    k(R) and depends on the number of samples.
    """
    from chisurf.plugins.calculator.fret_calculator.gui.model import KAPPA2, HeteroFretModel

    model = HeteroFretModel()
    model.R, model.sigma, model.R0, model.tau0 = 50.0, sigma, 52.0, 4.0

    def normal(r):
        return np.exp(-((r - 50.0) ** 2) / (2 * sigma**2)) / (sigma * np.sqrt(2 * np.pi))

    distance = next(c for c in model.distance_plot_series() if c["name"] == "Gaussian")
    np.testing.assert_allclose(distance["y"], normal(distance["x"]), atol=1e-6)

    rate = next(c for c in model.rate_plot_series() if c["name"] == "Gaussian")
    k = rate["x"]
    r = 52.0 * (4.0 * k / (1.5 * KAPPA2)) ** (-1 / 6)
    np.testing.assert_allclose(rate["y"], normal(r) * r / (6 * k), rtol=1e-3)
    # 1 % of the probability is cut from the two tails
    assert np.trapezoid(rate["y"], k) == pytest.approx(0.99, abs=2e-3)
