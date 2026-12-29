"""One recording: a source read in a worker thread, analysed live, written to a PTU as it arrives.

:class:`RecordSession` is what the Record tool starts and stops. The worker thread reads batches
from the source, pushes them into the live burst analyzer (tttrlib's ``StreamingBurstAnalyzer``;
the measurement type is the :class:`~.setups.Experiment`'s preset) and into the
recording; the view takes
:meth:`RecordSession.snapshot` at its own pace (about 5 Hz) and never touches photons. When the run
ends -- its duration reached, the source exhausted, or :meth:`stop` -- the open burst is closed,
the PTU is finished, and :meth:`RecordSession.register` puts the result into the project: the PTU
as a photons dataset (linked or embedded by the project's *Add as* setting) and the bursts as a
run in that dataset's analysis container, a child row of it in the workspace.
"""

from __future__ import annotations

import datetime
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import tttrlib

from . import settings_file
from .settings_file import CHISURF_SETTINGS_TAG
from .setups import Experiment, default_setup
from .sources import PhotonSource

if TYPE_CHECKING:
    from .bounded_analysis import BoundedAnalysis
    from .fcs import LiveCorrelations

_log = logging.getLogger(__name__)

__all__ = ["RecordSession", "RunResult", "RUN_NAME", "quality_record"]

#: Name of a live run inside the analysis container (``<stem>.pto/live_bursts``).
RUN_NAME = "live_bursts"
#: How often the quality checker re-evaluates the run while it is measured.
QC_INTERVAL_S = 2.0
#: How long the view waits for the accumulators before it shows the last state again. The analysis
#: takes them back at once after each batch: without a wait a busy run would never show a new state.
SNAPSHOT_WAIT_S = 0.02

_PQ_PTU = 0  # tttrlib container type of PicoQuant PTU
_TY_F8 = 0x20000008
_TY_I8 = 0x10000008
_TY_ANSI = 0x4001FFFF
_REC_MULTIHARP_T3 = 0x00010304  # PicoQuant T3 record layout shared by HydraHarp v2 / MultiHarp


@dataclass
class RunResult:
    """What a finished recording left: the PTU, its bursts, and the workspace rows if registered."""

    ptu: Path | None
    table: dict[str, np.ndarray]
    photons: int
    bursts: int
    elapsed_s: float
    stop_reason: str
    dataset_uid: str = ""
    run_address: str = ""
    qc: dict | None = None
    analysis_complete: bool = True


_TY_BOOL = 0x00000008


#: Photons a µs-ALEX run keeps for its live window check.
ALEX_SAMPLE_PHOTONS = 2_000_000


def _tag_type(value) -> int:
    """The PicoQuant tag type of a typed header value."""
    if isinstance(value, bool):
        return _TY_BOOL
    if isinstance(value, (int, np.integer)):
        return _TY_I8
    if isinstance(value, float):
        return _TY_F8
    return _TY_ANSI


def _header(source_info, name: str, settings: dict | None = None, tags: dict | None = None):
    """A PTU header for the source's clocks (T3, MultiHarp record layout), with the run's
    acquisition settings document in the ``ChiSurf_AcquisitionSettings`` tag when given, and the
    extra typed *tags* (a scan's ``ImgHdr_*``)."""
    probe = tttrlib.TTTR()
    probe.append_events(
        np.zeros(1, np.uint64), np.zeros(1, np.uint16), np.zeros(1, np.int8), np.zeros(1, np.int8)
    )
    h = probe.header
    h.set_tag("MeasDesc_GlobalResolution", float(source_info.macro_clock_s), _TY_F8)
    h.set_tag("MeasDesc_Resolution", float(source_info.micro_res_s), _TY_F8)
    # The micro-time channels of one laser period and the laser (sync) rate: without them readers
    # take one channel per period (period == dt) and every lifetime fit of the recording fails.
    n_micro = int(getattr(source_info, "n_micro", 0) or 0)
    if n_micro > 0:
        h.set_tag("MeasDesc_NumberMicrotimes", n_micro, _TY_I8)
        h.set_tag(
            "TTResult_SyncRate",
            int(round(1.0 / (n_micro * float(source_info.micro_res_s)))),
            _TY_I8,
        )
    h.set_tag("TTResultFormat_TTTRRecType", _REC_MULTIHARP_T3, _TY_I8)
    h.set_tag("MeasDesc_RecordingMode", 3, _TY_I8)
    h.set_tag("File_Comment", f"ChiSurf live recording: {name}", _TY_ANSI)
    if settings:
        h.set_tag(CHISURF_SETTINGS_TAG, settings_file.dumps(settings), _TY_ANSI)
    for key, value in (tags or {}).items():
        h.set_tag(key, value if not isinstance(value, np.integer) else int(value), _tag_type(value))
    return h


def quality_record(qc: dict) -> dict:
    """The verdict as stored with a run: overall light and every check (JSON-safe)."""
    return {
        "checker": "fret_check",
        "level": qc.get("level", "grey"),
        "checks": [
            {k: str(c.get(k, "")) for k in ("name", "light", "value", "detail", "action")}
            for c in qc.get("checks", [])
        ],
    }


#: The span the per-input count rates are taken over (s): the last second, as a rate meter.
RATE_WINDOW_S = 1.0
#: the step of the detected rate that decides the smFRET limit (s)
RATE_STEP_S = 0.25


class RecordSession:
    """A source, a live burst analysis and a recording, run in one worker thread.

    Parameters
    ----------
    source : PhotonSource
    experiment : Experiment or None
        Setup, preset and burst rule; ``None`` is PIE with the default setup for the source's
        period.
    duration_s : float or None
        Stop after this much measurement time; ``None`` until :meth:`stop`.
    ptu_path : str or Path or None
        Where the photons are written while measuring; ``None`` records nothing (view only).
    name : str
        The dataset name in the workspace.
    settings : dict or None
        The run's acquisition settings document (``live.settings_file``), written into the
        recording's header as the ``ChiSurf_AcquisitionSettings`` tag so the measurement can be
        repeated from the file alone.
    """

    #: the correlator as set on the Settings' Correlation page; given by the model before start
    correlation_settings: dict

    def __init__(
        self,
        source: PhotonSource,
        experiment: Experiment | None = None,
        *,
        duration_s: float | None = None,
        ptu_path: str | Path | None = None,
        name: str = "",
        embed: bool = True,
        settings: dict | None = None,
        header_tags: dict | None = None,
        trace_window_s: float = 1.0,
        trace_bin_s: float = 1e-3,
        analyzer=None,
    ):
        self.source = source
        info = source.info
        #: typed tags the recording's header carries besides the settings (a scan's ImgHdr_*)
        self.header_tags = dict(header_tags or {})
        self.header_tags["ChiSurf_InterruptMarkers"] = (
            "v2: special marker 13=analysis pause,14=end pause; analysis remains incomplete; raw photons recorded; TCSPC clock and "
            "illumination unchanged; external markers must be disabled; timestamps are "
            "last observed source ticks at the acknowledged batch boundary; timer includes pauses"
        )
        self.experiment = experiment or Experiment(
            default_setup("pie", info.n_micro), "pie", name="default PIE"
        )
        self.duration_s = duration_s
        self.ptu_path = Path(ptu_path) if ptu_path else None
        self.name = name or datetime.datetime.now().strftime("record_%Y%m%d_%H%M%S")
        #: store the recording inside the project (a fresh recording's default) or link it
        self.embed = bool(embed)
        self.settings = settings
        self._dataset = None  # the photons dataset, built (hashed) in the background at stop
        import threading as _threading

        self._dataset_done = _threading.Event()
        self.analyzer = analyzer if analyzer is not None else self._make_analyzer()
        #: the running mirrored trace (last ``trace_window_s`` s in ``trace_bin_s`` bins)
        self.trace = self._make_trace(trace_window_s, trace_bin_s)
        #: total photons per whole second of the run (the checker's stability trace)
        self._per_second = np.zeros(0, dtype=np.int64)
        self._first_macro: int | None = None
        #: µs-ALEX: the first photons' macro times and channels, for the live window check (the
        #: alternation is in the macro time, which the analyzer's decays do not carry)
        self._alex_parts: list[tuple[np.ndarray, np.ndarray]] = []
        self._alex_count = 0
        #: the decay of every routing channel as it is (micro-time histogram over one period):
        #: the detectors' own decays, which the analyzer's per-detector, per-window streams sum
        self._channel_decays: dict[int, np.ndarray] = {}
        #: show the channel decays of the last this many seconds only (0: the whole run) -- the
        #: test mode's integration time; the slices are ``(end macro tick, {ch: histogram})``
        self.decay_window_s = 0.0
        #: the span the per-input count rates average over (s; Settings: Count rates)
        self.rate_window_s = RATE_WINDOW_S
        #: per-batch histograms ``(first tick, last tick, {ch: histogram})`` of the last
        #: max(decay window, RATE_WINDOW_S): the windowed decays and the per-input count rates
        self._decay_slices: list[tuple[int, int, dict[int, np.ndarray]]] = []
        #: the setup's correlations (detectors, their cross, polarisation pairs), built live;
        #: in a windowed (test) run the last completed integration interval is held for the view
        self._correlations: LiveCorrelations | None = None
        self._corr_held: dict | None = None
        self._corr_start: int | None = None
        self._lock = threading.Lock()
        self._trace_config_lock = threading.Lock()
        self._pending_trace: tuple[float, float] | None = None
        #: a burst search changed during the run (set_burst_search), applied by the worker
        self._pending_burst: Experiment | None = None
        #: when (s of received photons) the live analysis restarted on a changed burst search
        self.analysis_restarts: list[float] = []
        #: PIE: the per-input lifetime/anisotropy histograms beside the run's (live.lifetime)
        self.lifetimes = self._make_lifetimes()
        #: the smFRET limit (detected photons/s, all detectors): above it the burst selection is
        #: no single-molecule analysis any more and the costliest part of the live analysis --
        #: it pauses (trace, FCS, decays and rates go on) until the rate is back below 80 %; the
        #: trace's bins grow meanwhile. None: never paused. Set by the model before start.
        self.burst_max_rate_hz: float | None = None
        #: the rate the decision uses (photons/s over the last RATE_STEP_S), and the pause state
        self.detected_rate_hz = 0.0
        self.bursts_paused = False
        #: (start, end) s of the run with the burst selection paused (end None: still paused)
        self.burst_pauses: list[list] = []
        self._rate_acc: list[Any] = [0, None]  # photons, first tick of the current rate step
        self._trace_user = (float(trace_window_s), float(trace_bin_s))
        if self.trace is not None and self._trace_coarsening() != 1.0:  # a long window, fine bins
            self.trace.configure(
                float(trace_window_s), float(trace_bin_s) * self._trace_coarsening()
            )
        self._analysis: BoundedAnalysis | None = None
        self._last_snapshot = self.analyzer.snapshot()
        self._stop = threading.Event()
        self._source_stop_lock = threading.Lock()
        self._source_stopped = False
        self._pause_requested = threading.Event()
        self.paused = False
        self.paused_photons = 0
        # One immutable snapshot: (count, first tick, last tick).
        self._received: tuple[int, int | None, int | None] = (0, None, None)
        self._analysis_gap = False
        self.pause_error = ""
        self._last_seen_macro = 0
        self._reserved_marker_seen = False
        self._interrupt_used = False
        self._thread: threading.Thread | None = None
        self._writer = None
        self._recorder = None
        #: a device whose acquisition timer ends the run: the session does not cut its batches
        #: (a simulated source that accepts a duration ends its generation there, like a timer)
        self._self_timed = duration_s is not None and (
            bool(getattr(source, "stops_itself", False)) or hasattr(source, "duration_s")
        )
        if self._self_timed and hasattr(source, "duration_s"):
            source.duration_s = duration_s
        self.batches = 0
        self.dropped = 0
        self.stop_reason = ""
        self.error = ""
        self.result: RunResult | None = None
        self.started_at: float | None = None
        #: the quality checker's latest verdict (``live.qc.live_qc``), refreshed every QC_INTERVAL_S
        self.qc: dict | None = None
        self._qc_at = 0.0

    #: what the recording becomes in the workspace (the linked reader of this kind reads it)
    dataset_kind = "photons"

    def _make_analyzer(self):
        """The live analysis: the experiment's burst analyzer."""
        info = self.source.info
        return self.experiment.analyzer(info.macro_clock_s, info.micro_res_s, info.n_micro)

    def _make_trace(self, window_s: float, bin_s: float):
        """The running smFRET trace of the experiment's preset (donor up, acceptor down)."""
        from .trace import LiveTrace, trace_streams

        exp = self.experiment
        streams = getattr(self, "trace_streams_override", None) or trace_streams(
            exp.setup,
            exp.preset,
            donor=exp.donor,
            acceptor=exp.acceptor,
            prompt=exp.prompt,
            delay=exp.delay,
        )
        return LiveTrace(
            streams,
            macro_clock_s=self.source.info.macro_clock_s,
            window_s=window_s,
            bin_s=bin_s,
            alex_period_s=exp.alex_period_s if exp.preset == "alex" else None,
        )

    def set_trace_streams(self, streams) -> None:
        """The running trace's curves (Settings: Count rates, Plot), before :meth:`start`:
        *streams* (:class:`~chisurf.plugins.core.acq.live.trace.TraceStream`), or None for the
        preset's own (donor up, acceptor down)."""
        self.trace_streams_override = list(streams) if streams else None
        window_s, bin_s = self._trace_user
        self.trace = self._make_trace(window_s, bin_s * self._trace_coarsening())

    def set_trace(self, window_s: float, bin_s: float) -> None:
        """Change the running trace's span and bin width (it starts over)."""
        self._trace_user = (float(window_s), float(bin_s))
        bin_s = float(bin_s) * self._trace_coarsening()
        if self.trace is not None:
            # Never wait on a stalled analyzer from the UI. The worker applies the
            # most recent request immediately before its next batch.
            with self._trace_config_lock:
                self._pending_trace = (window_s, bin_s)

    def set_burst_search(
        self,
        min_photons: int,
        window_photons: int,
        window_time_s: float,
        algorithm: str = "sliding_window",
        min_significance: float = 6.0,
    ) -> None:
        """Change the burst search during the run: the live analysis restarts on the new rule
        with the next photons (tttrlib's analyzer takes its rule once, before any photon). The
        recording is untouched; the run's bursts so far stay in the PTU for any later analysis."""
        from dataclasses import replace as _replace

        from .setups import BurstParameters

        burst = BurstParameters(
            int(min_photons),
            int(window_photons),
            float(window_time_s),
            str(algorithm),
            float(min_significance),
        )
        if burst == self.experiment.burst:
            return
        with self._trace_config_lock:
            self._pending_burst = _replace(self.experiment, burst=burst)

    def _make_lifetimes(self):
        """The lifetime histograms' analyzer for this run (``None``: nothing to add)."""
        from .lifetime import LiveLifetimes

        return LiveLifetimes.for_session(self.experiment, self.source.info)

    def _restart_analysis(self, experiment) -> None:
        """Under the lock: a fresh analyzer of *experiment* for the photons from now on."""
        self.analyzer.flush()
        self.experiment = experiment
        self.analyzer = self._make_analyzer()
        self.lifetimes = self._make_lifetimes()
        count, first, last = self._received
        clock = float(self.source.info.macro_clock_s)
        elapsed = (
            (int(last) - int(first)) * clock if first is not None and last is not None else 0.0
        )
        self.analysis_restarts.append(round(float(elapsed), 3))

    #: the most bins the trace keeps in its window: what a plot can show (the bins are drawn
    #: per pixel column anyway); a finer setting is coarsened to it
    TRACE_DRAW_BINS = 2000

    def _trace_coarsening(self) -> float:
        """How much coarser the trace's bins are than set, chosen automatically: 10x above the
        smFRET limit (the photons are decimated there, so this is for readability, not cost),
        and in any case coarse enough that the window holds at most TRACE_DRAW_BINS bins."""
        limit = self.burst_max_rate_hz
        factor = 10.0 if (self.bursts_paused and limit) else 1.0
        window, bin_s = getattr(self, "_trace_user", (1.0, 1e-3))
        while bin_s > 0 and window / (bin_s * factor) > self.TRACE_DRAW_BINS:
            factor *= 2.0
        return factor

    def _watch_rate(self, macro) -> None:
        """The detected rate over steps of RATE_STEP_S; across the smFRET limit the burst
        selection pauses (above) or resumes (below 80 %), and the trace's bins follow."""
        if len(macro) == 0:
            return
        clock = float(self.source.info.macro_clock_s)
        acc = self._rate_acc
        if acc[1] is None:
            acc[1] = int(macro[0])
        acc[0] += len(macro)
        span = (int(macro[-1]) - acc[1]) * clock
        if span < RATE_STEP_S:
            return
        self.detected_rate_hz = acc[0] / span
        self._rate_acc = [0, int(macro[-1])]
        limit = self.burst_max_rate_hz
        if not limit:
            return
        coarse = self._trace_coarsening()
        now = self._elapsed_received()
        if not self.bursts_paused and self.detected_rate_hz > limit:
            self.bursts_paused = True
            self.burst_pauses.append([round(now, 3), None])
            self._analysis_gap = True  # the run's bursts miss the paused span (the PTU has it)
        elif self.bursts_paused and self.detected_rate_hz < 0.8 * limit:
            self.bursts_paused = False
            self.burst_pauses[-1][1] = round(now, 3)
        if self.trace is not None and self._trace_coarsening() != coarse:
            window, bin_s = self._trace_user
            self.trace.configure(window, bin_s * self._trace_coarsening())

    def _trace_stride(self) -> int:
        """While the burst selection is paused the trace takes every k-th photon, at most the
        smFRET limit's rate of them: its cost stays bounded however bright the sample."""
        limit = self.burst_max_rate_hz
        if not self.bursts_paused or not limit:
            return 1
        return max(1, int(self.detected_rate_hz // limit))

    def _elapsed_received(self) -> float:
        count, first, last = self._received
        clock = float(self.source.info.macro_clock_s)
        return (int(last) - int(first)) * clock if first is not None and last is not None else 0.0

    def burst_pause_text(self) -> str:
        """What the view says while the burst selection is paused ('' otherwise)."""
        if not self.bursts_paused:
            return ""
        return (
            f"Burst selection paused: {self.detected_rate_hz / 1e3:.0f} kHz is above the smFRET "
            f"limit of {(self.burst_max_rate_hz or 0.0) / 1e3:.0f} kHz -- trace, FCS and rates only "
            f"(trace bins x{self._trace_coarsening():.0f}); the recording has every photon"
        )

    def _push(self, batch) -> None:
        """Feed one batch to the live analysis (called under the lock): photons only. Above
        the smFRET limit the burst selection and the per-burst lifetimes are left out."""
        photons = batch.photons()
        self._watch_rate(photons.macro)
        if not self.bursts_paused:
            self.analyzer.push_np(photons.macro, photons.micro, photons.channel.astype(np.int32))
            if getattr(self, "lifetimes", None) is not None:
                self.lifetimes.push(photons.macro, photons.micro, photons.channel)
        # above the smFRET limit the trace, the per-second totals, the decays and the count rates
        # are displays: every k-th photon, counted k times -- their cost stays at the limit's rate
        # however bright the sample (the recording and the correlator get every photon)
        k = self._trace_stride()
        macro, micro, channel = (
            (photons.macro[::k], photons.micro[::k], photons.channel[::k])
            if k > 1
            else (photons.macro, photons.micro, photons.channel)
        )
        if self.trace is not None:
            self.trace.push(macro, micro, channel, weight=k)
        self._count_seconds(macro, self.source.info.macro_clock_s, weight=k)
        self._count_channel_decays(channel, micro, macro, weight=k)
        self._correlate(photons.macro, photons.channel)
        if self.experiment.preset == "alex" and self._alex_count < ALEX_SAMPLE_PHOTONS:
            self._alex_parts.append(
                (np.array(photons.macro, copy=True), np.array(photons.channel, copy=True))
            )
            self._alex_count += len(photons.macro)

    def _count_channel_decays(self, channel, micro, macro=None, weight: int = 1) -> None:
        """Add a batch's micro times to the decay of each routing channel (and, for a windowed
        view, keep the batch's histograms as one time slice)."""
        n = max(1, int(self.source.info.n_micro))
        channel, micro = np.asarray(channel), np.asarray(micro)
        if channel.size == 0:
            return
        part: dict[int, np.ndarray] = {}
        # one histogram over (channel, micro time) for all channels: no per-channel masks
        ch = channel.astype(np.int64)
        ok = (micro < n) & (ch >= 0)
        lo = int(ch[ok].min()) if ok.any() else 0
        flat = np.bincount((ch[ok] - lo) * n + micro[ok].astype(np.int64))
        flat = np.pad(flat, (0, (-len(flat)) % n)).reshape(-1, n) * weight
        for k in np.flatnonzero(flat.any(axis=1)):
            h = flat[k]
            c = int(k) + lo
            part[c] = h
            acc = self._channel_decays.get(c)
            self._channel_decays[c] = h.copy() if acc is None else acc + h
        if macro is None or not len(macro):
            return
        macro = np.asarray(macro)
        start, end = int(macro[0]), int(macro[-1])
        self._decay_slices.append((start, end, part))
        keep_s = max(float(self.decay_window_s or 0.0), float(self.rate_window_s))
        keep = end - keep_s / max(self.source.info.macro_clock_s, 1e-15)
        while self._decay_slices and self._decay_slices[0][1] < keep:
            self._decay_slices.pop(0)

    def _recent(self, seconds: float) -> tuple[dict[int, np.ndarray], float]:
        """The channel histograms of the last *seconds* of slices, and the time they span."""
        if not self._decay_slices:
            return {}, 0.0
        end = self._decay_slices[-1][1]
        since = end - seconds / max(self.source.info.macro_clock_s, 1e-15)
        out: dict[int, np.ndarray] = {}
        first = end
        for s0, s1, part in self._decay_slices:
            if s1 < since:
                continue
            first = min(first, s0)
            for ch, h in part.items():
                out[ch] = h.copy() if ch not in out else out[ch] + h
        return out, max(0.0, (end - first) * self.source.info.macro_clock_s)

    def _correlate(self, macro, channel) -> None:
        """Hand a batch to the correlation worker, never waiting for it.

        The correlators run on a thread of their own (tttrlib's push releases the GIL, so on
        another core): the acquisition and the live analysis go on whatever the correlation
        costs. A batch that finds the worker's queue full is skipped and counted
        (``correlation_gaps`` in the snapshot) -- the curve misses those photons, the recording
        does not."""
        import queue
        import threading

        macro = np.asarray(macro)
        if not len(macro):
            return
        if getattr(self, "_corr_queue", None) is None:
            self._corr_queue: queue.Queue = queue.Queue(maxsize=16)
            self._corr_lock = threading.Lock()
            self.correlation_gaps = 0
            self._corr_thread = threading.Thread(
                target=self._correlation_worker, daemon=True, name="live-correlation"
            )
            self._corr_thread.start()
        # the worker behind (its queue filling): a random subset of the photons, not whole batches
        # skipped -- random thinning keeps the normalised G(tau) (and N); every k-th photon would
        # not (a dip at short lags). The curves' count rates are scaled back by the fraction kept.
        backlog = self._corr_queue.qsize()
        keep = 1.0 if backlog < 4 else 0.5 if backlog < 8 else 0.25 if backlog < 12 else 0.125
        channel = np.asarray(channel)
        if keep < 1.0:
            rng = self.__dict__.setdefault("_corr_rng", np.random.default_rng())
            pick = rng.random(len(macro)) < keep
            macro, channel = macro[pick], channel[pick]
            self.correlation_thinned = keep
        else:
            self.correlation_thinned = 1.0
        try:
            self._corr_queue.put_nowait(
                (np.array(macro, copy=True), np.array(channel, copy=True), keep)
            )
        except queue.Full:
            self.correlation_gaps += 1

    def _correlation_worker(self) -> None:
        import queue

        while True:
            try:
                item = self._corr_queue.get(timeout=0.5)
            except queue.Empty:
                if not getattr(self, "running", False):
                    return  # the run is over and nothing is queued: the worker ends with it
                continue
            try:
                if item is None:
                    return
                macro, channel, *kept = item
                with self._corr_lock:
                    self._correlate_now(macro, channel, weight=1.0 / kept[0] if kept else 1.0)
            except Exception:  # noqa: BLE001 - a correlation that fails leaves the run alone
                pass
            finally:
                self._corr_queue.task_done()

    def finish_correlations(self, timeout_s: float = 30.0) -> None:
        """Wait (up to *timeout_s*) until the worker has correlated every queued batch, then
        let it end: the run's correlations are complete."""
        import time as _time

        q = getattr(self, "_corr_queue", None)
        if q is None or not getattr(self, "_corr_thread", None) or not self._corr_thread.is_alive():
            return
        end = _time.monotonic() + float(timeout_s)
        while q.unfinished_tasks and _time.monotonic() < end:
            _time.sleep(0.01)
        try:
            q.put_nowait(None)
        except Exception:  # noqa: BLE001 - a full queue at the timeout: the daemon thread stays
            pass

    def _correlate_now(self, macro, channel, weight: float = 1.0) -> None:
        """Feed the setup's live correlations (made on the first batch). *weight*: how many
        photons each one stands for (a thinned batch)."""
        if self._correlations is None:
            from .fcs import LiveCorrelations

            setup = getattr(getattr(self, "experiment", None), "setup", None)
            # the correlator as the Settings' Correlation page set it (the model gives the session
            # ``correlation_settings`` before it starts)
            cs = dict(getattr(self, "correlation_settings", None) or {})
            self._correlations = LiveCorrelations(
                self.source.info.macro_clock_s,
                setup,
                n_bins=int(cs.get("n_bins", 8)),
                n_casc=int(cs.get("n_casc", 25)),
                combinations=str(cs.get("combinations", "setup")),
                max_lag_fraction=float(cs.get("max_lag_fraction", 0.1)),
                min_lag_s=float(cs.get("min_lag_s", 5e-6)),
                only=cs.get("only"),
            )
        window = float(self.decay_window_s or 0.0)
        if window > 0:
            first, last = int(macro[0]), int(macro[-1])
            if self._corr_start is None:
                self._corr_start = first
            elif (last - self._corr_start) * self.source.info.macro_clock_s >= window:
                self._correlations.flush()
                self._corr_held = self._correlations.snapshot()
                self._correlations.clear()
                self._corr_start = first
        else:
            self._corr_held, self._corr_start = None, None
        self._correlations.push_np(macro, channel, weight=weight)

    def _correlation_snapshot(self) -> dict:
        if self._correlations is None:
            return {}
        lock = getattr(self, "_corr_lock", None)
        if lock is None:
            return self._correlation_snapshot_now()
        with lock:
            return self._correlation_snapshot_now()

    def _correlation_snapshot_now(self) -> dict:
        if self._correlations is None:
            return {}
        if self._corr_held is not None and self.decay_window_s:
            return dict(self._corr_held)
        return self._correlations.snapshot()

    def analysis_snapshot(self) -> dict:
        """The live analysis' accumulators for the view (an FCS test run holds its last interval)."""
        return self.analyzer.snapshot()

    def _windowed_channel_decays(self) -> dict[int, np.ndarray]:
        """The channel decays the view shows: the last :attr:`decay_window_s` (or the run)."""
        if not (self.decay_window_s and self._decay_slices):
            return {ch: h.copy() for ch, h in self._channel_decays.items()}
        return self._recent(float(self.decay_window_s))[0]

    def _capture_batch(self, batch) -> None:
        """Capture-path safety hook, independent of optional analysis."""

    def _flush_analysis(self) -> None:
        with self._lock:
            self.analyzer.flush()

    def _analyze_batch(self, batch) -> None:
        with self._trace_config_lock:
            pending, self._pending_trace = self._pending_trace, None
            burst, self._pending_burst = self._pending_burst, None
        with self._lock:
            if pending is not None and self.trace is not None:
                self.trace.configure(*pending)
            if burst is not None:
                self._restart_analysis(burst)
            self._push(batch)
            self.batches += 1
        if time.monotonic() - self._qc_at >= QC_INTERVAL_S:
            self._qc_at = time.monotonic()
            self._update_qc()

    def alex_photons(self) -> tuple[np.ndarray, np.ndarray]:
        """µs-ALEX runs: ``(macro times, routing channels)`` of the first photons (up to
        :data:`ALEX_SAMPLE_PHOTONS`) -- what the live window check folds; empty otherwise."""
        with self._lock:
            parts = list(self._alex_parts)
        if not parts:
            return np.zeros(0, np.uint64), np.zeros(0, np.int8)
        return (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))

    # -- control --------------------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Open the PTU, start the source and the worker thread."""
        if self.running:
            return
        if self.ptu_path is not None and hasattr(self.source, "make_recorder"):
            # a device records its own raw records, header and all
            self.ptu_path.parent.mkdir(parents=True, exist_ok=True)
            extra = dict(self.header_tags)
            if self.settings:
                extra[CHISURF_SETTINGS_TAG] = settings_file.dumps(self.settings)
            self._recorder = self.source.make_recorder(
                self.ptu_path, self.name, extra=extra or None
            )
        elif self.ptu_path is not None:
            self.ptu_path.parent.mkdir(parents=True, exist_ok=True)
            writer = tttrlib.RecordStreamWriter(_PQ_PTU)
            if not writer.create(
                str(self.ptu_path),
                _header(self.source.info, self.name, self.settings, self.header_tags),
                self.name,
            ):
                raise OSError(f"cannot write {self.ptu_path}: {writer.error()}")
            writer.set_auto_checkpoint(200_000)
            self._writer = writer
        self.source.start()
        from .bounded_analysis import BoundedAnalysis

        self._analysis = BoundedAnalysis(
            self._analyze_batch, self._flush_analysis, capacity=16, max_batch_events=500_000
        )
        self.started_at = time.monotonic()
        self._thread = threading.Thread(target=self._run, name="record-session", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop measuring; the worker closes the open burst and the file."""
        if not self.stop_reason:
            self.stop_reason = "stopped"
        self._stop.set()

    def _stop_source(self):
        """Stop the underlying source once, including natural and requested stops."""
        with self._source_stop_lock:
            if self._source_stopped:
                return
            self._source_stopped = True
            self.source.stop()

    def pause(self) -> bool:
        """Pause live analysis at a batch boundary; raw recording and the TCSPC clock continue.

        The source keeps draining. Illumination and the hardware timer are unchanged.
        External markers must be disabled so software markers cannot be misidentified.
        """
        self.pause_error = ""
        if not self.running or self._stop.is_set():
            self.pause_error = "No active recording."
            return False
        device = getattr(self.source, "device", None)
        if device is not None:
            try:
                if int(device.get_parameter("marker_enable", -1)) != 0:
                    raise ValueError("Disable external markers before pausing live analysis.")
            except Exception as exc:
                self.pause_error = f"Cannot reserve interruption markers: {exc}"
                return False
        if self._reserved_marker_seen:
            self.pause_error = (
                "The input uses reserved marker 13 or 14; analysis pause is unavailable."
            )
            return False
        self._pause_requested.set()
        return True

    def resume(self) -> bool:
        """End the marked pause; analysis stays incomplete while raw recording continues."""
        if not self.running or self._stop.is_set():
            return False
        self._pause_requested.clear()
        return True

    def _write_batch(self, batch) -> None:
        """Submit every saved event and surface a writer refusal as data loss."""
        if self._recorder is not None:
            if not self._recorder.write(batch):
                raise OSError("The device PTU writer refused an event batch.")
        if self._writer is not None and len(batch):
            events = batch.event if batch.event is not None else np.zeros(len(batch), np.int8)
            if not self._writer.submit_events(batch.macro, batch.micro, batch.channel, events):
                self.dropped += 1
                raise OSError("The PTU writer refused an event batch.")
        # Count accepted source photons independently of optional live analysis.
        photons = batch.photons()
        if len(photons):
            count, first, _last = self._received
            first = int(photons.macro[0]) if first is None else first
            self._received = (count + len(photons), first, int(photons.macro[-1]))

    def _interrupt_marker(self, channel: int) -> None:
        """Write a real PTU special event; never feed software markers to burst analysis."""
        from .sources import PhotonBatch

        raw = None
        if self._recorder is not None:
            import phacq

            raw = np.zeros(1, dtype=phacq.EVENT_DTYPE)
            raw["macro_time"] = self._last_seen_macro
            raw["channel"] = channel
            raw["flags"] = phacq.kEventFlagMarker
        self._write_batch(
            PhotonBatch(
                np.array([self._last_seen_macro], np.uint64),
                np.zeros(1, np.uint16),
                np.array([channel], np.int8),
                raw=raw,
                event=np.ones(1, np.int8),
            )
        )

    def wait(self, timeout: float | None = None) -> RunResult | None:
        if self._thread is not None:
            self._thread.join(timeout)
        return self.result

    # -- the worker ----------------------------------------------------------------------------
    def _run(self) -> None:
        clock = self.source.info.macro_clock_s
        t0 = None
        drain_deadline = None
        collision_error = None
        capture_error = None

        def capture_safety(batch):
            nonlocal capture_error
            if capture_error is not None:
                return
            try:
                self._capture_batch(batch)
            except Exception as exc:
                capture_error = f"Capture safety failed: {type(exc).__name__}: {exc}"
                self._analysis_gap = True
                if self._analysis is not None:
                    self._analysis.disable(capture_error)
                self._stop.set()

        try:
            while True:
                if self._stop.is_set():
                    if drain_deadline is None:
                        self._stop_source()
                        if not getattr(self.source, "drain_after_stop", False):
                            break
                        drain_deadline = time.monotonic() + 5.0
                    if self.source.finished:
                        break
                    if time.monotonic() >= drain_deadline:
                        raise TimeoutError(
                            "Source did not drain after stop; buffered events may be lost."
                        )
                requested = self._pause_requested.is_set()
                if requested != self.paused:
                    self._interrupt_marker(13 if requested else 14)
                    self._interrupt_used = True
                    if requested:
                        self._analysis_gap = True
                        if self._analysis is not None:
                            self._analysis.disable(
                                "Live analysis paused and cannot resume in this run; raw recording continues."
                            )
                    self.paused = requested
                batch = self.source.read(timeout=0.2)
                if batch is None:
                    if self.source.finished:
                        default = "duration reached" if self._self_timed else "source finished"
                        self.stop_reason = self.stop_reason or default
                        break
                    continue
                if t0 is None and len(batch):
                    t0 = int(batch.macro[0])
                if self.duration_s is not None and t0 is not None and not self._self_timed:
                    limit = t0 + int(self.duration_s / clock)
                    if len(batch) and batch.macro[-1] >= limit:
                        self.stop_reason = "duration reached"
                        self._stop.set()
                if len(batch):
                    self._last_seen_macro = int(batch.macro[-1])
                if batch.event is not None:
                    reserved = (batch.event != 0) & np.isin(batch.channel, [13, 14])
                    if np.any(reserved):
                        self._reserved_marker_seen = True
                        if (
                            self._interrupt_used or self._pause_requested.is_set()
                        ) and collision_error is None:
                            # Preserve this and all buffered batches before reporting the collision.
                            collision_error = (
                                "Hardware marker collides with interruption markers 13/14."
                            )
                            self._analysis_gap = True
                            if self._analysis is not None:
                                self._analysis.disable(collision_error)
                            self._stop.set()
                if collision_error:
                    self._write_batch(batch)
                    capture_safety(batch)
                    continue
                if self.paused:
                    # A pause is an analysis gap, never a raw recording gap.
                    self._write_batch(batch)
                    capture_safety(batch)
                    self.paused_photons += len(batch.photons())
                    continue
                # Preserve this batch before running any live analysis.  This does not by itself
                # make the synchronous analyzer overload-safe; a bounded analysis worker is still
                # needed to keep slow analysis from delaying subsequent reads.
                self._write_batch(batch)
                capture_safety(batch)
                if capture_error is not None:
                    continue
                if self._analysis is not None and not self._analysis.submit(batch):
                    self._analysis_gap = True
            if collision_error or capture_error:
                raise ValueError("; ".join(e for e in (collision_error, capture_error) if e))
        except Exception as exc:  # noqa: BLE001 - shown in the tool; the file is still closed
            _log.exception("recording failed")
            self.error = f"{type(exc).__name__}: {exc}"
            self.stop_reason = "error"
        finally:

            def finalization_error(stage, exc):
                _log.exception("%s failed", stage)
                detail = f"{stage}: {type(exc).__name__}: {exc}"
                self.error = f"{self.error}; {detail}" if self.error else detail
                self.stop_reason = "error"

            # Close the recording before running fallible analysis finalization.  A broken
            # analyzer must not strand submitted raw records in an open writer.
            try:
                self._stop_source()
            except Exception as exc:
                finalization_error("source stop", exc)
            for label, writer in (
                ("PTU writer close", self._writer),
                ("device recorder close", self._recorder),
            ):
                if writer is not None:
                    try:
                        closed = writer.close()
                        if closed is False:
                            error = getattr(writer, "error", None)
                            detail = error() if callable(error) else error
                            raise OSError(f"writer refused to close: {detail or 'unknown error'}")
                    except Exception as exc:
                        finalization_error(label, exc)
            try:
                source_status = self.source.status()
                source_error = source_status.get("error", "")
                source_dropped = int(source_status.get("dropped", 0))
                if source_error or source_dropped:
                    detail = f"Source error: {source_error}" if source_error else ""
                    if source_dropped:
                        detail += (
                            "; " if detail else ""
                        ) + f"Source reported {source_dropped} overflow/loss event(s)."
                    self.error = f"{self.error}; {detail}" if self.error else detail
                    self.stop_reason = "error"
                    self._analysis_gap = True
            except Exception as exc:
                finalization_error("source status", exc)
                self._analysis_gap = True
            analysis_finished = self._analysis is None or self._analysis.finish()
            if not analysis_finished:
                self._analysis_gap = True
            analysis_complete = not bool(self.error) and not self._analysis_gap
            table = {}
            snap = {"photons": 0, "bursts": 0, "elapsed_s": 0.0}
            try:
                if self._analysis is not None and self._analysis._thread.is_alive():
                    snap = dict(self._last_snapshot)
                else:
                    with self._lock:
                        self.analyzer.flush()
                        table = self.table()
                        snap = self.analyzer.snapshot()
            except Exception as exc:
                finalization_error("analysis finalization", exc)
                analysis_complete = False
                table = {}
            if analysis_complete:
                try:
                    self._update_qc(table)
                except Exception as exc:
                    finalization_error("quality finalization", exc)
                    analysis_complete = False
            if not analysis_complete:
                self.qc = {
                    "ready": False,
                    "level": "grey",
                    "checks": [],
                    "metrics": {},
                    "why": (
                        self.error
                        or (self._analysis.reason if self._analysis else "")
                        or "Live analysis has a paused interval; raw recording continues throughout."
                    ),
                }
            self.result = RunResult(
                ptu=self.ptu_path,
                table=table,
                photons=int(snap["photons"]),
                bursts=int(snap["bursts"]),
                elapsed_s=float(snap["elapsed_s"]),
                stop_reason=self.stop_reason or "finished",
                qc=self.qc,
                analysis_complete=analysis_complete,
            )
            # the photons dataset (the file's sha256 for its link, and the reader) on a thread of
            # its own: the run is over now, its result there at once -- 0.9 s of hashing and 1.5 s
            # of reader for a 15 s run at 6 MHz (362 MB) on the instrument PC, longer under load
            import threading as _threading

            def build():
                try:
                    self._dataset = self._photon_dataset()
                finally:
                    self._dataset_done.set()

            _threading.Thread(target=build, name="record-dataset", daemon=True).start()

    def _photon_dataset(self):
        """The recording as a photons dataset, the way a dropped file becomes one: its link (size
        and sha256, hashed here in the worker), embedded when the run is stored in the project, read
        by the experiment that reads photons."""
        ptu = self.ptu_path
        if ptu is None or not ptu.exists():
            return None
        try:
            from chisurf.core.experiments.linked import reader_for_kind
            from chisurf.core.project.links import add_link

            link = add_link(str(ptu))
            if self.embed:
                link = {**link, "embedded": True}  # stored in the project at its next save
            reader = reader_for_kind(self.dataset_kind)
            dataset = reader.make_dataset(str(ptu), link=link)
            dataset.data_reader = reader
            dataset.name = ptu.name
            return dataset
        except Exception:  # noqa: BLE001 - register() falls back to the plain address
            _log.exception("building the recording's dataset failed")
            return None

    def table(self) -> dict:
        """The burst table as stored: the analyzer's columns, then ``First File`` / ``Last File``
        (one file per run)."""
        table = dict(self.analyzer.table())
        n = len(table.get("First Photon", ()))
        table["First File"] = np.zeros(n, np.int64)
        table["Last File"] = np.zeros(n, np.int64)
        return table

    def _count_seconds(self, macro, clock: float, weight: int = 1) -> None:
        if len(macro) == 0:
            return
        if self._first_macro is None:
            self._first_macro = int(macro[0])
        second = ((macro.astype(np.int64) - self._first_macro) * clock).astype(np.int64)
        counts = np.bincount(second) * weight
        if counts.size > self._per_second.size:
            self._per_second = np.concatenate(
                [self._per_second, np.zeros(counts.size - self._per_second.size, np.int64)]
            )
        self._per_second[: counts.size] += counts

    def trace_1s(self) -> tuple[np.ndarray, np.ndarray]:
        """Total count rate in 1 s bins: bin centres (s) and kHz (the last bin is partial)."""
        n = self._per_second.size
        return np.arange(n) + 0.5, self._per_second.astype(float) * 1e-3

    def _update_qc(self, table: dict | None = None) -> None:
        """Re-evaluate the quality checker on the bursts so far (worker thread, not the UI's)."""
        from .qc import live_qc

        info = self.source.info
        with self._lock:
            table = table if table is not None else self.analyzer.table()
            snap = self.analyzer.snapshot()
            trace = self.trace_1s()
        try:
            qc = live_qc(
                table,
                self.experiment,
                elapsed_s=float(snap["elapsed_s"]),
                background_cps=snap["background_cps"],
                trace=trace,
                macro_clock_s=info.macro_clock_s,
                micro_res_s=info.micro_res_s,
                n_micro=info.n_micro,
                n_photons=int(snap["photons"]),
            )
        except Exception as exc:  # noqa: BLE001 - no verdict is shown as such, the run goes on
            _log.exception("live quality check failed")
            qc = {"ready": False, "level": "grey", "checks": [], "metrics": {}, "why": str(exc)}
        with self._lock:
            self.qc = qc

    # -- the view's side ------------------------------------------------------------------------
    def snapshot(self) -> dict[str, Any]:
        """The accumulators and health, copied under the lock (no photons)."""
        if self._lock.acquire(timeout=SNAPSHOT_WAIT_S):
            try:
                snap = self.analysis_snapshot()
                if self.trace is not None:
                    snap["live_trace"] = self.trace.snapshot()
                snap["channel_decays"] = self._windowed_channel_decays()
                snap["channel_decays_window_s"] = float(self.decay_window_s or 0.0)
                corr = self._correlation_snapshot()
                if corr:
                    # the setup's correlations beside any the analysis has (an FCS run's)
                    snap["correlations"] = {**corr, **(snap.get("correlations") or {})}
                snap["correlation_gaps"] = int(getattr(self, "correlation_gaps", 0))
                snap["correlation_thinned"] = float(getattr(self, "correlation_thinned", 1.0))
                rate_hists, span = self._recent(float(self.rate_window_s))
                snap["channel_rate_hists"], snap["channel_rate_span_s"] = rate_hists, span
                if self.analysis_restarts:
                    snap["analysis_restarted_s"] = self.analysis_restarts[-1]
                snap["detected_rate_hz"] = float(self.detected_rate_hz)
                if self.bursts_paused:
                    snap["bursts_paused"] = True
                    snap.setdefault("analysis_warning", self.burst_pause_text())
                if getattr(self, "lifetimes", None) is not None:
                    # PR / anisotropy vs the bursts' mean arrival time, beside the run's own
                    snap["histograms"] = {
                        **(snap.get("histograms") or {}),
                        **self.lifetimes.histograms(),
                    }
                self._last_snapshot = snap
            finally:
                self._lock.release()
        else:
            snap = dict(self._last_snapshot)
        status = self.source.status()
        source_error = status.get("error", "")
        source_dropped = int(status.get("dropped", 0))
        health_error = self.error or (f"Source error: {source_error}" if source_error else "")
        if source_dropped and "overflow/loss" not in health_error:
            health_error += (
                "; " if health_error else ""
            ) + f"Source reported {source_dropped} overflow/loss event(s)."
        warning = self._analysis.reason if self._analysis else ""
        received, first, last = self._received
        raw_elapsed = (
            (last - first) * self.source.info.macro_clock_s
            if first is not None and last is not None
            else 0.0
        )
        snap.update(
            running=self.running,
            received_photons=received,
            received_elapsed_s=raw_elapsed,
            paused=self.paused,
            paused_photons=self.paused_photons,
            analysis_gap=self._analysis_gap or bool(self._analysis and self._analysis.reason),
            analysis_warning=warning,
            batches=self.batches,
            dropped=self.dropped + int(status.get("dropped", 0)),
            queued=int(status.get("queued", 0)),
            source_error=health_error,
            stop_reason=self.stop_reason,
            wall_s=(time.monotonic() - self.started_at) if self.started_at else 0.0,
            qc=(
                {
                    "ready": False,
                    "level": "grey",
                    "checks": [],
                    "metrics": {},
                    "why": health_error
                    or warning
                    or "Live analysis has a paused interval; raw recording continues throughout.",
                }
                if self._analysis_gap
                or warning
                or self.error
                or status.get("error")
                or status.get("dropped")
                else self.qc
            ),
        )
        return snap

    # -- into the project ------------------------------------------------------------------------
    def dataset_ready(self) -> bool:
        """The recording's dataset (hash and reader) is built: register() will not wait."""
        return self._dataset_done.is_set() or self.result is None or self.ptu_path is None

    def register(self) -> RunResult | None:
        """Add the recording and its burst run to the workspace (after the run ended): the photons
        dataset (embedded in the project or linked), its burst run -- written into the dataset's
        analysis container -- as its child, through the shell's API like a dropped file."""
        result = self.result
        if result is None or result.ptu is None or not result.ptu.exists():
            return result
        self._dataset_done.wait()  # the background hash (the model asks dataset_ready first)
        from chisurf.core.datastore import store_from_rows
        from chisurf.core.experiments.linked import BurstRunReader, reader_for_kind
        from chisurf.core.project.analysis import container_dir
        from chisurf.plugins.burst.burst_selection.api.io import write_container

        from .project import add_to_workspace

        photons = self._dataset
        if photons is None:  # hashing failed in the worker: link the file plainly
            reader = reader_for_kind(self.dataset_kind)
            assert reader is not None, f"no reader for {self.dataset_kind}"
            photons = reader.make_dataset(str(result.ptu))
            photons.data_reader = reader
        photons.name = result.ptu.name
        uid = str(getattr(photons, "unique_identifier", "") or "")
        result.dataset_uid = uid
        datasets = [photons]
        if result.bursts and result.analysis_complete:
            columns = list(result.table)
            rows = [
                {c: result.table[c][i].item() for c in columns}
                for i in range(len(result.table[columns[0]]))
            ]
            exp = self.experiment
            parameters = {
                "mode": "live",
                "preset": exp.preset,
                **exp.burst.record(),
                "setup_name": exp.name,
                "setup": exp.setup,
            }
            if result.qc:
                # The quality checker's verdict at stop, kept with the run's provenance.
                parameters["quality"] = quality_record(result.qc)
            container = write_container(
                result.ptu,
                store_from_rows(rows, columns),
                parameters=parameters,
                algorithm=exp.burst.algorithm,
                out_dir=container_dir(uid),
                raw_data="sidecar",
                run=RUN_NAME,
            )
            result.run_address = f"{container}/{RUN_NAME}"
            runs = reader_for_kind("bursts")
            assert isinstance(runs, BurstRunReader), "no reader for bursts"
            run = runs.make_dataset(result.run_address, result_of=uid)
            run.data_reader = runs
            datasets.append(run)
        add_to_workspace(datasets, f"Adding {result.ptu.name}")
        return result
