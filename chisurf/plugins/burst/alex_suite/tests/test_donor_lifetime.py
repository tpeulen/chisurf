"""The donor lifetime of the Simple mode is measured on the donor-only bursts, never assumed."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.burst.simulate import SmfretParameters, simulate_smfret
from chisurf.plugins.burst.accurate_fret import core
from chisurf.plugins.burst.alex_suite.api import auto


@pytest.fixture(scope="module")
def table():
    simulation = simulate_smfret(
        SmfretParameters(n_photons=400_000, seed=3, tau_d0=2.8, r0=52.0, alex_period=0.1)
    )
    return dict(simulation.burst_table(min_photons=50))


@pytest.fixture
def calibrated(monkeypatch):
    """``accurate_fret`` on a burst table in memory; returns what it stores and its note."""

    def run(table):
        stored = {}
        roles = ("i_dd", "i_da", "i_aa", "tau_f")
        monkeypatch.setattr(core, "read_burst_table", lambda _run: table)
        monkeypatch.setattr(
            core, "guess_columns", lambda names: {r: r for r in roles if r in names}
        )
        monkeypatch.setattr(
            core, "write_container", lambda _run, _result, parameters: stored.update(parameters)
        )
        monkeypatch.setattr(
            "chisurf.plugins.ndxplorer.calibration_bridge.background_from_container",
            lambda _run: {},
        )
        factors, note = auto.accurate_fret("run", 52.0, 2)
        return factors, note, stored

    return run


def test_it_is_that_of_the_donor_only_bursts(calibrated, table):
    """The pipeline used 4.0 ns for every sample; this donor has 2.8 ns."""
    _factors, note, stored = calibrated(table)
    assert stored["donor_lifetime"] == pytest.approx(2.8, abs=0.15)
    assert f"{stored['donor_lifetime']:.2f} ns" in note and "donor-only" in note


def test_without_burst_lifetimes_none_is_stored(calibrated, table):
    factors, note, stored = calibrated({k: v for k, v in table.items() if k != "tau_f"})
    assert stored["donor_lifetime"] is None and "no burst lifetimes" in note
    assert "none subtracted" in note  # nor does the run hold a background
    assert np.isfinite(factors["gamma"])


def test_too_few_donor_only_bursts_give_no_lifetime(calibrated, table, monkeypatch):
    monkeypatch.setattr(auto, "MIN_DONOR_ONLY", 10**6)
    _factors, note, stored = calibrated(table)
    assert stored["donor_lifetime"] is None and "too few" in note


def test_one_fret_population_gets_its_gamma_from_the_right_lifetime(calibrated):
    """gamma comes from the lifetimes then: with 4.0 ns it was 0.27, and E 0.70 instead of 0.5."""
    truth = SmfretParameters(
        efficiencies=(0.5,), n_photons=400_000, seed=3, tau_d0=2.8, r0=52.0, alex_period=0.1
    )
    bursts = dict(simulate_smfret(truth).burst_table(min_photons=50))
    factors, _note, stored = calibrated(bursts)
    assert stored["donor_lifetime"] == pytest.approx(2.8, abs=0.1)
    assert factors["gamma"] == pytest.approx(truth.gamma, abs=0.05)
    # without lifetimes nothing determines it, and the report says so
    _factors, note, _stored = calibrated({k: v for k, v in bursts.items() if k != "tau_f"})
    assert "gamma could not be determined" in note
