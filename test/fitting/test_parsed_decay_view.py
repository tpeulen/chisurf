"""TCSPC decay equations as a view on BFF, against the same decays written out with numpy.

Every equation of the catalogue is averaged over the channels, convolved with the IRF and
sent through the counting instrument: plain; a fractional timeshift with scatter, background
and a fixed scale; autoscaling against the data; pile-up. Until December 2026 the curves of
ChiSurf's classic ParseDecayModel were the reference. It took the equation at the start of
each channel, which gave no value for transient quenching at time 0.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pytest
import yaml

bff = pytest.importorskip("IMP.bff")

import chisurf.core.curve
import chisurf.core.data
import chisurf.core.fitting.fit as F
from chisurf.core.models.tcspc.parse import tcspc_parse

CATALOGUE = yaml.safe_load(
    pathlib.Path(tcspc_parse.__file__).with_name("tcspc_model.yaml").read_text(encoding="utf-8")
)
N, DT = 256, 0.05
PERIOD = N * DT
DEAD_TIME, T_DECAY = 85.0, 60.0  # ns, s
SETTINGS = {
    "plain": dict(timeshift=0.0, scatter=0.0, background=0.0, n0=1.0),
    "shifted": dict(timeshift=1.37, scatter=0.03, background=4.0, n0=2.5),
    "autoscale": dict(timeshift=-0.6, scatter=0.0, background=6.0, n0=1.0),
    "pile_up": dict(timeshift=0.0, scatter=0.0, background=1.0, n0=1.5),
}


def _axis():
    return np.arange(N) * DT


def _irf():
    return 2.0 + 1000.0 * np.exp(-0.5 * ((_axis() - 1.2) / 0.08) ** 2)


def _counts():
    light = 3000.0 * np.exp(-np.maximum(_axis() - 1.2, 0.0) / 3.0) + 40.0
    return np.random.default_rng(5).poisson(light).astype(float)


def _view(y=None):
    counts = _counts()
    data = chisurf.core.data.DataCurve(
        x=_axis(), y=counts if y is None else y, ey=np.sqrt(np.maximum(counts, 1.0))
    )
    fit = F.Fit(model_class=tcspc_parse.ParseDecayModel, data=data)
    fit.xmin, fit.xmax = 0, N
    model = fit.model
    model.set_dataset("response", chisurf.core.curve.Curve(x=_axis(), y=_irf()))
    model.set_scalar("period", PERIOD)
    return fit, model


def _set(problem, values):
    for name, value in values.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held


def _equation_values(problem):
    ids = [name for name in problem.get_parameter_ids() if not name.startswith("instrument.")]
    return {name: problem.get_parameter(name).value for name in ids}


def _collected(equation, values):
    """What the channels collect of an equation f(t), and what of light from the start of channel 0.

    Pulse and light are spread evenly over their channels: k channels later, the integral of
    f(t) (1 - |t / DT - k|). The integral runs over t^(1/6), in which f is smooth at t = 0.
    """
    node, weight = np.polynomial.legendre.leggauss(24)
    edges = (np.arange(N + 1) * DT) ** (1.0 / 6.0)
    half = 0.5 * np.diff(edges)[:, None]
    u = edges[:-1, None] + half * (node + 1.0)
    names = {"exp": np.exp, "sqrt": np.sqrt, "abs": np.abs, "pi": np.pi}
    law = eval(equation.replace("\n", " "), names, {**values, "x": u**6})
    part = law * half * weight * 6.0 * u**5 / DT
    into = u**6 / DT - np.arange(N)[:, None]
    late = np.append(0.0, (part * into).sum(axis=1)[:-1])
    return (part * (1.0 - into)).sum(axis=1) + late, part.sum(axis=1)


def _shifted_response(timeshift):
    k = np.arange(N)
    response = np.interp(k - timeshift, np.arange(-2, N + 2), np.pad(_irf(), 2))
    return response / response.sum()


def _pile_up(counts):
    """Coates (1968): the share of the photons that the first photon of a pulse lets through."""
    recorded = np.cumsum(counts)
    pulses = (T_DECAY - recorded[-1] * DEAD_TIME * 1e-9) / (PERIOD * 1e-9)
    share = counts / -np.log(1.0 - counts / (pulses - recorded))
    return share / share.mean()


@pytest.mark.parametrize("setting", sorted(SETTINGS))
@pytest.mark.parametrize("entry", sorted(CATALOGUE))
def test_every_equation_under_every_instrument_setting(entry, setting):
    fit, model = _view()
    if setting in ("autoscale", "pile_up"):
        model.set_scalar(setting, 1.0)
    if setting == "pile_up":
        model.set_scalar("dead_time", DEAD_TIME)
        model.set_scalar("t_decay", T_DECAY)
    problem = model.problem
    assert problem is not None, model.missing
    model.structure = entry
    values = SETTINGS[setting]
    _set(problem, {f"instrument.{name}": value for name, value in values.items()})
    model.update()

    response = _shifted_response(values["timeshift"])
    law, from_start = _collected(CATALOGUE[entry]["equation"], _equation_values(problem))
    curve = np.convolve(np.append(0.0, response[1:]), law)[:N] + response[0] * from_start
    curve += values["scatter"] * response
    if setting == "pile_up":
        curve *= _pile_up(_counts())
    n0 = values["n0"]
    if setting == "autoscale":  # least squares over the channels of the fit
        fitted = slice(fit.xmin, fit.xmax)
        c, y = curve[fitted], _counts()[fitted]
        n0 = ((y - values["background"]) * c / y).sum() / (c * c / y).sum()
        assert problem.get_parameter("instrument.n0").value == pytest.approx(n0, rel=1e-5)
    # from lag 8 on IMP.bff takes the equation and its second difference instead of the integral
    np.testing.assert_allclose(model.y, n0 * curve + values["background"], rtol=1e-5)


def test_a_fit_recovers_the_equation_that_made_the_decay():
    entry = "1-Lifetime"
    fit, model = _view()
    problem = model.problem
    model.structure = entry
    truth = _equation_values(problem)
    _set(problem, {"instrument.background": 4.0, "instrument.n0": 2.5})
    model.update()
    clean = np.array(model.y)

    fit, model = _view(clean)
    problem = model.problem
    model.structure = entry
    _set(problem, {k: v * 1.2 for k, v in truth.items()})
    _set(problem, {"instrument.n0": 2.5})
    fit.run()
    for name, value in truth.items():
        if not problem.get_parameter(name).fixed:
            assert problem.get_parameter(name).value == pytest.approx(value, rel=1e-3), name
