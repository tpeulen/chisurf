"""Example data for the maximum-entropy decay tool: a noisy bi-exponential decay and its response.

``make_demo`` writes ``maxent_demo.dat``, the time/count pairs of a seeded bi-exponential decay
(1.0 ns and 4.5 ns, 60:40 in amplitude, 2 counts of background per channel, Poisson noise), and
``maxent_demo_irf.dat``, the instrument response it was convolved with: a Gaussian away from the
first channel, with Poisson noise of its own. Both are the two-column text ``load_file`` reads.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

STEM = "maxent_demo"
#: The name of the response; the part after the last "_" makes the tool take it as the response.
RESPONSE_STEM = "maxent_demo_irf"
SEED = 9
#: The truth the reconstruction must find.
LIFETIMES_NS = (1.0, 4.5)
WEIGHTS = (0.6, 0.4)
N_BINS = 400
DT_NS = 0.05
BACKGROUND = 2.0
#: Photons of the decay without the background.
PHOTONS = 240_000
#: Centre and standard deviation of the Gaussian response, and its counts in the highest channel.
RESPONSE_CENTRE_NS = 2.0
RESPONSE_SIGMA_NS = 0.15
RESPONSE_PEAK = 2e4
#: The generator behind the cached decay.
DEMO = {
    "seed": SEED,
    "lifetimes_ns": LIFETIMES_NS,
    "weights": WEIGHTS,
    "n_bins": N_BINS,
    "dt_ns": DT_NS,
    "background": BACKGROUND,
    "photons": PHOTONS,
    "response_centre_ns": RESPONSE_CENTRE_NS,
    "response_sigma_ns": RESPONSE_SIGMA_NS,
    "response_peak": RESPONSE_PEAK,
}


def demo_folder() -> Path:
    """The settings-owned demonstration folder of the MEM tool."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "maxent_decay"


def synthetic_example(seed: int = SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Time axis, counts of the demo decay and counts of its response."""
    fine = 20  # steps per channel: the convolution is done on a finer axis than the histogram
    t = (np.arange(N_BINS * fine) + 0.5) * DT_NS / fine
    pulse = np.exp(-0.5 * ((t - RESPONSE_CENTRE_NS) / RESPONSE_SIGMA_NS) ** 2)
    decay = np.exp(-t[:, None] / np.array(LIFETIMES_NS)) @ np.array(WEIGHTS)
    decay = np.convolve(pulse, decay)[: t.size]
    decay, response = (curve.reshape(N_BINS, fine).sum(axis=1) for curve in (decay, pulse))
    rng = np.random.default_rng(seed)
    counts = rng.poisson(decay / decay.sum() * PHOTONS + BACKGROUND)
    prompt = rng.poisson(response / response.max() * RESPONSE_PEAK)
    return np.arange(N_BINS) * DT_NS, counts.astype(float), prompt.astype(float)


def make_demo(folder: Path | None = None, *, overwrite: bool = False) -> tuple[Path, Path]:
    """Write (or reuse) the demo decay and its response as two-column text; returns both paths."""
    folder = demo_folder() if folder is None else Path(folder)
    paths = folder / f"{STEM}.dat", folder / f"{RESPONSE_STEM}.dat"
    # A decay without its response is the example of an earlier version.
    if overwrite or not all(path.is_file() for path in paths):
        folder.mkdir(parents=True, exist_ok=True)
        t, *curves = synthetic_example()
        for path, counts in zip(paths, curves):
            table = np.column_stack([t, counts])
            np.savetxt(path, table, header="time_ns\tcounts", encoding="utf-8")
    for path in paths:
        if not path.is_file() or path.stat().st_size == 0:
            raise OSError(f"could not write the demo data to {path}")
    return paths


def load_into(model) -> Path:
    """Load the demo decay with its response and run the maximum-entropy reconstruction."""
    decay, response = make_demo()
    model.load_file(str(decay))
    model.load_file(str(response), irf=True)
    model.run()
    return decay
