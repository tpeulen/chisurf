"""Burst MLE's burst decay from one native pass gives the counts of the burst photons copied out.

``MleSession.burst_histograms`` (the decay every preview, floor, blind IRF and shift refinement
starts from) took ``tttr[burst photons]`` -- ~150 MB a file -- then histogrammed each
polarisation's channels. With the fused pipeline it is one ``BurstPipeline.decays`` call over
the bursts' runs (``fused_pipeline.burst_histograms``); the counts must be the same, for a
two-channel detector, a one-channel one, overlapping and touching bursts, and any binning (one
that does not divide the period: the photon path's last, partial bin is not there).
"""

from __future__ import annotations

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")

from chisurf.core.fluorescence.burst import fused_pipeline  # noqa: E402
from chisurf.plugins.burst.burst_mle_analysis.engine import (  # noqa: E402
    period_bins,
    vv_vh_period_histograms,
)
from test.core.test_fused_burst_pipeline import _stream  # noqa: E402

pytestmark = pytest.mark.skipif(
    not fused_pipeline.available(), reason="tttrlib without BurstPipeline"
)


def _runs(n, seed=2):
    rng = np.random.default_rng(seed)
    starts = np.sort(rng.choice(n - 400, 300, replace=False))
    lengths = rng.integers(1, 300, starts.size)  # some overlap or touch the next
    covered = np.zeros(n, dtype=bool)
    for s, length in zip(starts, lengths):
        covered[s : s + length] = True
    idx = np.flatnonzero(covered)
    breaks = np.flatnonzero(np.diff(idx) != 1)
    return idx, np.r_[idx[0], idx[breaks + 1]], np.r_[idx[breaks], idx[-1]]


@pytest.mark.parametrize("chs", [[3, 0], [2, 1], [1], [0, 1, 2, 3]])
@pytest.mark.parametrize("binning", [1, 4, 7])
def test_the_native_burst_histograms_are_those_of_the_copied_photons(chs, binning):
    tttr = _stream()
    idx, first, last = _runs(len(tttr))
    native = fused_pipeline.burst_histograms(
        tttr, first, last, chs, binning, period_bins(tttr, binning)
    )
    copied = vv_vh_period_histograms(tttr[idx], chs, binning)
    for a, b in zip(native, copied):
        assert a.dtype == b.dtype == np.float64
        np.testing.assert_array_equal(a, b)
    assert native[0].sum() > 0
