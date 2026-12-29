r"""Fluorescence-Intensity Distribution Analysis (FIDA).

FIDA (Kask et al., PNAS 1999) fits the photon-counting histogram (PCH) of a
confocal intensity trace to recover, for each molecular species, its specific
molecular **brightness** :math:`q` (counts per molecule per bin) and its mean
**number** :math:`N` in the detection volume — the same observables as PCH but
computed through the probability *generating function* with an explicit spatial
brightness profile, which handles arbitrary (non-Gaussian) detection volumes and
multiple species cleanly.

The generating function of the photon count in one bin is

.. math::

    G(\xi) = \exp\!\Big\{ \sum_i N_i \int_0^1 w(x)\,
             \big[e^{(\xi-1)\,q_i x} - 1\big]\,dx
             + (\xi - 1)\,\lambda_\mathrm{bg} \Big\},

where :math:`w(x)` is the spatial *brightness profile* — the differential
detection volume at relative brightness :math:`x \in (0, 1]`, normalised to
:math:`\int w\,dx = 1` (the FIDA ``dV/dx``) — and :math:`\lambda_\mathrm{bg}` is
the mean background per bin.  The histogram :math:`P(k)` is recovered as the
Taylor coefficients of :math:`G`, obtained by evaluating :math:`G` on the
complex unit circle and inverse-FFT (:math:`P(k)` is the coefficient of
:math:`\xi^k`, since :math:`G(\xi) = \sum_k P(k)\,\xi^k`).

The histogram itself is computed by ``tttrlib.fida_pch``; the fit is ChiSurf's own.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import tttrlib as _ttl


def dvdx_gaussian(
    n_bins: int = 256,
    x_min: float = 1e-4,
) -> tuple[np.ndarray, np.ndarray]:
    r"""Spatial brightness profile ``w(x)`` for a 3-D Gaussian detection volume.

    For a 3-D Gaussian profile the volume with relative brightness :math:`\ge x`
    scales as :math:`(-\ln x)^{3/2}`, so the differential volume is
    :math:`w(x) \propto (-\ln x)^{1/2}/x`.  Returned normalised to unit integral.

    Parameters
    ----------
    n_bins : int
        Number of brightness bins on ``(x_min, 1]``.
    x_min : float
        Lower brightness cutoff (the profile diverges mildly as ``x -> 0``).

    Returns
    -------
    x, w : numpy.ndarray
        Brightness grid and the normalised profile weight (``sum(w) * dx == 1``).
    """
    x = np.linspace(x_min, 1.0, n_bins)
    w = np.sqrt(-np.log(x)) / x
    dx = x[1] - x[0]
    w = w / (w.sum() * dx)
    return x, w


def fida_pch(
    k_max: int,
    species: Sequence[tuple[float, float]],
    profile: tuple[np.ndarray, np.ndarray] | None = None,
    background: float = 0.0,
    oversample: int = 8,
) -> np.ndarray:
    r"""Photon-counting histogram ``P(0..k_max)`` via the FIDA generating function.

    Parameters
    ----------
    k_max : int
        Largest photon count in the histogram (inclusive).
    species : sequence of (float, float)
        ``(q, N)`` per species: molecular brightness ``q`` (counts/molecule/bin)
        and mean number ``N`` in the reference volume.
    profile : (x, w), optional
        Spatial brightness profile (:func:`dvdx_gaussian` by default), with
        ``w`` normalised to unit integral over ``x`` on a uniform ``x`` grid.
    background : float
        Mean background counts per bin.
    oversample : int
        FFT length factor ``M = oversample * (k_max + 1)`` for the PGF inversion
        (larger reduces circular-aliasing of the tail).

    Returns
    -------
    numpy.ndarray
        ``P(k)`` for ``k = 0 .. k_max`` (non-negative, summing to ~1).
    """
    if profile is None:
        profile = dvdx_gaussian()
    x = np.asarray(profile[0], dtype=float).ravel()
    w = np.asarray(profile[1], dtype=float).ravel()
    if x.size != w.size or x.size < 2:
        raise ValueError("profile needs matching x and w arrays of at least two bins")
    # The kernel integrates with the spacing of the first two bins, so the grid must be uniform.
    if not np.allclose(np.diff(x), x[1] - x[0], rtol=1e-6, atol=0.0):
        raise ValueError("profile x must be a uniform grid")

    species_flat = []
    for q, n in species:
        species_flat.extend([float(q), float(n)])
    profile_flat = np.concatenate([x, w]).tolist()
    return np.asarray(
        _ttl.fida_pch(
            int(k_max),
            species_flat,
            len(species),
            float(background),
            profile_flat,
            int(x.size),
            max(int(oversample), 1),
        )
    )
