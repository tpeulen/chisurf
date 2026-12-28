"""A run's background: per-detector rates from the strict selection, stored with the run.

``chisurf.plugins.core.formats.fluorescence.run_background`` computes each detector's background rate from
the strict selection of background photons around a run's bursts and stores it as
``<run>/background`` (``Detector``, ``Rate`` kHz, ``Source``, ``Seconds``), derived from the
run's burst table. ndX reads it back as ``Bg_<detector>`` -- what it opens a run with.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

RUN = "sliding_window_All 0.1500#60"
RES_S = 1e-7


def _photons(seed=2, seconds=200.0, rates=(1.2, 0.8), bursts_hz=0.5):
    """A flat background on two detectors (channels 0, 1) and bright bursts on both."""
    rng = np.random.default_rng(seed)
    times, channels, bursts = [], [], []
    for ch, khz in enumerate(rates):
        t = rng.random(rng.poisson(khz * 1e3 * seconds)) * seconds
        times.append(t)
        channels.append(np.full(t.size, ch))
    for start in rng.random(int(bursts_hz * seconds)) * seconds:
        n = rng.poisson(120)
        t = start + rng.random(n) * 2e-3
        times.append(t)
        channels.append(rng.integers(0, 2, n))
        bursts.append((start, start + 2e-3))
    t = np.concatenate(times)
    ch = np.concatenate(channels)
    order = np.argsort(t, kind="stable")
    t, ch = t[order], ch[order]
    in_burst = np.zeros(t.size, bool)
    for lo, hi in bursts:
        in_burst[np.searchsorted(t, lo) : np.searchsorted(t, hi)] = True
    tttr = SimpleNamespace(
        macro_times=np.round(t / RES_S).astype(np.int64),
        routing_channel=ch.astype(np.int16),
        micro_times=np.zeros(t.size, dtype=np.int32),
        header=SimpleNamespace(macro_time_resolution=RES_S),
    )
    return tttr, in_burst


DETECTORS = {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}}


def test_each_detector_gets_its_own_rate():
    from chisurf.plugins.core.formats.fluorescence.run_background import strict_selection_rates

    tttr, in_burst = _photons()
    rates, info = strict_selection_rates(tttr, in_burst, DETECTORS)
    assert rates["G|G"] == pytest.approx(1.2, rel=0.08)
    assert rates["R|G"] == pytest.approx(0.8, rel=0.08)
    assert info["seconds"] > 0.5 * info["total_seconds"]


def _container(tmp_path):
    from chisurf.plugins.core.formats.fluorescence.burst_tree import OPERATION
    from chisurf.plugins.core.formats.pto import Measurement

    path = tmp_path / "m000.pto"
    with Measurement.create_empty(path, title="test") as m:
        m.put_table(
            f"{RUN}/bi4_bur/m000.bur",
            {
                "First Photon": np.arange(0, 100, 10, dtype=np.int64),
                "Last Photon": np.arange(5, 105, 10, dtype=np.int64),
                "Duration (ms)": np.full(10, 2.0),
            },
            artifact_kind="burst_table",
            operation_type=OPERATION,
            row_grain="burst",
            parameters={"min_photons": 60},
        )
    return path


def test_the_record_is_the_runs_and_ndx_reads_it(tmp_path):
    from chisurf.plugins.core.formats.fluorescence.run_background import (
        read_run_background,
        write_run_background,
    )
    from chisurf.plugins.core.formats.pto import Measurement

    path = _container(tmp_path)
    with Measurement.open(path, writable=True) as m:
        uid = write_run_background(
            m,
            RUN,
            {"G|G": 1.9, "R|G": 0.67, "R|R": float("nan")},
            "strict selection",
            seconds=120.0,
        )
        parents = m.parents(uid)
        assert m._f.find(f"{RUN}/bi4_bur/m000.bur") in parents  # linked to the run's bursts
    # writing again replaces it
    with Measurement.open(path, writable=True) as m:
        write_run_background(m, RUN, {"G|G": 2.0, "R|G": 0.7}, {"G|G": "buffer", "R|G": "model"})
        assert [str(o.name) for o in m._f.objects()].count(f"{RUN}/background") == 1
    back = read_run_background(path, RUN)
    assert back["G|G"] == {
        "rate_khz": 2.0,
        "source": "buffer",
        "seconds": pytest.approx(np.nan, nan_ok=True),
    }
    assert set(back) == {"G|G", "R|G"}

    ndx = pytest.importorskip("ndxplorer.analysis.fret_background")
    found = ndx.stored_background(str(path), RUN)
    assert found["G|G"]["rate"] == 2.0 and found["R|G"]["source"] == "model"
    assert ndx.stored_background_constants(str(path), RUN) == {"Bg_G|G": 2.0, "Bg_R|G": 0.7}


GATED = {
    "G|G": {"chs": [0, 1], "micro_time_ranges": [[100, 900], [2100, 2900]]},
    "R|G": {"chs": [2, 3], "micro_time_ranges": [[150, 950]]},
    "R|R": {"chs": [2, 3, 3], "micro_time_ranges": [[2000, 3000], [2500, 3500]]},
    "all": {"chs": [0, 1, 2, 3]},
}


def _stream(seed=3, seconds=120.0, rates=(1.1, 0.9), bursts_hz=0.5):
    """A real TTTR: flat background on four channels, bright bursts, micro times over 4096."""
    tttrlib = pytest.importorskip("tttrlib")
    tttr, in_burst = _photons(seed=seed, seconds=seconds, rates=rates, bursts_hz=bursts_hz)
    rng = np.random.default_rng(seed)
    n = len(tttr.macro_times)
    routing = (np.asarray(tttr.routing_channel) * 2 + rng.integers(0, 2, n)).astype(np.int8)
    stream = tttrlib.TTTR(
        tttr.macro_times.astype(np.uint64),
        rng.integers(0, 4096, n).astype(np.uint16),
        routing,
        np.zeros(n, dtype=np.int8),
    )
    stream.header.set_macro_time_resolution(RES_S)
    return stream, in_burst


def test_the_native_selection_gives_the_python_rates(monkeypatch):
    """The fused ``StrictBackground`` path (no photon mask, GIL released) and the Python mask keep
    the same photons over the same time; the rates differ only by the tail-rate fit's rounding
    (``np.polyfit`` against tttrlib's closed-form least squares, ~1e-11 relative on DNA13bp_3)."""
    from chisurf.core.fluorescence.burst import fused_pipeline
    from chisurf.plugins.core.formats.fluorescence import run_background as rb

    if not fused_pipeline.available():
        pytest.skip("tttrlib without the fused pipeline")
    stream, in_burst = _stream()
    monkeypatch.setenv(fused_pipeline.ENV, "1")
    native = rb.strict_selection_rates(stream, in_burst, GATED)
    monkeypatch.setenv(fused_pipeline.ENV, "0")
    python = rb.strict_selection_rates(stream, in_burst, GATED)
    (rates_n, info_n), (rates_p, info_p) = native, python
    assert rates_n and set(rates_n) == set(rates_p)
    for key in ("seconds", "total_seconds", "warning"):
        assert info_n[key] == info_p[key], key
    assert info_n["rate_scale"] == pytest.approx(info_p["rate_scale"], rel=1e-9)
    for det in rates_p:
        assert rates_n[det] == pytest.approx(rates_p[det], rel=1e-9)
        # what the rate scale multiplies is the count of kept photons over the kept time: equal
        assert rates_n[det] / info_n["rate_scale"] == pytest.approx(
            rates_p[det] / info_p["rate_scale"], rel=1e-15, abs=0.0
        )


@pytest.mark.parametrize("fused", ["1", "0"], ids=["native", "python"])
@pytest.mark.parametrize("bursts_hz", [0.5, 25.0, 60.0])
def test_many_bursts_do_not_hide_the_background(monkeypatch, bursts_hz, fused):
    """The step over a burst that was cut out is no gap of the background: with 25 bursts per second
    (the ALEX Suite's demo) those steps gave a start rate of a fifth, below which nothing was kept,
    and the rates came from one photon in 18 ms."""
    from chisurf.plugins.core.formats.fluorescence.run_background import strict_selection_rates

    monkeypatch.setenv("CHISURF_FUSED_BURST_PIPELINE", fused)
    stream, in_burst = _stream(seconds=30.0, rates=(1.5, 1.5), bursts_hz=bursts_hz)
    detectors = {"green": {"chs": [0, 1]}, "red": {"chs": [2, 3]}}
    rates, info = strict_selection_rates(stream, in_burst, detectors)
    assert not info["warning"] and info["seconds"] > 0.1 * info["total_seconds"]
    assert rates == {"green": pytest.approx(1.5, rel=0.05), "red": pytest.approx(1.5, rel=0.05)}


@pytest.mark.parametrize("fused", ["1", "0"], ids=["native", "python"])
def test_a_detector_without_background_has_the_rate_zero(monkeypatch, fused):
    """Nothing counted in long enough a time is measured, not undetermined."""
    from chisurf.plugins.core.formats.fluorescence.run_background import strict_selection_rates

    monkeypatch.setenv("CHISURF_FUSED_BURST_PIPELINE", fused)
    stream, in_burst = _stream(seconds=30.0, rates=(1.5, 0.0))
    detectors = {"green": {"chs": [0, 1]}, "red": {"chs": [2, 3]}}
    rates, info = strict_selection_rates(stream, in_burst, detectors)
    assert rates == {"green": pytest.approx(1.5, rel=0.05), "red": 0.0} and not info["warning"]
