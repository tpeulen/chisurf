"""Burst-wise PDA of a selected population (:mod:`chisurf.core.experiments.pda2c.burstwise`)."""

from __future__ import annotations

import types

import numpy as np
import pytest

from chisurf.core.experiments.pda2c import burstwise as bw


def test_accurate_corrections_reproduce_the_hellenkamp_signals():
    """gR = gamma, cRD = alpha/gamma, ExAG = delta*beta is the accurate-FRET convention.

    A doubly labelled molecule at efficiency E gives I_DD ∝ 1 − E and
    I_DA ∝ gamma·E + alpha·(1 − E) + delta·I_AA with I_AA = beta·gamma (1:1 labelling).
    """
    from chisurf.core.fitting.fit import Fit
    from chisurf.core.models.pda2c.common import green_probability_from_efficiency
    from chisurf.core.models.pda2c.pdagauss import Pda2cGaussianDistanceModel
    from test.models.test_pda2c_statistics import _make_pda_data

    model = Fit(model_class=Pda2cGaussianDistanceModel, data=_make_pda_data()).model
    alpha, beta, gamma, delta = 0.126, 1.13, 0.82, 0.074
    bw.apply_accurate_corrections(
        model, alpha=alpha, beta=beta, gamma=gamma, delta=delta,
        background_green_khz=0.5, background_red_khz=0.3, window_length=2e-3,
    )
    E = np.linspace(0.05, 0.95, 7)
    i_dd = 1.0 - E
    i_da = gamma * E + alpha * (1.0 - E) + delta * beta * gamma
    expected = i_dd / (i_dd + i_da)
    np.testing.assert_allclose(green_probability_from_efficiency(E, model.nuisance), expected, rtol=1e-12)
    # backgrounds are mean counts per observation: rate x T
    assert model.nuisance.BG == pytest.approx(1.0)
    assert model.nuisance.BR == pytest.approx(0.6)


def _stream(macro, routing, micro, resolution=1e-6):
    return types.SimpleNamespace(
        macro_times=np.asarray(macro, dtype=np.int64),
        routing_channels=np.asarray(routing),
        micro_times=np.asarray(micro),
        header=types.SimpleNamespace(macro_time_resolution=resolution),
    )


def test_windows_start_at_each_burst_and_keep_only_complete_ones():
    # one burst, photons every 100 µs from t = 1000 µs to 3450 µs: 2.45 ms -> two complete 1 ms windows
    macro = np.arange(1000, 3500, 100)
    routing = np.tile([0, 1], macro.size // 2 + 1)[: macro.size]
    micro = np.zeros(macro.size, dtype=int)
    population = bw.BurstPopulation(np.array([0]), np.array([macro.size - 1]), np.array([0]), 1, "test")
    green, red = bw.Stream((0,), (0, 10)), bw.Stream((1,), (0, 10))
    g, r, burst = bw.window_counts(_stream(macro, routing, micro), population, green, red, 1e-3)
    assert g.size == 2 and (g + r).tolist() == [10, 10] and burst.tolist() == [0, 0]


def test_photons_outside_a_colours_gate_are_not_counted():
    # acceptor photons under acceptor excitation (micro-time 50) must not count as FRET signal
    macro = np.arange(0, 2000, 100)
    routing = np.ones(macro.size, dtype=int)
    micro = np.where(np.arange(macro.size) % 2 == 0, 5, 50)
    population = bw.BurstPopulation(np.array([0]), np.array([macro.size - 1]), np.array([0]), 1, "test")
    green, red = bw.Stream((0,), (0, 10)), bw.Stream((1,), (0, 10))
    g, r, _ = bw.window_counts(_stream(macro, routing, micro), population, green, red, 1e-3)
    assert g.sum() == 0 and r.tolist() == [5]


def test_stream_from_a_setup_detector_turns_the_half_open_gate_inclusive():
    stream = bw.Stream.from_detector({"chs": [1], "micro_time_ranges": [[578, 3782]]})
    assert stream == bw.Stream((1,), (578, 3781))
