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


def arrivals(rng: np.random.Generator, duration: float, truth=Focus, foci=(0.0,)) -> list:
    """Arrival times (s) of the photons from each of the *foci* (positions along x in nm)."""
    step = 10e-6
    box = np.array([8.0, 8.0, 24.0], np.float32)  # in units of w_r
    kappa = truth.w_z / truth.w_r
    number = round(truth.molecules * float(box.prod()) / (np.pi**1.5 * kappa))
    sigma = np.float32(np.sqrt(2 * truth.diffusion * step) / (truth.w_r * 1e-3))
    position = (rng.random((number, 3), dtype=np.float32) - 0.5) * box
    steps = round(duration / step)
    profile = np.empty((len(foci), steps))
    for start in range(0, steps, 4000):
        n = min(4000, steps - start)
        path = position + np.cumsum(rng.standard_normal((n, number, 3), np.float32) * sigma, axis=0)
        path -= box * np.round(path / box)
        position = path[-1].copy()
        across = path[..., 1] ** 2 + path[..., 2] ** 2 / kappa**2
        for row, x in zip(profile, foci):
            exponent = (path[..., 0] - x / truth.w_r) ** 2 + across
            row[start : start + n] = np.exp(-2.0 * exponent).sum(axis=1)
    mean = number * (np.pi / 2.0) ** 1.5 * kappa / float(box.prod())
    times = []
    for row in profile:
        count = rng.poisson(truth.rate / mean * row * step)
        times.append(np.sort((np.repeat(np.arange(steps), count) + rng.random(count.sum())) * step))
    return times


def photons(seed: int, duration: float = 4.0) -> tuple[np.ndarray, np.random.Generator]:
    """Arrival times (s) of the photons of one measurement of *duration* seconds."""
    rng = np.random.default_rng(seed)
    return arrivals(rng, duration)[0], rng


def write(path: Path, times: np.ndarray, rng: np.random.Generator, lifetime: float) -> Path:
    """A Becker & Hickl SPC-130 file of these photons on two detectors; *lifetime* 0: the pulse."""
    return write_streams(path, rng, [(times, lifetime, rng.integers(0, 2, times.size))])


def write_streams(path: Path, rng: np.random.Generator, streams) -> Path:
    """An SPC-130 file of several species or foci: ``(times (s), lifetime (ns), detector)`` each."""
    period = PERIOD * 1e9
    delays = []
    for times, lifetime, _ in streams:
        delay = rng.normal(PULSE, 0.1, times.size)
        delays.append(delay + rng.exponential(lifetime, times.size) if lifetime else delay)
    times, delay = np.concatenate([s[0] for s in streams]), np.concatenate(delays)
    detector = np.concatenate([np.broadcast_to(s[2], s[0].shape) for s in streams])
    order = np.argsort(times, kind="stable")
    stream = tttrlib.TTTR()
    stream.append_events(
        np.floor(times[order] / PERIOD).astype(np.uint64),
        ((delay[order] % period) / period * CHANNELS).astype(np.uint16),
        detector[order].astype(np.int8),
        np.zeros(times.size, np.int8),
    )
    header = stream.header
    header.set_macro_time_resolution(PERIOD)
    header.set_micro_time_resolution(PERIOD / CHANNELS)
    header.set_number_of_micro_time_channels(CHANNELS)
    assert stream.write(str(path), "SPC-130", header)
    return path
