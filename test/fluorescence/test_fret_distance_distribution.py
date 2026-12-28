"""The Gaussian distance distribution behind the FRET lines."""

import numpy as np
import pytest

from chisurf.core.fluorescence.fret.lines import gaussian_distance_distribution


def test_distances_below_the_bound_keep_their_share():
    """Mean 10, sigma 6 Angstrom: 6.6 % of the Gaussian lies below 1 Angstrom.

    The weight was taken from the distance after clipping, the one at the bound, and gave 21.8 %.
    """
    from scipy.stats import norm

    weights, distances = gaussian_distance_distribution(10.0, 6.0, n_points=2001, n_sigma=6.0)
    assert weights.sum() == pytest.approx(1.0)
    share = weights[0][distances[0] <= 1.0].sum()
    assert share == pytest.approx(norm.cdf((1.0 - 10.0) / 6.0), abs=2e-3)


def test_a_distribution_away_from_the_bound_has_its_mean_and_width():
    weights, distances = gaussian_distance_distribution([50.0, 60.0], 5.0, n_sigma=6.0)
    mean = np.sum(weights * distances, axis=-1)
    assert mean == pytest.approx([50.0, 60.0])
    assert np.sqrt(np.sum(weights * (distances - mean[:, None]) ** 2, axis=-1)) == pytest.approx(
        [5.0, 5.0], rel=1e-3
    )
