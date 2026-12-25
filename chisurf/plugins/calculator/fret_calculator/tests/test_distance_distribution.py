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
