"""Many seeds instead of one: no bias in the factors and rates, and honest uncertainties (slow)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from .conftest import search
from .test_burst_later_steps import K12, K21, TWO_STATES
from .test_burst_paths import FACTORS, command, efficiencies
from .truth import Truth, simulate

pytestmark = pytest.mark.slow
SEEDS = range(11, 17)


@pytest.mark.parametrize(
    "molecules, seconds, scatter",
    [(0.4, 100.0, 0.07), (2.0, 30.0, 0.07), (0.4, 400.0, 0.045), (1.0, 120.0, 0.035)],
    ids=["dilute-short", "dense-short", "dilute-long", "medium"],
)
def test_the_factors_are_right_on_average(molecules, seconds, scatter, workspace):
    """The mean over the seeds lies within the error of a mean (*scatter* of one gamma / sqrt 6,
    three times); the uncertainty stated for gamma is that scatter within a factor of two."""
    truth = Truth(excitation="pie", seconds=seconds, molecules=molecules)
    rows, stated = [], []
    for seed in SEEDS:
        photons = simulate(Truth(excitation="pie", seconds=seconds, molecules=molecules, seed=seed))
        (run,) = search([photons.write(workspace / f"m{seed}.ptu")], truth.setup("probe"))
        text = command("accurate_fret", run, "--as-json", "--no-store", "--estimate-background")
        result = json.loads(text.stdout)
        rows.append([result["factors"][n] for n in FACTORS] + efficiencies(result))
        stated.append(result["uncertainties"]["gamma"])
    alpha, beta, gamma, delta, low, high = np.mean(rows, axis=0)
    spread = np.std(rows, axis=0, ddof=1)[2]
    allowed = 3.0 * scatter / np.sqrt(len(SEEDS))
    assert gamma == pytest.approx(truth.gamma, abs=allowed)
    assert beta == pytest.approx(truth.beta, abs=2.0 * allowed)
    assert (alpha, delta) == (
        pytest.approx(truth.alpha, abs=0.01),
        pytest.approx(truth.delta, abs=0.01),
    )
    assert (low, high) == (pytest.approx(0.25, abs=0.02), pytest.approx(0.75, abs=0.02))
    assert spread < scatter and 0.5 < np.mean(stated) / spread < 2.0


def test_the_exchange_rates_over_seeds(workspace):
    """Overlapping molecules look like exchange: up to 30 % too fast on average, never too slow."""
    rates = []
    for seed in list(SEEDS)[:4]:
        photons = simulate(Truth(**{**TWO_STATES, "seed": seed}, k12=K12, k21=K21))
        (run,) = search([photons.write(workspace / f"m{seed}.ptu")], photons.truth.setup("probe"))
        fit = json.loads(command("burst_gs", run, "--as-json", "--states", "2").stdout)["fit"]
        rates.append((fit["rate_matrix"][1][0], fit["rate_matrix"][0][1]))
    k12, k21 = np.mean(rates, axis=0)
    assert 0.9 * K12 < k12 < 1.3 * K12 and 0.9 * K21 < k21 < 1.3 * K21
