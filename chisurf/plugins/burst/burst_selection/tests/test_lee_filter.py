"""Lee-filtered inter-photon-time burst search (the legacy Paris burstwise search)."""
import numpy as np

from chisurf.core.fluorescence.burst.lee import lee_burst_mask, lee_bursts, lee_filter
from chisurf.plugins.burst.burst_selection.api.models import (
    BurstFilterMode,
    LeeFilterSettings,
    PhotonFilterSettings,
)


def _trace(seed=1):
    """Background at 2 kHz (0.5 ms) with three bursts at 100 kHz (0.01 ms)."""
    rng = np.random.default_rng(seed)
    dt = rng.exponential(0.5, 3000)
    for start, size in ((500, 120), (1500, 80), (2400, 40)):
        dt[start:start + size] = rng.exponential(0.01, size)
    return np.r_[0.0, np.cumsum(dt)]


def test_lee_filter_is_a_local_mean_when_s0_dominates():
    dt = np.r_[np.full(50, 1.0), np.full(50, 3.0)]
    f = lee_filter(dt, m=5, s0=1e6)
    assert np.allclose(f[:40], 1.0) and np.allclose(f[60:], 3.0)


def test_bursts_core_minimum_and_plus_minus():
    t = _trace()
    b = lee_bursts(t, m=10, s0=10.0, threshold=0.1, min_photons=60, plus_minus=7)
    sizes = b[:, 1] - b[:, 0] + 1
    assert len(b) == 2                      # the 40-photon burst has a core below 60
    assert all(s >= 60 + 14 - 2 for s in sizes)
    assert b[0, 0] < 500 + 7 and b[0, 1] > 620


def test_mask_matches_bursts():
    t = _trace()
    kw = dict(m=10, s0=10.0, threshold=0.1, min_photons=60, plus_minus=7)
    mask = lee_burst_mask(t, **kw)
    b = lee_bursts(t, **kw)
    assert mask.sum() == int(sum(e - s + 1 for s, e in b))


def test_mode_and_settings_round_trip():
    s = PhotonFilterSettings(used_filter=BurstFilterMode.LEE,
                             lee_filter=LeeFilterSettings(threshold=0.07))
    assert BurstFilterMode("lee") is BurstFilterMode.LEE and s.lee_filter.m == 30


def test_tttrlib_search_equals_the_definition():
    """With a tttrlib that has 'lee', ChiSurf's mode runs it; same bursts as the numpy definition."""
    import pytest
    import tttrlib

    from chisurf.core.fluorescence.burst.lee import tttrlib_has_lee, tttrlib_lee_mask
    if not tttrlib_has_lee():
        pytest.skip("installed tttrlib has no 'lee' burst search")
    t_ms = _trace()
    ticks = np.round(t_ms * 1e-3 / 1e-9).astype(np.uint64)
    n = ticks.size
    tttr = tttrlib.TTTR(ticks, np.zeros(n, np.uint16), np.zeros(n, np.int8), np.zeros(n, np.int8))
    tttr.header.set_macro_time_resolution(1e-9)
    seen = np.asarray(tttr.macro_times, dtype=np.float64) * 1e-6        # ms
    kw = dict(m=10, s0=10.0, threshold=0.1, min_photons=60, plus_minus=7)
    assert np.array_equal(tttrlib_lee_mask(tttr, **kw), lee_burst_mask(seen, **kw))
