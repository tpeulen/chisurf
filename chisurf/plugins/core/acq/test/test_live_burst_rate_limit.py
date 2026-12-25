"""Above the smFRET limit the live burst selection pauses -- the window stays responsive -- and
the trace's bins grow; trace, decays and rates go on, the recording keeps every photon."""

from chisurf.plugins.core.acq.live.session import RecordSession
from chisurf.plugins.core.acq.live.sources import Population, SimulatedPieSource


def _session(limit_hz, seconds=4.0):
    src = SimulatedPieSource((Population(0.5, 0.5, 2.0),), duration_s=None, realtime=False, seed=3)
    session = RecordSession(src, duration_s=seconds, trace_window_s=1.0, trace_bin_s=1e-3)
    session.burst_max_rate_hz = limit_hz
    return session


def test_a_rate_above_the_limit_pauses_the_burst_selection_and_coarsens_the_trace():
    session = _session(limit_hz=1.0)          # any real rate is above 1 Hz
    session.start()
    result = session.wait(300)
    assert result is not None and not session.error, session.error
    assert session.bursts_paused and session.burst_pauses
    assert session.detected_rate_hz > 1.0
    assert result.bursts == 0                    # nothing went to the burst selection
    assert not result.analysis_complete          # the run says its bursts miss the span
    assert session.trace.bin_s >= 10e-3          # 1 ms set, 10x or 100x coarser
    assert session.burst_pause_text().startswith("Burst selection paused")
    assert sum(int(h.sum()) for h in session._channel_decays.values()) > 0   # decays go on


def test_below_the_limit_nothing_changes():
    session = _session(limit_hz=1e9)
    session.start()
    result = session.wait(300)
    assert not session.bursts_paused and not session.burst_pauses
    assert result.bursts > 0 and session.trace.bin_s == 1e-3


def test_above_the_limit_the_displays_take_every_kth_photon_counted_k_times():
    """The trace, the per-second totals and the decays keep their scale while decimated."""
    from types import SimpleNamespace

    import numpy as np

    session = _session(limit_hz=5e5)
    clock = session.source.info.macro_clock_s
    rng = np.random.default_rng(0)
    n, dt = 400_000, 0.1                       # 4 MHz
    for b in range(6):
        macro = np.sort(rng.integers(int(b * dt / clock), int((b + 1) * dt / clock), n)).astype(np.uint64)
        photons = SimpleNamespace(macro=macro, micro=rng.integers(0, 100, n).astype(np.uint16),
                                  channel=rng.integers(0, 4, n).astype(np.int8))
        session._received = (0, 0, int(macro[-1]))
        session._push(SimpleNamespace(photons=lambda p=photons: p))
    assert session.bursts_paused and session._trace_stride() == 8
    total = sum(int(h.sum()) for h in session._channel_decays.values())
    assert abs(total - 6 * n) / (6 * n) < 0.01           # the decays' scale is kept
    assert abs(int(session._per_second.sum()) - 6 * n) / (6 * n) < 0.01


def test_the_trace_coarsens_itself_to_what_a_plot_can_show():
    """A window of many fine bins is coarsened to at most TRACE_DRAW_BINS; above the smFRET
    limit 10x (readability: the photons are decimated there anyway), never 100x."""
    src = SimulatedPieSource((Population(0.5, 0.5, 2.0),), duration_s=None, realtime=False, seed=3)
    s = RecordSession(src, duration_s=1.0, trace_window_s=60.0, trace_bin_s=1e-3)
    assert s.trace.n_bins <= RecordSession.TRACE_DRAW_BINS
    s.set_trace(1.0, 1e-3)
    assert s._trace_coarsening() == 1.0
    s.burst_max_rate_hz, s.bursts_paused, s.detected_rate_hz = 5e5, True, 50e6   # 100x the limit
    assert s._trace_coarsening() == 10.0
