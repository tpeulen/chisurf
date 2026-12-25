"""The burst-variance engine BVA and SVA share (`core.fluorescence.burst.variance`).

The NumPy implementation is checked against hand arithmetic and against the binomial coverage
of its static bound; when the installed tttrlib has ``BurstVariance``, the two implementations
must agree to 1e-12 on every per-burst statistic and slice.
"""

from __future__ import annotations

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.burst import variance


def _stream(rng, n_bursts=80, burst_len=120, p_a=0.4):
    macro, a, b, first, last = [], [], [], [], []
    t = 0
    for _ in range(n_bursts):
        first.append(len(macro))
        for _ in range(burst_len):
            t += int(rng.integers(1, 4))
            macro.append(t)
            u = rng.random()
            gated = u >= 0.1
            in_a = gated and rng.random() < p_a
            a.append(in_a)
            b.append(gated and not in_a)
        last.append(len(macro) - 1)
        t += 100_000
    return (
        np.asarray(macro, np.int64),
        np.asarray(a),
        np.asarray(b),
        np.asarray(first),
        np.asarray(last),
    )


def _tttr(macro, a, b):
    chan = np.where(a, 1, np.where(b, 0, 2)).astype(np.int8)
    d = tttrlib.TTTR()
    d.append_events(
        macro.astype(np.uint64),
        np.zeros(macro.size, np.uint16),
        chan,
        np.zeros(macro.size, np.int8),
        False,
        0,
    )
    return d


def test_photon_slices_by_hand():
    # 7 gated photons: two whole 3-photon slices and a dropped partial one
    a = np.array([1, 0, 1, 0, 0, 1, 1], bool)
    b = ~a
    r = variance.burst_variance(
        [0], [6], a, b, mode="photons", photons_per_slice=3, ddof=1, native=False
    )
    # slices [1,0,1] and [0,0,1]; the 7th photon is the dropped partial slice
    np.testing.assert_allclose(r.mean, [(2 / 3 + 1 / 3) / 2])
    np.testing.assert_allclose(r.sd, [np.std([2 / 3, 1 / 3], ddof=1)])
    np.testing.assert_allclose(r.ratio, [3 / 6])
    assert r.n_slices.tolist() == [2] and r.slice_photons.tolist() == [3, 3]


def test_time_windows_drop_the_partial_one_and_align():
    macro = np.arange(0, 100, dtype=np.int64)  # one photon per tick
    a = (macro % 2) == 0
    r = variance.burst_variance(
        [0], [99], a, ~a, time_axis=macro, mode="time", window_ticks=30, native=False
    )
    assert r.n_slices.tolist() == [3]  # 0-29, 30-59, 60-89; 90-99 is partial
    r = variance.burst_variance(
        [0],
        [99],
        a,
        ~a,
        time_axis=macro,
        mode="time",
        window_ticks=30,
        align_ticks=25,
        native=False,
    )
    # whole multiples of 25 inside the burst: 25 ... 75, room for one 30-tick window (25-54)
    assert r.n_slices.tolist() == [1] and not r.tested.any()


def test_untested_bursts_classify_minus_one():
    rng = np.random.default_rng(1)
    macro, a, b, first, last = _stream(rng, n_bursts=5, burst_len=8)
    r = variance.burst_variance(
        first, last, a, b, mode="photons", photons_per_slice=50, native=False
    )
    assert not r.tested.any()
    assert np.all(variance.classify(r.sd, variance.static_bound(r)) == -1)


def test_static_bound_covers_static_bursts():
    rng = np.random.default_rng(2)
    macro, a, b, first, last = _stream(rng, n_bursts=300)
    r = variance.burst_variance(
        first, last, a, b, mode="photons", photons_per_slice=8, native=False
    )
    cls = variance.classify(r.sd, variance.static_bound(r, quantile=0.9, n_mc=400))
    ok = cls >= 0
    assert abs(float(np.mean(cls[ok] == 1)) - 0.9) < 0.05


@pytest.mark.skipif(variance.native_engine() is None, reason="tttrlib without BurstVariance")
@pytest.mark.parametrize("mode", ["photons", "time", "time_aligned", "anisotropy"])
def test_numpy_and_tttrlib_agree(mode):
    rng = np.random.default_rng(3)
    macro, a, b, first, last = _stream(rng)
    tttr = _tttr(macro, a, b)
    kw = {
        "photons": dict(mode="photons", photons_per_slice=7),
        "time": dict(mode="time", time_axis=macro, window_ticks=40.0, min_photons=4),
        "time_aligned": dict(
            mode="time", time_axis=macro, window_ticks=40.0, align_ticks=20.0, min_photons=4
        ),
        "anisotropy": dict(
            mode="photons",
            photons_per_slice=9,
            time_axis=macro,
            kind="anisotropy",
            g_factor=1.2,
            l1=0.03,
            l2=0.02,
        ),
    }[mode]
    if mode == "anisotropy" and not hasattr(variance.native_engine(), "set_statistic"):
        pytest.skip("tttrlib without BurstVariance.set_statistic")
    py = variance.burst_variance(first, last, a, b, native=False, **kw)
    cc = variance.burst_variance(first, last, a, b, tttr=tttr, native=True, **kw)
    for name in ("mean", "sd", "ratio", "chi2", "mean_slice_photons", "pooled"):
        np.testing.assert_allclose(
            getattr(cc, name),
            getattr(py, name),
            rtol=1e-12,
            atol=1e-12,
            equal_nan=True,
            err_msg=name,
        )
    for name in ("n_slices", "slice_photons", "slice_a", "slice_owner"):
        np.testing.assert_array_equal(getattr(cc, name), getattr(py, name), err_msg=name)
    if cc.slice_duration is not None:
        np.testing.assert_array_equal(cc.slice_duration, py.slice_duration)
    # the two bounds come from different generators: agree in distribution, not bit-for-bit
    b_py = variance.static_bound(py, n_mc=400)
    b_cc = variance.static_bound(cc, n_mc=400)
    ok = np.isfinite(b_py)
    assert np.median(np.abs(b_cc[ok] - b_py[ok]) / b_py[ok]) < 0.05


def test_declared_columns_cover_both_analyses():
    assert [c["column"] for c in variance.columns_of("bva")] == [
        "Proximity Ratio Mean",
        "SD(Proximity Ratio)",
        "BVA Class",
    ]
    assert [c["column"] for c in variance.columns_of("sva")] == ["SD(Sapp)", "SVA Class"]
    assert variance.stored({"SD(Proximity Ratio)": [0.1]}, "bva", "sd").tolist() == [0.1]
    assert variance.column("ava", "classes", "R|G") == "AVA Class R|G"


def test_background_aware_bound_reduces_false_dynamics():
    """Static bursts with background: the plain binomial bound over-flags, the background-aware
    one keeps the false-positive rate at 1 - quantile."""
    rng = np.random.default_rng(9)
    macro, a, b, first, last = [], [], [], [], []
    t = 0.0
    signal_rate, bg_b = 0.2, 0.05  # photons per tick: background only in B (donor-like)
    for _ in range(600):
        first.append(len(macro))
        # bursts of varying brightness: the background fraction differs between slices
        rate = signal_rate * rng.uniform(0.3, 1.5)
        for _ in range(int(rng.integers(60, 200))):
            total = rate + bg_b
            t += rng.exponential(1.0 / total)
            macro.append(int(t))
            if rng.random() < bg_b / total:
                a.append(False)
                b.append(True)
            else:
                in_a = rng.random() < 0.5
                a.append(in_a)
                b.append(not in_a)
        last.append(len(macro) - 1)
        t += 1e5
    macro = np.asarray(macro, np.int64)
    a, b = np.asarray(a), np.asarray(b)
    r = variance.burst_variance(
        first, last, a, b, mode="photons", photons_per_slice=8, time_axis=macro, native=False
    )
    plain = variance.classify(r.sd, variance.static_bound(r, quantile=0.95))
    aware = variance.classify(r.sd, variance.static_bound(r, quantile=0.95, background=(0.0, bg_b)))
    fp_plain = float(np.mean(plain[plain >= 0] == 0))
    fp_aware = float(np.mean(aware[aware >= 0] == 0))
    assert fp_aware < fp_plain
    assert abs(fp_aware - 0.05) < 0.03
