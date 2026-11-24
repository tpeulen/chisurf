"""A digitiser-sized histogram with an empty tail is one excitation period."""

import numpy as np

from chisurf.plugins.core.formats.micro_time import clip_to_excitation_period


def test_an_empty_tail_past_the_laser_period_is_dropped():
    counts = np.zeros(32768)
    counts[177] = 80
    counts[1562] = 4
    clipped = clip_to_excitation_period(counts, 1563)
    assert clipped.size == 1563
    assert clipped[177] == 80 and clipped[1562] == 4


def test_photons_past_the_period_keep_the_full_histogram():
    counts = np.zeros(32768)
    counts[2000] = 1
    assert clip_to_excitation_period(counts, 1563).size == 32768
