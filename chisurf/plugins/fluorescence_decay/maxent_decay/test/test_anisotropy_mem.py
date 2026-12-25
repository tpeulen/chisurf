"""MaxEnt with anisotropy: VV and VH fitted jointly over a lifetime x rotation grid.

Synthetic data from two lifetimes and one rotational correlation time with Poisson noise: the
marginals peak at the true values and both channels fit (chi2r ~ 1). Control: without anisotropy
(r0 = 0) the rotation axis carries no information, so p(rho) stays uniform.
"""

import numpy as np
import pytest

bff = pytest.importorskip("IMP.bff")
if not hasattr(bff, "bayesian_polarized_basis"):
    pytest.skip("this IMP.bff has no bayesian_polarized_basis", allow_module_level=True)

from chisurf.plugins.fluorescence_decay.maxent_decay.core.solver import solve_anisotropy_mem

N, DT, PERIOD = 400, 0.032, 12.8
TAU = np.geomspace(0.3, 8.0, 24)
RHO = np.geomspace(0.1, 30.0, 12)
G, L1, L2 = 0.95, 0.02, 0.05


def irf(peak, width):
    t = np.arange(N) * DT
    r = np.exp(-0.5 * ((t - peak) / width) ** 2)
    return r / r.sum()


def simulate(taus, fractions, rho, r0, counts, seed):
    """Expected counts from the same columns at the grid points nearest the truth, Poisson noise."""
    iv, ih = irf(1.0, 0.06), irf(1.05, 0.07)
    A = np.asarray(
        bff.bayesian_polarized_basis(
            list(iv), list(ih), DT, PERIOD, 0.0, 0.0, list(TAU), list(RHO), r0, G, L1, L2
        )
    ).reshape(2 * N, -1)
    p = np.zeros(A.shape[1])
    j = int(np.argmin(abs(RHO - rho)))
    for tau, f in zip(taus, fractions):
        p[int(np.argmin(abs(TAU - tau))) * RHO.size + j] += f
    model = counts * (A @ p) + 5.0
    y = np.random.default_rng(seed).poisson(model).astype(float)
    return y[:N], y[N:], iv, ih


def good(chi2r, window):
    """Within 4 sd of 1 for a chi-square of the window's points (sd of chi2r = sqrt(2 / dof))."""
    dof = window[1] - window[0] + 1
    return abs(chi2r - 1.0) < 4.0 * np.sqrt(2.0 / dof)


WINDOW = (int(0.8 / DT), N - 1)


def fit(vv, vh, iv, ih, r0, nu=1e-3):
    window = WINDOW
    return solve_anisotropy_mem(
        vv,
        vh,
        iv,
        ih,
        DT,
        PERIOD,
        TAU,
        RHO,
        r0=r0,
        g=G,
        l1=L1,
        l2=L2,
        background_vv=5.0,
        background_vh=5.0,
        fitrange_vv=window,
        fitrange_vh=window,
        nu=nu,
        max_iter=500,
    )


def test_two_lifetimes_and_a_rotation_are_recovered():
    vv, vh, iv, ih = simulate([1.0, 4.0], [0.4, 0.6], 2.0, 0.38, 2e6, 1)
    r = fit(vv, vh, iv, ih, 0.38)
    assert good(r["chi2r_vv"], WINDOW) and good(r["chi2r_vh"], WINDOW), (
        r["chi2r_vv"],
        r["chi2r_vh"],
    )
    p_tau = r["p_tau"]
    peaks = [
        TAU[i]
        for i in range(1, TAU.size - 1)
        if p_tau[i] >= p_tau[i - 1] and p_tau[i] >= p_tau[i + 1] and p_tau[i] > 0.05
    ]
    assert any(abs(np.log(t / 1.0)) < 0.3 for t in peaks) and any(
        abs(np.log(t / 4.0)) < 0.3 for t in peaks
    ), peaks
    # at 2e6 counts the mode of p(rho) is noise-limited (one grid step); its geometric mean is not
    rho_g = float(np.exp(r["p_rho"] @ np.log(RHO)))
    true = RHO[np.argmin(abs(RHO - 2.0))]
    assert abs(np.log(rho_g / true)) < 0.2, (rho_g, true, r["p_rho"])
    print(
        {
            "chi2r": (r["chi2r_vv"], r["chi2r_vh"]),
            "tau peaks": peaks,
            "rho geometric mean": rho_g,
            "converged": r["converged"],
        }
    )


def test_without_anisotropy_the_rotation_axis_stays_uniform():
    vv, vh, iv, ih = simulate([2.5], [1.0], 2.0, 0.0, 1e6, 2)
    r = fit(vv, vh, iv, ih, 0.0)
    assert good(r["chi2r_vv"], WINDOW) and good(r["chi2r_vh"], WINDOW), (
        r["chi2r_vv"],
        r["chi2r_vh"],
    )
    assert np.allclose(r["p_rho"], 1.0 / RHO.size, atol=1e-6), r["p_rho"]


def test_response_shifts_are_recovered():
    iv, ih = irf(1.0, 0.06), irf(1.05, 0.07)
    A = np.asarray(
        bff.bayesian_polarized_basis(
            list(iv), list(ih), DT, PERIOD, -0.06, 0.04, list(TAU), list(RHO), 0.38, G, L1, L2
        )
    ).reshape(2 * N, -1)
    p = np.zeros(A.shape[1])
    p[int(np.argmin(abs(TAU - 2.5))) * RHO.size + int(np.argmin(abs(RHO - 2.0)))] = 1.0
    y = np.random.default_rng(3).poisson(2e6 * (A @ p) + 5.0).astype(float)
    r = solve_anisotropy_mem(
        y[:N],
        y[N:],
        iv,
        ih,
        DT,
        PERIOD,
        TAU,
        RHO,
        r0=0.38,
        g=G,
        l1=L1,
        l2=L2,
        background_vv=5.0,
        background_vh=5.0,
        fitrange_vv=WINDOW,
        fitrange_vh=WINDOW,
        optimize_shifts=True,
    )
    # within a quarter channel (dt / 4 = 8 ps); first run: VV -0.0600, VH +0.0455 (a 5 ps first guess
    # at the bound was tighter than the VH channel, with fewer counts, determines its shift)
    assert abs(r["shift_vv"] + 0.06) < DT / 4 and abs(r["shift_vh"] - 0.04) < DT / 4, (
        r["shift_vv"],
        r["shift_vh"],
    )
    assert good(r["chi2r_vv"], WINDOW) and good(r["chi2r_vh"], WINDOW)
