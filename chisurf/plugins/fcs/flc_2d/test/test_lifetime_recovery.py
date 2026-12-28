"""Lifetime resolution must recover the two reference species (tau = 1 and 3 ns)."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.plugins.fcs.flc_2d.api import (
    lifetime_spectrum,
    two_d_fdc,
    two_d_spectrum,
)
from chisurf.plugins.fcs.flc_2d.fit.ilt import build_exp_basis, ilt_1d, lifetime_grid


def test_ilt_1d_recovers_synthetic_biexponential():
    """A counted 1+3 ns decay (no IRF) is resolved into two components.

    Counted, as a measurement is: without noise the L-curve has no corner, and rounding errors
    choose the regularisation.
    """
    time_ns = np.linspace(0, 20, 400)
    tau_true = (1.0, 3.0)
    decay = 0.6 * np.exp(-time_ns / tau_true[0]) + 0.4 * np.exp(-time_ns / tau_true[1])
    decay = np.random.default_rng(0).poisson(decay / decay.max() * 1e5)
    tau = lifetime_grid(0.3, 8.0, 40)
    E = build_exp_basis(time_ns, tau, normalize=True)
    res = ilt_1d(decay, E, tau, method="nnls", reg=None)
    peaks = np.sort(res.peak_lifetimes(2))
    assert peaks.size == 2
    assert 0.6 < peaks[0] < 1.5
    assert 2.4 < peaks[1] < 3.8


@pytest.mark.slow
def test_lifetime_spectrum_reference(reference_photons):
    """1D ILT of the reference micro-time decay yields ~1 ns and ~3 ns components.

    The weight is fixed rather than left to the L-curve. On the recorded
    MATLAB stream the corner landed at 5e-4 and resolved 0.76 / 2.91 ns; on
    simulated streams whose decay histograms agree with it region by region
    (within 1-2%) the corner jumps to ~2e-2 and merges the two species into one
    peak. That is a fragility of the corner, not of the data; at a fixed
    1e-3 every seed tried gives 0.70-0.76 / 2.91 ns.
    """
    res = lifetime_spectrum(
        reference_photons["micro_ticks"],
        n_microtime_bins=reference_photons["n_microtime_bins"],
        micro_time_resolution_ns=reference_photons["micro_resolution_ns"],
        tau_range=(0.3, 8.0),
        n_components=40,
        irf=reference_photons["irf"],
        irf_time_ns=reference_photons["irf_time_ns"],
        method="nnls",
        reg=1e-3,
    )
    peaks = np.sort(res.peak_lifetimes(2))
    assert peaks.size == 2, f"expected two components, got {peaks}"
    assert 0.6 <= peaks[0] <= 1.4, f"short lifetime off: {peaks[0]}"
    assert 2.4 <= peaks[1] <= 3.7, f"long lifetime off: {peaks[1]}"


@pytest.mark.slow
def test_two_d_spectrum_reference(reference_photons):
    """The 2D-FDC inverts to a non-negative spectrum whose marginal spans the species."""
    out = two_d_fdc(
        reference_photons["macro_ticks"],
        reference_photons["micro_ticks"],
        dT=1000,
        ddT=2000,
        tMin=1,
        tMax=reference_photons["n_microtime_bins"],
        logt_imax=60,
    )
    tstep = reference_photons["micro_resolution_ns"]
    time_ns = (out["mat_lin_t"] + 1) * tstep
    res = two_d_spectrum(
        out["mat_lin"],
        time_ns,
        tau_range=(0.3, 8.0),
        n_components=24,
        irf=reference_photons["irf"],
        irf_time_ns=reference_photons["irf_time_ns"],
        method="tikhonov",
        max_bins=80,
    )
    assert np.all(res.spectrum >= 0)
    assert np.isfinite(res.chi2)
    # marginal should carry weight in the 1-3 ns lifetime band
    band = (res.tau_grid >= 0.7) & (res.tau_grid <= 3.5)
    assert res.marginal[band].sum() > 0.5 * res.marginal.sum()


def _stream(tau_ns, n_photons=200_000, n_channels=1000, tstep_ns=0.0125, seed=0):
    """Micro times of single-exponential photons and a scatter peak in the first channels."""
    rng = np.random.default_rng(seed)
    micro = (rng.exponential(tau_ns, n_photons) / tstep_ns).astype(np.int64)
    scatter = rng.integers(0, 40, n_photons // 2)
    micro = np.concatenate([micro, scatter])
    return micro[micro < n_channels], n_channels, tstep_ns


def test_the_gate_reaches_the_lifetimes():
    """The gate of the form cut the correlation only: the scatter peak stayed in the decay."""
    from chisurf.plugins.fcs.flc_2d.gui.client import FlcClient

    micro, n_channels, tstep_ns = _stream(2.0)
    client = FlcClient()
    arguments = dict(tau_range=(0.05, 8.0), n_components=40, reg=1e-3)

    def mean_lifetime(gate):
        spectrum = client.lifetime_spectrum(micro, n_channels, tstep_ns, gate=gate, **arguments)
        tau, amplitude = np.asarray(spectrum["tau_grid"]), np.asarray(spectrum["amplitudes"])
        return float(np.sum(tau * amplitude) / np.sum(amplitude))

    assert mean_lifetime(None) < 1.5  # with the scatter peak
    assert mean_lifetime((50, n_channels)) == pytest.approx(2.0, rel=0.1)
    curve = client.lifetime_lcurve(micro, n_channels, tstep_ns, gate=(50, n_channels))
    assert len(curve["reg"]) > 3
    with pytest.raises(Exception, match="no photon in the micro-time gate"):
        client.lifetime_spectrum(micro, n_channels, tstep_ns, gate=(800, 200), **arguments)


def test_the_run_uses_the_gate_and_refuses_an_empty_one():
    """An inverted gate built the map from one channel; the result was not a number."""
    from chisurf.plugins.fcs.flc_2d import api
    from chisurf.plugins.fcs.flc_2d.gui.model import FlcModel

    micro, n_channels, tstep_ns = _stream(2.0, n_photons=20_000)
    model = FlcModel()
    model.tttr = api.TttrData(
        macro_times=np.arange(micro.size, dtype=np.int64) * 40,
        micro_times=micro,
        routing_channels=np.zeros(micro.size, dtype=np.int64),
        macro_time_resolution_s=1e-6,
        micro_time_resolution_ns=tstep_ns,
        n_microtime_channels=n_channels,
    )
    model.dT_ms, model.ddT_ms, model.compute_dynamics = 1.0, 0.5, False
    gates = []
    client = model.get_client()
    spectrum = client.lifetime_spectrum

    def recorded(*args, gate=None, **kwargs):
        gates.append(gate)
        return spectrum(*args, gate=gate, **kwargs)

    client.lifetime_spectrum = recorded
    model.get_client = lambda: client
    model.tmin_ns, model.tmax_ns = 0.0, 12.5
    model.run()
    model.tmin_ns = 1.0
    model.run()
    assert gates == [None, (80, n_channels)]
    model.tmin_ns, model.tmax_ns = 10.0, 2.0
    with pytest.raises(ValueError, match="gate from 10 to 2 ns is empty"):
        model.run()


def test_the_simulated_decay_has_no_peak_in_its_last_channel():
    """Photons after the window were counted into the last channel: 1.4 % of all."""
    from chisurf.plugins.fcs.flc_2d.simulate import simulate_photon_stream

    stream = simulate_photon_stream(
        [[-20.0, 20.0], [20.0, -20.0]], [1.0, 3.0], [2e4, 2e4], total_time_s=5.0, seed=1
    )
    decay = np.bincount(stream.micro_times, minlength=stream.n_microtime_channels)
    assert decay.size == stream.n_microtime_channels
    assert decay[-1] < 5 * max(decay[-20:-1].mean(), 1.0)
