"""Count rate of the China FCS ``.mat`` reader, checked against the curves' own noise."""

from __future__ import annotations

import pathlib

import numpy as np
import pytest

from chisurf.plugins.core.formats.fluorescence.fcs.china import read_china_mat

DATA = pathlib.Path(__file__).resolve().parents[1] / "data" / "fcs" / "china_mat"


@pytest.mark.parametrize("name", ["Alexa488.mat", "nano_beads.mat"])
def test_the_count_rate_explains_the_shot_noise_of_the_curve(name):
    """At lags far below the diffusion time sigma(G) = sqrt(G) / (rate * sqrt(T * width)).

    The scatter between repeats gives the rate without the trace. The trace was summed and
    divided by the duration, which is right for bins of 1 s only: 10 times too much here.
    """
    curves = [c for c in read_china_mat(str(DATA / name)) if c["measurement_id"].startswith("AA_")]
    first = slice(0, 16)  # equally spaced lags of 90 ns
    tau = np.asarray(curves[0]["correlation_times"])[first]
    g = np.asarray([c["correlation_amplitudes"] for c in curves])[:, first]
    difference = np.diff(g, axis=0) / np.sqrt(2.0)
    # curvature along the lags: drops what differs smoothly between the repeats
    noise = (difference[:, 1:-1] - 0.5 * (difference[:, 2:] + difference[:, :-2])) / np.sqrt(1.5)
    sigma = np.sqrt(np.mean(noise**2))
    width, duration = np.diff(tau).mean() * 1e-3, curves[0]["acquisition_time"]
    from_noise = np.sqrt(g.mean()) / (sigma * np.sqrt(duration * width)) / 1000.0

    rate = np.mean([c["mean_count_rate"] for c in curves])
    assert rate == pytest.approx(from_noise, rel=0.4)


def test_two_detectors_give_the_mean_rate_per_detector():
    """As for the other formats; the second detector of this file saw nothing."""
    curves = {c["measurement_id"]: c for c in read_china_mat(str(DATA / "Alexa488.mat"))}
    single, cross = curves["AA_1"]["mean_count_rate"], curves["AAxB_1"]["mean_count_rate"]
    assert single == pytest.approx(51.332, abs=0.01)
    assert cross == pytest.approx(single / 2.0)
