"""Data models for the H2MM API."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR


@dataclass
class StreamSettings:
    """One H2MM photon-stream (detector category) definition.

    Attributes
    ----------
    name : str
        Human-readable stream name.
    channels : list of int
        TCSPC routing channel numbers assigned to this stream.
    micro_time_ranges : list of tuple[int, int]
        Inclusive micro-time windows (empty accepts any micro time).
    """

    name: str = "stream"
    channels: list[int] = field(default_factory=list)
    micro_time_ranges: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class H2mmSettings:
    """Settings for an H2MM burst analysis.

    Attributes
    ----------
    streams : list of StreamSettings
        Photon-stream definitions. The first two are treated as donor and
        acceptor for apparent-FRET reporting.
    micro_time_resolution_ps : float or None
        Channel width of stream gates in picoseconds; None uses raw channels.
    min_states : int
        Smallest state count to scan.
    max_states : int
        Largest state count to scan.
    criterion : str
        Model-selection criterion, ``"bic"`` or ``"icl"``.
    n_restarts : int
        Random initialisations per state count.
    max_iter : int
        Maximum EM iterations per fit.
    tol : float
        Convergence threshold on the log-likelihood increment.
    divisors : int
        Nanotime divisors — split each photon stream into this many micro-time
        (fluorescence-lifetime) bins, adding streams so H2MM can separate states
        that share an apparent FRET E but differ in lifetime. ``1`` (default) is
        off; bin edges are per-stream micro-time quantiles (≈equal occupancy).
    time_scale : int
        Integer down-scaling of macro times (coarser base unit).
    fold_alternation : bool
        µs-ALEX data: fold the laser alternation out of the photon arrival times before the fit
        (default on; no effect on TCSPC/PIE data). On the raw clock the model finds states
        cycling between donor- and acceptor-excitation photons at the alternation rate -- the
        laser, not the molecule. Rates stay in real seconds (the folded tick is
        ``tick_scale`` macro ticks); see ``docs/concepts/alternation_fold.md``.
    min_photons : int
        Minimum stream-assigned photons for a burst to be analysed.
    file_type : str
        tttrlib container name (e.g. ``"SPC-130"`` or ``"auto"``).
    seed : int
        Base RNG seed for reproducible restarts.
    engine : str
        Compute engine for the fits: ``"em"`` (exact, default),
        ``"em-float32"`` (fast/approximate), ``"surrogate"`` (amortised NN,
        fastest/approximate), or ``"surrogate-refine"``.
    refine_iters : int
        EM polish maps for the ``surrogate-refine`` engine.
    patience : int or None
        If set, early-stop the state-count scan once the criterion has risen for
        ``patience + 1`` consecutive counts (safe ~1.6× faster scan). ``None``
        scans every state count.
    surrogate_path : str
        Path to a trained surrogate (``.pkl``) for the surrogate engines; empty
        falls back to exact EM.
    decoder : str
        How to assign one state per photon: ``"viterbi"`` (most likely path, the
        default), ``"jitter"`` (draw each photon from its posterior — faithful
        photon distribution), or ``"ffbs"`` (draw whole paths — faithful and
        keeps dwell structure). Viterbi answers "what is the single most likely
        sequence"; a per-state decay or an occupancy asks "how do the photons
        distribute over the states", which the argmax answers with a
        one-directional bias. The unbiased occupancy is always reported
        alongside as ``posterior_populations``.
    decoder_seed : int
        Seed for the sampling decoders. Results are reproducible and independent
        of thread count.
    write_state_tttr : bool
        Also write the decoded assignment back into the photon stream, beside
        each source measurement: a PTU whose routing channels encode
        ``(stream, state)`` and/or a msgpack state sidecar. This is what makes a
        per-state decay or per-state FCS an ordinary channel selection in any
        tool, with no H2MM-aware plumbing.
    state_tttr_ptu, state_tttr_sidecar : bool
        Which of the two the previous flag produces. Independent choices: the
        PTU is self-describing but rewrites channel ids, the sidecar leaves the
        source untouched and has no id budget.
    write_photons : bool
        Record the run in each measurement's container: per-burst states, dwells,
        the per-photon Viterbi states and the per-state decays.
    """

    streams: list[StreamSettings] = field(
        default_factory=lambda: [
            StreamSettings(DONOR, [0, 8], []),
            StreamSettings(ACCEPTOR, [1, 9], []),
        ]
    )
    micro_time_resolution_ps: float | None = None
    min_states: int = 1
    max_states: int = 3
    criterion: str = "bic"
    n_restarts: int = 2
    max_iter: int = 500
    tol: float = 1e-7
    divisors: int = 1
    time_scale: int = 1
    fold_alternation: bool = True
    min_photons: int = 5
    file_type: str = "SPC-130"
    seed: int = 0
    engine: str = "em"
    refine_iters: int = 20
    patience: int | None = None
    surrogate_path: str = ""
    decoder: str = "viterbi"
    decoder_seed: int = 0
    write_state_tttr: bool = False
    state_tttr_ptu: bool = True
    state_tttr_sidecar: bool = True
    write_photons: bool = True

    @property
    def state_counts(self) -> list[int]:
        """The list of state counts to scan."""
        return list(range(int(self.min_states), int(self.max_states) + 1))


@dataclass
class StateFitSummary:
    """Per-state-count model-selection summary."""

    n_states: int
    loglik: float
    bic: float
    icl: float
    converged: bool
    n_iter: int


@dataclass
class H2mmResult:
    """Result of an H2MM analysis.

    Attributes
    ----------
    n_states : int
        Selected number of hidden states.
    criterion : str
        Model-selection criterion used.
    scan : list of StateFitSummary
        Scores for every fitted state count.
    prior : list of float
        Selected model initial-state probabilities.
    trans : list of list of float
        One-step transition matrix (row-stochastic).
    obs : list of list of float
        Emission matrix (row-stochastic).
    trans_rates : list of list of float
        Transition rates in 1/s (diagonal zeroed).
    fret : list of float
        Apparent per-state FRET efficiency.
    stoichiometry : list of float
        Apparent per-state stoichiometry ``S`` (µsALEX/PIE). Empty when the data
        has no acceptor-excitation stream.
    has_alex : bool
        Whether an acceptor-excitation stream was defined (stoichiometry valid).
    populations : list of float
        Photon fraction per state, counted from the decoded path. With
        ``decoder="viterbi"`` this is the **biased** winner-takes-all count;
        ``posterior_populations`` is the unbiased estimate.
    posterior_populations : list of float
        Photon fraction per state from the per-photon posterior — the unbiased
        occupancy, whichever decoder ran. Empty when unavailable.
    decoder : str
        Decoder that produced the per-photon assignment.
    decoder_seed : int
        Seed of the draw (meaningless for ``"viterbi"``).
    n_underflow : int
        Photons whose posterior carried no information; non-zero means the model
        gives part of the data (near-)zero probability.
    dwell_decoder : str
        Decoder the dwell/transition statistics were derived from — Viterbi even
        under ``"jitter"``, whose independent draws shatter dwells.
    dwell_mean_s : list of float or None
        Mean dwell time per state (s) over the dwells that begin and end inside their burst;
        None for a state without such a dwell.
    n_transitions : int
        Number of within-burst transitions found.
    n_bursts : int
        Bursts analysed.
    n_photons : int
        Photons analysed.
    base_time_s : float
        Seconds per base time unit.
    output_paths : dict
        Files written by the analysis.
    settings_applied : dict
        The settings that were used.
    alternation_fold : dict
        The clock the photons were fitted on: ``fold_alternation`` (whether the µs-ALEX
        alternation was folded out), the period, slot starts and ``alternation_tick_scale``
        (real macro ticks per folded tick, already contained in ``base_time_s``).
    warnings : list of str
        The excitation-window pre-flight of the streams' micro-time ranges: one line per
        measurement whose ranges do not hold its excitation pulses.
    """

    n_states: int = 0
    criterion: str = "bic"
    scan: list[StateFitSummary] = field(default_factory=list)
    prior: list[float] = field(default_factory=list)
    trans: list[list[float]] = field(default_factory=list)
    obs: list[list[float]] = field(default_factory=list)
    trans_rates: list[list[float]] = field(default_factory=list)
    fret: list[float] = field(default_factory=list)
    stoichiometry: list[float] = field(default_factory=list)
    has_alex: bool = False
    populations: list[float] = field(default_factory=list)
    posterior_populations: list[float] = field(default_factory=list)
    decoder: str = "viterbi"
    decoder_seed: int = 0
    n_underflow: int = 0
    dwell_decoder: str = "viterbi"
    dwell_mean_s: list[float | None] = field(default_factory=list)
    n_transitions: int = 0
    n_bursts: int = 0
    n_photons: int = 0
    base_time_s: float = 1.0
    output_paths: dict = field(default_factory=dict)
    settings_applied: dict = field(default_factory=dict)
    alternation_fold: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def convergence_warning(self) -> str:
        """Say that the selected fit stopped at the iteration limit; empty when it converged."""
        fit = next((f for f in self.scan if f.n_states == self.n_states), None)
        if fit is None or fit.converged:
            return ""
        return f"the fit with {fit.n_states} states did not converge in {fit.n_iter} iterations"

    def to_dict(self) -> dict[str, Any]:
        """Return the result as a JSON-compatible dictionary."""
        return asdict(self)
