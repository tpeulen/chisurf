"""Simulated single-molecule FRET measurements with known answers, for the pipeline tests.

``simulate(Truth(excitation="alex", seconds=30)).write("m.ptu")`` writes a measurement; its
``Truth.setup()`` is the detector setup that describes the instrument.

One run of tttrlib's photon simulator gives the diffusion, the exchange between the FRET states and the
photon statistics; three detection channels (donor and acceptor detector after the donor laser, acceptor
detector after the acceptor laser) make both lasers see the same molecules. What the instrument does to a
photon is then drawn from the declared numbers: which laser was on (cw, PIE or us-ALEX), the micro time
(donor decay, sensitised and direct acceptor decay, instrument response), the polarisation, and the
background (dark counts, flat; scattered laser light, prompt).

    I_DD = (1 - E) B,   I_DA = gamma E B + alpha I_DD + delta I_AA,   I_AA = beta gamma B
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np

MACRO_S = 50e-9  # 20 MHz laser: a 4 ns decay ends inside its own excitation window
N_MICRO = 4096
DT_MS = 0.01


@dataclasses.dataclass(frozen=True)
class Truth:
    """One sample on one instrument."""

    excitation: str = "pie"  # "cw" | "pie" | "alex"
    polarised: bool = False
    #: FRET states: efficiency, and molecules in the box (relative)
    efficiencies: tuple = (0.25, 0.75)
    weights: tuple = (0.35, 0.35)
    donor_only: float = 0.15
    acceptor_only: float = 0.15
    #: exchange rates (1/s) between the first two states, 1->2 and 2->1 (0: static)
    k12: float = 0.0
    k21: float = 0.0
    gamma: float = 0.7
    alpha: float = 0.08
    beta: float = 1.3
    delta: float = 0.06
    tau_d: float = 4.0
    tau_a: float = 1.2
    rho: float = 1.0  # rotational correlation time of the donor (ns)
    rho_a: float = 1.0
    r0: float = 0.38
    #: detection efficiency parallel over perpendicular (the G factor that multiplies VH) per colour
    g_green: float = 1.0
    g_red: float = 1.0
    molecules: float = 2.0
    brightness: float = 220.0  # donor photons per ms in the focus centre
    diffusion: float = 0.05  # um^2/ms
    dark_khz: float = 0.3  # per detector
    scatter_khz: float = 0.7  # per detector and laser
    irf_sigma_ns: float = 0.12
    donor_pulse_ns: float = 1.5
    acceptor_pulse_ns: float = 26.5
    alex_period: int = 2000  # macro-time ticks (100 us)
    seconds: float = 20.0
    seed: int = 1
    swap: bool = False  # donor on the higher channel

    @property
    def donor(self) -> tuple:
        chs = (0, 8) if self.polarised else (0,)
        return tuple(c + 1 for c in chs) if self.swap else chs

    @property
    def acceptor(self) -> tuple:
        chs = (1, 9) if self.polarised else (1,)
        return tuple(c - 1 for c in chs) if self.swap else chs

    @property
    def period_ns(self) -> float:
        return MACRO_S * 1e9

    @property
    def dt_ns(self) -> float:
        return self.period_ns / N_MICRO

    @property
    def windows(self) -> dict:
        """The excitation windows in micro-time channels ([start, stop))."""
        mid = int(round((self.acceptor_pulse_ns - 1.0) / self.dt_ns))
        return {"prompt": [0, mid], "delayed": [mid, N_MICRO]}

    def raw_ratio(self, efficiency: float) -> float:
        """The uncorrected proximity ratio ``I_DA / (I_DD + I_DA)`` of a FRET state, no background."""
        dd = 1.0 - efficiency
        da = self.gamma * efficiency + self.alpha * dd + self.delta * self.beta * self.gamma
        return da / (dd + da)

    def setup(self, name: str = "truth") -> dict:
        """The detector setup that describes this instrument (cw: no windows)."""
        det = {}
        pie = self.excitation == "pie"
        w = self.windows if pie else {}

        def gates(key):
            return [list(w[key])] if pie else []

        det["G|G"] = {
            "chs": list(self.donor),
            "micro_time_ranges": gates("prompt"),
            "g_factor": self.g_green,
        }
        det["R|G"] = {
            "chs": list(self.acceptor),
            "micro_time_ranges": gates("prompt"),
            "g_factor": self.g_red,
        }
        if pie:
            det["R|R"] = {
                "chs": list(self.acceptor),
                "micro_time_ranges": gates("delayed"),
                "g_factor": self.g_red,
            }
        return {
            "setup_name": name,
            "detectors": det,
            "windows": dict(w),
            "tttr_reading": {
                "micro_time_resolution": self.dt_ns * 1e3,
                "macro_time_resolution": MACRO_S * 1e9,
                "micro_time_binning": 1,
            },
        }


@dataclasses.dataclass
class Photons:
    """The simulated photons in time order, with where each came from."""

    macro: np.ndarray
    micro: np.ndarray
    channel: np.ndarray
    species: np.ndarray  # -1 background
    molecule: np.ndarray
    stream: np.ndarray  # 0 DD, 1 DA, 2 AA (emitted), -1 background
    truth: Truth

    def tttr(self, lo: int | None = None, hi: int | None = None, rebase: bool = True):
        """Photons ``[lo, hi)`` as a ``tttrlib.TTTR``, by default with the clock started again (at a
        whole alternation period, so the laser phase is kept)."""
        import tttrlib

        s = slice(lo, hi)
        macro = self.macro[s]
        if rebase and macro.size:
            macro = macro - macro[0] // np.uint64(self.truth.alex_period) * np.uint64(
                self.truth.alex_period
            )
        out = tttrlib.TTTR()
        out.append_events(macro, self.micro[s], self.channel[s], np.zeros(macro.size, np.int8))
        h = out.header
        h.set_macro_time_resolution(MACRO_S)
        h.set_micro_time_resolution(MACRO_S / N_MICRO)
        h.set_number_of_micro_time_channels(N_MICRO)
        return out

    def write(self, path, kind: str | None = None, lo=None, hi=None) -> Path:
        """Photons ``[lo, hi)`` as a measurement file; the format follows the ending."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        kind = (
            kind
            or {
                ".ptu": "PTU",
                ".spc": "SPC-130",
                ".ht3": "HT3",
                ".h5": "PHOTON-HDF5",
                ".hdf5": "PHOTON-HDF5",
            }[path.suffix]
        )
        t = self.tttr(lo, hi)
        if not t.write(str(path), kind, t.header):
            raise OSError(path)
        return path


def _engine(t: Truth):
    """``(time (s), stream, species, molecule)`` of every fluorescence photon, stream 0 DD, 1 DA, 2 AA."""
    import tttrlib

    b = t.brightness
    i_aa = t.beta * t.gamma * b
    rows, pop = [], []
    for e, w in zip(t.efficiencies, t.weights):
        dd = (1 - e) * b
        rows.append([dd, t.gamma * e * b + t.alpha * dd + t.delta * i_aa, i_aa])
        pop.append(w)
    if t.donor_only > 0:
        rows.append([b, t.alpha * b, 0.0])
        pop.append(t.donor_only)
    if t.acceptor_only > 0:
        rows.append([0.0, t.delta * i_aa, i_aa])
        pop.append(t.acceptor_only)
    n = len(rows)
    k = np.zeros((n, n))
    if t.k12 or t.k21:
        k[0, 1], k[1, 0] = t.k12 * 1e-3, t.k21 * 1e-3  # row source, column target, per ms
    pop = np.asarray(pop, float)
    pop = pop / pop.sum() * t.molecules
    cfg = {
        "settings": {
            "dt": DT_MS,
            "n_channels": 3,
            "n_microtime_channels": 16,
            "microtime_resolution": 1.0,
            "laser_period": 16.0,
            "max_windows": int(round(t.seconds / (DT_MS * 1e-3))),
            "per_molecule_skip": True,
            "active_margin": 0.0 if (t.k12 or t.k21) else 1.0,
            "fast_grid_bbox": True,
            "seed_diffusion": 1000 + t.seed,
            "seed_emission": 5000 + t.seed,
        },
        "box": {"xy": 2.0, "z": 4.0},
        "k_rad": [0.0] * n * n,
        "k_nrad": [float(v) for v in k.ravel()],
        "background": [0.0] * 3,
        "population": [float(p) for p in pop],
        "species": [{"D": t.diffusion, "q": [max(float(v), 1e-9) for v in r]} for r in rows],
        "excitation": {
            "type": "gaussian3d",
            "w0": 0.3,
            "z0": 2.0,
            "extent_xy": 2.0,
            "extent_z": 4.0,
            "spacing": 0.1,
        },
    }
    eng = tttrlib.SimEngine.from_dict(cfg)
    eng.run()
    ph = eng.photons()
    keep = np.asarray(ph["event_type"]) == 0
    time_s = (
        np.asarray(ph["macro_window"])[keep] * DT_MS + np.asarray(ph["arrival_time"])[keep]
    ) * 1e-3
    return (
        time_s,
        np.asarray(ph["channel"])[keep].astype(int),
        np.asarray(eng.emitting_species())[keep].astype(int),
        np.asarray(eng.emitting_molecule())[keep].astype(np.int64),
    )


def _polarised_delays(rng, tau, rho: float, r0: float, g: float, plain) -> np.ndarray:
    """Delays of the photons that reach the parallel or the perpendicular detector.

    Both detectors together see ``e^(-t/tau) (G (1 + 2 r) + 1 - r)`` with ``r = r0 e^(-t/rho)``, which is
    not an exponential: a second one, ``1/tau + 1/rho``, takes its share of the photons.
    """
    tau = np.broadcast_to(np.asarray(tau, float), plain.shape)
    fast = tau * rho / (tau + rho)
    slow_part, fast_part = (g + 1.0) * tau, r0 * (2.0 * g - 1.0) * fast
    share = np.divide(fast_part, slow_part + fast_part, out=np.zeros(plain.shape), where=tau > 0)
    unit = np.divide(plain, tau, out=np.zeros(plain.shape), where=tau > 0)
    return np.where(rng.random(plain.shape) < share, unit * fast, plain)


def simulate(t: Truth) -> Photons:
    """The photons of *t* in time order."""
    rng = np.random.default_rng(t.seed + 77)
    time_s, stream, species, molecule = _engine(t)
    if t.excitation == "cw":
        keep = stream < 2
        time_s, stream, species, molecule = (a[keep] for a in (time_s, stream, species, molecule))
    n = time_s.size
    n_fret = len(t.efficiencies)
    e_of = np.array(
        list(t.efficiencies)
        + ([0.0] if t.donor_only > 0 else [])
        + ([0.0] if t.acceptor_only > 0 else [])
    )
    is_a_only = np.zeros(e_of.size, bool)
    if t.acceptor_only > 0:
        is_a_only[-1] = True
    e = e_of[species]
    fret = species < n_fret
    tau_da = t.tau_d * (1 - e)
    # where an acceptor-detector photon after the donor laser comes from
    i_aa = t.beta * t.gamma
    has_a = fret | is_a_only[species]
    w_fret = np.where(fret, t.gamma * e, 0.0)
    w_leak = np.where(is_a_only[species], 0.0, t.alpha * (1 - e))
    w_direct = np.where(has_a, t.delta * i_aa, 0.0)
    u = rng.random(n) * (w_fret + w_leak + w_direct)
    origin = np.where(
        u < w_fret, 0, np.where(u < w_fret + w_leak, 1, 2)
    )  # sensitised, leak, direct
    d_emission = (stream == 0) | ((stream == 1) & (origin == 1))
    t_d = rng.exponential(1.0, n) * tau_da
    t_a = rng.exponential(t.tau_a, n)
    if t.polarised:
        t_d = np.where(d_emission, _polarised_delays(rng, tau_da, t.rho, t.r0, t.g_green, t_d), t_d)
        direct = ~d_emission & ~((stream == 1) & (origin == 0))
        t_a = np.where(direct, _polarised_delays(rng, t.tau_a, t.rho_a, t.r0, t.g_red, t_a), t_a)
    emission = np.where(d_emission, t_d, np.where((stream == 1) & (origin == 0), t_d + t_a, t_a))
    t0 = np.where(stream == 2, t.acceptor_pulse_ns, t.donor_pulse_ns)
    # polarisation from the anisotropy at the emission time
    r = np.where(
        d_emission,
        t.r0 * np.exp(-emission / t.rho),
        np.where((stream == 1) & (origin == 0), 0.0, t.r0 * np.exp(-emission / t.rho_a)),
    )
    green = stream == 0
    macro = np.floor(time_s / MACRO_S).astype(np.int64)

    # background: dark counts on every detector; scattered light of each laser
    t_bg, ch_bg, mic_bg = [], [], []
    total = t.seconds
    for c in range(2):
        k = rng.poisson(t.dark_khz * 1e3 * total)
        t_bg.append(rng.uniform(0, total, k))
        ch_bg.append(np.full(k, c))
        mic_bg.append(rng.uniform(0, t.period_ns, k))
        for pulse in (
            (t.donor_pulse_ns,)
            if t.excitation == "cw" or c == 0
            else (t.donor_pulse_ns, t.acceptor_pulse_ns)
        ):
            k = rng.poisson(t.scatter_khz * 1e3 * total)
            t_bg.append(rng.uniform(0, total, k))
            ch_bg.append(np.full(k, c))
            mic_bg.append(np.full(k, pulse))
    t_bg, ch_bg, mic_bg = np.concatenate(t_bg), np.concatenate(ch_bg), np.concatenate(mic_bg)
    colour = np.concatenate([np.where(green, 0, 1), ch_bg])
    macro = np.concatenate([macro, np.floor(t_bg / MACRO_S).astype(np.int64)])
    ns = np.concatenate([t0 + emission, mic_bg]) + rng.normal(0, t.irf_sigma_ns, macro.size)
    r = np.concatenate([r, np.zeros(t_bg.size)])
    stream_all = np.concatenate([stream, np.full(t_bg.size, -1)])
    species = np.concatenate([species, np.full(t_bg.size, -1)])
    molecule = np.concatenate([molecule, np.full(t_bg.size, -1)])
    keep = np.ones(macro.size, bool)
    if t.excitation == "alex":
        # the lasers alternate on the macro clock: a photon of a laser that is off never happened
        phase = macro % t.alex_period
        half = t.alex_period // 2
        gap = t.alex_period // 40
        on_d = (phase >= gap) & (phase < half - gap)
        on_a = (phase >= half + gap) & (phase < t.alex_period - gap)
        keep = np.where(stream_all == 2, on_a, np.where(stream_all >= 0, on_d, True))
        ns = np.zeros(macro.size)
    if t.polarised:
        g = np.where(colour == 0, t.g_green, t.g_red)
        par, perp = g * (1 + 2 * r), (1 - r)  # G = eta_par / eta_perp
        second = rng.random(macro.size) >= par / (par + perp)
    else:
        second = np.zeros(macro.size, bool)
    chans = np.array([[t.donor[0], t.donor[-1]], [t.acceptor[0], t.acceptor[-1]]])
    routing = chans[colour, second.astype(int)]
    micro = np.floor((ns % t.period_ns) / t.dt_ns).astype(np.int64) % N_MICRO
    order = np.flatnonzero(keep)
    order = order[np.argsort(macro[order], kind="stable")]
    return Photons(
        macro[order].astype(np.uint64),
        micro[order].astype(np.uint16),
        routing[order].astype(np.int8),
        species[order],
        molecule[order],
        stream_all[order],
        t,
    )
