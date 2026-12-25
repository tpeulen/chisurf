"""The background factor of a correlation amplitude, ((S - B) / S)^2."""

import numpy as np
import pytest

from chisurf.core.fluorescence.fcs import background_factor_ac, background_factor_cc


def test_the_factor_of_an_autocorrelation_and_a_cross_correlation():
    assert background_factor_ac(100.0, 10.0) == pytest.approx(0.81)
    assert background_factor_ac(100.0, 0.0) == 1.0
    assert background_factor_cc(100.0, 10.0, 50.0, 10.0) == pytest.approx(0.9 * 0.8)


def test_it_takes_the_amplitude_of_a_measurement_with_background_back_to_the_signals():
    """G - 1 of a mixture of fluctuating signal and constant-rate background."""
    rng = np.random.default_rng(4)
    signal_rate = rng.gamma(4.0, 25.0, 400_000)  # variance / mean^2 = 1/4
    counts = rng.poisson(signal_rate) + rng.poisson(30.0, signal_rate.size)
    # <n (n - 1)> removes the shot noise
    amplitude = np.mean(counts * (counts - 1.0)) / counts.mean() ** 2 - 1.0
    assert amplitude / background_factor_ac(130.0, 30.0) == pytest.approx(0.25, rel=0.02)


@pytest.mark.parametrize(
    "rates", [(10.0, 10.0), (10.0, 12.0), (0.0, 0.0), (float("nan"), 1.0), (10.0, -1.0)]
)
def test_without_signal_above_the_background_there_is_no_factor(rates, caplog):
    """It was 1, the factor of a measurement without background, and nobody was told."""
    assert np.isnan(background_factor_ac(*rates))
    assert np.isnan(background_factor_cc(100.0, 10.0, *rates))
    assert np.isnan(background_factor_cc(*rates, 100.0, 10.0))
