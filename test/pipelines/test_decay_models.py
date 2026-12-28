"""Energy migration and the mixture of measured species, against decays computed independently."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from test.pipelines.curves import DT, FINE, PERIOD, N, T, decay, irf, lifetime_fit
from test.pipelines.program import Program

R0, TAU0 = 52.0, 4.0
#: Two chromophores A (4 ns) and B (2.5 ns), 50 A apart with a width of 5 A.
PAIR = {
    "tA0": 4.0,
    "tD0": 2.5,  # the program's name of the lifetime of B
    "RDA0": 50.0,
    "s0": 5.0,
    "AtB": 1.0,
    "BtA": 0.3,
    "xA": 0.9,
    "xB": 0.1,
    "mA": 0.3,
    "mB": 0.7,
}


def _migration(counts, seed=None, background=2.0):
    """The coupled rate equations of both populations, solved per distance and averaged."""
    p, t = PAIR, (np.arange(N * FINE) + 0.5) * DT / FINE
    r = np.linspace(p["RDA0"] - 6.0 * p["s0"], p["RDA0"] + 6.0 * p["s0"], 241)
    weight = np.exp(-0.5 * ((r - p["RDA0"]) / p["s0"]) ** 2)
    y = np.zeros(t.size)
    for distance, share in zip(r, weight / weight.sum()):
        k = (R0 / distance) ** 6 / TAU0
        to_b, to_a = k * p["AtB"], k * p["BtA"]
        rates, vectors = np.linalg.eig(
            [[-1.0 / p["tA0"] - to_b, to_a], [to_b, -1.0 / p["tD0"] - to_a]]
        )
        amplitudes = np.array([p["mA"], p["mB"]]) @ vectors
        amplitudes = amplitudes * np.linalg.solve(vectors, [p["xA"], p["xB"]])
        for a, rate in zip(amplitudes, rates):
            y += share * a * np.exp(rate * t) / (1.0 - np.exp(rate * PERIOD))
    pulse = np.exp(-0.5 * ((t - 2.0) / 0.15) ** 2)
    y = np.fft.irfft(np.fft.rfft(pulse) * np.fft.rfft(y), t.size).reshape(N, FINE).sum(axis=1)
    y = counts * np.maximum(y, 0.0) / y.sum() + background
    if seed is not None:
        y = np.random.default_rng(seed).poisson(y).astype(float)
    data = DataCurve(x=T, y=y, ey=np.sqrt(np.maximum(y, 1.0)), name="migration")
    data.meta_data["excitation_period_ns"] = PERIOD
    return data


def _migration_fit(program, data):
    response = program.add("TCSPC", irf())
    fit = program.fit(program.add("TCSPC", data), "PDDEM: partial donor-donor energy migration")
    program.api.model_curve_set("convolve.irf", response, fit_uid=fit)
    program.group(fit).grouped_fits[0].fit_range = (0, N)
    program.model(fit).distance_axis.linear = True
    p = program.parameters(fit)
    for name, value in PAIR.items():
        p[name].value, p[name].fixed = value, True
    for name in ("x1", "x2"):  # one distance, not three
        p[name].value, p[name].fixed = 0.0, True
    p["timeshift"].value, p["timeshift"].fixed = 0.0, True
    return fit


def test_energy_migration_is_the_solution_of_its_rate_equations():
    program, data = Program(), _migration(1e7)
    fit = _migration_fit(program, data)
    program.run(fit)  # the number of photons and the background only
    model, seen = np.asarray(program.model(fit).y), slice(30, 300)  # behind the pulse
    np.testing.assert_allclose(model[seen], np.asarray(data.y)[seen], rtol=2e-3)


def test_the_distance_of_energy_migration():
    program = Program()
    fit = _migration_fit(program, _migration(2e6, seed=1))
    p = program.parameters(fit)
    for name, start in (("RDA0", 58.0), ("s0", 8.0)):
        p[name].value, p[name].fixed = start, False
    assert program.run(fit)["chi2r"] < 1.4
    p = program.parameters(fit)
    assert p["RDA0"].value == pytest.approx(50.0, abs=0.3)  # 16 runs scatter by 0.08
    assert p["s0"].value == pytest.approx(5.0, abs=0.8)  # by 0.18


@pytest.fixture
def mixture():
    """Two species measured alone, and a mixture with 30 % of the second; all fitted."""
    program = Program()
    members = [
        lifetime_fit(program, decay(1e6, i, (1.0, tau), background=2.0, name=f"species {i}"))
        for i, tau in enumerate((4.0, 1.2))
    ]
    for member in members:
        program.run(member)
    response = program.add("TCSPC", irf())
    mixed = decay(1e6, 5, (0.7, 4.0), (0.3, 1.2), background=2.0, name="mixture")
    fit = program.fit(program.add("TCSPC", mixed), "Lifetime mixture")
    program.api.model_curve_set("convolve.irf", response, fit_uid=fit)
    program.group(fit).grouped_fits[0].fit_range = (0, N)
    for member in members:
        program.model(fit).append_model(program.model(member))
    program.run(fit)
    return program, members, fit


def test_the_share_of_a_species_in_a_mixture(mixture):
    program, _, fit = mixture
    p = program.parameters(fit)
    first, second = p["x0"].value, p["x1"].value
    assert second / (first + second) == pytest.approx(0.3, abs=0.01)  # 12 runs scatter by 0.002
    assert program.info(fit)["chi2r"] < 1.4


def test_a_mixture_follows_its_species(mixture):
    """It kept the chi2r of its last run beside species that had changed since."""
    program, (first, _), fit = mixture
    done = program.info(fit)["chi2r"]
    assert done == pytest.approx(program.info(fit)["chi2r_current"])

    program.api.set_parameter_value("t0", 3.0, fit_uid=first)
    edited = program.info(fit)
    assert edited["chi2r"] is None and edited["chi2r_current"] > 10.0 * done

    program.run(first)  # back to 4 ns: the mixture is computed with the species as it is now
    again = program.info(fit)
    assert again["chi2r_current"] == pytest.approx(done, rel=1e-3)
    program.run(fit)
    assert program.info(fit)["chi2r"] == pytest.approx(done, rel=1e-3)


def test_a_project_keeps_the_species_of_a_mixture(mixture, tmp_path):
    program, (first, _), fit = mixture
    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    assert again.info(fit)["chi2r"] == pytest.approx(program.info(fit)["chi2r"], rel=1e-9)
    again.api.set_parameter_value("t0", 3.0, fit_uid=first)
    assert again.info(fit)["chi2r"] is None
    answer = again.api.remove_fits(fit_uids=[first])
    assert not answer["ok"] and "computes from" in answer["error"]
