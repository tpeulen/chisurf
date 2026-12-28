"""Where a decay or an IRF is found to start (chisurf.core.fluorescence.tcspc.irf)."""

import numpy as np
import pytest

from chisurf.core.fluorescence.tcspc.irf import detect_rising_edge, prompt_channel

DT = 0.008  # ns per channel
TIME = np.arange(4096) * DT


@pytest.mark.parametrize("fwhm", [0.05, 0.15, 0.30])
def test_the_centre_of_the_pulse_is_found_from_the_decay_and_from_the_irf(fwhm):
    """The IRF's flank was reported as its centre: 0.128 ns too early at 0.3 ns FWHM."""
    centre = 1250
    irf = np.exp(-0.5 * ((TIME - centre * DT) / (fwhm / 2.3548)) ** 2)
    decay = np.convolve(irf, np.exp(-TIME / 4.0))[: TIME.size]
    assert abs(detect_rising_edge(decay) - centre) <= 1
    assert prompt_channel(irf) == centre


@pytest.mark.parametrize("smooth", [1, 5, 9])
def test_a_step_rises_where_it_is(smooth):
    step = np.zeros(300)
    step[100:] = 1.0
    assert detect_rising_edge(step, smooth=smooth) == 100
