"""Errors of a maximum-entropy distribution: against the analytic case, a chain and repeats."""

from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.fluorescence_decay.maxent_decay.core import uncertainty
from chisurf.plugins.fluorescence_decay.maxent_decay.core.solver import (
    solve_fret_mem,
    solve_lifetime_mem,
)
from chisurf.plugins.fluorescence_decay.maxent_decay.demo import synthetic_example


@pytest.fixture(scope="module", params=["lifetime", "fret", "lifetime-tiny", "fret-tiny"])
def fitted_result(request):
    """Share one SDK evaluation for each scientific objective scenario."""
    return _fit_real_case(request.param)


def _fit_real_case(mode):
    """Fit real D0 and DA decays with fixed, declared instrument parameters."""
    folder = Path(__file__).resolve().parents[5] / "test/data/tcspc/EasyTau300"
    lifetime = mode.startswith("lifetime")
    name = "D0" if lifetime else "DA"
    data = np.loadtxt(folder / f"215-268 {name}.dat")
    lamp = np.loadtxt(folder / f"215-268 {name} irf.dat")[:, 1]
    options = dict(
        decay=data[:, 1],
        lamp=lamp,
        dt=np.diff(data[:, 0]).mean(),
        fitrange=(700, data.shape[0] - 1),
        max_iter=80,
        nu=0.001,
        background=5.0,
        irf_background=1.0,
        optimize_nuisance=False,
    )
    prior = None if lifetime else np.linspace(1.0, 3.0, 24)
    if mode.endswith("tiny"):
        prior = np.linspace(1.0, 3.0, 24)
        prior[[0, 1, 2]] = [1e-20, 0.0, -1.0]
    if lifetime:
        result = solve_lifetime_mem(tau=np.linspace(0.4, 8.0, 24), prior=prior, **options)
    else:
        result = solve_fret_mem(
            R=np.linspace(20.0, 100.0, 24),
            donly=[0.6, 3.6, 0.4, 4.1],
            x_donly=0.15,
            timeshift=0.7,
            lamp_scatter=0.0001,
            period=10.0,
            prior=prior,
            **options,
        )
    return result


def _reference(result, u):
    """Evaluate the SDK objective independently from the measured design."""
    counts = np.maximum(result["y"] - result["fit_additive"], 0.0).sum()
    design = result["Fi"] * result["sigma"][:, None]
    scale = counts * result["p"].size / design.sum()
    p = result["p"] * np.exp(u)
    p *= result["p"].sum() / p.sum()
    fractions = p / scale
    entropy = np.sum(fractions - result["prior"] - fractions * np.log(fractions / result["prior"]))
    target = (result["y"] - result["fit_additive"]) / result["sigma"]
    chi = np.mean((target - result["Fi"] @ p) ** 2)
    objective = chi - 0.5 * result["nu"] * entropy
    return scale, entropy, chi, objective, np.mean(target**2)


def test_exported_inputs_reconstruct_sdk_entropy_and_objective(fitted_result):
    """The scale comes from observables, not the returned amplitude sum."""
    scale, entropy, chi, objective, _ = _reference(fitted_result, np.zeros(24))
    assert scale > 1.0
    assert fitted_result["p"].sum() / scale != pytest.approx(1.0, abs=1e-3)
    assert entropy == pytest.approx(fitted_result["S"], rel=1e-10, abs=1e-10)
    assert chi == pytest.approx(fitted_result["chisq"], rel=1e-10)
    assert objective == pytest.approx(fitted_result["Q"], rel=1e-10)


def test_the_errors_take_the_entropy_in_the_units_of_the_solver(fitted_result):
    """At the solution the gradient of the function whose curvature gives the errors is zero."""
    result = fitted_result
    scale = uncertainty.amplitude_scale(result)
    assert scale == pytest.approx(_reference(result, np.zeros(24))[0], rel=1e-12)
    p, design = result["p"] / scale, result["Fi"] * scale
    target = (result["y"] - result["fit_additive"]) / result["sigma"]
    alpha = result["y"].size * result["nu"] / 4.0
    slope = design.T @ (design @ p - target) + alpha * np.log(p / result["prior"])
    assert np.abs(slope * p).max() < 1e-6 * np.abs(design.T @ target * p).max()


@pytest.mark.parametrize("missing", ["Fi", "y", "sigma", "fit_additive"])
def test_a_result_without_its_design_has_no_errors(fitted_result, missing):
    result = {key: value for key, value in fitted_result.items() if key != missing}
    with pytest.raises(ValueError, match=missing):
        uncertainty.mem_uncertainty(result)


@pytest.mark.parametrize("mode", ["lifetime-tiny", "fret-tiny"])
def test_tiny_positive_prior_is_distinct_from_nonpositive_floor(mode):
    """A real SDK fit retains the tiny raw weight instead of replacing it."""
    result = _fit_real_case(mode)
    prior = result["prior"]
    assert prior[0] / prior[1] == pytest.approx(1e-8, rel=1e-14, abs=0.0)
    assert prior[1] == prior[2]
    _, entropy, _, objective, _ = _reference(result, np.zeros(24))
    assert entropy == pytest.approx(result["S"], rel=1e-10, abs=1e-10)
    assert objective == pytest.approx(result["Q"], rel=1e-10)


CHANNELS, DT, WINDOW, BACKGROUND = 1024, 0.025, (40, 1000), 100.0
TIME = np.arange(CHANNELS) * DT
LAMP = 2e4 * np.exp(-0.5 * ((TIME - 2.0) / 0.08) ** 2)


def _peak(axis, mean, width):
    return np.exp(-0.5 * ((axis - mean) / width) ** 2)


def _decays(solve, truth, photons, seeds, **grid):
    """Simulated decays of the amplitudes *truth* on the grid of the solver."""
    flat = np.full(CHANNELS, 50.0)
    options = dict(background=BACKGROUND, irf_background=0.0, fitrange=WINDOW, **grid)
    basis = solve(flat, LAMP, DT, nu=1e-2, max_iter=5, errors=False, **options)
    signal = basis["Fi"] @ truth * basis["sigma"]
    expected = np.full(CHANNELS, BACKGROUND)
    expected[WINDOW[0] : WINDOW[1] + 1] += signal * photons / signal.sum()
    for seed in seeds:
        yield np.random.default_rng(seed).poisson(expected).astype(float), options


def _value(result, key, peak=None):
    row = next(r for r in result["derived"] if (r["key"], r["peak"]) == (key, peak))
    return row["value"], row["sd"]


def test_two_lifetimes_have_the_errors_of_a_least_squares_fit():
    """With two amplitudes and hardly any entropy the errors are those of linear least squares."""
    tau = np.array([1.0, 4.0])
    ((decay, options),) = _decays(solve_lifetime_mem, np.ones(2), 1e6, [1], tau=tau)
    result = solve_lifetime_mem(decay, LAMP, DT, nu=1e-6, **options)
    analytic = np.sqrt(np.diag(np.linalg.inv(result["Fi"].T @ result["Fi"])))
    np.testing.assert_allclose(result["p_sd"], analytic, rtol=0.01)
    assert analytic[0] / analytic[1] > 2.0  # the total is not held, else both are the same


def test_errors_agree_with_a_chain_over_the_same_posterior():
    """Metropolis steps in ``q = 2 sqrt(p)``, where the measure of the entropy is flat."""
    tau = np.linspace(1.0, 4.0, 4)
    truth = np.array([1.0, 2.0, 2.0, 1.0])
    ((decay, options),) = _decays(solve_lifetime_mem, truth, 3e6, [3], tau=tau)
    result = solve_lifetime_mem(decay, LAMP, DT, nu=1e-2, **options)
    scale = uncertainty.amplitude_scale(result)
    design = result["Fi"] * scale
    gram, slope = (
        design.T @ design,
        design.T @ ((result["y"] - result["fit_additive"]) / result["sigma"]),
    )
    alpha, prior = result["y"].size * result["nu"] / 4.0, result["prior"]

    def energy(q):
        p = np.maximum(q * q / 4.0, 1e-300)
        fit = 0.5 * np.einsum("wi,ij,wj->w", p, gram, p) - p @ slope
        return fit + alpha * (p * (np.log(p / prior) - 1.0)).sum(1)

    rng = np.random.default_rng(0)
    start = 2.0 * np.sqrt(result["p"] / scale)
    root = np.sqrt(result["p"] / scale)
    step = np.linalg.cholesky(result["p_cov"] / scale**2 / np.outer(root, root))
    q = start + 0.3 * rng.standard_normal((400, 4)) @ step.T
    current, kept = energy(q), []
    for i in range(1500):
        trial = q + 1.1 * rng.standard_normal(q.shape) @ step.T
        proposed = energy(trial)
        accept = np.log(rng.random(400)) < current - proposed
        q[accept], current[accept] = trial[accept], proposed[accept]
        if i >= 500 and i % 5 == 0:
            kept.append(q * q / 4.0 * scale)
    chain = np.concatenate(kept)
    np.testing.assert_allclose(result["p_sd"], chain.std(0), rtol=0.05)
    means = chain @ tau / chain.sum(1)
    assert _value(result, "mean")[1] == pytest.approx(means.std(), rel=0.05)


def test_the_true_mean_lifetime_is_inside_the_error_in_two_of_three_decays():
    """One broad distribution, 40 decays: 55 to 80 % of the intervals hold the truth."""
    tau = np.linspace(0.5, 6.0, 56)
    truth = _peak(tau, 2.5, 0.5)
    found = np.array(
        [
            _value(solve_lifetime_mem(decay, LAMP, DT, nu=1e-2, **options), "mean")
            for decay, options in _decays(solve_lifetime_mem, truth, 1.5e6, range(40), tau=tau)
        ]
    )
    inside = np.mean(np.abs(found[:, 0] - truth @ tau / truth.sum()) < found[:, 1])
    assert 0.55 <= inside <= 0.8
    assert found[:, 0].std(ddof=1) == pytest.approx(found[:, 1].mean(), rel=0.35)


def test_a_fitted_background_and_shift_widen_the_errors():
    tau = np.linspace(0.5, 6.0, 40)
    truth = _peak(tau, 1.2, 0.15) + _peak(tau, 4.0, 0.3)
    ((decay, options),) = _decays(solve_lifetime_mem, truth, 1.5e6, [2], tau=tau)
    held = solve_lifetime_mem(decay, LAMP, DT, nu=1e-2, **options)
    free = solve_lifetime_mem(decay, LAMP, DT, nu=1e-2, optimize_nuisance=True, **options)
    for key in ("mean", "mean_fluorescence"):
        assert _value(free, key)[1] > 1.15 * _value(held, key)[1]


R = np.linspace(20.0, 100.0, 56)
FRET = dict(R=R, donly=[1.0, 4.0], x_donly=0.1)
TAU = np.linspace(0.5, 6.0, 56)


@pytest.mark.parametrize("nu", [1e-2, 1e-5])
@pytest.mark.parametrize(
    "solve, truth, grid, count",
    [
        (solve_fret_mem, _peak(R, 50.0, 6.0), FRET, 1),
        (solve_fret_mem, _peak(R, 40.0, 3.0) + _peak(R, 60.0, 3.0), FRET, 2),
        (solve_lifetime_mem, _peak(TAU, 2.5, 0.5), {"tau": TAU}, 1),
        (solve_lifetime_mem, _peak(TAU, 1.2, 0.15) + _peak(TAU, 4.0, 0.3), {"tau": TAU}, 2),
    ],
    ids=["one distance", "two distances", "one lifetime", "two lifetimes"],
)
def test_only_peaks_that_the_decay_asks_for_are_listed(solve, truth, grid, count, nu):
    """Noise splits one broad distribution into several maxima; that is not two states."""
    split = 0
    for decay, options in _decays(solve, truth, 1.5e6, range(5), **grid):
        result = solve(decay, LAMP, DT, nu=nu, **options)
        p = result["p"]
        inner = (p[1:-1] > p[:-2]) & (p[1:-1] >= p[2:]) & (p[1:-1] > 0.05 * p.max())
        split += inner.sum() > count
        assert len(uncertainty.peaks(result)) == count
        listed = {row["peak"] for row in result["derived"] if row["peak"]}
        assert listed == (set(range(1, count + 1)) if count > 1 else set())
    assert split or nu > 1e-3  # the case is not empty: there were maxima to refuse


def test_a_spike_at_the_shortest_lifetime_does_not_move_the_peaks():
    """Two lifetimes, 1.0 and 4.5 ns; noise adds amplitude below the width of a channel.

    Joined with its neighbour, that spike left the cut between the two peaks beside itself (seeds 5
    and 14); a high one hid the peak at 4.5 ns, which was lower than 5 % of it (seed 37).
    """
    for seed in (5, 14, 37):
        t, counts, response = synthetic_example(seed)
        result = solve_lifetime_mem(
            counts, response, t[1] - t[0], tau=np.linspace(0.01, 6.0, 192), nu=1e-3
        )
        spike = result["p"][:2].max()  # at 0.01 or 0.04 ns, the channels are 0.05 ns wide
        assert spike == result["p"][:10].max() > 0.05 * result["p"].max(), "the spike"
        listed = {(row["key"], row["peak"]): row for row in result["derived"]}
        assert set(row["peak"] for row in result["derived"]) == {None, 1, 2}
        long = listed["peak_mean", 2]
        assert long["value"] == pytest.approx(4.5, abs=0.3)
        assert abs(long["value"] - 4.5) < 3.0 * long["sd"]
        assert listed["peak_share", 2]["value"] == pytest.approx(0.4, abs=0.2)


def test_the_command_and_the_typed_result_give_fit_and_errors(tmp_path):
    """Both failed or returned the measured decay as the fit, with residuals of zero."""
    import json

    from click.testing import CliRunner

    from chisurf.plugins.fluorescence_decay.maxent_decay.api.helpers import request_to_result
    from chisurf.plugins.fluorescence_decay.maxent_decay.api.models import MEMRequest, MEMSettings
    from chisurf.plugins.fluorescence_decay.maxent_decay.cli.cli import cli

    tau = np.linspace(0.5, 6.0, 24)
    ((decay, _),) = _decays(solve_lifetime_mem, _peak(tau, 2.5, 0.5), 1e6, [0], tau=tau)
    for name, curve in (("decay", decay), ("irf", LAMP)):
        np.savetxt(tmp_path / f"{name}.txt", np.column_stack((TIME, curve)))
    files = ["--decay", f"{tmp_path}/decay.txt", "--irf", f"{tmp_path}/irf.txt", "--dt", str(DT)]
    for command in (["lifetime", "--tau-bins", "24"], ["fret", "--r-bins", "24"]):
        run = CliRunner().invoke(cli, command + files)
        assert run.exit_code == 0, run.exception
        saved = json.loads(run.output)
        assert len(saved["p_sd"]) == 24 and saved["derived"][0]["key"] == "mean"

    request = MEMRequest(
        decay=decay.tolist(),
        irf=LAMP.tolist(),
        dt=DT,
        fitrange=WINDOW,
        settings=MEMSettings(tau_bins=24, tau_min=0.5, background=BACKGROUND, irf_background=0.0),
    )
    residuals = np.array(request_to_result(request).residuals)
    weighted = residuals / np.sqrt(np.maximum(decay[WINDOW[0] : WINDOW[1] + 1], 1.0))
    assert np.mean(weighted**2) == pytest.approx(1.0, abs=0.2)
