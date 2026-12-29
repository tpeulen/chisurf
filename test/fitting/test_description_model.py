"""ChiSurf's view on a model BFF owns.

Every property here is about the absence of a copy: the parameters are the
model's ports, the curve is the model's output, the fit and the search write
the model in place, and changing the data rebuilds nothing the view holds.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import pytest

bff = pytest.importorskip("IMP.bff")

import chisurf.core.curve
import chisurf.core.data
import chisurf.core.fitting.fit as fitting
import chisurf.core.models.model
from chisurf.core.fitting.mcts.dispatcher import prepare_model_search
from chisurf.core.models.description import DescriptionModel, for_family

#: ChiSurf's classic LifetimeModel at the numbers the parity tests below use,
#: recorded before it was removed (see the file's _comment).
CLASSIC = json.loads(
    (pathlib.Path(__file__).parent / "data" / "classic_tcspc_reference.json").read_text()
)["lifetime"]

N = 128
DT = 0.048
PERIOD = 12.5
TRUTH = {
    "lifetime.tau.0": 3.2,
    "lifetime.amplitude.1": 0.45,
    "lifetime.tau.1": 0.6,
    "instrument.background": 2.0,
    "instrument.n0": 60000.0,
}


def _axis():
    return np.arange(N) * DT


def _irf():
    return 1000.0 * np.exp(-0.5 * ((_axis() - 1.0) / 0.08) ** 2)


def _light(response, amplitudes, lifetimes, periodic=True, trapezoid=False):
    """The convolution written out: the light of each channel of a response of unit sum.

    The classic model had the trapezoid rule for the integral over a channel. The recorded
    curves are reproduced with it; what the model has to give is the integral itself.
    """
    lag = np.arange(N)[:, None] - np.arange(N)[None, :]
    out = np.zeros(N)
    for amplitude, tau in zip(amplitudes, lifetimes, strict=True):
        v, one = DT / tau, 1.0 / (1.0 - np.exp(-PERIOD / tau))
        if trapezoid:
            weight = np.where(lag > 0, 1.0, np.where(lag == 0, 0.5, 0.0))
            law = weight * np.exp(-np.maximum(lag, 0) * v)
            earlier = one * np.exp(-(round(PERIOD / DT) + lag) * v)
        else:
            law = np.where(
                lag > 0,
                np.expm1(-v) ** 2 * np.exp(-(np.maximum(lag, 1) - 1) * v),
                np.where(lag == 0, v + np.expm1(-v), 0.0),
            )
            law, earlier = law / v**2, one * np.exp(-PERIOD / tau - lag * v)
            earlier = earlier * (2.0 * np.sinh(v / 2.0) / v) ** 2
        out += amplitude * DT * (law + periodic * earlier) @ response
    return out


def _assert_curve(got, recorded, build):
    """*build* gives the recorded curve with the trapezoid rule and the model's with the integral."""
    np.testing.assert_allclose(build(True), recorded, rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(got, build(False), rtol=1e-9, atol=1e-9)


def _shifted(response, channels):
    """The response, later by *channels*, with unit sum."""
    out = np.interp(np.arange(N) - channels, np.arange(N), response, left=0, right=0)
    return out / out.sum()


#: the classic model's amplitudes with the sum 1
FRACTIONS = np.array(CLASSIC["amplitudes"]) / np.sum(CLASSIC["amplitudes"])


def _view(y=None):
    x = _axis()
    y = np.full(N, 10.0) if y is None else y
    data = chisurf.core.data.DataCurve(x=x, y=y, ey=np.sqrt(np.maximum(y, 1.0)))
    fit = fitting.Fit(model_class=for_family("tcspc_lifetime"), data=data)
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=x, y=_irf()))
    model.set_scalar("period", PERIOD)
    return fit, model


def _simulated():
    """A decay the model itself generates at TRUTH, so recovery means something."""
    _, model = _view()
    problem = model.problem
    model.structure = "lifetime.components.2"
    for canonical, value in TRUTH.items():
        port = problem.get_parameter(canonical)
        port.fixed = False
        port.value = value
    active = problem.get_active_structure()
    return np.array(
        problem.get_structure_output(active, problem.get_structure_curve_node(active, "decay"))
    )


def test_the_family_is_data_and_the_class_is_generic():
    cls = for_family("tcspc_lifetime")
    assert issubclass(cls, DescriptionModel)
    assert for_family("tcspc_lifetime") is cls
    assert cls.family == "tcspc_lifetime"


def test_an_incomplete_model_says_what_it_is_missing():
    x = _axis()
    data = chisurf.core.data.DataCurve(x=x, y=np.ones(N), ey=np.ones(N))
    fit = fitting.Fit(model_class=for_family("tcspc_lifetime"), data=data)
    fit.model.set_scalar("generated_response", 0.0)  # a measured IRF, and none loaded
    assert fit.model.problem is None
    assert fit.model.missing == ["response"]


def test_parameters_are_the_models_own_ports():
    _, model = _view()
    problem = model.problem
    assert problem is not None, model.missing
    for parameter in model.parameters_all:
        if getattr(parameter, "is_output", False):
            continue  # a statistic shown beside the parameters, not a port
        assert parameter._port.uid == problem.get_parameter(parameter.canonical_id).uid


def test_the_curve_is_the_models_output():
    fit, model = _view()
    model.update()
    problem = model.problem
    active = problem.get_active_structure()
    expected = problem.get_structure_output(
        active, problem.get_structure_curve_node(active, "decay")
    )
    assert np.asarray(model.y) == pytest.approx(np.asarray(expected))


def test_picking_a_topology_shows_its_rows_and_frees_them():
    _, model = _view()
    model.structure = "lifetime.components.2"
    lifetimes = model.lifetimes.visible_parameters()
    assert [p.canonical_id for p in lifetimes] == [
        "lifetime.amplitude.0",
        "lifetime.tau.0",
        "lifetime.amplitude.1",
        "lifetime.tau.1",
    ]
    free = {p.canonical_id for p in model.parameters}
    assert {"lifetime.tau.0", "lifetime.tau.1", "lifetime.amplitude.1"} <= free


def test_a_fit_writes_the_model_in_place_and_recovers_the_truth():
    y = _simulated()
    fit, model = _view(y)
    model.structure = "lifetime.components.2"
    starts = {"lifetime.tau.0": 2.5, "lifetime.amplitude.1": 0.6, "lifetime.tau.1": 0.8}
    for parameter in model.parameters_all:
        if getattr(parameter, "is_output", False):
            continue
        if parameter.canonical_id in starts:
            parameter.value = starts[parameter.canonical_id]
    fit.run()
    values = {
        p.canonical_id: p.value for p in model.parameters_all if not getattr(p, "is_output", False)
    }
    for canonical in ("lifetime.tau.0", "lifetime.tau.1", "lifetime.amplitude.1"):
        assert values[canonical] == pytest.approx(TRUTH[canonical], rel=1e-3), canonical
        assert values[canonical] == model.problem.get_parameter(canonical).value


def test_fixing_holds_for_every_topology_and_freeing_releases_the_instrument():
    _, model = _view()
    by_id = {p.canonical_id: p for p in model.parameters_all if not getattr(p, "is_output", False)}
    by_id["instrument.n0"].fixed = True
    model.structure = "lifetime.components.3"
    assert by_id["instrument.n0"].fixed
    assert by_id["instrument.response_background"].fixed
    by_id["instrument.response_background"].fixed = False
    assert not by_id["instrument.response_background"].fixed
    assert model.problem.get_parameter_released("instrument.response_background")


def test_new_data_keeps_every_port_the_view_holds():
    fit, model = _view()
    ports = {
        p.canonical_id: p._port.uid
        for p in model.parameters_all
        if not getattr(p, "is_output", False)
    }
    model.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=np.roll(_irf(), 2)))
    fit.data = chisurf.core.data.DataCurve(x=_axis(), y=np.full(N, 50.0), ey=np.full(N, 7.0))
    assert model.problem is not None
    assert {
        p.canonical_id: p._port.uid
        for p in model.parameters_all
        if not getattr(p, "is_output", False)
    } == ports
    for canonical, uid in ports.items():
        assert model.problem.get_parameter(canonical).uid == uid


def test_the_search_leaves_the_model_at_its_winner_without_a_copy():
    y = _simulated()
    fit, model = _view(y)
    prepared = prepare_model_search(fit)
    assert prepared.supported, prepared.reasons
    assert (
        prepared.problem.get_parameter("lifetime.tau.0").uid
        == model.problem.get_parameter("lifetime.tau.0").uid
    )
    config = bff.ModelSearchConfig()
    config.set_number_of_simulations(16)
    config.set_dirichlet_fraction(0.0)
    search = bff.ModelSearch(prepared.problem)
    search.set_config(config)
    best = search.run().get_best_state()
    prepared.binding.apply_state(prepared.problem, best)
    assert model.structure == best.get_structure_key() == "lifetime.components.2"
    taus = sorted(
        p.value
        for p in model.lifetimes.visible_parameters()
        if p.canonical_id.startswith("lifetime.tau")
    )
    assert taus == pytest.approx([0.6, 3.2], rel=1e-2)


def test_a_refused_search_puts_the_model_back():
    fit, model = _view(_simulated())
    before = {
        p.canonical_id: p.value for p in model.parameters_all if not getattr(p, "is_output", False)
    }
    structure = model.structure
    prepared = prepare_model_search(fit)
    prepared.problem.get_initial_state()
    prepared.binding.restore(prepared.problem)
    assert {
        p.canonical_id: p.value for p in model.parameters_all if not getattr(p, "is_output", False)
    } == before
    assert model.structure == structure


def test_state_round_trips_without_rebuilding_twice():
    fit, model = _view()
    model.structure = "lifetime.components.2"
    by_id = {p.canonical_id: p for p in model.parameters_all if not getattr(p, "is_output", False)}
    by_id["lifetime.tau.1"].value = 1.7
    by_id["instrument.n0"].fixed = True
    state = model.get_state()

    other_fit, other = _view()
    other.set_state(state)
    assert other.structure == "lifetime.components.2"
    other_by_id = {p.canonical_id: p for p in other.parameters_all}
    assert other_by_id["lifetime.tau.1"].value == pytest.approx(1.7)
    assert other_by_id["instrument.n0"].fixed


def test_the_editor_is_derived_from_the_description():
    """A TCSPC view's editor is the classic lifetime editor, over the view's own parameters."""
    _, model = _view()
    model.problem
    spec = model.view_spec()
    assert [s.title for s in spec.sections][:4] == [
        "Convolution",
        "Generic",
        "Corrections",
        "Lifetimes",
    ]
    shown = {
        getattr(p, "canonical_id", None)
        for target in spec.section_targets()
        for p in getattr(getattr(model, target, None), "parameters_all", ())
    }
    assert {p.canonical_id for p in model.instrument.visible_parameters()} <= shown
    labels = [getattr(s, "label", None) for s in spec.flat_sections()]
    assert "IRF" in labels and "Convolve" in labels


def test_the_view_reproduces_the_classic_lifetime_model_with_its_irf_preparation():
    """Lamp background, IRF window, shift, scatter, background: one curve, two owners.

    The classic LifetimeModel prepares the IRF in Python -- subtract the lamp
    background, clip, zero outside [irf_start, irf_stop), shift, normalise --
    and BFF now does the same in the graph, so the view needs no Python curve.
    """
    x = _axis()
    irf = _irf() + 6.0  # a lamp background under the IRF
    y = (
        np.random.default_rng(4)
        .poisson(2000.0 * np.exp(-np.maximum(x - 1.0, 0) / 2.0) + 10)
        .astype(float)
    )
    ey = np.sqrt(np.maximum(y, 1.0))
    reference = np.asarray(CLASSIC["irf_preparation"])

    fit, model = _view(y)
    fit.data = chisurf.core.data.DataCurve(x=x, y=y, ey=ey)
    model.set_dataset("response", chisurf.core.curve.Curve(x=x, y=irf.copy()))
    model.set_scalar("response_start", 0.4)
    model.set_scalar("response_stop", 3.6)
    problem = model.problem
    model.structure = "lifetime.components.2"
    amplitudes = CLASSIC["amplitudes"]
    values = {
        "lifetime.amplitude.0": amplitudes[0],
        "lifetime.tau.0": 3.2,
        "lifetime.amplitude.1": amplitudes[1],
        "lifetime.tau.1": 0.6,
        "instrument.response_background": 6.5,
        "instrument.timeshift": 0.7,
        "instrument.n0": 9000.0,
        "instrument.scatter": 0.02,
        "instrument.background": 3.0,
    }
    for name, value in values.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held
    model.update()
    lamp = np.clip(irf - 6.5, 0.0, None) * ((x >= 0.4) & (x < 3.6))
    lamp = _shifted(lamp, 0.7)
    _assert_curve(
        model.y,
        reference,
        lambda rule: (
            9000.0 * (_light(lamp, FRACTIONS, (3.2, 0.6), trapezoid=rule) + 0.02 * lamp) + 3.0
        ),
    )


def test_the_view_reproduces_the_classic_background_pattern():
    """A measured background decay, split from the fluorescence by measurement time."""
    x = _axis()
    pattern = 30.0 + 20.0 * np.exp(-0.5 * ((x - 2.5) / 0.6) ** 2)
    y = (
        np.random.default_rng(8)
        .poisson(2000.0 * np.exp(-np.maximum(x - 1.0, 0) / 2.0) + 40)
        .astype(float)
    )
    ey = np.sqrt(np.maximum(y, 1.0))
    reference = np.asarray(CLASSIC["background_pattern"])

    fit, model = _view(y)
    fit.data = chisurf.core.data.DataCurve(x=x, y=y, ey=ey)
    model.set_dataset("background_pattern", chisurf.core.curve.Curve(x=x, y=pattern.copy()))
    model.set_scalar("t_background", 5.0)
    model.set_scalar("t_decay", 3.0)
    problem = model.problem
    model.structure = "lifetime.components.1"
    for name, value in {
        "lifetime.tau.0": 2.1,
        "instrument.timeshift": 0.8,
        "instrument.n0": 1.0,
        "instrument.background": 0.0,
    }.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held
    model.update()
    lamp = _shifted(_irf(), 0.8)
    # 3 s of the 5 s of the pattern, shifted as the response; the decay has the other photons
    behind = np.interp(np.arange(N) - 0.8, np.arange(N), pattern)
    behind[0] = 0.2 * pattern[0]  # there is no light before the first channel
    behind *= 0.6 * pattern.sum() / behind.sum()

    def build(rule):
        light = _light(lamp, [1.0], [2.1], trapezoid=rule)
        return (y.sum() - behind.sum()) * light / light.sum() + behind

    _assert_curve(model.y, reference, build)


def _view_at_classic_numbers(configure_view, n_lifetimes=2):
    """The view over the decay and IRF the classic parity cases used, at their numbers."""
    x = _axis()
    y = (
        np.random.default_rng(11)
        .poisson(2000.0 * np.exp(-np.maximum(x - 1.0, 0) / 2.0) + 20)
        .astype(float)
    )
    ey = np.sqrt(np.maximum(y, 1.0))
    fit, model = _view(y)
    fit.data = chisurf.core.data.DataCurve(x=x, y=y, ey=ey)
    configure_view(model)
    problem = model.problem
    model.structure = f"lifetime.components.{n_lifetimes}"
    amplitudes = CLASSIC["amplitudes"]
    values = {
        "lifetime.amplitude.0": amplitudes[0],
        "lifetime.tau.0": 3.2,
        "instrument.n0": 5000.0,
        "instrument.scatter": 0.01,
        "instrument.background": 2.0,
    }
    if n_lifetimes == 2:
        values.update({"lifetime.amplitude.1": amplitudes[1], "lifetime.tau.1": 0.6})
    for name, value in values.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held
    model.update()
    return model


def _classic_curve(periodic, trapezoid):
    """What ``_view_at_classic_numbers`` shows, written out."""
    lamp = _irf() / _irf().sum()
    light = _light(lamp, FRACTIONS, (3.2, 0.6), periodic, trapezoid)
    return 5000.0 * (light + 0.01 * lamp) + 2.0


@pytest.mark.parametrize("mode, convolve", [("exp", True), ("per", False), ("exp", False)])
def test_the_view_reproduces_the_classic_convolution_modes(mode, convolve):
    def view(model):
        model.set_scalar("periodic_excitation", 1.0 if mode == "per" else 0.0)
        model.set_scalar("convolve", 1.0 if convolve else 0.0)

    got, recorded = _view_at_classic_numbers(view).y, CLASSIC["convolution"][f"{mode}-{convolve}"]
    if convolve:
        _assert_curve(got, recorded, lambda rule: _classic_curve(mode == "per", rule))
    else:
        np.testing.assert_allclose(got, recorded, rtol=1e-9, atol=1e-9)


def test_without_an_irf_a_peak_at_the_rise_is_the_response():
    """No IRF loaded: a generalized-normal peak at the decay's rise, here channel 0.

    The light in channel 0 of the response comes at the start of the window, as an impulse
    does that stands for no response; that of the later channels is spread over its channel.
    """

    def view(model):
        model.unset_dataset("response")
        model.set_scalar("generated_response", 1.0)
        problem = model.problem
        for name, value in {"instrument.irf_width": 0.09, "instrument.irf_shape": -0.25}.items():
            port = problem.get_parameter(name)
            held = port.fixed
            port.fixed = False
            port.value = value
            port.fixed = held

    model = _view_at_classic_numbers(view)
    x, photons = _axis(), model.fit.data.y.sum()
    peak = np.exp(-0.5 * (np.log(1.0 + 0.25 * x / 0.09) / 0.25) ** 2)
    peak[peak / peak.sum() * photons < 1.0] = 0.0  # less than a photon is no light
    peak /= peak.sum()

    lifetimes, later = (3.2, 0.6), np.where(np.arange(N) > 0, peak, 0.0)
    light = _light(later, FRACTIONS, lifetimes)
    for amplitude, tau in zip(FRACTIONS, lifetimes, strict=True):
        first = tau * -np.expm1(-DT / tau) * np.exp(-x / tau) / -np.expm1(-PERIOD / tau)
        light += amplitude * peak[0] * first
    np.testing.assert_allclose(model.y, 5000.0 * (light + 0.01 * peak) + 2.0, rtol=1e-9)


def test_the_irf_is_modelled_until_one_is_loaded():
    """As ChiSurf's lifetime model did: no IRF loaded, a modelled one; a loaded one wins.

    A switch the user sets is theirs: switched off explicitly, a missing IRF is missing.
    """
    x = _axis()
    data = chisurf.core.data.DataCurve(x=x, y=np.ones(N), ey=np.ones(N))
    fit = fitting.Fit(model_class=for_family("tcspc_lifetime"), data=data)
    model = fit.model
    model.set_scalar("period", PERIOD)
    assert model.problem is not None, model.missing
    assert model.get_scalar("generated_response") == 1.0
    model.set_dataset("response", chisurf.core.curve.Curve(x=x, y=_irf()))
    assert model.problem is not None and model.get_scalar("generated_response") == 0.0
    model.unset_dataset("response")
    model.set_scalar("generated_response", 0.0)
    assert model.problem is None and "response" in model.missing


@pytest.mark.parametrize("polarization, code", [("vv", 1.0), ("vh", 2.0), ("vv/vh", 3.0)])
def test_the_polarized_view_reproduces_the_classic_anisotropy(polarization, code):
    """VV, VH and VV/VH decays with two rotations, g and the l1/l2 mixing."""
    x = _axis()
    irf = _irf()
    y = (
        np.random.default_rng(12)
        .poisson(2000.0 * np.exp(-np.maximum(x - 1.0, 0) / 2.0) + 20)
        .astype(float)
    )
    ey = np.sqrt(np.maximum(y, 1.0))
    reference = np.asarray(CLASSIC["polarized"][polarization])
    amplitudes = CLASSIC["amplitudes"]
    rotations = CLASSIC["polarized_rotations"]

    data = chisurf.core.data.DataCurve(x=x, y=y, ey=ey)
    fit = fitting.Fit(model_class=for_family("tcspc_polarized"), data=data)
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=x, y=irf.copy()))
    model.set_scalar("period", PERIOD)
    model.set_scalar("polarization", code)
    problem = model.problem
    assert problem is not None, model.missing
    model.structure = "lifetime.components.2.rotations.2"
    values = {
        "lifetime.amplitude.0": amplitudes[0],
        "lifetime.tau.0": 3.2,
        "lifetime.amplitude.1": amplitudes[1],
        "lifetime.tau.1": 0.6,
        "rotation.amplitude.0": rotations[0],
        "rotation.time.0": 0.8,
        "rotation.amplitude.1": rotations[1],
        "rotation.time.1": 4.0,
        "anisotropy.r0": 0.36,
        "anisotropy.g": 1.2,
        "anisotropy.l1": 0.03,
        "anisotropy.l2": 0.04,
        "instrument.n0": 5000.0,
        "instrument.scatter": 0.0,
        "instrument.background": 0.0,
    }
    for name, value in values.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held
    model.update()

    def build(rule):
        lamp, lifetimes, g, l1, l2 = irf / irf.sum(), np.array([3.2, 0.6]), 1.2, 0.03, 0.04
        total = _light(lamp, FRACTIONS, lifetimes, trapezoid=rule)
        turning = sum(
            b * _light(lamp, FRACTIONS, 1 / (1 / lifetimes + 1 / rho), trapezoid=rule)
            for b, rho in zip(rotations, (0.8, 4.0), strict=True)
        )
        vv = total + (2.0 - 3.0 * l1) * turning
        vh = (total - (1.0 - 3.0 * l2) * turning) / g
        return 5000.0 * {"vv": vv, "vh": vh, "vv/vh": vv + vh}[polarization]

    _assert_curve(model.y, reference, build)


def _component_view(family: str):
    x = _axis()
    y = 2000.0 * np.exp(-x / 4.0) + 1.0
    data = chisurf.core.data.DataCurve(x=x, y=y, ey=np.sqrt(y))
    fit = fitting.Fit(model_class=for_family(family), data=data)
    fit.xmin, fit.xmax = 0, N
    assert fit.model.problem is not None, fit.model.missing
    return fit, fit.model


def _count(model, group: str) -> int:
    return model._component_counts(model.problem, model.structure).get(group, 0)


def test_removing_a_rotation_leaves_the_donor_lifetimes_alone():
    """It tried one donor lifetime fewer first: that raised and left the model without a donor."""
    fit, model = _component_view("tcspc_fret_gaussian")
    assert model.change_components("rotations", +1) and _count(model, "rotations") == 2
    assert model.change_components("rotations", -1) and _count(model, "rotations") == 1
    assert _count(model, "donor") == 1
    fit.update()
    assert np.ptp(np.asarray(model.y)) > 0


def test_a_group_with_a_fixed_limit_says_so_before_it_is_pressed():
    """The polarised decay has at most two rotations; its lifetimes have no limit."""
    _fit, model = _component_view("tcspc_polarized")
    assert model.add_refusal("rotations") == "" and model.add_refusal("lifetimes") == ""
    assert model.change_components("rotations", +1)
    assert model.add_refusal("rotations") == "This model has at most 2 rotations."
    assert not model.change_components("rotations", +1) and _count(model, "rotations") == 2
    for _ in range(4):
        assert model.add_refusal("lifetimes") == ""
        assert model.change_components("lifetimes", +1)
    assert _count(model, "lifetimes") == 5


@pytest.mark.parametrize("reverse", [False, True])
def test_the_view_reproduces_the_classic_dnl_correction(reverse):
    """A measurement of uncorrelated light, smoothed into a table, multiplies the model."""
    x = _axis()
    lamp = np.random.default_rng(3).poisson(np.sin(x * 2.0) * 60 + 5000).astype(float)

    def view(model):
        model.set_dataset("linearization_curve", chisurf.core.curve.Curve(x=x, y=lamp.copy()))
        model.set_scalar("lin_window_length", 9)
        model.set_scalar("lin_window", 2)
        model.set_scalar("reverse_linearization", 1.0 if reverse else 0.0)

    got = _view_at_classic_numbers(view).y
    table = np.asarray(CLASSIC["dnl"][str(reverse)]) / _classic_curve(True, trapezoid=True)
    assert 0.97 < table.min() < 0.99 and 1.01 < table.max() < 1.03
    np.testing.assert_allclose(got, table * _classic_curve(True, trapezoid=False), rtol=1e-9)


def test_the_view_presents_the_classic_outputs():
    """The lifetime distribution, the averaged lifetimes and the photon modes."""
    view = _view_at_classic_numbers(lambda m: None)
    spectrum = np.asarray(view.lifetime_spectrum)
    np.testing.assert_allclose(
        np.sort(spectrum[1::2]), np.sort(CLASSIC["lifetime_spectrum"][1::2]), rtol=1e-12
    )
    outputs = {p.name: p.value for p in view.parameters_all if getattr(p, "is_output", False)}
    assert outputs["<tau>x"] == pytest.approx(CLASSIC["tau_x"], rel=1e-12)
    assert outputs["<tau>F"] == pytest.approx(CLASSIC["tau_f"], rel=1e-12)
    assert {m.key for m in view.get_plot_reference_modes()} == {
        "tcspc_total_photons",
        "tcspc_peak_photons",
    }
    assert "distribution" in [plot.key for plot in view.view_spec().plots]


def test_a_lifetime_linked_across_two_views_is_fitted_globally():
    """A ChiSurf link between two described models: one lifetime, two decays."""
    y = _simulated()
    curves = [
        chisurf.core.data.DataCurve(x=_axis(), y=y.copy(), ey=np.sqrt(np.maximum(y, 1.0)))
        for _ in range(2)
    ]
    group = fitting.FitGroup(
        data=chisurf.core.data.DataGroup(curves), model_class=for_family("tcspc_lifetime")
    )
    for member in group:
        member.xmin, member.xmax = 0, N
        member.model.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
        member.model.set_scalar("period", PERIOD)
        assert member.model.problem is not None, member.model.missing
        member.model.structure = "lifetime.components.2"
    first, second = (
        {p.canonical_id: p for p in m.model.parameters_all if not getattr(p, "is_output", False)}
        for m in group
    )
    second["lifetime.tau.0"].link = first["lifetime.tau.0"]
    for member in group:
        member.model.find_parameters()
    group._model.find_parameters()
    group.run(local_first=False)
    assert second["lifetime.tau.0"].value == first["lifetime.tau.0"].value
    taus = sorted([first["lifetime.tau.0"].value, first["lifetime.tau.1"].value])
    assert taus == pytest.approx([TRUTH["lifetime.tau.1"], TRUTH["lifetime.tau.0"]], rel=1e-3)
    # Rebuilding the follower keeps the link.
    group[1].model.set_scalar("period", PERIOD + 0.5)
    assert group[1].model.problem is not None
    assert second["lifetime.tau.0"].is_linked


def test_a_described_model_offers_model_search_and_a_refused_one_does_not(monkeypatch):
    """The search button follows BFF's capability; there is no other engine."""
    from chisurf.core.fitting.mcts import dispatcher
    from chisurf.core.fitting.mcts.native import unsupported

    fit, _ = _view()
    assert dispatcher.model_search_available(fit)

    x = _axis()
    other = fitting.Fit(
        model_class=_ClassicStandIn,
        data=chisurf.core.data.DataCurve(x=x, y=np.ones(N), ey=np.ones(N)),
    )
    monkeypatch.setattr(
        dispatcher,
        "declare_model_search",
        lambda _fit: unsupported("test", "no_native_graph", "a Python node"),
    )
    assert not dispatcher.model_search_available(other)


class _ClassicStandIn(chisurf.core.models.model.ModelCurve):
    name = "stand-in"

    def _update_model(self, **kwargs):
        pass


def _lifetime_view(taus, amplitudes, y=None):
    fit, model = _view(y)
    model.structure = f"lifetime.components.{len(taus)}"
    problem = model.problem
    for i, (a, t) in enumerate(zip(amplitudes, taus)):
        for name, value in ((f"lifetime.amplitude.{i}", a), (f"lifetime.tau.{i}", t)):
            port = problem.get_parameter(name)
            held = port.fixed
            port.fixed = False
            port.value = value
            port.fixed = held
    return fit, model


def _mixture_view(sources, y=None):
    x = _axis()
    y = np.full(N, 10.0) if y is None else y
    fit = fitting.Fit(
        model_class=for_family("tcspc_mixture"),
        data=chisurf.core.data.DataCurve(x=x, y=y, ey=np.sqrt(np.maximum(y, 1.0))),
    )
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=x, y=_irf()))
    model.set_scalar("period", PERIOD)
    assert model.problem is None and model.missing == ["lifetime_spectrum.0"]
    for i, source in enumerate(sources):
        model.append_model(source, name=f"species {i}")
    return fit, model


def test_a_mixture_view_mixes_the_lifetimes_of_other_views():
    _, fast = _lifetime_view([0.5], [1.0])
    _, slow = _lifetime_view([3.0], [1.0])
    _, mixture = _mixture_view([fast, slow])
    assert mixture.problem is not None, mixture.missing
    assert mixture.model_names == ["species 0", "species 1"]
    fractions = mixture._fractions
    assert [p.canonical_id for p in fractions] == ["mixture.fraction.0", "mixture.fraction.1"]
    fractions[1].value = 3.0
    _, reference = _lifetime_view([0.5, 3.0], [0.25, 0.75])
    for model in (mixture, reference):
        for name, value in (("instrument.n0", 4000.0), ("instrument.background", 2.0)):
            port = model.problem.get_parameter(name)
            held = port.fixed
            port.fixed = False
            port.value = value
            port.fixed = held
        model.update()
    np.testing.assert_allclose(np.asarray(mixture.y), np.asarray(reference.y), rtol=1e-9, atol=1e-9)
    assert "fit_mixer" in [
        getattr(s, "key", "")
        for panel in mixture.view_spec().sections
        for s in getattr(panel, "sections", ())
    ]


def test_a_mixture_fit_recovers_the_fractions_of_fixed_species():
    y = _simulated()
    _, slow = _lifetime_view([TRUTH["lifetime.tau.0"]], [1.0])
    _, fast = _lifetime_view([TRUTH["lifetime.tau.1"]], [1.0])
    fit, mixture = _mixture_view([slow, fast], y)
    fit.run()
    x = [p.value for p in mixture._fractions]
    # The simulation leaves the first amplitude where the model starts it.
    a0 = _view()[1].problem.get_parameter("lifetime.amplitude.0").value
    a1 = TRUTH["lifetime.amplitude.1"]
    assert x[1] / x[0] == pytest.approx(a1 / a0, rel=1e-3)


def test_only_a_model_that_publishes_lifetimes_can_be_mixed():
    _, fast = _lifetime_view([0.5], [1.0])
    _, mixture = _mixture_view([fast])
    with pytest.raises(ValueError):
        mixture.append_model(mixture)
    with pytest.raises(TypeError):
        mixture.append_model(object())
    mixture.pop_model()
    assert mixture.problem is None and mixture.missing == ["lifetime_spectrum.0"]


def test_a_fresh_mixture_and_one_that_bound_its_sources_have_one_state():
    """The source count is derived: a mixture that never bound a source is the same state as one emptied.

    A fresh *Lifetime mixture* had not written ``number_of_models`` and a restored one had, so
    the history's capture (``capture_session``) refused every action once a mixture
    fit existed ("state changed after reconstruction").
    """
    _, fresh = _mixture_view([])
    _, fast = _lifetime_view([0.5], [1.0])
    _, emptied = _mixture_view([fast])
    emptied.pop_model()
    assert fresh.get_state()["scalars"] == emptied.get_state()["scalars"]
    assert fresh.source_info["count"] not in fresh.get_state()["scalars"]


def test_a_lifetime_spectrum_is_evaluated_and_the_model_put_back():
    """What the FCS filter calculator asks of a fit: its decay at a spectrum it chose."""
    from chisurf.core.fluorescence.decay import compute_model_decay

    truth = _simulated()
    fit, model = _view(truth)
    model.structure = "lifetime.components.1"
    for canonical in ("instrument.background", "instrument.n0"):
        port = model.problem.get_parameter(canonical)
        port.fixed = False
        port.value = TRUTH[canonical]
    model.update()
    before_y = np.array(model.y, copy=True)
    before = {p.canonical_id: p.value for p in model.parameters_all}

    amplitude_0 = _view()[1].problem.get_parameter("lifetime.amplitude.0").value
    spectrum = [
        amplitude_0,
        TRUTH["lifetime.tau.0"],
        TRUTH["lifetime.amplitude.1"],
        TRUTH["lifetime.tau.1"],
    ]
    decay = compute_model_decay(model, spectrum)

    np.testing.assert_allclose(decay, np.maximum(truth, 0.0), rtol=1e-9, atol=1e-9)
    assert model.problem.get_active_structure() == "lifetime.components.1"
    assert np.array_equal(model.y, before_y)
    assert {p.canonical_id: p.value for p in model.parameters_all} == before
