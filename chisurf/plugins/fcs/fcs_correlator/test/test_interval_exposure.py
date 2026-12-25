"""Compare window exposure with an independent enumeration of tick pairs."""

import numpy as np
import pytest

from chisurf.plugins.fcs.fcs_correlator.interval_exposure import lag_bin_exposure


def test_exposure_matches_exact_pair_enumeration_with_large_timestamp_origin():
    spans = [(0, 5), (9, 14), (18, 22)]
    edges = [0, 1, 3, 7, 12, 25]
    ticks = [t for a, b in spans for t in range(a, b)]
    expected = [
        sum(lo <= b - a < hi for a in ticks for b in ticks) for lo, hi in zip(edges, edges[1:])
    ]
    assert lag_bin_exposure(spans, edges).tolist() == expected
    shifted = [(a + 10**15, b + 10**15) for a, b in spans]
    assert lag_bin_exposure(shifted, edges).tolist() == expected


def test_exposure_rejects_overlapping_windows():
    with pytest.raises(ValueError, match="overlap"):
        lag_bin_exposure([(0, 3), (2, 4)], [0, 1])


def test_stationary_photons_corrected_using_native_pair_counts():
    import tttrlib

    rng = np.random.default_rng(181)
    intervals = [(i, i + 5000) for i in range(0, 2_000_000, 10_000)]
    times = np.flatnonzero(rng.random(2_000_000) < 0.1).astype(np.uint64)
    times = times[(times // 5000) % 2 == 0]
    corr = tttrlib.Correlator(n_bins=4, n_casc=10)
    corr.method = "laurence"
    corr.set_macrotimes(times, times)
    corr.set_weights(np.ones(len(times)), np.ones(len(times)))
    edges = np.asarray(corr.x_axis, dtype=np.int64)
    raw = np.asarray(corr.get_corr(), dtype=float)
    exposure = np.asarray(lag_bin_exposure(intervals, edges), dtype=float)
    rate = len(times) / sum(b - a for a, b in intervals)
    normalized = raw[:-1] / (rate * rate * np.maximum(exposure, 1))
    assert np.allclose(normalized[5:30], 1.0, atol=0.04)
    assert np.mean(np.asarray(corr.correlation)[5:20]) > 1.5


def test_native_cross_correlation_bins_match_direct_ordered_pairs():
    """Check the native bin convention independently of its normalization."""
    import tttrlib

    rng = np.random.default_rng(10)
    a = np.flatnonzero(rng.random(10_000) < 0.08).astype(np.uint64)
    b = np.flatnonzero(rng.random(10_000) < 0.08).astype(np.uint64)
    corr = tttrlib.Correlator(n_bins=4, n_casc=6)
    corr.method = "laurence"
    corr.set_macrotimes(a, b)
    corr.set_weights(np.ones(len(a)), np.ones(len(b)))
    edges = np.asarray(corr.x_axis, dtype=np.int64)
    differences = b.astype(np.int64)[None, :] - a.astype(np.int64)[:, None]
    expected = [
        np.count_nonzero((differences >= lo) & (differences < hi))
        for lo, hi in zip(edges, edges[1:])
    ]
    np.testing.assert_array_equal(np.asarray(corr.get_corr())[:-1], expected)


def test_exposure_correction_retains_known_cross_correlation_peak():
    """Independent fixed windows preserve an injected three-tick correlation."""
    import tttrlib

    rng = np.random.default_rng(13)
    n_ticks = 2_000_000
    a = np.flatnonzero(rng.random(n_ticks) < 0.02).astype(np.uint64)
    independent = np.flatnonzero(rng.random(n_ticks) < 0.02).astype(np.uint64)
    b = np.sort(np.concatenate([independent, a[a < n_ticks - 3] + 3]))
    windows = [(i, i + 5000) for i in range(0, n_ticks, 10_000)]
    a, b = a[(a // 5000) % 2 == 0], b[(b // 5000) % 2 == 0]
    corr = tttrlib.Correlator(n_bins=4, n_casc=10)
    corr.method = "laurence"
    corr.set_macrotimes(a, b)
    corr.set_weights(np.ones(len(a)), np.ones(len(b)))
    edges = np.asarray(corr.x_axis, dtype=np.int64)
    exposure = np.asarray(lag_bin_exposure(windows, edges), dtype=float)
    duration = sum(stop - start for start, stop in windows)
    values = np.asarray(corr.get_corr(), dtype=float)[:-1] / (
        exposure * (len(a) / duration) * (len(b) / duration)
    )
    assert np.allclose(values[[0, 1, 2, 4, 5, 6, 7, 8]], 1.0, atol=0.08)
    assert 24.0 < values[3] < 28.0
