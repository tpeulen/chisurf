"""The kappa^2 calculator, checked against values it cannot get wrong.

This plugin turns residual anisotropies into an orientation-factor
distribution, and that distribution is what turns a FRET distance into a
distance *range*. Two properties pin it down without needing a reference
implementation: the mean orientation factor is 2/3, and a reported statistic
must not depend on how many histogram bins the caller asked for.

Both were violated. The moments were taken from the histogram paired with the
*upper* bin edges, so every mean sat half a bin too high and moved when
``n_bins`` changed; the isotropic model, whose mean is exactly 2/3, reported
0.71.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.plugins.calculator.kappa2_dist.core.algorithms import compute_kappa2_dist

#: Residual anisotropies of a real donor (measured from the VV/VH pair in
#: test/data) with plausible acceptor values.
ANISOTROPIES = {"r_0": 0.38, "r_Dinf": 0.0453, "r_Ainf": 0.10, "r_ADinf": 0.005}


@pytest.fixture(autouse=True)
def _seeded():
    """The cone model samples orientations; keep it reproducible."""
    np.random.seed(20260726)


def test_the_isotropic_model_averages_two_thirds():
    """Its exact value, and the reason 2/3 is quoted everywhere."""
    result = compute_kappa2_dist(model_type="isotropic", r_0=0.38)
    assert result["k2_mean"] == pytest.approx(2.0 / 3.0, abs=0.01)


@pytest.mark.parametrize("model_type", ["isotropic", "cone"])
def test_the_reported_mean_does_not_depend_on_the_bin_count(model_type):
    """``n_bins`` chooses a plot's resolution, not the answer."""
    means = [
        compute_kappa2_dist(model_type=model_type, n_bins=n, **ANISOTROPIES)["k2_mean"]
        for n in (61, 131, 501)
    ]
    assert max(means) - min(means) < 0.03, f"{model_type}: means drift with n_bins: {means}"


def test_the_cone_model_also_averages_two_thirds():
    """Restraining the dyes shapes the distribution; it does not move its mean."""
    result = compute_kappa2_dist(model_type="cone", **ANISOTROPIES)
    assert result["k2_mean"] == pytest.approx(2.0 / 3.0, abs=0.05)
    assert result["k2_sd"] > 0.05, "a cone model should carry real spread"


def test_an_apparent_distance_is_unbiased_when_the_assumption_holds():
    """Assuming the kappa^2 the model produces must leave the distance alone."""
    result = compute_kappa2_dist(model_type="cone", kappa2_true=2.0 / 3.0, **ANISOTROPIES)
    assert result["Rapp_mean"] == pytest.approx(1.0, abs=0.02)
    assert 0.0 < result["RappSD"] < 0.5


def test_the_order_parameters_follow_from_the_anisotropies():
    """S^2 = sqrt(r_inf / r_0), donor negative by the usual convention."""
    result = compute_kappa2_dist(model_type="cone", **ANISOTROPIES)
    assert result["SD2"] == pytest.approx(-np.sqrt(0.0453 / 0.38), rel=1e-6)
    assert result["SA2"] == pytest.approx(np.sqrt(0.10 / 0.38), rel=1e-6)
    assert 0.0 <= result["delta_deg"] <= 180.0


def test_the_histogram_still_has_the_resolution_that_was_asked_for():
    """Fixing the statistics must not change what gets plotted."""
    result = compute_kappa2_dist(model_type="cone", n_bins=61, **ANISOTROPIES)
    assert len(result["k2_scale"]) == len(result["k2_hist"]) + 1


def test_the_advertised_rpc_method_runs():
    """The manifest promises ``kappa2_dist.compute``; it has to answer."""
    from chisurf.plugins.calculator.kappa2_dist.backend.services import register_services

    handlers: dict = {}
    register_services(type("D", (), {"register": lambda self, n, h: handlers.__setitem__(n, h)})())

    assert "kappa2_dist.compute" in handlers
    reply = handlers["kappa2_dist.compute"]({"model_type": "cone", **ANISOTROPIES})
    assert reply["ok"], reply
    assert reply["result"]["k2_mean"] == pytest.approx(2.0 / 3.0, abs=0.05)


def test_an_unknown_model_is_refused_rather_than_guessed():
    with pytest.raises(ValueError, match="model_type"):
        compute_kappa2_dist(model_type="wobble", **ANISOTROPIES)


def test_the_cone_model_with_a_known_delta_also_averages_two_thirds():
    """``rAD_known=True`` takes the deterministic beta1/phi grid sweep path.

    This used to crash: the grid's kappa^2 values came back as a 2D
    ``(n_beta1, n_phi)`` array, and pairing it with a same-shaped weights
    array through ``np.dot`` computes a matrix product on non-square shapes
    (raising ``ValueError: shapes ... not aligned``) rather than the
    weighted sum the caller means. The grid sweep now returns its values
    flat, matching the random-sampling path, so ``np.dot`` is a plain
    weighted sum again.
    """
    result = compute_kappa2_dist(model_type="cone", rAD_known=True, **ANISOTROPIES)
    assert result["k2_mean"] == pytest.approx(2.0 / 3.0, abs=0.05)
    assert result["k2_sd"] > 0.05, "a restrained-delta cone model should carry real spread"


@pytest.mark.parametrize("r_acceptor", [0.10, 0.20, 0.30])
@pytest.mark.parametrize("r_donor", [0.05, 0.095, 0.15, 0.30])
def test_restricted_dyes_never_give_a_negative_orientation_factor(r_donor, r_acceptor):
    """kappa^2 is a mean of squares, and <P2(cos)> lies between -1/2 and 1.

    The donor's order parameter was the negative root at any anisotropy: below
    -1/2 for r_inf / r_0 > 1/4, with kappa^2 down to -0.9 and a distance error up
    to twice too large.
    """
    result = compute_kappa2_dist(
        model_type="cone", r_0=0.38, r_Dinf=r_donor, r_Ainf=r_acceptor, r_ADinf=0.005
    )
    assert -0.5 <= result["SD2"] <= 1.0
    assert result["SD2"] ** 2 == pytest.approx(r_donor / 0.38)
    assert min(result["k2_values"]) >= 0.0
    assert sum(result["k2_hist"]) == len(result["k2_values"]), "samples outside 0..4"


@pytest.mark.parametrize("r_donor, r_acceptor", [(0.05, 0.10), (0.15, 0.20)])
def test_the_trap_model_averages_the_efficiency_of_trapped_and_free_dyes(r_donor, r_acceptor):
    """Against the model written out: a dye is trapped with probability r_inf / r_0.

    A trapped dye keeps r_0 and its orientation, a free one averages over all of
    them. The calculator passed order parameters, -sqrt and +sqrt of that ratio.
    """
    r_0, efficiency, n = 0.38, 0.5, 200_000
    donor_trapped, acceptor_trapped = r_donor / r_0, r_acceptor / r_0
    rng = np.random.default_rng(11)
    donor, acceptor = rng.standard_normal((2, n, 3))
    donor /= np.linalg.norm(donor, axis=1)[:, None]
    acceptor /= np.linalg.norm(acceptor, axis=1)[:, None]
    both = ((donor * acceptor).sum(axis=1) - 3.0 * donor[:, 0] * acceptor[:, 0]) ** 2
    donor_only = (1.0 + 3.0 * donor[:, 0] ** 2) / 3.0  # averaged over the free acceptor
    acceptor_only = (1.0 + 3.0 * acceptor[:, 0] ** 2) / 3.0
    distance6 = 1.0 / efficiency - 1.0  # (R / R0)^6 for kappa^2 = 2/3

    def transfer(kappa2):
        return kappa2 / (kappa2 + 2.0 / 3.0 * distance6)

    mean = (
        (1 - donor_trapped) * (1 - acceptor_trapped) * efficiency
        + donor_trapped * acceptor_trapped * transfer(both)
        + donor_trapped * (1 - acceptor_trapped) * transfer(donor_only)
        + (1 - donor_trapped) * acceptor_trapped * transfer(acceptor_only)
    )
    expected = 2.0 / 3.0 * distance6 * mean / (1.0 - mean)

    result = compute_kappa2_dist(
        model_type="diffusion",
        r_0=r_0,
        r_Dinf=r_donor,
        r_Ainf=r_acceptor,
        fret_efficiency=efficiency,
    )
    assert result["k2_mean"] == pytest.approx(expected.mean(), abs=0.01)
    assert result["k2_sd"] == pytest.approx(expected.std(), rel=0.05)
