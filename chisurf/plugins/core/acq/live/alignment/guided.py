"""Guided alignment: a foolproof procedure that anyone can run, developed and tested on the digital twin (rvz_twin).

Principles:
- the software decides, the operator only does one simple, labelled action at a time;
- motors first: the operator is asked to touch a knob only when the motors cannot fix the problem;
- every manual action is checked. With a live meter (0..100 % of the best seen, with the best marked), the
  software tells the operator when to stop. If an action made things worse, the operator is told how to undo it;
- every step ends in a measured pass / fail with a plain-language diagnosis, and every run writes a report.

Interfaces:
- Instrument: what the procedure needs from the hardware (motors, count rates, FCS); see live/motors.py and
  live/alignment/scan.py;
- Operator: say / ask / adjust (a manual knob task with a live meter). Implementations: ConsoleOperator (terminal),
  VirtualOperator (the twin's simulated person, with human errors), and later the emtk panel in PhAcq.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .scan import CHANNELS, Photons, RateObjective, align_group, fcs_fit, spiral_search

LABELS = {"s_short": "S1", "s_long": "S2", "p_short": "P1", "p_long": "P2"}


# --- what the procedure needs from the instrument --------------------------------------------------------------------
class Instrument:
    """motors (named MotorAxis), a photon reader (alignment.Photons), and the instrument's own reference numbers"""

    def __init__(
        self, axes: dict, photons: Photons, reference: dict | None = None, power_monitor=None
    ):
        self.axes = axes
        self.photons = photons
        self.power_monitor = (
            power_monitor  # () -> laser power in uW at the PBS monitor port (DLight), or None
        )
        # reference = what this instrument delivers when it is well aligned (from its last good alignment or the
        # factory acceptance): per-detector rate shares and the CPM of the calibration dye at the standard power
        self.reference = reference or {}

    def rates(self, dwell=0.2):
        ph = self.photons.read(dwell)
        n = np.bincount(ph["channel"], minlength=4)[:4]
        return {c: float(n[i] / dwell) for i, c in enumerate(CHANNELS)}

    def fcs(self, dwell=5.0, band="short"):
        ph = self.photons.read(dwell)
        a = ph["channel"] == CHANNELS.index(f"s_{band}")
        b = ph["channel"] == CHANNELS.index(f"p_{band}")
        N, td, rate, _ = fcs_fit(ph["macro"][a], ph["macro"][b], ph["macro_ns"], dwell, aspect=5.0)
        return {
            "N": N,
            "tauD_us": td * 1e6 if np.isfinite(td) else np.nan,
            "rate_hz": rate,
            "cpm_hz": rate / N if np.isfinite(N) and N > 0 else 0.0,
        }


# --- the operator ----------------------------------------------------------------------------------------------------
@dataclass
class KnobTask:
    """one manual adjustment: turn ONE labelled knob while watching the meter"""

    knob: str  # label on the instrument (e.g. "PH-X")
    where: str  # where the knob is (plain words; the GUI shows a picture)
    meter_channels: tuple  # detectors whose count rate drives the meter
    hint_turns: float = 0.5  # how far it may have to go (turns), for the operator's patience


def turn_words(t):
    """0.25 -> 'a quarter turn clockwise' (seen from the operator); negative: anticlockwise"""
    a = abs(t)
    n = {
        0.25: "a quarter turn",
        0.5: "half a turn",
        0.75: "three quarters of a turn",
        1.0: "one full turn",
    }.get(round(a * 4) / 4, f"{a:.2g} turns")
    return n + (" clockwise" if t > 0 else " anticlockwise")


class Operator:
    def say(self, text: str, kind: str = "info"):
        raise NotImplementedError

    def ask(self, text: str, options=("OK",)) -> str:
        raise NotImplementedError

    def step(self, knob: str, where: str, turns: float) -> str:
        """an instructed turn: 'turn knob X a quarter turn clockwise, then press OK'. Default: as a question"""
        return self.ask(f"Turn knob {knob} ({where}) {turn_words(turns)}, then press OK.", ("OK",))

    def adjust(self, task: KnobTask, meter: Callable[[], dict]) -> str:
        """let the operator turn task.knob while meter() returns {"value", "best", "percent", "advice"}; returns
        'done' or 'stuck'"""
        raise NotImplementedError


class ConsoleOperator(Operator):
    """a person at the terminal"""

    def say(self, text, kind="info"):
        print(
            {"info": "  ", "ok": "✔ ", "warn": "⚠ ", "fail": "✘ ", "do": "👉 "}.get(kind, "  ")
            + text,
            flush=True,
        )

    def ask(self, text, options=("OK",)):
        while True:
            a = input(f"{text} [{'/'.join(options)}] ").strip()
            for o in options:
                if a.lower() == o.lower() or (a and o.lower().startswith(a.lower())):
                    return o

    def adjust(self, task, meter):
        print(
            f"👉 Turn knob {task.knob} ({task.where}) slowly, a little at a time. Press Enter to read the meter, "
            f"type d + Enter when the meter says STOP, or s + Enter if nothing helps."
        )
        while True:
            m = meter()
            bar = "█" * int(m["percent"] / 4)
            print(f"   {bar:<25s} {m['percent']:5.1f} %   {m['advice']}")
            a = input().strip().lower()
            if a.startswith("d"):
                return "done"
            if a.startswith("s"):
                return "stuck"


@dataclass
class VirtualOperator(Operator):
    """the twin's person: turns the twin's knobs by looking at the meter, with human errors.
    labels: knob label -> twin knob name"""

    twin: object
    labels: dict
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(0))
    p_wrong_knob: float = 0.1  # starts on the wrong knob (a neighbour), notices only via the meter
    p_wrong_way: float = 0.5  # first turn direction is a coin toss
    step_turns: float = 0.05  # one "little turn"
    overshoot: float = 0.5  # turns on a bit after the advice says stop (in steps)
    patience: int = 60  # meter reads before giving up
    transcript: list = field(default_factory=list)

    def say(self, text, kind="info"):
        self.transcript.append(("say", kind, text))

    def ask(self, text, options=("OK",)):
        self.transcript.append(("ask", text, options))
        return options[0]

    def step(self, knob, where, turns):
        """a person told to turn a quarter turn turns a bit more or less, and now and then the wrong way"""
        k = self.labels[knob]
        sgn = -1 if self.rng.random() < self.p_wrong_way * 0.2 else 1
        self.twin.turn(k, sgn * turns * (1 + 0.2 * self.rng.standard_normal()))
        self.transcript.append(("step", knob, turns, sgn))
        return "OK"

    def adjust(self, task, meter):
        knob = self.labels[task.knob]
        if self.rng.random() < self.p_wrong_knob:
            others = [v for v in self.labels.values() if v != knob]
            knob = others[self.rng.integers(len(others))]
            self.transcript.append(("mistake", "wrong knob", knob))
        d = self.step_turns * (1 if self.rng.random() > self.p_wrong_way else -1)
        reads = 0
        while reads < self.patience:
            m = meter()
            reads += 1
            self.transcript.append(("meter", task.knob, round(m["percent"], 1), m["advice"]))
            if m["advice"] == "STOP":
                # a person stops a little late
                if self.rng.random() < self.overshoot:
                    self.twin.turn(knob, d)
                return "done"
            if m["advice"] == "BACK":
                d = -d
            elif m["advice"] == "OTHER KNOB?" and knob != self.labels[task.knob]:
                self.transcript.append(("fix", "back to the right knob"))
                knob = self.labels[task.knob]
            self.twin.turn(knob, d * (1 + 0.3 * self.rng.standard_normal()))
        return "stuck"


class Meter:
    """live meter for a manual task: count rate of the chosen detectors, smoothed, relative to the best seen.
    Advice: TURN (keep going), BACK (got worse: turn the other way), STOP (passed the top and came back near it),
    OTHER KNOB? (nothing changes)."""

    def __init__(self, inst: Instrument, channels, dwell=0.3):
        self.inst, self.channels, self.dwell = inst, tuple(channels), dwell
        self.hist: list = []
        self.best = 0.0
        self.passed_top = False

    def __call__(self):
        r = self.inst.rates(self.dwell)
        v = sum(r[c] for c in self.channels)
        sig = max(
            np.sqrt(v * self.dwell) / self.dwell, 0.04 * v
        )  # counting + molecule-number noise
        self.hist.append(v)
        prev = self.hist[-2] if len(self.hist) > 1 else None
        self.best = max(self.best, v)
        pct = 100.0 * v / self.best if self.best > 0 else 0.0
        if prev is None:
            adv = "TURN"
        elif v < prev - 2 * sig:
            adv = "BACK"
            if self.best > v + 3 * sig:
                self.passed_top = True
        elif self.passed_top and v >= self.best - 1.5 * sig:
            adv = "STOP"
        elif len(self.hist) > 6 and np.ptp(self.hist[-6:]) < 2 * sig and pct > 97:
            adv = "STOP"  # flat top
        elif len(self.hist) > 8 and np.ptp(self.hist[-8:]) < 2 * sig:
            adv = "OTHER KNOB?"
        else:
            adv = "TURN"
        return {"value": v, "best": self.best, "percent": pct, "advice": adv}


# --- the procedure ---------------------------------------------------------------------------------------------------
@dataclass
class Limits:
    """pass / fail numbers (ASSUMED until set from the instrument's acceptance test)"""

    min_signal_over_dark: float = 3.0  # sample present and light reaches the detectors
    detector_share_tol: float = (
        0.25  # each detector within +-25 % of its reference share of the counts
    )
    cpm_fraction: float = 0.85  # CPM >= 85 % of the instrument's reference CPM
    tau_tol: float = 0.25  # diffusion time within +-25 % of the reference
    n_range: tuple = (0.2, 10.0)  # molecules in the focus: concentration sanity


@dataclass
class StepResult:
    name: str
    ok: bool
    message: str
    data: dict = field(default_factory=dict)
    seconds: float = 0.0


class GuidedAlignment:
    """the procedure. knobs: label -> {"where", "detectors"} for the manual adjusters that exist on this
    instrument (the pinhole and the detector lenses); groups: motor groups (alignment.Group) in procedure order"""

    def __init__(
        self,
        inst: Instrument,
        op: Operator,
        knobs: dict,
        limits: Limits | None = None,
        band="short",
    ):
        self.inst, self.op, self.knobs = inst, op, knobs
        self.limits = limits or Limits()
        self.band = band
        self.results: list[StepResult] = []

    # -- helpers ----------------------------------------------------------------------------------------------
    def _step(self, name, fn):
        t0 = self.inst.photons.seconds
        try:
            ok, msg, data = fn()
        except Exception as e:  # noqa: BLE001  a crash is a failed step with its reason
            ok, msg, data = False, f"internal error: {type(e).__name__}: {e}", {}
        r = StepResult(name, ok, msg, data, self.inst.photons.seconds - t0)
        self.results.append(r)
        self.op.say(f"{name}: {msg}", "ok" if ok else "fail")
        return r

    def _shares(self, r):
        tot = sum(r.values())
        return {c: (r[c] / tot if tot > 0 else 0.0) for c in CHANNELS}

    # -- steps ------------------------------------------------------------------------------------------------
    def preflight(self):
        """motors: clear old errors, reference doubtful positions (no endstops: alignment is relative), and move
        one motor per box a few steps out and back so a wiring or chain fault shows now, not mid-alignment"""
        bad, boxes = [], {}
        for name, ax in self.inst.axes.items():
            boxes.setdefault(id(ax.box), (ax.box, name))
        for box, _ in boxes.values():
            if box.status().error:
                box.clear()
        for name, ax in self.inst.axes.items():
            if ax.doubtful():
                ax.reference(ax.position() if hasattr(ax, "position") else 0)
        for box, name in boxes.values():
            ax = self.inst.axes[name]
            try:
                p = ax.position()
                ax.move_to(p + 8)
                ax.move_to(p)
                if box.status().status & 16:
                    raise RuntimeError("fault latched")
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name}: {e}")
        if bad:
            return (
                False,
                (
                    "a stepper box reports a fault. Switch the instrument off and on again; if the message "
                    "stays, call service (stepper box wiring)."
                ),
                {"faults": bad},
            )
        return True, "motors ready", {}

    def signal_check(self):
        r = self.inst.rates(0.5)
        tot = sum(r.values())
        dark = self.inst.reference.get("dark_hz", 4 * 300.0)
        pw = self.inst.power_monitor() if self.inst.power_monitor else None
        pref = self.inst.reference.get("power_uw")
        if pw is not None and pref and pw < 0.3 * pref:
            return (
                False,
                (
                    "the laser is off or blocked (power monitor reads "
                    f"{pw:.0f} uW, normally {pref:.0f} uW). Switch the laser on; check the key and the fibre plug."
                ),
                {"rates": r, "power_uw": pw},
            )
        if tot < 0.5 * dark:
            return (
                False,
                "the detectors count nothing. Check that the detector box is switched on (green lights).",
                {"rates": r},
            )
        if tot < self.limits.min_signal_over_dark * dark:
            # background only: no dye, or an instrument so far off that no light gets through. Ask; with the dye
            # confirmed, the motors search for the signal (the automatic step)
            a = self.op.ask(
                "Only background light. Is a fresh drop of the green calibration dye on the cover slip, "
                "with the objective focused into it?",
                ("Yes", "No"),
            )
            if a != "Yes":
                return (
                    False,
                    (
                        "no dye signal, only background. Put a drop of the green calibration dye on the cover "
                        "slip, focus into it, and press Start alignment again."
                    ),
                    {"rates": r, "power_uw": pw},
                )
            self.signal_lost = True
            return (
                True,
                "no signal yet: the motors will search for it",
                {"rates": r, "power_uw": pw},
            )
        # the commonest mistake: a wrong dye concentration. A short FCS says so before minutes of alignment
        f = self.inst.fcs(3.0, self.band)
        lo, hi = self.limits.n_range
        if np.isfinite(f["N"]) and f["N"] > hi:
            return (
                False,
                (
                    f"the dye is too concentrated ({f['N']:.0f} molecules in the focus): dilute it about "
                    f"{max(2, round(f['N'] / 2))}x with water, or use the 1 nM calibration vial."
                ),
                {"rates": r, "fcs": f},
            )
        if not np.isfinite(f["N"]) or f["N"] < lo:
            return (
                False,
                (
                    "no dye molecules seen (the light does not fluctuate): use a fresh drop of the calibration "
                    "dye and focus into the drop."
                ),
                {"rates": r, "fcs": f},
            )
        return (
            True,
            f"signal {tot / 1e3:.1f} kHz, {f['N']:.1f} molecules in the focus",
            {"rates": r, "power_uw": pw, "fcs": f},
        )

    SEARCH_GROUPS = ("dichroic", "side_mirror", "coupler")

    def search(self, groups, log):
        """the signal is lost: spiral search on the mounts that move the focus against the pinhole, most sensitive
        first, until the count rate is clearly above the dark rate"""
        dark = self.inst.reference.get("dark_hz", 4 * 300.0)
        floor = self.limits.min_signal_over_dark * dark
        obj = RateObjective(CHANNELS, 0.2)
        for gname in self.SEARCH_GROUPS:
            g = next((x for x in groups if x.name == gname), None)
            if g is None or len(g.axes) != 2:
                continue
            start = {n: self.inst.axes[n].position() for n in g.axes}
            if spiral_search(g, self.inst.axes, self.inst.photons, obj, floor, log):
                # light above dark is not yet dye: scatter, a reflection or a noise spike pass the floor too. A
                # short FCS must show molecules (a finite, plausible N), or the search goes on from the start
                if self._dye_seen():
                    return gname
                self.op.say(
                    f"light found with the {gname} motors, but no dye molecules in it", "info"
                )
            for n, p in start.items():
                self.inst.axes[n].move_to(p)
        return None

    def _dye_seen(self, seconds=3.0):
        f = self.inst.fcs(seconds, self.band)
        lo, hi = self.limits.n_range
        return bool(np.isfinite(f["N"]) and lo <= f["N"] <= 3 * hi)

    def auto(self, groups):
        log, problems = [], {}
        if getattr(self, "signal_lost", False):
            found = self.search(groups, log)
            if found is None:
                return (
                    False,
                    (
                        "no signal found by the motors. If the dye drop is on and focused, call service "
                        "(laser coupling or a detector)."
                    ),
                    {"scans": len(log)},
                )
            self.op.say(f"signal found with the {found} motors", "info")
        for g in groups:
            align_group(g, self.inst.axes, self.inst.photons, log)
            problems.update(getattr(g, "problems", {}) or {})
        r = self.inst.rates(1.0)
        lash = {
            n: round(a.lash_hs)
            for n, a in self.inst.axes.items()
            if getattr(a, "lash_hs", None) is not None
        }
        data = {"scans": len(log), "rates": r, "lash_hs": lash, "problems": problems}
        msg = f"motors aligned ({len(groups)} groups), {sum(r.values()) / 1e3:.1f} kHz"
        if problems:
            # the alignment worked around them (other mounts compensate); the verdict decides if that was enough
            for n, p in problems.items():
                self.op.say(
                    f"Motor {n} {p}. The alignment worked around it; tell service at the next visit.",
                    "warn",
                )
            msg += "; motor problems: " + ", ".join(problems)
        return True, msg, data

    def _low(self, ref, sh):
        return [c for c in CHANNELS if sh[c] < ref[c] * (1 - self.limits.detector_share_tol)]

    def knob_sweep(self, label, k, c, max_turns=2.0, step=0.25):
        """the detector sees nothing (its spot is off the chip): the meter cannot help yet. Counted quarter turns
        in a widening zig-zag (+1/4, -1/2, +3/4, ...) until the detector counts clearly above dark; returns True
        when found (the knob stays there)"""
        dark1 = self.inst.reference.get("dark_hz", 4 * 300.0) / 4
        pos, k_ = 0.0, 1
        while True:
            target = (k_ // 2 + k_ % 2) * step * (1 if k_ % 2 else -1)
            if abs(target) > max_turns + 1e-9:
                break
            self.op.step(label, k["where"], target - pos)
            pos = target
            if self.inst.rates(0.5)[c] > 4 * dark1 + 500:
                return True
            k_ += 1
        self.op.step(label, k["where"], -pos)  # back to where it was
        return False

    def detector_balance(self):
        """each detector against its reference share. Its mounts were aligned by the motors already; a detector still
        low gets its lens knobs: an instructed sweep if it sees nothing, then the meter. Stop as soon as it is fine."""
        ref = self.inst.reference.get("shares")
        r = self.inst.rates(2.0)
        sh = self._shares(r)
        if not ref:
            return True, "no reference shares yet: recorded these as the reference", {"shares": sh}
        fixed = []
        dark1 = self.inst.reference.get("dark_hz", 4 * 300.0) / 4
        for c in self._low(ref, sh):
            knobs = [
                (lab, k)
                for lab, k in self.knobs.items()
                if c in k["detectors"] and k.get("kind") == "lens"
            ]
            self.op.say(
                f"Detector {LABELS[c]} gets too little light. We fix it with its lens knobs.", "do"
            )
            if self.inst.rates(1.0)[c] < 4 * dark1 + 500:
                for lab, k in knobs[:2]:  # X, then Y: find the spot
                    if self.knob_sweep(lab, k, c):
                        fixed.append((c, lab, "found"))
                        break
            for lab, k in knobs:
                task = KnobTask(lab, k["where"], (c,), k.get("hint_turns", 0.5))
                res = self.op.adjust(task, Meter(self.inst, (c,)))
                fixed.append((c, lab, res))
                if c not in self._low(ref, self._shares(self.inst.rates(2.0))):
                    break
        r = self.inst.rates(2.0)
        sh = self._shares(r)
        still = self._low(ref, sh)
        if still:
            return (
                False,
                "detector(s) "
                + ", ".join(LABELS[c] for c in still)
                + " still low: call service (the detector may be off or its lid loose).",
                {"shares": sh, "manual": fixed},
            )
        return True, "all detectors in balance", {"shares": sh, "manual": fixed}

    def verify(self):
        f = self.inst.fcs(5.0, self.band)
        ref = self.inst.reference
        msgs, ok = [], True
        lo, hi = self.limits.n_range
        if not (lo <= f["N"] <= hi):
            ok = False
            msgs.append(
                f"{f['N']:.2f} molecules in the focus: the dye drop is too {'dilute' if f['N'] < lo else 'concentrated'} — use the 1 nM calibration vial"
            )
        if "cpm_hz" in ref and f["cpm_hz"] < self.limits.cpm_fraction * ref["cpm_hz"]:
            ok = False
            msgs.append(
                f"brightness {f['cpm_hz'] / 1e3:.1f} kHz per molecule is below {self.limits.cpm_fraction:.0%} of this instrument's {ref['cpm_hz'] / 1e3:.1f} kHz"
            )
        if "tauD_us" in ref and abs(f["tauD_us"] / ref["tauD_us"] - 1) > self.limits.tau_tol:
            ok = False
            msgs.append(
                f"diffusion time {f['tauD_us']:.0f} µs differs from the usual {ref['tauD_us']:.0f} µs: the focus is distorted (cover slip, correction collar or focus depth)"
            )
        return (
            ok,
            ("PASS: " if ok else "FAIL: ")
            + (
                f"{f['cpm_hz'] / 1e3:.1f} kHz per molecule, N {f['N']:.2f}, tauD {f['tauD_us']:.0f} µs"
                if ok
                else "; ".join(msgs)
            ),
            f,
        )

    # -- the whole thing --------------------------------------------------------------------------------------
    def run(self, groups, quick=True):
        """the whole procedure. quick: after the signal check, measure first (about 5 s of FCS); an instrument that
        already passes is done, and only one that fails gets the automatic and the guided alignment"""
        self.op.say("Alignment starts. Follow the instructions; you never need tools.", "info")
        for name, fn in (("preflight", self.preflight), ("signal", self.signal_check)):
            if not self._step(name, fn).ok:
                return self.report()
        if quick and self.inst.reference.get("cpm_hz") and not getattr(self, "signal_lost", False):
            ok, msg, data = self.verify()
            sh = self._shares(self.inst.rates(1.0))
            ref = self.inst.reference.get("shares") or {}
            balanced = all(sh[c] >= ref[c] * (1 - self.limits.detector_share_tol) for c in ref)
            if ok and balanced:
                self.results.append(StepResult("verify", True, "already aligned. " + msg, data))
                self.op.say("verify: already aligned. " + msg, "ok")
                return self.report()
            self.op.say(
                "quick check: "
                + ("detectors out of balance" if ok else msg.removeprefix("FAIL: "))
                + ". Aligning now.",
                "info",
            )
        start = {n: a.position() for n, a in self.inst.axes.items()}
        ok = self._step("motors", lambda: self.auto(groups)).ok
        if ok:
            self._step("detectors", self.detector_balance)
            self._step("verify", self.verify)
        rep = self.report()
        if not rep["ok"] and getattr(self, "signal_lost", False):
            # the motors searched without a confirmed signal: whatever they did is not known to be better. Put every
            # motor back, so a wrong answer (no dye after all) cannot leave a misaligned instrument
            for n, p in start.items():
                self.inst.axes[n].move_to(p)
            self.op.say("All motors are back where they were.", "info")
            rep["steps"].append(
                {
                    "name": "restore",
                    "ok": True,
                    "message": "motors back at their start positions",
                    "data": {},
                }
            )
        return rep

    def report(self):
        return {
            "ok": all(r.ok for r in self.results) and any(r.name == "verify" for r in self.results),
            "steps": [r.__dict__ for r in self.results],
            "measured_s": self.inst.photons.seconds,
        }
