"""Curves with a known answer: the lag of every value, burst windows over chunks, filtered curves in the merger."""

from __future__ import annotations

import numpy as np
import pytest

from chisurf.core.fluorescence.fcs.correlate import lag_ticks
from chisurf.core.fluorescence.fcs.merge import compute_average_correlations

from ..correlator_model import METHODS, CorrelatorSettingsModel
from .streams import DEMO, poisson_spc

TICK_MS = DEMO["macro_resolution_s"] * 1e3


def _stream(tmp_path, **kwargs):
    from chisurf.plugins.core.formats.staging import open_tttr

    return open_tttr(str(poisson_spc(tmp_path, "a.spc", **kwargs)), "SPC-130")


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("lag", [5, 90, 150])
def test_photon_pairs_at_one_lag_are_drawn_at_that_lag(method, lag):
    """Sparse pairs, one photon in each detector: the curve's centre of mass is their distance.

    With the lower edges of its bins laurence was 4 to 5 % early at the two longer lags.
    """
    import tttrlib

    rng = np.random.default_rng(1)
    # the bins hold the pairs of a range of lags: a uniform spread of one bin width around the lag
    width = 1 if lag < 10 else 32
    first = np.cumsum(rng.integers(1 << 22, 1 << 23, 4000)).astype(np.uint64)
    spread = rng.integers(-width // 2, width // 2 + 1, len(first)) if width > 1 else 0
    second = (first.astype(np.int64) + lag + spread).astype(np.uint64)
    times = np.stack([first, second], 1).ravel()
    weights = np.tile([1.0, 0.0], len(first))
    correlator = tttrlib.Correlator(n_bins=9, n_casc=8)
    correlator.method = method
    correlator.set_macrotimes(times, times)
    correlator.set_weights(weights, 1.0 - weights)
    lags = lag_ticks(correlator.x_axis, method)
    pairs = np.asarray(correlator.get_corr(), dtype=float)[: len(lags)]
    assert np.sum(lags * pairs) / pairs.sum() == pytest.approx(np.mean(second - first), rel=0.02)


@pytest.mark.parametrize("splits", [1, 4])
def test_selected_windows_give_one_for_uncorrelated_photons_in_any_number_of_chunks(
    tmp_path, splits
):
    """Four chunks used to give G = 4: each was normalised by the observation time of all."""
    tttr = _stream(tmp_path, duration_s=1.0)
    ticks = np.asarray(tttr.macro_times).astype(np.int64)
    width = 200_000
    model = CorrelatorSettingsModel()
    model._tttr = tttr[np.flatnonzero((ticks // width) % 2 == 0)]
    model._photon_record = {"burst_selection": {"bounds": "inclusive"}}
    model._selected_tick_windows = [
        (i * width, (i + 1) * width) for i in range(0, int(ticks[-1] // width) + 1, 2)
    ]
    model.n_splits, model.channel_a, model.channel_b = splits, "0", "1"
    model.correlate_data()
    assert len(model._correlations) == splits
    merged = compute_average_correlations(model._correlations)
    used = (merged["x"] > 0.05) & (merged["x"] < 10.0)
    assert np.mean(merged["y"][used]) == pytest.approx(1.0, abs=0.02)
    assert sum(c["duration"] for c in model._correlations) == pytest.approx(
        sum(b - a for a, b in model._selected_tick_windows) * TICK_MS / 1e3, rel=1e-6
    )


@pytest.mark.parametrize("change", [{"method": "wahl"}, {"make_fine": True}])
def test_selected_windows_refuse_settings_they_cannot_normalise(tmp_path, change):
    model = CorrelatorSettingsModel()
    model._tttr = _stream(tmp_path, duration_s=0.1)
    model._photon_record = {"burst_selection": {"bounds": "inclusive"}}
    model._selected_tick_windows = [(0, 10**7)]
    for name, value in change.items():
        setattr(model, name, value)
    assert "laurence" in model.correlate_data()
    assert model._correlations == []


def test_filtered_curves_merge_with_error_bars(tmp_path):
    """The merger stopped with KeyError 'counts'."""
    model = CorrelatorSettingsModel()
    model._tttr = _stream(tmp_path, duration_s=1.0)
    ramp = np.linspace(0.0, 2.0, DEMO["micro_channels"])
    model.set_lifetime_filters(np.vstack([ramp, 2.0 - ramp]), ["a", "b"])
    model.n_splits = 4
    model.correlate_data()
    assert len(model._correlations) == 4
    merged = compute_average_correlations(model._correlations)
    assert merged["duration"] == pytest.approx(1.0, rel=0.02)
    assert merged["count_rate"] == pytest.approx(len(model._tttr) / 1e3, rel=0.02)
    assert np.all(merged["x"] > 0) and np.count_nonzero(merged["ey"]) > 100
