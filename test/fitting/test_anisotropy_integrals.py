import pytest

# Imported by name rather than loaded from a hand-built path: the path form
# silently rotted into a collection error when the module moved under
# ``chisurf.core``, and ``integrals`` pulls in nothing but numpy anyway.
from chisurf.core.fluorescence.anisotropy.integrals import (
    anisotropy_from_integrals,
    compute_g_factor_isotropic,
    compute_g_factor_perrin,
    perrin_steady_state_anisotropy,
)


def test_perrin_steady_state_anisotropy_monotonic() -> None:
    r_fast = perrin_steady_state_anisotropy(tau=4.0, rho=0.5, r0=0.38)
    r_slow = perrin_steady_state_anisotropy(tau=4.0, rho=20.0, r0=0.38)
    assert 0.0 <= r_fast < r_slow < 0.38


def test_compute_g_factor_perrin_matches_equation_22422() -> None:
    sp = [1000.0, 950.0, 900.0]
    ss = [650.0, 610.0, 580.0]
    l1 = 0.03
    l2 = 0.02
    g = compute_g_factor_perrin(sp, ss, tau=3.2, rho=6.8, r0=0.38, l1=l1, l2=l2)
    res = anisotropy_from_integrals(sp, ss, G=g, l1=l1, l2=l2)
    r_target = perrin_steady_state_anisotropy(tau=3.2, rho=6.8, r0=0.38)
    assert res.r_e == pytest.approx(r_target, rel=1e-10, abs=1e-12)


def test_anisotropy_from_integrals_scatter_branch() -> None:
    res = anisotropy_from_integrals(
        s_p=[100.0, 120.0, 110.0],
        s_s=[60.0, 58.0, 62.0],
        G=1.1,
        l1=0.02,
        l2=0.01,
        gamma=0.1,
        B_p=10.0,
        B_s=8.0,
        scatter_corrected=True,
    )
    assert isinstance(res.r_e, float)
    assert isinstance(res.r_s, float)
    assert isinstance(res.chi, float)
    assert isinstance(res.S_ges, float)


def test_the_g_factor_of_an_unpolarised_sample_makes_its_anisotropy_zero() -> None:
    """The isotropic estimate was the reciprocal of the G factor every other function takes."""
    vv, vh = [30.0, 90.0], [20.0, 60.0]
    g = compute_g_factor_isotropic(vv, vh)
    assert g == pytest.approx(1.5)
    assert anisotropy_from_integrals(vv, vh, G=g).r_e == pytest.approx(0.0)
    assert compute_g_factor_perrin(vv, vh, tau=4.0, rho=1e-9) == pytest.approx(g)


def test_corrections_belong_to_one_call() -> None:
    """They were written into the module, and the next call set them back to the defaults."""
    from chisurf.core.fluorescence.anisotropy import r_exp, r_scatter

    corrected = dict(Gfactor=1.2, l1=0.1, l2=0.2)
    assert r_scatter(100, 150, Bp=10, Bs=5, **corrected) == pytest.approx(73 / 228.7)
    assert r_exp(150, 100) == pytest.approx(50 / 350)
    assert r_exp(150, 100, **corrected) == pytest.approx(80 / 242)
    assert r_exp.__name__ == "r_exp"


@pytest.mark.parametrize("l1, l2", [(0.0, 0.0), (0.05, 0.03)])
@pytest.mark.parametrize("gamma", [0.0, 0.1])
def test_the_scatter_corrected_anisotropy_is_that_of_the_dye(l1, l2, gamma):
    """r = 0.3, G = 1.5, a tenth of the light scattered: 0.58 came out even without scatter."""
    r, g, total = 0.3, 1.5, 3.0e5
    # tttrlib's mixing: Fp = F/3 (1 + r (2 - 3 l1)), Fs = F/3 (1 - r (1 - 3 l2)) / G
    signal_p = (1.0 - gamma) * total / 3.0 * (1.0 + r * (2.0 - 3.0 * l1))
    signal_s = (1.0 - gamma) * total / 3.0 * (1.0 - r * (1.0 - 3.0 * l2)) / g
    dye = signal_p + 2.0 * g * signal_s
    chi = 0.2  # share of the scattered light in 2 G S_perp
    scatter = dye * gamma / (1.0 - gamma)
    result = anisotropy_from_integrals(
        signal_p + (1.0 - chi) * scatter,
        signal_s + 0.5 * chi * scatter / g,
        G=g,
        l1=l1,
        l2=l2,
        gamma=gamma,
        B_p=(1.0 - chi) * 50.0,
        B_s=0.5 * chi * 50.0 / g,
        scatter_corrected=True,
    )
    assert result.r_s == pytest.approx(r, rel=1e-12)
    assert result.S_ges == pytest.approx(dye + scatter)
    if gamma == 0.0:
        assert result.r_e == pytest.approx(r, rel=1e-12)
