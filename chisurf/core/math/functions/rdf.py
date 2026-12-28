from __future__ import annotations

from math import exp

import numpy as np

_trapz = getattr(np, "trapezoid", getattr(np, "trapz", None))


def gaussian_chain_ree(segment_length: float, number_of_segments: int) -> float:
    """Calculates the root mean square end-to-end distance of a Gaussian chain

    :param segment_length: float
        The length of a segment
    :param number_of_segments: int
        The number of segments
    :return:
    """
    from IMP.bff import gaussian_chain_ree as _f

    return float(_f(segment_length, int(number_of_segments)))


def gaussian_chain(r, segment_length: float, number_of_segments: int) -> float:
    """Calculates the radial distribution function of a Gaussian chain in three dimensions

    :param number_of_segments: int
        The number of segments
    :param segment_length: float
        The segment length
    :param r: numpy-array
        values of r should be in range [0, 1) - not including 1

    ..plot:: plots/rdf-gauss.py

    """
    from IMP.bff import gaussian_chain as _f

    return _f(np.asarray(r, dtype=float), segment_length, int(number_of_segments))


def saw_nu(
    r,
    r_rms: float,
    nu: float = 0.588,
    gamma_exp: float = 1.1615,
):
    """Radial distribution of a self-avoiding walk with Flory exponent ``nu``.

    The SAW-ν inter-monomer distance distribution (des Cloizeaux form; Zheng
    et al., J. Chem. Phys. 148, 123329 (2018)), the standard model for disordered/unfolded
    chains in single-molecule FRET:

    .. math::

        P(r) \\propto r^{2+\\theta}\\,\\exp[-(r/r_0)^{\\delta}], \\quad
        \\theta = (\\gamma-1)/\\nu, \\quad \\delta = 1/(1-\\nu),

    with the scale :math:`r_0` fixed so that :math:`\\sqrt{\\langle r^2\\rangle}
    = r_\\mathrm{rms}`.  With ``nu = 0.5`` and ``gamma_exp = 1`` it reduces to the
    :func:`gaussian_chain`.  Complements :func:`worm_like_chain`.

    :param r: numpy-array of inter-dye distances (> 0).
    :param r_rms: target root-mean-square inter-dye distance.
    :param nu: Flory scaling exponent (``~0.588`` expanded, ``0.5`` theta,
        ``< 0.4`` collapsed); ``0 < nu < 1``.
    :param gamma_exp: SAW susceptibility exponent (default 1.1615; 1.0 = ideal).
    :return: the (analytically normalised) radial distribution ``P(r)``.
    """
    from IMP.bff import saw_nu as _f

    return _f(np.asarray(r, dtype=float), r_rms, nu, gamma_exp)


def ising_chain(
    r,
    number_of_residues: int,
    b_structured: float,
    b_unstructured: float,
    coupling: float = 1.5,
    field: float = 0.0,
    n_k: int = 2000,
):
    r"""Inter-dye distance distribution of an Ising two-state Gaussian chain.

    The tractable form of the Ising-worm-like-chain FRET model for partially
    structured / folded-unfolded chains (cf. Fretica ``FIsingWLCFRET*``): every
    residue is either **structured** (``S``) or **unstructured** (``U``) with a
    nearest-neighbour Ising Hamiltonian (cooperativity ``coupling`` J, field
    ``field`` h biasing towards S), and each residue contributes a Gaussian bond
    whose mean-square extension is :math:`b_S^2` (S) or :math:`b_U^2` (U).

    For a Gaussian-segment chain the characteristic function factorises per
    residue, so the Boltzmann-weighted end-to-end characteristic function is an
    exact 2x2 **transfer-matrix product** in Fourier (``k``) space,

    .. math::

        \varphi(k) = \frac{\mathbf{1}^\top \big[\prod_i M_i(k)\big]\,\mathbf{1}}
                          {\varphi(0)}, \quad
        M(k)_{\sigma\sigma'} = W(\sigma,\sigma')\,
        e^{-k^2 b_{\sigma'}^2/6},

    and the radial distribution is recovered by the isotropic inverse transform
    :math:`P(R) = (2R/\pi)\int_0^\infty k\,\sin(kR)\,\varphi(k)\,dk`.  With
    ``b_S = b_U`` (or all residues in one state) it reduces to the
    :func:`gaussian_chain`.

    :param r: numpy-array of inter-dye distances (> 0).
    :param number_of_residues: number of residues (bonds) between the dyes.
    :param b_structured: RMS bond contribution per structured residue.
    :param b_unstructured: RMS bond contribution per unstructured residue.
    :param coupling: Ising nearest-neighbour coupling ``J`` (cooperativity).
    :param field: Ising field ``h`` (positive biases towards structured).
    :param n_k: number of ``k`` grid points for the inverse transform.
    :return: the (numerically normalised) radial distribution ``P(R)``.

    **Moved to IMP.bff** -- what is left here is a thin forwarder.
    The transfer-matrix product is a Python loop over ``n_k`` k-points,
    each stepping a 2-vector through ``number_of_residues`` 2x2 multiplies,
    so the interpreter ran ~80k iterations of arithmetic numpy cannot
    vectorise away. It measured **55 ms per curve**, which at ten free
    parameters is 0.6 s per Levenberg-Marquardt iteration -- more than half
    of all the model compute ChiSurf still held in Python
    (``imp.bff test/minimizer/bench_models.py``). The C++ kernel is the
    same arithmetic in the same order, agrees to 6e-17, and is **61x**
    faster.
    """
    from IMP.bff import ising_chain as _f

    return _f(
        np.asarray(r, dtype=float),
        int(number_of_residues),
        b_structured,
        b_unstructured,
        coupling,
        field,
        n_k,
    )


# TODO: needs docstring
def Qd(r, kappa) -> float:
    return (
        pow((3.0 / (4.0 * 3.14159265359 * kappa)), (3.0 / 2.0))
        * exp(-3.0 / 4.0 * r * r / kappa)
        * (1.0 - 5.0 / 4.0 * kappa + 2.0 * r * r - 33.0 / 80.0 * r * r * r * r / kappa)
    )


def worm_like_chain(
    distances: np.ndarray,
    kappa: float,
    chain_length: float = 0.0,
    normalize: bool = True,
):
    """Distribution of the end-to-end distance of a worm-like chain.

    The piecewise interpolation of [1]_ for the end-to-end vector, multiplied with
    :math:`R^2`: the distribution of the distance.

    Parameters
    ----------
    distances : numpy.ndarray
        The distances at which the density is evaluated.
    kappa : float
        Persistence length over contour length.
    chain_length : float
        The contour length, in the unit of *distances*; 0: their maximum.
    normalize : bool
        Scale the sum of the returned values to one.

    Returns
    -------
    numpy.ndarray
        The density at *distances*.

    Examples
    --------
    The mean square distance is that of Kratky and Porod,
    :math:`2 l_p L (1 - l_p / L (1 - e^{-L / l_p}))`, here 65.3 for a contour of 100 and a
    persistence length of 30. The interpolation is within 2 % of it:

    >>> import chisurf.core.math.functions.rdf as rdf
    >>> import numpy as np
    >>> r = np.linspace(0.1, 99.9, 999)
    >>> p = rdf.worm_like_chain(r, 0.3, 100.0)
    >>> bool(abs(np.sqrt((p * r**2).sum()) - 65.3) < 1.3)
    True

    References
    ----------
    .. [1] Becker NB, Rosa A, Everaers R, Eur Phys J E Soft Matter, 2010 May;32(1):53-69,
       The radial distribution function of worm-like chains.

    """
    from IMP.bff import worm_like_chain as _f

    return _f(np.asarray(distances, dtype=float), kappa, chain_length, normalize)


def distance_between_gaussian(
    distances: np.ndarray,
    separation_distance: float | np.ndarray,
    sigma: float,
    normalize: bool = False,
) -> np.ndarray:
    """Calculates the distance distribution between two separated Gaussians a distance

    :param distances:
    :param separation_distance:
    :param sigma:
    :param normalize:
    :return:
    """
    separation = np.asarray(separation_distance, dtype=float)
    if separation.ndim == 0:
        # The scalar case is bff's. The broadcasting case is NOT: it builds a
        # 2-D kernel from a column of separations against a row of distances,
        # which the C++ signature (one scalar separation) cannot express. Its
        # only caller was `worm_like_chain_linker`, which is now bff's
        # wholesale, so this branch is kept for external callers rather than
        # for us -- see okf/log.md 2026-09-02.
        from IMP.bff import distance_between_gaussian as _f

        return _f(np.asarray(distances, dtype=float), float(separation), sigma, normalize)

    def gaussian(x: np.ndarray, loc: np.ndarray | float) -> np.ndarray:
        # Evaluated here, not through `normal_distribution`: that forwards to
        # bff, whose `loc` is one double, so a column of separations raised
        # TypeError and this branch never worked.
        return np.exp(-0.5 * ((x - loc) / sigma) ** 2) / (sigma * np.sqrt(2.0 * np.pi))

    distances = np.asarray(distances, dtype=float)
    positive = separation > 0.0
    safe_separation = np.where(positive, separation, 1.0)
    separated = (
        distances
        / safe_separation
        * (gaussian(distances, safe_separation) - gaussian(distances, -safe_separation))
    )
    coincident = 2.0 * distances**2 / sigma**2 * gaussian(distances, 0.0)
    pr = np.where(positive, separated, coincident)
    if normalize:
        pr = pr / pr.sum()
    return pr


def worm_like_chain_linker(
    distances: np.ndarray,
    kappa: float,
    chain_length: float = 0.0,
    sigma: float = 6.0,
    normalize: bool = True,
) -> np.ndarray:
    """
    Calculates the radial distribution function of a worm-like-chain given the multiple piece-solution
    according to:

    The radial distribution function of worm-like chain
    Eur Phys J E, 32, 53-69 (2010)

    Additionally the broadening by the dye-linkers is considered

    :param r: numpy-array
        values of r should be in range [0, 1) - not including 1
    :param kappa: float

    Examples
    --------

    .. [1] Becker NB, Rosa A, Everaers R, Eur Phys J E Soft Matter, 2010 May;32(1):53-69,
       The radial distribution function of worm-like chains.

    """
    from IMP.bff import worm_like_chain_linker as _f

    return _f(np.asarray(distances, dtype=float), kappa, chain_length, sigma, normalize)
