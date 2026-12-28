"""Simulated decays and correlation curves with known truth, and a lifetime fit of them."""

from __future__ import annotations

import numpy as np

from chisurf.core.data import DataCurve

DT, N, PERIOD = 0.1, 512, 51.2  # ns, channels, ns
T = np.arange(N) * DT
FINE = 20  # points per channel of the simulation


def shape(*species):
    """Probability per channel of a photon of (share, lifetime) pairs behind a 0.15 ns pulse at 2 ns.

    Convolved on a grid finer than the channels, then summed into them, as a card does.
    """
    t = (np.arange(N * FINE) + 0.5) * DT / FINE
    y = pulse = np.exp(-0.5 * ((t - 2.0) / 0.15) ** 2)
    if species:
        decay = sum(a * np.exp(-t / tau) / (1.0 - np.exp(-PERIOD / tau)) for a, tau in species)
        y = np.fft.irfft(np.fft.rfft(pulse) * np.fft.rfft(decay), t.size)  # N channels: one period
    y = np.maximum(y.reshape(N, FINE).sum(axis=1), 0.0)
    return y / y.sum()


def decay(counts, seed, *species, background=0.0, name="decay"):
    """*counts* photons of :func:`shape` over *background* photons per channel."""
    y = np.random.default_rng(seed).poisson(counts * shape(*species) + background).astype(float)
    data = DataCurve(x=T, y=y, ey=np.sqrt(np.maximum(y, 1.0)), name=name)
    data.meta_data["excitation_period_ns"] = PERIOD
    return data


def irf(shift=0):
    """The pulse itself, *shift* channels late."""
    y = np.roll(np.round(1.0e7 * shape()), shift)
    return DataCurve(x=T, y=y, ey=np.sqrt(y + 1.0), name="irf")


def correlation(repeats):
    """The mean of eight curves of a solution: 100 um^2/s behind a focus of 200 and 800 nm, N = 1."""
    lag = np.logspace(-3.0, 1.5, 60)  # ms
    rng = np.random.default_rng(3)
    truth = 1.0 + 1.0 / (1.0 + lag / 0.1) / np.sqrt(1.0 + lag / 1.6)
    tilt = np.tanh(np.log10(lag / 0.1))
    pieces = truth + rng.normal(0.0, 0.03, (8, 1)) * tilt * (truth - 1.0)
    pieces = pieces + rng.normal(0.0, 0.002, pieces.shape)
    data = DataCurve(x=lag, y=pieces.mean(axis=0), ey=np.full(lag.size, 0.002 / np.sqrt(8.0)))
    data.meta_data["points_vary_together"] = True
    if repeats:
        data.meta_data["repeats"] = pieces.tolist()
    return data


def lifetime_fit(program, *curves):
    """``Lifetime`` with the measured IRF over all channels, not run; returns its uid."""
    response = program.add("TCSPC", irf())
    fit = program.fit(program.add("TCSPC", *curves), "Lifetime")
    program.api.model_curve_set("convolve.irf", response, fit_uid=fit)
    for member in program.group(fit).grouped_fits:
        member.fit_range = (0, N)
    return fit
