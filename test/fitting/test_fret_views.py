"""FRET models described by BFF, against the same decays written out with numpy.

Each family is a donor lifetime spectrum quenched over a distance distribution,
through the same instrument as a lifetime fit. Until December 2026 the curves of
ChiSurf's classic models, recorded before those were removed, were the reference.
The axis here is 256 channels of 50 ps, longer than the 12.5 ns between two pulses,
and the classic models had the light of the earlier pulses 5 channels too early there.
"""

from __future__ import annotations

import math
import pathlib

import numpy as np
import pytest

import chisurf.core.curve
import chisurf.core.data
import chisurf.core.fitting.fit as fitting
from chisurf.core.models.description import for_family

N = 256
DT = 0.05
PERIOD = 12.5


def _axis():
    return np.arange(N) * DT


def _irf():
    return 1000.0 * np.exp(-0.5 * ((_axis() - 1.0) / 0.08) ** 2)


def _data():
    x = _axis()
    y = (
        np.random.default_rng(3)
        .poisson(2000.0 * np.exp(-np.maximum(x - 1.0, 0) / 2.0) + 20)
        .astype(float)
    )
    return chisurf.core.data.DataCurve(x=x, y=y, ey=np.sqrt(np.maximum(y, 1.0)))


def _set(problem, canonical, value):
    port = problem.get_parameter(canonical)
    held = port.fixed
    port.fixed = False
    port.value = float(value)
    port.fixed = held


def _view(family, structure, values, scalars=None):
    fit = fitting.Fit(model_class=for_family(family), data=_data())
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
    model.set_scalar("period", PERIOD)
    for name, value in (scalars or {}).items():
        model.set_scalar(name, value)
    problem = model.problem
    assert problem is not None, model.missing
    if structure:
        model.structure = structure
    shared = {
        "donor.amplitude.0": 1.0,
        "donor.tau.0": 3.8,
        "fret.x_donly": 0.15,
        "instrument.n0": 5000.0,
        "instrument.scatter": 0.01,
        "instrument.background": 2.0,
    }
    ids = set(problem.get_parameter_ids())
    for canonical, value in {**{k: v for k, v in shared.items() if k in ids}, **values}.items():
        _set(problem, canonical, value)
    model.update()
    return model


CHANNELS = round(PERIOD / DT)
R0, TAU0, TAU_D, X_DONLY = 52.0, 4.0, 3.8, 0.15
#: the distance axis of the FRET families, and the orientation factor they start with
AXIS = np.geomspace(1.0, 130.0, 96)
KAPPA2 = 0.66667


def _response():
    """The response as the light of one period, of unit sum."""
    response = np.zeros(CHANNELS)
    np.add.at(response, np.arange(N) % CHANNELS, _irf())
    return response / response.sum()


def _law(amplitudes, lifetimes):
    """The light *k* channels after the pulse, with that of all earlier pulses.

    The integral over the time since a channel of the response is the trapezoid
    rule: the channel of the pulse itself counts half.
    """
    amplitudes, lifetimes = np.ravel(amplitudes), np.ravel(lifetimes)
    k = np.arange(CHANNELS)
    law = np.zeros(CHANNELS)
    for part in np.array_split(np.arange(lifetimes.size), lifetimes.size // 4096 + 1):
        q = np.exp(-DT / lifetimes[part])[:, None]
        law += amplitudes[part] @ (
            np.where(k == 0, 0.5, 1.0) * q**k + q ** (CHANNELS + k) / (1.0 - q**CHANNELS)
        )
    return DT * law


def _counts(law):
    """n0 (response * decay + scatter response) + background, at the numbers of ``_view``."""
    lag = (np.arange(CHANNELS)[:, None] - np.arange(CHANNELS)[None, :]) % CHANNELS
    return 5000.0 * np.resize(law[lag] @ _response() + 0.01 * _response(), N) + 2.0


def _gaussian(mean, sigma):
    p = np.exp(-0.5 * ((AXIS - mean) / sigma) ** 2)
    return p / p.sum()


def _transfer_rate(r, kappa2=KAPPA2):
    return 1.5 * kappa2 / TAU0 * (R0 / np.asarray(r)) ** 6


def _quenched(p, rates):
    """Amplitudes and lifetimes: 85 % quenched donors and 15 % without an acceptor."""
    amplitudes = np.append((1.0 - X_DONLY) * np.ravel(p), X_DONLY)
    return amplitudes, 1.0 / (1.0 / TAU_D + np.append(np.ravel(rates), 0.0))


def _assert_same(expected, view, rtol=1e-9):
    np.testing.assert_allclose(np.asarray(view.y), expected, rtol=rtol)


def test_gaussian_distances():
    view = _view(
        "tcspc_fret_gaussian",
        "tcspc_fret_gaussian.components.2",
        {
            "distance.mean.0": 41.0,
            "distance.sigma.0": 5.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 0.6,
            "distance.mean.1": 62.0,
            "distance.sigma.1": 9.0,
            "distance.shape.1": 0.0,
            "distance.amplitude.1": 0.4,
        },
    )
    p = 0.6 * _gaussian(41.0, 5.0) + 0.4 * _gaussian(62.0, 9.0)
    amplitudes, lifetimes = _quenched(p, _transfer_rate(AXIS))
    _assert_same(_counts(_law(amplitudes, lifetimes)), view)
    outputs = {p.name: p.value for p in view.parameters_all if getattr(p, "is_output", False)}
    assert outputs["E"] == pytest.approx(1.0 - amplitudes @ lifetimes / TAU_D, rel=1e-9)


def test_discrete_distances():
    view = _view(
        "tcspc_fret_discrete",
        "tcspc_fret_discrete.components.2",
        {
            "distance.mean.0": 45.0,
            "distance.amplitude.0": 0.7,
            "distance.mean.1": 60.0,
            "distance.amplitude.1": 0.3,
        },
    )
    _assert_same(_counts(_law(*_quenched([0.7, 0.3], _transfer_rate([45.0, 60.0])))), view)


def _worm_like_chain(r, contour, persistence):
    """Becker, Rosa and Everaers, Eur. Phys. J. E 32, 53 (2010), eq. 14 and 15, times r^2."""
    k = persistence / contour
    x2 = np.minimum(r / contour, 1.0 - 1e-12) ** 2
    a, b = 14.054, 0.473
    c = 1.0 - (1.0 + (0.38 * k**-0.95) ** -5.0) ** -0.2
    d = 1.0 if k < 0.125 else 1.0 - 1.0 / (0.177 / (k - 0.111) + 6.4 * (k - 0.111) ** 0.783)
    series = (-3 / 4 / k - 1 / 2) * x2 + (23 / 64 / k + 17 / 16) * x2**2
    series += (-7 / 64 / k - 9 / 16) * x2**3
    log_p = 2.5 * np.log((1.0 - c * x2) / (1.0 - x2)) + series / (1.0 - x2)
    log_p -= d * k * a * b * (1.0 + b) * x2 / (1.0 - b**2 * x2)
    bessel = d * k * a * (1.0 + b) * np.sqrt(x2) / (1.0 - b**2 * x2)
    log_p += np.log(np.i0(bessel))
    return np.where(r < contour, r**2 * np.exp(log_p), 0.0)


def _self_avoiding(r, r_rms, nu):
    """r^(2+g) exp(-(r/s)^d), g = 0.1615/nu, d = 1/(1-nu), with the scale s that gives *r_rms*."""
    g, d = 0.1615 / nu, 1.0 / (1.0 - nu)
    scale = r_rms * math.sqrt(math.gamma((3.0 + g) / d) / math.gamma((5.0 + g) / d))
    return r ** (2.0 + g) * np.exp(-((r / scale) ** d))


@pytest.mark.parametrize("linear", [False, True])
@pytest.mark.parametrize(
    ("family", "values", "density"),
    [
        (
            "tcspc_fret_worm_like_chain",
            {"chain.contour_length": 120.0, "chain.persistence_length": 25.0},
            lambda r: _worm_like_chain(r, 120.0, 25.0),
        ),
        (
            "tcspc_fret_worm_like_chain",
            {"chain.contour_length": 100.0, "chain.persistence_length": 9.0},
            lambda r: _worm_like_chain(r, 100.0, 9.0),
        ),
        (
            "tcspc_fret_saw_nu",
            {"chain.r_rms": 48.0, "chain.nu": 0.55},
            lambda r: _self_avoiding(r, 48.0, 0.55),
        ),
    ],
    ids=["stiff chain", "flexible chain", "self-avoiding chain"],
)
def test_the_efficiency_is_that_of_the_chain(family, values, density, linear):
    """Every distance of the axis is a species with the density as its amplitude, 15 % donor only."""
    view = _view(family, None, values)
    view.distance_axis.linear = linear
    view.update()
    low, high, n = (view.get_scalar(f"rda_{k}") for k in ("min", "max", "resolution"))
    r = (np.linspace if linear else np.geomspace)(low, high, int(n))
    p = density(r)
    # R0 belongs to a donor of tau0; this one has 3.8 ns
    r0, tau0 = (view.problem.get_parameter(f"fret.{k}").value for k in ("forster_radius", "tau0"))
    expected = 0.85 * float((p / (1.0 + tau0 / 3.8 * (r / r0) ** 6)).sum() / p.sum())
    assert view.fret_parameters.fret_efficiency == pytest.approx(expected, abs=1e-6)


_CHAINS = {
    "tcspc_fret_gaussian": {"distance.mean.0": 45.0, "distance.sigma.0": 7.0},
    "tcspc_fret_discrete": {"distance.mean.0": 45.0},
    "tcspc_fret_worm_like_chain": {"chain.contour_length": 120.0},
    "tcspc_fret_saw_nu": {"chain.r_rms": 48.0},
    "tcspc_fret_ising_chain": {"chain.n_residues": 30.0, "chain.coupling": 1.2, "chain.field": 0.3},
}


@pytest.mark.parametrize("family", sorted(_CHAINS))
def test_the_donor_only_fraction_is_a_fraction(family):
    """The decay is (1 - x) that of the pairs and x that of the donor.

    The chain models gave the pairs the weight of their unnormalised density: 0.3 donor only acted
    as another fraction.
    """
    curves = {}
    for x in (0.0, 0.3, 1.0):
        curves[x] = np.array(_view(family, None, {**_CHAINS[family], "fret.x_donly": x}).y)
    np.testing.assert_allclose(curves[0.3], 0.7 * curves[0.0] + 0.3 * curves[1.0], rtol=1e-6)


def test_a_fret_model_can_be_mixed():
    view = _view("tcspc_fret_gaussian", None, {"distance.mean.0": 45.0})
    mixture = fitting.Fit(model_class=for_family("tcspc_mixture"), data=_data()).model
    mixture.append_model(view)
    assert mixture.model_names


@pytest.mark.parametrize("polarization, code", [("vv", 1), ("vh", 2)])
def test_a_polarized_fret_decay(polarization, code):
    """The detectors see f (1 + (2 - 3 l1) r) and f (1 - (1 - 3 l2) r) / G."""
    r0, rho, g, l1, l2 = 0.38, 2.0, 1.3, 0.00308, 0.00368
    view = _view(
        "tcspc_fret_gaussian",
        None,
        {
            "distance.mean.0": 44.0,
            "distance.sigma.0": 6.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 1.0,
            "anisotropy.r0": r0,
            "anisotropy.g": g,
            "anisotropy.l1": l1,
            "anisotropy.l2": l2,
            "rotation.amplitude.0": r0,
            "rotation.time.0": rho,
        },
        scalars={"polarization": code},
    )
    amplitudes, lifetimes = _quenched(_gaussian(44.0, 6.0), _transfer_rate(AXIS))
    total = _law(amplitudes, lifetimes)
    difference = r0 * _law(amplitudes, 1.0 / (1.0 / lifetimes + 1.0 / rho))
    if polarization == "vv":
        light = total + (2.0 - 3.0 * l1) * difference
    else:
        light = (total - (1.0 - 3.0 * l2) * difference) / g
    _assert_same(_counts(light), view)


def test_static_isotropic_orientation_factors():
    """ChiSurf's 'slow' orientation mode: every molecule keeps the kappa^2 it has.

    For random directions of the dipoles kappa^2 is c^2 (1 + 3 x^2), with c and x
    uniform between 0 and 1.
    """
    c, x = np.meshgrid((np.arange(300) + 0.5) / 300, (np.arange(30) + 0.5) / 30)
    kappa2 = (c**2 * (1.0 + 3.0 * x**2)).ravel()
    p = np.repeat(_gaussian(47.0, 6.0) / kappa2.size, kappa2.size)
    rates = _transfer_rate(AXIS[:, None], kappa2[None, :])
    expected = _counts(_law(*_quenched(p, rates)))
    view = _view(
        "tcspc_fret_gaussian",
        None,
        {
            "distance.mean.0": 47.0,
            "distance.sigma.0": 6.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 1.0,
        },
        scalars={"static_orientation": 1.0, "kappa2_bins": 0.0},
    )
    _assert_same(expected, view, rtol=2e-4)
    # Binned by apparent distance, the curve moves by less than the noise of any decay.
    binned = _view(
        "tcspc_fret_gaussian",
        None,
        {
            "distance.mean.0": 47.0,
            "distance.sigma.0": 6.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 1.0,
        },
        scalars={"static_orientation": 1.0, "kappa2_bins": 512.0},
    )
    _assert_same(expected, binned, rtol=2e-3)


@pytest.mark.parametrize("mode", [1.0, 0.0], ids=["regularised", "exact"])
def test_pddem(mode):
    """Energy migration A <-> B: the two excited states and their 2 x 2 matrix of rates.

    A site is empty in 10 % (A) and 5 % (B) of the cases, so a molecule with light carries
    one dye alone or both. The pulse excites A and B 9 to 1, and the detector
    sees 0.2 of A's light and 0.8 of B's.
    """
    view = _view(
        "tcspc_pddem",
        None,
        {
            "chromophore_a.amplitude.0": 1.0,
            "chromophore_a.tau.0": 1.2,
            "distance.mean.0": 45.0,
            "distance.sigma.0": 6.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 1.0,
            "pddem.f_ab": 1.0,
            "pddem.f_ba": 0.3,
            "pddem.pure_a": 0.1,
            "pddem.pure_b": 0.05,
            "pddem.excitation_a": 0.9,
            "pddem.excitation_b": 0.1,
            "pddem.emission_a": 0.2,
            "pddem.emission_b": 0.8,
        },
        scalars={"transfer_mode": mode},
    )
    excited, seen = np.array([0.9, 0.1]), np.array([0.2, 0.8])
    decay_rates = np.array([1.0 / 1.2, 1.0 / TAU_D])
    alone_a, alone_b = np.array([0.1 * 0.95, 0.05 * 0.9]) / (1.0 - 0.1 * 0.05)
    amplitudes = list(np.array([alone_a, alone_b]) * excited * seen)
    lifetimes = list(1.0 / decay_rates)
    for p, k in zip(_gaussian(45.0, 6.0), _transfer_rate(AXIS)):
        kinetics = np.array([[-k, 0.3 * k], [k, -0.3 * k]]) - np.diag(decay_rates)
        eigenvalues, modes = np.linalg.eig(kinetics)
        weights = (seen @ modes) * np.linalg.solve(modes, excited)
        amplitudes += list((1.0 - alone_a - alone_b) * p * weights)
        lifetimes += list(-1.0 / eigenvalues)
    _assert_same(_counts(_law(amplitudes, lifetimes)), view, rtol=1e-7)
    # The share of each chromophore in the light the detector sees.
    outputs = {p.name: p.value for p in view.parameters_all if getattr(p, "is_output", False)}
    assert outputs["share of A in the emission"] == pytest.approx(0.2, rel=1e-12)
    assert outputs["share of B in the emission"] == pytest.approx(0.8, rel=1e-12)


def _acceptor_density_law(dimension, periodic):
    """The light a channel collects *k* channels after the one that excited it.

    Light and pulse are spread evenly over their channels, so that lag k is the integral of
    the decay times 1 - |t / DT - k|. The donor without acceptors has the trapezoid rule, as
    every lifetime model; what the acceptors take away has an infinite slope at t = 0 and is
    integrated over u = t^(1/6), in which it is smooth.
    """
    channels = np.arange(CHANNELS if periodic else N)
    node, weight = np.polynomial.legendre.leggauss(24)
    edges = (np.append(channels, channels.size) * DT) ** (1.0 / 6.0)
    half = 0.5 * np.diff(edges)[:, None]
    u = edges[:-1, None] + half * (node + 1.0)
    taken = np.zeros_like(u)
    for start in np.arange(21 if periodic else 1) * PERIOD:
        since = start + u**6
        factor = -math.gamma(1.0 - dimension / 6.0) * 0.8 * (since / TAU0) ** (dimension / 6.0)
        taken += np.exp(-since / TAU_D) * np.expm1(factor)
    taken *= half * weight * 6.0 * u**5
    into = u**6 / DT - channels[:, None]
    lost, late = (taken * (1.0 - into)).sum(axis=1), (taken * into).sum(axis=1)
    if periodic:
        return _law(1.0, TAU_D) + lost + np.roll(late, 1)
    donor = DT * np.where(channels == 0, 0.5, 1.0) * np.exp(-channels * DT / TAU_D)
    return donor + lost + np.append(0.0, late[:-1])


@pytest.mark.parametrize("dimension", [1, 2, 3])
@pytest.mark.parametrize("periodic", [False, True])
def test_acceptor_density(dimension, periodic):
    """A donor quenched by acceptors at a density in 1, 2 or 3 dimensions.

    I(t) = exp(-t / tau) exp(-Gamma(1 - d/6) C/C0 (t / tau0)^(d/6)) of the donor, for
    C/C0 = 0.8, tau0 = 4 ns. Counts are n0 (IRF * decay + scatter IRF) + background with an
    IRF of unit sum, over the earlier pulses when the excitation is periodic. Until
    December 2026 this test compared with the curves of ChiSurf's classic model, which had
    no light before the rising edge and took the decay at the start of each channel.
    """
    view = _view(
        "tcspc_fret_acceptor_density",
        f"tcspc_fret_acceptor_density.dimensions.{dimension}",
        {"acceptor.c_over_c0": 0.8, "fret.tau0": 4.0},
        scalars={"periodic_excitation": 1.0 if periodic else 0.0},
    )
    law = _acceptor_density_law(dimension, periodic)
    if periodic:
        expected = _counts(law)
    else:
        irf = _irf() / _irf().sum()
        expected = 5000.0 * (np.convolve(irf, law)[:N] + 0.01 * irf) + 2.0
    # from lag 8 on IMP.bff takes the decay and its second difference instead of the integral
    _assert_same(expected, view, rtol=1e-6)


def test_a_structure_ensemble():
    """FRET against the accessible volumes of two structures at equal fractions.

    The model draws 50000 pairs of dye positions; here every pair of positions counts.
    """
    import chisurf.core.structure
    from chisurf.core.models.tcspc.fret_structure import FRETStructure
    from chisurf.core.structure.av import ACV

    fit = fitting.Fit(model_class=FRETStructure, data=_data())
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
    model.set_scalar("period", PERIOD)
    model.res_1, model.res_2, model.atom_name_1, model.atom_name_2 = 18, 577, "CB", "CB"
    pdbs = pathlib.Path(__file__).resolve().parents[1] / "data" / "atomic_coordinates" / "pdb_files"
    model.load_structures([pdbs / "hGBP1_closed.pdb", pdbs / "hGBP1_open.pdb"])
    assert model.names and len(model.structure_files) == 2
    problem = model.problem
    assert problem is not None, model.missing
    for canonical, value in {
        "donor.amplitude.0": 1.0,
        "donor.tau.0": 3.8,
        "fret.x_donly": 0.15,
        "instrument.n0": 5000.0,
        "instrument.scatter": 0.01,
        "instrument.background": 2.0,
        "distance.amplitude.0": 0.5,
        "distance.amplitude.1": 0.5,
    }.items():
        _set(problem, canonical, value)
    model.update()
    axis, distribution = model.rda_axis, 0.0
    closest = 0.5 * (axis[1:] + axis[:-1])
    dye = {
        "linker_length": 20.0,
        "linker_width": 4.5,
        "radius1": 3.5,
        "radius2": 4.5,
        "radius3": 1.5,
        "simulation_grid_resolution": 0.9,
    }
    for pdb in ("hGBP1_closed.pdb", "hGBP1_open.pdb"):
        structure = chisurf.core.structure.Structure(str(pdbs / pdb))
        donor, acceptor = (
            ACV(structure=structure, residue_seq_number=k, atom_name="CB", **dye).points
            for k in (18, 577)
        )
        p = np.zeros(axis.size)
        for x, y, z, weight in donor:
            r = np.linalg.norm(acceptor[:, :3] - (x, y, z), axis=1)
            p += np.bincount(np.searchsorted(closest, r), weight * acceptor[:, 3], axis.size)
        distribution = distribution + 0.5 * p / p.sum()
    expected = _counts(_law(*_quenched(distribution, _transfer_rate(axis))))
    _assert_same(expected, model, rtol=2e-3)
    # The ensemble and its label settings survive a save and reload.
    restored = fitting.Fit(model_class=FRETStructure, data=_data()).model
    restored.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
    restored.set_scalar("period", PERIOD)
    restored.set_state(model.get_state())
    assert restored.res_2 == 577 and restored.structure_files == model.structure_files
