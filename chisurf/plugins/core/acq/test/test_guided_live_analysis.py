"""Live reference curves and scalar checks use generated photons, not fixtures of results."""

import numpy as np

from chisurf.plugins.core.acq.live.sources import PhotonBatch


def test_live_reference_analysis_accumulates_rates_decays_correlations_and_honest_checks():
    from chisurf.plugins.core.acq.live.guided_analysis import GuidedLiveAnalysis

    rng = np.random.default_rng(9)
    ticks = np.cumsum(rng.integers(1, 100, 8000)).astype(np.uint64)
    micro = np.clip(rng.exponential(80, 8000), 0, 999).astype(np.uint16)
    channel = np.arange(8000, dtype=np.int8) % 2
    a = GuidedLiveAnalysis(1e-6, 8e-12, 1000, "green_reference")
    a.push(PhotonBatch(ticks, micro, channel))
    snap = a.snapshot()
    assert snap["stage"] == "green_reference"
    assert sum(int(h.sum()) for h in snap["decays"].values()) == 8000
    assert all(v["tau_s"].size > 0 for v in snap["correlations"].values())
    assert all(v > 0 for v in snap["rates_hz"].values())
    assert snap["quality"]
    assert any(r["status"] == "unverified" for r in snap["quality"]), (
        "unconfigured scientific limits must never pass"
    )


def test_rate_trace_uses_each_bin_while_summary_uses_the_whole_acquisition():
    from chisurf.plugins.core.acq.live.guided_analysis import GuidedLiveAnalysis

    a = GuidedLiveAnalysis(1e-6, 8e-12, 1000, "buffer")
    a.push(
        PhotonBatch(
            np.asarray([100, 200, 300], dtype=np.uint64),
            np.ones(3, dtype=np.uint16),
            np.zeros(3, dtype=np.int8),
        )
    )
    a.push(
        PhotonBatch(
            np.asarray([400], dtype=np.uint64),
            np.ones(1, dtype=np.uint16),
            np.zeros(1, dtype=np.int8),
        )
    )
    snap = a.snapshot()
    np.testing.assert_allclose(snap["rate_curves_hz"][0], [15000.0, 10000.0])
    np.testing.assert_allclose(snap["rates_hz"][0], 4 / 0.0003)
