"""FRET models described by BFF, against the classic ChiSurf FRET models.

Each family is a donor lifetime spectrum quenched over a distance
distribution, through the same instrument as a lifetime fit. The contract is
the classic model's curve at the same numbers for Gaussian and discrete
distances. The classic models are gone; their curves at these numbers are in
``data/classic_tcspc_reference.json``, recorded before they were removed. The
chain models were wrong there (a sign, a missing R^2, a donor-only fraction
that was none): they are held against the published densities, written out here.
"""

from __future__ import annotations

import json
import math
import pathlib

import numpy as np
import pytest

import chisurf.core.curve
import chisurf.core.data
import chisurf.core.fitting.fit as fitting
from chisurf.core.models.description import for_family

CLASSIC = json.loads(
    (pathlib.Path(__file__).parent / "data" / "classic_tcspc_reference.json").read_text()
)["fret"]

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


def _assert_same(classic, view):
    np.testing.assert_allclose(np.asarray(view.y), np.asarray(classic), rtol=1e-9, atol=1e-9)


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
    _assert_same(CLASSIC["gaussian"], view)
    outputs = {p.name: p.value for p in view.parameters_all if getattr(p, "is_output", False)}
    assert outputs["E"] == pytest.approx(CLASSIC["gaussian_efficiency"], rel=1e-9)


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
    _assert_same(CLASSIC["discrete"], view)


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
    reference = CLASSIC["polarized"][polarization]
    view = _view(
        "tcspc_fret_gaussian",
        None,
        {
            "distance.mean.0": 44.0,
            "distance.sigma.0": 6.0,
            "distance.shape.0": 0.0,
            "distance.amplitude.0": 1.0,
            "anisotropy.r0": 0.38,
            "anisotropy.g": 1.3,
            "anisotropy.l1": reference["l1"],
            "anisotropy.l2": reference["l2"],
            "rotation.amplitude.0": reference["b0"],
            "rotation.time.0": reference["rho0"],
        },
        scalars={"polarization": code},
    )
    _assert_same(reference["y"], view)


def test_static_isotropic_orientation_factors():
    """ChiSurf's 'slow' orientation mode, on its exact path: every (distance, kappa^2) pair."""
    reference = CLASSIC["static_isotropic"]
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
    _assert_same(reference, view)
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
    np.testing.assert_allclose(np.asarray(binned.y), np.asarray(reference), rtol=2e-3)


@pytest.mark.parametrize("mode, rtol", [(1.0, 1e-9), (0.0, 1e-6)])
def test_pddem(mode, rtol):
    """Energy migration A <-> B through the one transfer-kinetics implementation."""
    reference = CLASSIC["pddem"]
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
    np.testing.assert_allclose(
        np.asarray(view.y), np.asarray(reference["chisurf"]), rtol=rtol, atol=1e-9
    )
    # alpha, as the classic group reported it: each chromophore's emission share.
    outputs = {p.name: p.value for p in view.parameters_all if getattr(p, "is_output", False)}
    assert outputs["share of A in the emission"] == pytest.approx(reference["alpha_a"], rel=1e-15)
    assert outputs["share of B in the emission"] == pytest.approx(reference["alpha_b"], rel=1e-15)


@pytest.mark.parametrize("dimension", [1, 2, 3])
@pytest.mark.parametrize("periodic", [False, True])
def test_acceptor_density(dimension, periodic):
    """A donor quenched by acceptors at a density in 1, 2 or 3 dimensions.

    The parameters reach the model as the lifetime models have them: counts are
    n0 (IRF * decay + scatter IRF) + background, with an IRF of unit sum and the
    decay per channel, over the earlier pulses when the excitation is periodic.
    Until December 2026 this test compared with the curves of ChiSurf's classic
    model, which had no light before the rising edge and took the decay at the
    start of each channel; IMP.bff's tests check the decay itself.
    """
    import IMP.bff as bff

    view = _view(
        "tcspc_fret_acceptor_density",
        f"tcspc_fret_acceptor_density.dimensions.{dimension}",
        {"acceptor.c_over_c0": 0.8, "fret.tau0": 4.0},
        scalars={"periodic_excitation": 1.0 if periodic else 0.0},
    )
    period = round(PERIOD / DT)
    decay = np.asarray(
        bff.acceptor_density_channels(
            [1.0, 3.8], N, DT, 4.0, 0.8, dimension, PERIOD if periodic else 0.0
        )
    )
    irf = _irf() / _irf().sum()
    lag = np.arange(N)[:, None] - np.arange(N)[None, :]
    if periodic:
        lag = np.where(lag < 0, lag + period, lag)
    fluorescence = (np.where(lag >= 0, decay[np.maximum(lag, 0)], 0.0) * irf[None, :]).sum(axis=1)
    np.testing.assert_allclose(
        np.asarray(view.y), 5000.0 * (fluorescence + 0.01 * irf) + 2.0, rtol=1e-9
    )


def test_a_structure_ensemble():
    """FRET against the accessible volumes of two structures at equal fractions.

    ChiSurf's classic structure model is replaced; its curve at these numbers was
    stored before, and regenerated when the labels took FPS's AV defaults (IMP.bff
    51a31f831: radius 3.5 Å, grid 0.9 Å, FPS's first linker step). At the classic
    settings (radius 4 Å, grid 0.5 Å) the new search stays within 0.52 % of the classic
    curve (data/fret_structure_reference.json). Regenerated again 2026-10-12 when the AV
    search became FPS's link search (IMP.bff e4a3e2b9d; at most 0.85 % per channel, the
    replaced curve kept under ``_previous``), and again the same day when the AV obstacle
    radii took IMP.bff 3b1751b7e's declared radius scale 0.84 (at most 0.41 % per channel),
    and once more when BasicAV's obstacles became IMP's radii by residue and atom name times
    that scale instead of the reader's radius column (IMP.bff 113a0b1d6; at most 0.48 % per
    channel, and no longer dependent on whether IMP is linked). Regenerated 2026-10-26 when IMP.bff's
    seeded draws became platform-independent (imp.bff 924be7949): a different 50,000-pair sample,
    at most 8.5e-4 per channel (Monte Carlo noise); macOS and Linux now give the same curve.
    Regenerated 2026-12-25: BasicAV's points lie on IMP.bff's grid (b641e4c44), and the default link
    search is "fast" (imp.bff b9f3676c7); undoing both gives the replaced curve to 1e-9.
    """
    import json
    import pathlib

    import chisurf.core.structure
    from chisurf.core.models.tcspc.fret_structure import FRETStructure

    reference = json.loads(
        (pathlib.Path(__file__).parent / "data" / "fret_structure_reference.json").read_text()
    )["curve"]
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
    np.testing.assert_allclose(np.asarray(model.y), np.asarray(reference), rtol=1e-9, atol=1e-9)
    # The ensemble and its label settings survive a save and reload.
    restored = fitting.Fit(model_class=FRETStructure, data=_data()).model
    restored.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
    restored.set_scalar("period", PERIOD)
    restored.set_state(model.get_state())
    assert restored.res_2 == 577 and restored.structure_files == model.structure_files
