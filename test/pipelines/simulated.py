"""Photon streams with known truth: molecules that diffuse through a focus and fluoresce.

Brownian motion in a periodic box, a three-dimensional Gaussian focus, Poisson photons and an
exponential decay. Nothing here uses a formula that the program fits.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import tttrlib

#: Laser period = macro time unit (s), and channels of the TAC over it.
PERIOD = 50e-9
CHANNELS = 4096
#: Position of the laser pulse in the TAC window (ns).
PULSE = 2.0


class Focus:
    """The truth of a simulated measurement."""

    #: 1/e^2 radii of the detection profile (nm)
    w_r, w_z = 200.0, 800.0
    #: diffusion coefficient (um^2/s), i.e. a diffusion time of 0.2 ms
    diffusion = 50.0
    #: molecules in the effective volume pi^(3/2) w_r^2 w_z
    molecules = 1.0
    #: fluorescence lifetime (ns)
    lifetime = 4.0
    #: mean count rate (Hz)
    rate = 90e3


def photons(seed: int, duration: float = 4.0) -> tuple[np.ndarray, np.random.Generator]:
    """Arrival times (s) of the photons of one measurement of *duration* seconds."""
    rng = np.random.default_rng(seed)
    step = 10e-6
    box = np.array([8.0, 8.0, 24.0], np.float32)  # in units of w_r
    kappa = Focus.w_z / Focus.w_r
    number = round(Focus.molecules * float(box.prod()) / (np.pi**1.5 * kappa))
    sigma = np.float32(np.sqrt(2 * Focus.diffusion * step) / (Focus.w_r * 1e-3))
    position = (rng.random((number, 3), dtype=np.float32) - 0.5) * box
    steps = round(duration / step)
    profile = np.empty(steps)
    for start in range(0, steps, 4000):
        n = min(4000, steps - start)
        path = position + np.cumsum(rng.standard_normal((n, number, 3), np.float32) * sigma, axis=0)
        path -= box * np.round(path / box)
        position = path[-1].copy()
        squared = path**2
        exponent = squared[..., 0] + squared[..., 1] + squared[..., 2] / kappa**2
        profile[start : start + n] = np.exp(-2.0 * exponent).sum(axis=1)
    mean = number * (np.pi / 2.0) ** 1.5 * kappa / float(box.prod())
    count = rng.poisson(Focus.rate / mean * profile * step)
    times = (np.repeat(np.arange(steps), count) + rng.random(count.sum())) * step
    return np.sort(times), rng


def write(path: Path, times: np.ndarray, rng: np.random.Generator, lifetime: float) -> Path:
    """A Becker & Hickl SPC-130 file of these photons on two detectors; *lifetime* 0: the pulse."""
    delay = rng.normal(PULSE, 0.1, times.size)
    if lifetime:
        delay = delay + rng.exponential(lifetime, times.size)
    period = PERIOD * 1e9
    stream = tttrlib.TTTR()
    stream.append_events(
        np.floor(times / PERIOD).astype(np.uint64),
        ((delay % period) / period * CHANNELS).astype(np.uint16),
        rng.integers(0, 2, times.size).astype(np.int8),
        np.zeros(times.size, np.int8),
    )
    header = stream.header
    header.set_macro_time_resolution(PERIOD)
    header.set_micro_time_resolution(PERIOD / CHANNELS)
    header.set_number_of_micro_time_channels(CHANNELS)
    assert stream.write(str(path), "SPC-130", header)
    return path
