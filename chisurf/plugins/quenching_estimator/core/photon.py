"""The photon trace: IMP.bff's C++ ``simulate_photon_trace`` under QuEst's name.

Imports are lazy: ``import quest.core`` must not pull ``IMP`` in
(okf/references/known-issues.md).
"""

from __future__ import annotations

import secrets
from typing import Tuple

import numpy as np

from .av import cxx_seed

__all__ = ["simulate_photon_trace_rate"]


def _kernel_seed(random_seed: int | None) -> int:
    """The kernel's seed: the caller's, or one drawn here for the whole call.

    Without a seed the kernel asks the system's random device twice for every photon. On a virtual
    machine one such read can take microseconds, and two million photons took minutes.
    """
    return secrets.randbelow(2**31) if random_seed is None else cxx_seed(random_seed)


def simulate_photon_trace_rate(
    n_ph: int,
    kQ: np.ndarray,
    t_step: float = 0.01,
    tau0: float = 0.25,
    random_seed: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Monte-Carlo photon trace against a per-frame quenching rate.

    Delegates to :func:`IMP.bff.simulate_photon_trace`. Passing ``random_seed``
    makes the trace reproducible.
    """
    from IMP.bff import simulate_photon_trace

    delays, emitted = simulate_photon_trace(
        int(n_ph),
        np.ascontiguousarray(kQ, dtype=np.float64).ravel(),
        float(t_step),
        float(tau0),
        _kernel_seed(random_seed),
    )
    return np.asarray(delays), np.asarray(emitted)
