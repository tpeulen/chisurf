"""The experiment a live run analyses: the shared channel definition, its preset, the burst rule.

A measurement type is not a class here: it is the **Instrument setup** (the shared ChiSurf/CMC
channel definition: ``detectors``, ``windows``, ``tttr_reading``) read with one of the analyzer's
presets -- ``single_color``, ``two_color``, ``pie``, ``alex``, ``mfd``, ``three_color_pie``
(:data:`chisurf.plugins.core.acq.live.analyzer.PRESETS`). :func:`infer_preset` proposes the preset a
setup describes; the user may pick another.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from chisurf.core.fluorescence import detector_names as dn

from .analyzer import PRESETS, make_analyzer

__all__ = [
    "BurstParameters",
    "Experiment",
    "PRESET_LABELS",
    "default_setup",
    "infer_preset",
    "unwrap",
]

#: What the Record tool calls each preset.
PRESET_LABELS = {
    "single_color": "Single colour",
    "two_color": "Two colour (no alternation)",
    "pie": "PIE (pulsed interleaved excitation)",
    "alex": "µs-ALEX (alternating excitation)",
    "mfd": "MFD (polarisation-resolved)",
    "three_color_pie": "Three-colour PIE",
}


SLIDING_WINDOW = "sliding_window"
#: the live burst searches, the recommended one first: ``{tttrlib name: label}``
BURST_ALGORITHMS = {
    "maxtree": "Max-tree",
    "bayesian_blocks": "Bayesian blocks",
    SLIDING_WINDOW: "Sliding window",
    "cusum_sprt": "CUSUM",
}
#: those with a minimum significance
SIGNIFICANCE_ALGORITHMS = ("maxtree", "bayesian_blocks")
#: length and context (s) of the blocks the searches other than the sliding window see
BURST_BLOCK_S = (0.5, 0.25)


def burst_algorithms() -> tuple[str, ...]:
    """The searches the installed tttrlib runs live (an older one: the sliding window only)."""
    import tttrlib

    known = getattr(tttrlib.StreamingBurstAnalyzer, "SEARCHES", (SLIDING_WINDOW,))
    return tuple(a for a in BURST_ALGORITHMS if a in known)


@dataclass(frozen=True)
class BurstParameters:
    """The live burst search: at least ``min_photons``, found by ``algorithm``.

    ``sliding_window``: ``window_photons`` within ``window_time_s``, photon by photon -- the
    three numbers burst selection's search takes. The others (:data:`BURST_ALGORITHMS`) are
    tttrlib's registered searches, run on blocks of the stream
    (``StreamingBurstAnalyzer.set_block_search``): a burst shows up to block + context later.
    ``min_significance`` (sigma above the local background) is max-tree's and Bayesian blocks'."""

    min_photons: int = 30
    window_photons: int = 10
    window_time_s: float = 1e-3
    algorithm: str = SLIDING_WINDOW
    min_significance: float = 6.0

    def search_parameters(self) -> dict:
        """The parameters of a block search, as tttrlib names them."""
        if self.algorithm == "cusum_sprt":
            return {"min_photons": int(self.min_photons)}
        out: dict[str, float] = {"L": int(self.min_photons)}
        if self.algorithm in SIGNIFICANCE_ALGORITHMS:
            out["min_significance"] = float(self.min_significance)
        return out

    def record(self) -> dict:
        """What a run's provenance keeps of the search: its name and every parameter of it."""
        if self.algorithm == SLIDING_WINDOW:
            return {
                "algorithm": self.algorithm,
                "min_photons": self.min_photons,
                "window_photons": self.window_photons,
                "window_time_s": self.window_time_s,
            }
        from chisurf.core.fluorescence.burst import tttrlib_search

        try:
            defaults = tttrlib_search.defaults(self.algorithm)
        except ValueError:  # a tttrlib without a registry
            defaults = {}
        return {
            "algorithm": self.algorithm,
            "min_photons": self.min_photons,
            **defaults,
            **self.search_parameters(),
            "block_s": BURST_BLOCK_S[0],
            "context_s": BURST_BLOCK_S[1],
        }


def unwrap(setup: dict) -> dict:
    """The definition itself (a setup file may hold it under ``data``)."""
    return dict(setup.get("data", setup)) if isinstance(setup, dict) else {}


def infer_preset(setup: dict) -> str:
    """The preset a setup describes: polarisation pairs -> MFD, three colours with their own
    windows -> three-colour PIE, a prompt/delay pair -> PIE, two detectors -> two colour, else
    single colour. (µs-ALEX needs an alternation period, so it is never inferred.)"""
    s = unwrap(setup)
    det = list((s.get("detectors") or {}).keys())
    win = set((s.get("windows") or {}).keys())
    if any(d.endswith("_par") for d in det) and any(d.endswith("_perp") for d in det):
        return "mfd"
    # tttrlib's three-colour PIE names detectors by emission colour and windows by excitation
    # colour (streams "blue green"), not E|X: these colour words stay.
    if {"blue", "green", "red"} <= set(det) and {"blue", "green", "red"} <= win:
        return "three_color_pie"
    if {"prompt", "delayed"} <= win and len(det) >= 2:
        return "pie"
    if len(det) >= 2:
        return "two_color"
    return "single_color"


def channel_names(setup: dict | None) -> dict[int, str]:
    """A name for every routing channel a setup assigns: its detector's colour, and with a
    polarisation-resolved setup the polarisation (``[parallel, perpendicular]`` per detector,
    as ChiSurf's channel definition orders a pair): ``G|G`` on channels [3, 0] gives
    ``{3: "GVV", 0: "GVH"}``. Without polarisation, a detector's channels are numbered.
    """
    setup = unwrap(setup or {})
    polarised = bool(setup.get("polarization_resolved"))
    out: dict[int, str] = {}
    for name, det in (setup.get("detectors") or {}).items():
        chs = [int(c) for c in (det or {}).get("chs") or []]
        colour = str(name).split("|", 1)[0] or str(name)
        for k, ch in enumerate(chs):
            if ch in out:
                continue
            if polarised and len(chs) == 2:
                out[ch] = f"{colour}{'VV' if k == 0 else 'VH'}"
            else:
                out[ch] = colour if len(chs) == 1 else f"{colour}{k + 1}"
    return out


#: The excitation each PIE window stands for, in a PIE channel's name (GG, GR, RG, RR).
WINDOW_EXCITATION = {"prompt": "G", "delayed": "R", "delay": "R"}


def rate_definitions(setup: dict | None, inputs) -> list[tuple[str, tuple, tuple | None, int]]:
    """Every way a setup splits the photons: ``(name, channels, micro-time window or None,
    sign)``, in the order the count rates list them.

    Per detector of the setup: the detector as a whole (``G``), then each of its inputs as it
    is (``GVV``, ``GVH`` with polarisation; see :func:`channel_names`). Then per window and
    detector, the PIE channel -- excitation then detection, ``GG``, ``GR``, ``RG``, ``RR`` --
    as a whole and, for a polarisation pair, per polarisation (``GG VV``, ``GG VH``). Inputs
    no detector takes (of *inputs*) follow as ``input n``. *sign*: +1 for the setup's first
    detector (the donor's, drawn up in a mirrored trace), -1 for the others.
    """
    setup = unwrap(setup or {})
    names = channel_names(setup)
    detectors = [
        (str(n).split("|", 1)[0] or str(n), tuple(int(c) for c in (d or {}).get("chs") or []))
        for n, d in (setup.get("detectors") or {}).items()
    ]
    out: list[tuple[str, tuple, tuple | None, int]] = []
    for k, (colour, chs) in enumerate(detectors):
        sign = 1 if k == 0 else -1
        out.append((colour, chs, None, sign))
        if len(chs) > 1:
            out += [(names.get(c, f"input {c}"), (c,), None, sign) for c in chs]
    for win, rng in (setup.get("windows") or {}).items():
        window = (int(rng[0]), int(rng[1]))
        exc = WINDOW_EXCITATION.get(str(win).lower(), str(win))
        for k, (colour, chs) in enumerate(detectors):
            sign = 1 if k == 0 else -1
            name = f"{exc}{colour}"
            out.append((name, chs, window, sign))
            if len(chs) == 2 and setup.get("polarization_resolved"):
                out += [
                    (f"{name} {'VV' if j == 0 else 'VH'}", (c,), window, sign)
                    for j, c in enumerate(chs)
                ]
    taken = {c for _, chs in detectors for c in chs}
    out += [
        (f"input {ch}", (int(ch),), None, 1)
        for ch in sorted(int(c) for c in inputs)
        if int(ch) not in taken
    ]
    return out


def split_rates(hists: dict, span_s: float, setup: dict | None) -> list[tuple[str, float]]:
    """Count rates (Hz) of every way a setup splits the photons (:func:`rate_definitions`),
    from per-input micro-time histograms over *span_s* seconds."""
    if span_s <= 0 or not hists:
        return []
    rows: list[tuple[str, float]] = []
    for name, chs, window, _sign in rate_definitions(setup, hists.keys()):
        total = 0.0
        for c in chs:
            h = hists.get(c)
            if h is None:
                continue
            h = np.asarray(h)
            total += float(np.sum(h if window is None else h[window[0] : window[1]]))
        rows.append((name, total / span_s))
    return rows


def polarisation_pairs(hists: dict, setup: dict | None) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """``(name, VV, VH)`` decays for every polarisation pair a setup has: the PIE channels (window
    x detector: ``GG``, ``GR``, ``RG``, ``RR``) first, each pair's decays zero outside its
    window, then each detector whole (``G``, ``R``). A pair is a detector's two inputs,
    ``[parallel, perpendicular]`` (:func:`channel_names`); detectors with another number of
    inputs give none.
    """
    setup = unwrap(setup or {})
    pairs = [
        (str(n).split("|", 1)[0] or str(n), [int(c) for c in (d or {}).get("chs") or []])
        for n, d in (setup.get("detectors") or {}).items()
    ]
    pairs = [
        (colour, chs) for colour, chs in pairs if len(chs) == 2 and all(c in hists for c in chs)
    ]
    out: list[tuple[str, np.ndarray, np.ndarray]] = []
    for win, rng in (setup.get("windows") or {}).items():
        lo, hi = int(rng[0]), int(rng[1])
        exc = WINDOW_EXCITATION.get(str(win).lower(), str(win))
        for colour, (vv, vh) in pairs:
            a = np.zeros(len(hists[vv]))
            b = np.zeros(len(hists[vh]))
            a[lo:hi] = np.asarray(hists[vv], float)[lo:hi]
            b[lo:hi] = np.asarray(hists[vh], float)[lo:hi]
            out.append((f"{exc}{colour}", a, b))
    for colour, (vv, vh) in pairs:
        out.append((colour, np.asarray(hists[vv], float), np.asarray(hists[vh], float)))
    return out


def default_setup(preset: str, n_micro: int) -> dict:
    """The simulator's (and a first measurement's) setup: routing channel 0 the donor (``G|G``)
    detector, 1 the acceptor (``R|G``); PIE splits the laser period into prompt and delay halves."""
    det = {dn.DONOR: {"chs": [0]}, dn.ACCEPTOR: {"chs": [1]}}
    if preset == "single_color":
        return {"detectors": {dn.DONOR: {"chs": [0]}}}
    if preset == "pie":
        half = int(n_micro) // 2
        return {"detectors": det, "windows": {"prompt": [0, half], "delayed": [half, int(n_micro)]}}
    if preset in ("two_color", "alex"):
        return {"detectors": det}
    raise ValueError(f"no default setup for preset {preset!r}: pick an Instrument setup")


@dataclass
class Experiment:
    """A setup read with a preset, and the burst rule.

    Attributes
    ----------
    setup : dict
        The shared channel definition (``detectors``, ``windows``, ...).
    preset : str
        One of the analyzer presets.
    burst : BurstParameters
    name : str
        Where the setup came from, for display.
    alex_period_s : float or None
        The alternation period of a µs-ALEX measurement.
    """

    setup: dict
    preset: str
    burst: BurstParameters = field(default_factory=BurstParameters)
    name: str = ""
    alex_period_s: float | None = None
    #: µs-ALEX laser windows ``{name: (start, stop)}`` in seconds of the cycle (``None``: halves)
    alex_windows_s: dict | None = None
    donor: str = dn.DONOR
    acceptor: str = dn.ACCEPTOR
    prompt: str = "prompt"
    delay: str = "delayed"

    def __post_init__(self) -> None:
        self.setup = unwrap(self.setup)
        if self.preset not in PRESETS:
            raise ValueError(f"unknown preset {self.preset!r}; one of {PRESETS}")

    @property
    def alternating(self) -> bool:
        """The acceptor is excited directly (stoichiometry exists)."""
        return self.preset in ("pie", "alex", "three_color_pie")

    def factors(self) -> dict | None:
        """gamma, beta, alpha, delta when the setup carries all four, else ``None`` (raw E/S)."""
        corr = self.setup.get("corrections") or self.setup.get("fret") or self.setup
        keys = {"gamma": ("gamma",), "beta": ("beta",), "alpha": ("alpha", "crosstalk", "leakage"),
                "delta": ("delta", "direct", "direct_excitation")}  # fmt: skip
        out = {}
        for k, names in keys.items():
            for n in names:
                if isinstance(corr, dict) and corr.get(n) is not None:
                    out[k] = float(corr[n])
                    break
        return out if len(out) == 4 else None

    def channels(self, role: str) -> list[int]:
        det = (self.setup.get("detectors") or {}).get(
            self.donor if role == "donor" else self.acceptor
        ) or {}
        return [int(c) for c in det.get("chs", [])]

    def analyzer(self, macro_clock_s: float, micro_res_s: float, n_micro: int):
        """The live analyzer for this experiment (tttrlib's class, or the stand-in)."""
        b = self.burst
        search = (
            {}
            if b.algorithm == SLIDING_WINDOW
            else {
                "search": b.algorithm,
                "search_parameters": b.search_parameters(),
                "block": BURST_BLOCK_S,
            }
        )
        return make_analyzer(
            self.setup,
            self.preset,
            min_photons=b.min_photons,
            window_photons=b.window_photons,
            window_time=b.window_time_s,
            macro_time_resolution=macro_clock_s,
            micro_time_resolution=micro_res_s,
            donor=self.donor,
            acceptor=self.acceptor,
            prompt=self.prompt,
            delay=self.delay,
            factors=self.factors() if self.preset in ("pie", "alex") else None,
            alex_period=self.alex_period_s,
            alex_windows=self.alex_windows_s if self.preset == "alex" else None,
            trace=(0.1, 600),
            decays=(min(int(n_micro), 1024), int(n_micro), False),
            **search,
        )

    def describe(self) -> str:
        det = self.setup.get("detectors") or {}
        win = self.setup.get("windows") or {}
        parts = [", ".join(f"{n} {list(d.get('chs', []))}" for n, d in det.items())]
        if win:
            parts.append("; ".join(f"{n} {list(r)}" for n, r in win.items()))
        f = self.factors()
        if self.preset in ("pie", "alex"):
            parts.append(
                "corrected E/S (gamma {gamma}, beta {beta}, alpha {alpha}, delta {delta})".format(
                    **f
                )
                if f
                else "raw proximity ratio and stoichiometry"
            )
        return " — ".join(p for p in parts if p)
