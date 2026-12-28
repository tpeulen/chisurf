from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class AnisotropyResult:
    r_e: float
    r_s: float | None
    G: float
    chi: float | None
    S_ges: float | None


def perrin_steady_state_anisotropy(
    tau: float,
    rho: float,
    r0: float = 0.38,
) -> float:
    """Compute the Perrin steady-state anisotropy.

    Parameters
    ----------
    tau : float
        Fluorescence lifetime.
    rho : float
        Rotational correlation time.
    r0 : float, optional
        Fundamental anisotropy at time zero (default 0.38).

    Returns
    -------
    float
        The steady-state anisotropy.

    Raises
    ------
    ValueError
        If rho is non-positive.
    """
    tau = float(tau)
    rho = float(rho)
    if rho <= 0.0:
        raise ValueError("rho must be > 0")
    return float(r0 / (1.0 + tau / rho))


def compute_g_factor_isotropic(
    s_p,
    s_s,
) -> float:
    """Compute the G-factor of a sample whose emission is not polarised.

    The VV/VH sensitivity ratio, the convention of :func:`compute_g_factor_perrin` (its
    limit for fast rotation) and :func:`anisotropy_from_integrals`.

    Parameters
    ----------
    s_p : array-like
        VV signal intensities.
    s_s : array-like
        VH signal intensities.

    Returns
    -------
    float
        The computed G-factor.

    Raises
    ------
    ZeroDivisionError
        If the sum of the VH signal is zero.
    """
    sp = float(np.sum(np.asarray(s_p, dtype=float)))
    ss = float(np.sum(np.asarray(s_s, dtype=float)))
    if ss == 0.0:
        raise ZeroDivisionError("Cannot compute G: sum(S_s) is zero")
    return sp / ss


def compute_g_factor_perrin(
    s_p,
    s_s,
    tau: float,
    rho: float,
    r0: float = 0.38,
    l1: float = 0.0,
    l2: float = 0.0,
) -> float:
    """Compute G from integrated channels using Perrin-corrected anisotropy.

    Uses Eq. (2.4-22) solved for G with r = r0 / (1 + tau/rho).
    """
    sp = float(np.sum(np.asarray(s_p, dtype=float)))
    ss = float(np.sum(np.asarray(s_s, dtype=float)))
    if sp == 0.0:
        raise ZeroDivisionError("Cannot compute G: sum(S_p) is zero")
    r = perrin_steady_state_anisotropy(tau=tau, rho=rho, r0=r0)
    den = sp * (1.0 - r * (1.0 - 3.0 * float(l2)))
    if den == 0.0:
        raise ZeroDivisionError("Cannot compute G: denominator is zero")
    num = ss * (1.0 + r * (2.0 - 3.0 * float(l1)))
    if num == 0.0:
        raise ZeroDivisionError("Cannot compute G: numerator is zero")
    # G is the **VV/VH** sensitivity ratio, the convention of
    # Schaffer, Volkmer, Eggeling, Subramaniam, Striker & Seidel, J. Phys. Chem.
    # A 103 (1999) 331, and the one tttrlib's estimators take. This used to
    # return its reciprocal, so a G measured here and handed to tttrlib (or to
    # the VM combination `vv + 2 G vh`) inverted the correction.
    return float(den / num)


def anisotropy_from_integrals(
    s_p,
    s_s,
    G: float,
    l1: float = 0.0,
    l2: float = 0.0,
    gamma: float = 0.0,
    B_p: float = 0.0,
    B_s: float = 0.0,
    scatter_corrected: bool = False,
) -> AnisotropyResult:
    """Compute anisotropy from integrated signal intensities.

    Parameters
    ----------
    s_p : array-like
        VV signal intensities.
    s_s : array-like
        VH signal intensities.
    G : float
        G-factor correction for detection sensitivity.
    l1 : float, optional
        Mixing factor for VV channel (default 0.0).
    l2 : float, optional
        Mixing factor for VH channel (default 0.0).
    gamma : float, optional
        Scatter correction factor (default 0.0).
    B_p : float, optional
        Background for VV channel (default 0.0).
    B_s : float, optional
        Background for VH channel (default 0.0).
    scatter_corrected : bool, optional
        If True, apply scatter correction (default False).

    Returns
    -------
    AnisotropyResult
        Dataclass containing computed anisotropy values.

    Raises
    ------
    ValueError
        If G is non-positive.
    ZeroDivisionError
        If the anisotropy denominator is zero.
    """
    g = float(G)
    if g <= 0.0:
        raise ValueError("G must be > 0")

    sp = float(np.sum(np.asarray(s_p, dtype=float)))
    ss = float(np.sum(np.asarray(s_s, dtype=float)))

    # r = (Sp - G Ss) / ((1 - 3 l2) Sp + (2 - 3 l1) G Ss)  -- Schaffer/Eggeling.
    num_e = sp - g * ss
    den_e = (1.0 - 3.0 * float(l2)) * sp + (2.0 - 3.0 * float(l1)) * g * ss
    if den_e == 0.0:
        raise ZeroDivisionError("Denominator in r_E is zero")
    r_e = num_e / den_e

    if not scatter_corrected:
        return AnisotropyResult(r_e=float(r_e), r_s=None, G=g, chi=None, S_ges=None)

    den_chi = float(B_p) + 2.0 * g * float(B_s)
    if den_chi == 0.0:
        raise ZeroDivisionError("Denominator in chi is zero")
    chi = (2.0 * g * float(B_s)) / den_chi
    s_ges = sp + 2.0 * g * ss

    # The scattered light is the fraction gamma of the total intensity Sp + 2 G Ss, chi of it
    # perpendicular; the anisotropy is that of what is left.
    scatter = float(gamma) * s_ges
    parallel = sp - (1.0 - chi) * scatter
    perpendicular = g * ss - 0.5 * chi * scatter
    num_s = parallel - perpendicular
    den_s = (1.0 - 3.0 * float(l2)) * parallel + (2.0 - 3.0 * float(l1)) * perpendicular
    if den_s == 0.0:
        raise ZeroDivisionError("Denominator in r_S is zero")
    r_s = num_s / den_s
    return AnisotropyResult(r_e=float(r_e), r_s=float(r_s), G=g, chi=float(chi), S_ges=float(s_ges))
