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
