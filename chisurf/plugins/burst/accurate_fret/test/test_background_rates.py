"""The background is a rate per detector (Bg_G|G, Bg_R|G, Bg_R|R in kHz), as ndX names it.

A burst carries the rate times its duration (kHz x ms = counts), and a table read from a
measurement's container starts with the rates Burst Analysis stored there.
"""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.plugins.burst.accurate_fret import core as _core


def test_a_rate_is_taken_off_each_burst_times_its_duration():
    columns = {"Duration (ms)": np.array([1.0, 2.0, 4.0])}
    i_dd = np.array([10.0, 10.0, 10.0])
    i_da = np.array([5.0, 5.0, 5.0])
    (dd, da, aa), missing = _core.subtract_background([i_dd, i_da, None], (1.5, 2.0, 0.4), columns)
    np.testing.assert_allclose(dd, [8.5, 7.0, 4.0])
    # Not cut at 0: the bursts of a channel that is all background are 0 on average.
    np.testing.assert_allclose(da, [3.0, 1.0, -3.0])
    assert aa is None and missing == []
    removed = _core.removed_background([i_dd, i_da, None], [dd, da, aa])
    assert list(removed) == ["removed_da"]
    np.testing.assert_allclose(removed["removed_da"], [2.0, 4.0, 8.0])


def test_the_factors_do_not_depend_on_the_background_that_was_taken_off():
    """Donor-only, acceptor-only and two FRET populations of known factors: with 1, 3 and 1 kHz
    of background, delta is that of its 9000 acceptor-only bursts to 1.8 %."""
    truth = {"gamma": 0.8, "alpha": 0.07, "beta": 0.9, "delta": 0.05}
    rates, deltas = (1.0, 3.0, 1.0), []
    for seed in range(3):
        rng = np.random.default_rng(seed)
        sizes = {(0.0, 1, 0): 500, (0.0, 0, 1): 3000, (0.3, 1, 1): 1500, (0.75, 1, 1): 1500}
        kind = np.repeat(np.array(list(sizes), float), list(sizes.values()), axis=0)
        e, donor, acceptor = kind.T
        n, ms = len(e), rng.uniform(1.0, 3.0, len(e))
        photons = rng.gamma(4.0, 30.0, n) + 40.0
        dd = photons * (1 - e) / truth["gamma"] * donor
        aa = truth["beta"] * photons * acceptor
        da = photons * e * donor * acceptor + truth["alpha"] * dd + truth["delta"] * aa
        measured = [rng.poisson(v + r * ms).astype(float) for v, r in zip((dd, da, aa), rates)]
        left, _missing = _core.subtract_background(measured, rates, {"Duration (ms)": ms})
        result = _core.calibrate(
            *left,
            use_priors=False,
            n_bootstrap=5,
            removed=_core.removed_background(measured, left),
        )
        deltas.append(result.factors["delta"])
        for name, tolerance in (("gamma", 0.03), ("alpha", 0.01), ("beta", 0.03)):
            assert result.factors[name] == pytest.approx(truth[name], abs=tolerance), name
    assert np.mean(deltas) == pytest.approx(truth["delta"], rel=0.018)


def test_the_burst_duration_wins_and_no_duration_is_reported():
    """Every detector's background accumulates over the burst's Duration (ms); a detector's own
    span (its first to last photon) is read only from a table without it."""
    columns = {"Duration (G|G) (ms)": np.array([2.0]), "Duration (ms)": np.array([1.0])}
    (dd, da, _aa), missing = _core.subtract_background(
        [np.array([10.0]), np.array([10.0]), None], (1.0, 1.0, 0.0), columns
    )
    np.testing.assert_allclose(dd, [9.0])  # the burst's duration, not G|G's span
    np.testing.assert_allclose(da, [9.0])
    (dd, *_), missing = _core.subtract_background(
        [np.array([10.0]), None, None], (1.0, 0, 0), {"Duration (G|G) (ms)": np.array([2.0])}
    )
    np.testing.assert_allclose(dd, [8.0])  # no burst duration: the detector's span
    (dd, *_), missing = _core.subtract_background([np.array([10.0]), None, None], (1.0, 0, 0), {})
    np.testing.assert_allclose(dd, [10.0])
    assert missing == ["Bg_G|G"]


def test_a_table_from_a_container_starts_with_its_stored_rates(monkeypatch):
    from chisurf.plugins.burst.accurate_fret.gui.view_model import AccurateFretViewModel
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates
    from chisurf.plugins.ndxplorer import calibration_bridge

    stored = RunRates({"Bg_G|G": 1.79, "Bg_R|G": 0.69, "Bg_R|R": 0.43})
    monkeypatch.setattr(calibration_bridge, "background_from_container", lambda source: stored)
    model = AccurateFretViewModel()
    model.filename = "m000.pto/run"
    assert model.take_stored_background()
    assert (model.background_dd, model.background_da, model.background_aa) == pytest.approx(
        (1.79, 0.69, 0.43)
    )


def test_the_stored_rates_go_with_their_table_and_typed_ones_stay(monkeypatch):
    from chisurf.plugins.burst.accurate_fret.gui.view_model import AccurateFretViewModel
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates
    from chisurf.plugins.ndxplorer import calibration_bridge

    stored = {
        "a.pto/run": RunRates({"Bg_G|G": 1.79, "Bg_R|G": 0.69}),
        "b.pto/run": RunRates(reason="too little"),
    }
    monkeypatch.setattr(calibration_bridge, "background_from_container", stored.__getitem__)
    model = AccurateFretViewModel()
    model.filename = "a.pto/run"
    assert model.take_stored_background()
    model.background_da = 0.8  # typed over the stored one
    model.filename = "b.pto/run"
    assert not model.take_stored_background()
    assert (model.background_dd, model.background_da) == (0.0, 0.8)
    assert not model.background_note()  # a rate is typed in
    model.background_da = 0.0
    assert "too little. Nothing is subtracted" in model.background_note()


def test_a_rate_without_an_estimate_is_reported_and_leaves_the_channel():
    columns = {"Duration (ms)": np.array([1.0, 2.0])}
    (dd, da, _aa), missing = _core.subtract_background(
        [np.array([10.0, 10.0]), np.array([10.0, 10.0]), None], (float("nan"), 1.0, 0.0), columns
    )
    np.testing.assert_allclose(dd, [10.0, 10.0])  # NaN counts were every burst before
    np.testing.assert_allclose(da, [9.0, 8.0])
    assert missing == ["Bg_G|G"]


def test_rates_of_a_model_are_named_until_others_are_typed(monkeypatch):
    from chisurf.plugins.burst.accurate_fret.gui.view_model import AccurateFretViewModel
    from chisurf.plugins.core.formats.fluorescence.run_background import RunRates
    from chisurf.plugins.ndxplorer import calibration_bridge

    stored = RunRates({"Bg_G|G": 0.76}, modelled=True)
    monkeypatch.setattr(calibration_bridge, "background_from_container", lambda source: stored)
    model = AccurateFretViewModel()
    model.filename = "m000.pto/run"
    assert model.take_stored_background() and "model of Burst MLE" in model.background_note()
    model.background_dd = 0.9
    assert not model.background_note()
