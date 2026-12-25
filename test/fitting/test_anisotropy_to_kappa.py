"""AnisotropyToKappaModel against kappa^2 averaged over the direction of the donor-acceptor vector."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fitting.fit import Fit
from chisurf.core.fluorescence.anisotropy.kappa2 import kappasq_all_delta
from chisurf.core.models.anisotropy_to_kappa import AnisotropyToKappaModel

R0 = 0.38


def _kappa_squared(r_donor: float, r_acceptor: float, r_sensitized: float) -> float:
    model = AnisotropyToKappaModel(fit=Fit(), r0=R0)
    model.r_donor.value = r_donor
    model.r_acceptor.value = r_acceptor
    model.r_sensitized.value = r_sensitized
    model._update_model()
    return model.kappa_squared.value


def _wobbling(axis, order_parameter, u):
    """Unit vectors with <P2> = ``order_parameter`` about ``axis``: along it or perpendicular to it."""
    perpendicular = np.cross(axis, u)
    perpendicular /= np.linalg.norm(perpendicular, axis=1, keepdims=True)
    along = np.arange(len(u)) < len(u) * (order_parameter + 0.5) / 1.5
    return np.where(along[:, None], axis, perpendicular)


@pytest.mark.parametrize(
    "r_donor,r_acceptor,r_sensitized",
    [(0.10, 0.15, 0.02), (0.05, 0.05, 0.01), (0.15, 0.20, 0.03), (0.25, 0.10, 0.05)],
)
def test_kappa_squared_is_the_mean_over_simulated_dipoles(r_donor, r_acceptor, r_sensitized):
    """Dipoles of known order about axes at a known angle, the connecting vector isotropic.

    With both axes along the vector although they enclose an angle, the model gave up to 3.1.
    """
    s_donor = np.sqrt(r_donor / R0)
    s_donor = -s_donor if s_donor <= 0.5 else s_donor
    s_acceptor = np.sqrt(r_acceptor / R0)
    s_delta = r_sensitized / R0 / (s_donor * s_acceptor)
    delta = np.arccos(np.sqrt((2 * s_delta + 1) / 3))

    rng = np.random.default_rng(1)

    def directions():
        v = rng.normal(size=(1_000_000, 3))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    donor = _wobbling(np.array([0.0, 0.0, 1.0]), s_donor, directions())
    axis = np.array([np.sin(delta), 0.0, np.cos(delta)])
    acceptor = rng.permutation(_wobbling(axis, s_acceptor, directions()))
    vector = directions()
    kappa = np.sum(donor * acceptor, axis=1) - 3 * np.sum(donor * vector, axis=1) * np.sum(
        acceptor * vector, axis=1
    )
    value = _kappa_squared(r_donor, r_acceptor, r_sensitized)
    assert value == pytest.approx(np.mean(kappa**2), abs=3e-3)

    # and the mean of the distribution the kappa2 calculator shows for a known angle
    _, _, values, weights = kappasq_all_delta(delta, s_donor, s_acceptor)
    assert value == pytest.approx(np.average(values, weights=weights), abs=1e-3)


def test_the_default_input_has_a_kappa_squared():
    """r_inf / r0 = 0.26 for the donor: the negative root gave NaN. All axes are parallel here."""
    assert _kappa_squared(0.1, 0.1, 0.1) == pytest.approx(2 / 3 * (1 + 0.1 / R0 / 5))


def test_anisotropies_without_an_angle_have_no_kappa_squared():
    """The sensitized anisotropy cannot exceed that of the two dyes combined."""
    assert np.isnan(_kappa_squared(0.1, 0.1, 0.2))
