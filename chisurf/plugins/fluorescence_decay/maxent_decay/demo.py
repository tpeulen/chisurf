"""Example data for the maximum-entropy decay tool: a noisy bi-exponential decay and its IRF.

``make_demo`` writes ``maxent_demo.dat`` — time/count pairs of a seeded
bi-exponential decay (1.0 ns and 4.5 ns behind a Gaussian instrument response,
a background of two counts, Poisson noise), the two-column text the model's
``load_file`` reads. With :func:`synthetic_irf` as its IRF the MEM grid must put
its mass near the two lifetimes.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

STEM = "maxent_demo"
SEED = 9
#: The truth the reconstruction must find.
LIFETIMES_NS = (1.0, 4.5)
WEIGHTS = (0.6, 0.4)
N_BINS = 400
DT_NS = 0.05
BACKGROUND = 2.0
#: Counts in the highest channel.
PEAK_COUNTS = 2e4
#: Centre and full width at half maximum of the instrument response.
IRF_CENTRE_NS = 1.5
IRF_FWHM_NS = 0.25
#: The generator behind the cached decay.
DEMO = {
    "seed": SEED,
    "lifetimes_ns": LIFETIMES_NS,
    "weights": WEIGHTS,
    "n_bins": N_BINS,
    "dt_ns": DT_NS,
    "background": BACKGROUND,
    "peak_counts": PEAK_COUNTS,
    "irf_centre_ns": IRF_CENTRE_NS,
    "irf_fwhm_ns": IRF_FWHM_NS,
}


def demo_folder() -> Path:
    """The settings-owned demonstration folder of the MEM tool."""
    from chisurf.core.settings import get_path

    return get_path("settings") / "demos" / "maxent_decay"


def _response(t: np.ndarray) -> np.ndarray:
    return np.exp(-4.0 * np.log(2.0) * ((t - IRF_CENTRE_NS) / IRF_FWHM_NS) ** 2)


def synthetic_irf() -> tuple[np.ndarray, np.ndarray]:
    """Time axis and counts of the instrument response the demo decay was made with."""
    t = np.arange(N_BINS) * DT_NS
    return t, np.random.default_rng(SEED + 1).poisson(2e4 * _response(t)).astype(float)


def synthetic_decay() -> tuple[np.ndarray, np.ndarray]:
    """Time axis and counts of the demo decay."""
    t = np.arange(N_BINS) * DT_NS
    decay = sum(w * np.exp(-t / tau) for w, tau in zip(WEIGHTS, LIFETIMES_NS))
    decay[0] *= 0.5  # the integral over a step at t = 0 (trapezium rule)
    decay = np.convolve(_response(t), decay)[:N_BINS]
    decay = decay / decay.max() * PEAK_COUNTS + BACKGROUND
    rng = np.random.default_rng(SEED)
    return t, rng.poisson(decay).astype(float)


def make_demo(folder: Path | None = None, *, overwrite: bool = False) -> Path:
    """Write (or reuse) the demo decay as two-column text."""
    folder = demo_folder() if folder is None else Path(folder)
    path = folder / f"{STEM}.dat"
    if overwrite or not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        t, counts = synthetic_decay()
        np.savetxt(path, np.column_stack([t, counts]), header="time_ns\tcounts", encoding="utf-8")
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError(f"could not write the demo decay to {path}")
    return path


def load_into(model) -> Path:
    """Load the demo decay and run the maximum-entropy reconstruction."""
    from types import SimpleNamespace

    path = make_demo()
    model.load_file(str(path))
    t, counts = synthetic_irf()
    model.select_irf(SimpleNamespace(x=t, y=counts, name=f"{STEM} IRF"))
    model.run()
    return path
