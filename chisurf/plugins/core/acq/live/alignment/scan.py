"""Auto-alignment on count rate and FCS counts per molecule (CPM). Hardware-agnostic: it sees named MotorAxis objects
and a photon source, so the same procedure runs on the digital twin (rvz_twin) and on the instrument.

Strategy, per group of axes (the two axes of one mount):
- line scans in the approach direction only. The scan starts below the range (one overshoot move), then only
  steps up, so the lash is never crossed during a scan;
- the new set point is the centroid of the points within `keep` of the best. A peak gives its top, a flat
  plateau (tolerant optics after the pinhole) its middle, which is the most robust place;
- both axes alternate with shrinking ranges until the gain is below the noise.

Objectives:
- rate: the count rate in the selected channels over `dwell` seconds; sigma = sqrt(n) / dwell;
- cpm: an FCS measurement. Cross-correlation of the two polarization channels of one band (no afterpulsing,
  no dead time), fitted for N with a 3D-diffusion model, gives CPM = rate / N.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

CHANNELS = ("s_short", "s_long", "p_short", "p_long")


# --- measuring -------------------------------------------------------------------------------------------------------
class Photons:
    """a photon source with a clock: read(dt) -> dict(macro, channel, macro_ns). On the twin, reading also lets the
    twin's time pass (sleep); on hardware, time passes by itself."""

    def __init__(self, stream, sleep=None):
        self.stream = stream
        self.sleep = sleep or (lambda dt: None)
        self.n_reads = 0
        self.seconds = 0.0

    def read(self, dt):
        ph = self.stream.read(dt)
        self.sleep(dt)
        self.n_reads += 1
        self.seconds += dt
        return ph


@dataclass
class RateObjective:
    channels: tuple = CHANNELS
    dwell: float = 0.2

    def __call__(self, photons: Photons):
        ph = photons.read(self.dwell)
        idx = [CHANNELS.index(c) for c in self.channels]
        sel = np.isin(ph["channel"], idx)
        n = int(sel.sum())
        # sigma from 10 sub-intervals: in solution the number of molecules in the focus fluctuates, which is far
        # more noise than counting statistics
        t = (ph["macro"][sel].astype(np.float64) * ph["macro_ns"] * 1e-9) - ph["t0_ns"] * 1e-9
        k = np.bincount(np.clip((t / self.dwell * 10).astype(int), 0, 9), minlength=10)
        sd = np.std(k, ddof=1) * 10 / np.sqrt(10) / self.dwell
        return n / self.dwell, max(sd, np.sqrt(max(n, 1)) / self.dwell)


def fcs_fit(macro_a, macro_b, macro_ns, duration_s, aspect=2.4):
    """cross-correlation of two detectors and a 3D diffusion fit: (N, tauD s, rate Hz, curve)"""
    import tttrlib

    from chisurf.core.math.numerics import curve_fit

    c = tttrlib.Correlator()
    c.n_bins, c.n_casc = 8, 25
    c.set_macrotimes(macro_a.astype(np.uint64), macro_b.astype(np.uint64))
    c.set_weights(np.ones(len(macro_a)), np.ones(len(macro_b)))
    x = np.asarray(c.x_axis) * macro_ns * 1e-9
    y = np.asarray(c.correlation)
    m = (x > 1e-6) & (x < duration_s / 20) & np.isfinite(y)

    def g(t, N, td, off):
        return off + 1 / N / (1 + t / td) / np.sqrt(1 + t / td / aspect**2)

    try:
        p, _ = curve_fit(
            g, x[m], y[m], p0=(1.0, 1e-4, 1.0), bounds=([1e-3, 1e-6, 0.5], [1e4, 1.0, 1.5])
        )
    except Exception:
        return np.nan, np.nan, np.nan, (x, y)
    rate = (len(macro_a) + len(macro_b)) / duration_s
    return float(p[0]), float(p[1]), rate, (x, y)


@dataclass
class CpmObjective:
    """counts per molecule in one band (short or long) from the cross-correlation of its s and p detectors"""

    band: str = "short"
    dwell: float = 3.0

    def __call__(self, photons: Photons):
        ph = photons.read(self.dwell)
        a = ph["channel"] == CHANNELS.index(f"s_{self.band}")
        b = ph["channel"] == CHANNELS.index(f"p_{self.band}")
        N, td, rate, _ = fcs_fit(ph["macro"][a], ph["macro"][b], ph["macro_ns"], self.dwell)
        if not np.isfinite(N):
            return 0.0, np.inf
        cpm = rate / N
        # relative error of N from an FCS of duration T: ~ 1/sqrt(T / tauD) (rough, counting the independent windows)
        rel = 1.0 / np.sqrt(max(self.dwell / max(td, 1e-6), 1.0)) * 3.0
        return cpm, cpm * rel


# --- strategies ------------------------------------------------------------------------------------------------------
@dataclass
class ScanLog:
    axis: str
    positions: list
    values: list
    sigmas: list
    chosen: int
    note: str = ""


def line_scan(
    axis, objective, photons, center, half_range, n=9, keep=0.9, log=None, lo=None, hi=None
):
    """scan [center - half_range, center + half_range] in the approach direction; returns (set point, best value,
    edge): edge is -1 / +1 when the best point is the first / last of the scan (the top lies further out), else 0"""
    a, b = center - half_range, center + half_range
    if lo is not None:
        a = max(a, lo)
    if hi is not None:
        b = min(b, hi)
    pos = np.unique(np.round(np.linspace(a, b, n)).astype(int))
    if axis.approach < 0:
        pos = pos[::-1]
    vals, sig = [], []
    for p in pos:
        axis.move_to(int(p))
        v, s = objective(photons)
        vals.append(v)
        sig.append(s)
    vals = np.asarray(vals, float)
    sig = np.asarray(sig, float)
    best = np.nanmax(vals)
    edge = 0
    if not np.isfinite(best) or best <= 0:
        set_pt = int(center)
    else:
        # points that are within `keep` of the best, or within 2 sigma of it
        ib = int(np.nanargmax(vals))
        good = vals >= np.minimum(keep * best, best - 2 * sig[ib])
        w = np.clip(vals[good] - np.min(vals), 1e-12, None)
        set_pt = int(round(np.sum(pos[good] * w) / np.sum(w)))
        clear = best - np.min(vals) > 3 * sig[ib]  # a real slope, not noise
        if clear and pos[ib] == pos.max() and pos.max() < (hi if hi is not None else np.inf):
            edge = +1
        elif clear and pos[ib] == pos.min() and pos.min() > (lo if lo is not None else -np.inf):
            edge = -1
    axis.move_to(set_pt)
    retries = 0
    if np.isfinite(best) and best > 0:
        order = np.argsort(pos)
        _, retries = settle_check(
            axis,
            objective,
            photons,
            float(np.interp(set_pt, pos[order], vals[order])),
            float(np.nanmedian(sig)),
        )
    if log is not None:
        log.append(
            ScanLog(
                axis.name,
                pos.tolist(),
                vals.tolist(),
                sig.tolist(),
                set_pt,
                ("edge " if edge else "") + (f"re-approaches {retries}" if retries else ""),
            )
        )
    return set_pt, best, edge


MAX_LASH_HS = (
    250  # more play than this: a loose coupling, a worn gear or old grease (reported, compensated)
)
STIFF_LASH_HS = 100  # more than this (fresh: ~40): work the grease in and slow the axis down first


def _top(pos, vals, sig, keep=0.9):
    """centroid of the points near the best (within keep x best or 2 sigma of it)"""
    ib = int(np.nanargmax(vals))
    best = vals[ib]
    good = vals >= np.minimum(keep * best, best - 2 * sig[ib])
    w = np.clip(vals[good] - np.min(vals), 1e-12, None)
    return float(np.sum(pos[good] * w) / np.sum(w)), ib


def bidir_scan(axis, objective, photons, center, half_range, n=9, log=None, keep=0.9):
    """forward / backward scan, as done by hand: run through the peak in the approach direction, then back
    through it without the anti-backlash detour. Both runs show the peak, shifted by the play between screw and
    optic: the lash is the distance between the two apparent peaks, and the forward peak is where an
    approach-direction move puts the optic on the true top. Returns a dict:
    set_pt (half-steps, to approach to), lash_hs, best, sigma, flat (no response either way: the optic does not
    follow), edge (the top lies beyond the forward run)."""
    lo, hi = getattr(axis, "lo", -np.inf), getattr(axis, "hi", np.inf)
    a = int(max(center - half_range, lo))
    b = int(min(center + half_range, hi))
    pos = np.unique(np.round(np.linspace(a, b, n)).astype(int))
    if axis.approach < 0:
        pos = pos[::-1]
    axis.move_to(int(pos[0]))  # preloaded in the approach direction
    fv, fs = [], []
    for p in pos:
        axis.raw_move(int(p) - axis.position())
        v, sg = objective(photons)
        fv.append(v)
        fs.append(sg)
    # backward: through the same points, and on past the start until the backward curve has gone over its own
    # top (the play has to be taken up before the optic moves back: with a lot of play the top comes late)
    bv, bs, bpos = [], [], []
    step = int(abs(pos[1] - pos[0])) if len(pos) > 1 else 10
    back = -axis.approach
    p = int(pos[-1])
    extra_max = 2 * MAX_LASH_HS
    while True:
        axis.raw_move(p - axis.position())
        v, sg = objective(photons)
        bv.append(v)
        bs.append(sg)
        bpos.append(p)
        past_start = (p - int(pos[0])) * back >= 0
        ib = int(np.argmax(bv))
        over_top = ib < len(bv) - 1 and bv[ib] - v > max(3 * sg, (1 - keep) * bv[ib])
        if past_start and (over_top or abs(p - int(pos[0])) >= extra_max):
            break
        nxt = p + back * step
        if not (lo <= nxt <= hi):
            break
        p = nxt
    fv, fs, bv, bs = (np.asarray(x, float) for x in (fv, fs, bv, bs))
    bpos = np.asarray(bpos)
    sig = float(np.nanmedian(np.r_[fs, bs]))
    level = float(np.nanmax(np.r_[fv, bv]))
    # does the optic respond? Noise alone gives a peak-to-peak of about 4 sigma over 10..20 points: ask for 6
    thr = max(6 * sig, 0.05 * level)
    flat = (np.ptp(fv) < thr) and (np.ptp(bv) < thr)
    out = {
        "best": level,
        "sigma": sig,
        "flat": bool(flat),
        "lash_hs": None,
        "edge": 0,
        "set_pt": int(center),
    }
    if not flat and level > 0:
        pf, ibf = _top(pos, fv, fs, keep)
        pb, _ = _top(bpos, bv, bs, keep)
        lash = abs(pf - pb)
        out["lash_hs"] = float(lash)
        out["set_pt"] = int(round(pf))
        clear = fv[ibf] - np.min(fv) > 3 * fs[ibf]
        if clear and ibf == len(pos) - 1 and pos[-1] != (hi if axis.approach > 0 else lo):
            out["edge"] = axis.approach
        elif clear and ibf == 0 and pos[0] != (lo if axis.approach > 0 else hi):
            out["edge"] = -axis.approach
    axis.move_to(out["set_pt"])
    out["retries"] = 0
    if not flat and level > 0:
        _, out["retries"] = settle_check(
            axis,
            objective,
            photons,
            float(np.interp(out["set_pt"], np.sort(pos), fv[np.argsort(pos)])),
            sig,
        )
    if log is not None:
        note = (
            "flat both ways"
            if flat
            else f"lash {out['lash_hs']:.0f} hs, re-approaches {out['retries']}"
        )
        log.append(
            ScanLog(
                axis.name,
                pos.tolist() + bpos.tolist(),
                fv.tolist() + bv.tolist(),
                fs.tolist() + bs.tolist(),
                out["set_pt"],
                "bidir: " + note,
            )
        )
    return out


def settle_check(axis, objective, photons, expect, sigma, tries=2):
    """after moving to a set point: does the signal reproduce what the scan saw there? Stiff old grease makes the
    optic stop short (stick-slip) or the lash larger than the overshoot. If it falls short by more than 3 sigma and
    5 %, approach again with a larger overshoot and at half the speed. Returns (value, retries)"""
    v, s = objective(photons)
    k = 0
    while k < tries and v < expect - max(3 * max(s, sigma), 0.05 * expect):
        k += 1
        axis.overshoot = int(axis.overshoot * 1.6)
        if hasattr(axis, "set_speed"):
            axis.set_speed(max(100, int(getattr(axis, "speed_hs_s", 400) / 2)))
        target = axis.position()
        axis.raw_move(-axis.approach * axis.overshoot)
        axis.move_to(target)
        v, s = objective(photons)
    if v < expect - max(3 * max(s, sigma), 0.05 * expect):
        v, n = nudge(axis, objective, photons, expect, max(s, sigma))
        k += n
    return v, k


def nudge(axis, objective, photons, expect, sigma, max_moves=24):
    """the optic stopped short of where the scan saw `expect` (a sticking mount, stiff grease, a jammed thread):
    feel it in by the light, as one does by hand. Creep on in the approach direction while the signal rises;
    nothing changes for two creeps: push harder (the mount is held, the screw must wind further before it lets
    go); the signal falls: it went past the top, so back off (full overshoot), come in again to just before the
    best place seen and creep with half the step. Ends at the best place seen. Returns (value, moves)."""
    tol = max(3 * sigma, 0.05 * expect)
    step = max(4, int(axis.lash_hs or axis.overshoot) // 8)
    v, s = objective(photons)
    best_v, best_p = v, axis.position()
    flat = 0
    moves = 0
    while moves < max_moves and v < expect - tol:
        if not (axis.lo <= axis.position() + axis.approach * step <= axis.hi):
            break
        axis.raw_move(axis.approach * step)
        moves += 1
        v1, s = objective(photons)
        noise = 2 * max(s, sigma)
        if v1 > best_v:
            best_v, best_p = v1, axis.position()
        if v1 > v + noise:
            flat = 0  # it follows: keep creeping
        elif v1 < v - noise:
            # past the top: back off, come in to just before the best place, finer steps
            step = max(2, step // 2)
            axis.move_to(int(best_p - axis.approach * step))
            moves += 1
            flat = 0
            v1, s = objective(photons)
        else:
            flat += 1
            if flat >= 2:  # held: wind the screw further before it lets go
                step = min(2 * step, int(axis.overshoot))
                flat = 0
        v = v1
    if v < best_v - 2 * max(s, sigma):
        axis.move_to(int(best_p))
        v, s = objective(photons)
        moves += 1
    return v, moves


def exercise(axis, amount=400, times=2):
    """free a sticking mount: run it out and back a few times (approach-only at the end), as one would by hand"""
    p = axis.position()
    for _ in range(times):
        for t in (p - amount, p + amount):
            t = int(min(max(t, axis.lo), axis.hi))
            axis.raw_move(t - axis.position())
    axis.move_to(p)


def spiral_search(g, axes, photons, objective, floor, log=None, step=None, rings=8):
    """two axes of one mount, signal lost: a square spiral around the start (approach-only moves), steps of a
    third of the group's first range, until the objective exceeds `floor`. Returns True when found (stays there)."""
    a, b = (axes[n] for n in g.axes)
    x0, y0 = a.position(), b.position()
    step = int(step or max(20, g.range_hs / 3))
    pts = [(0, 0)]
    for k in range(1, rings + 1):
        for i in range(-k, k + 1):
            pts += [(i, -k), (k, i), (-i, k), (-k, -i)]
    seen = set()
    for i, j in pts:
        if (i, j) in seen:
            continue
        seen.add((i, j))
        tx, ty = x0 + i * step, y0 + j * step
        if not (a.lo <= tx <= a.hi and b.lo <= ty <= b.hi):
            continue
        a.move_to(tx)
        b.move_to(ty)
        v, s = objective(photons)
        if log is not None:
            log.append(ScanLog(g.name, [tx, ty], [v], [s], -1, "search"))
        if v > floor:
            return True
    a.move_to(x0)
    b.move_to(y0)
    return False


@dataclass
class Group:
    """axes of one mount aligned together on one objective"""

    name: str
    axes: list
    objective: Callable[..., Any]
    range_hs: float  # first scan half-range (half-steps)
    min_range_hs: float = 8.0
    n: int = 9
    passes: int = 4
    problems: dict = field(
        default_factory=dict
    )  # axis -> what is wrong with it (filled by align_group)


def align_group(g: Group, axes: dict, photons: Photons, log, follow=6):
    """align the axes of one group. As done by hand:
    - first pass per axis: a forward / backward scan through the peak. It measures this axis's lash from the light
      (the two apparent peaks), sets its overshoot to clear it, and finds the top. If neither direction responds,
      the mount is run out and back to free it and scanned again; still nothing: the axis is reported stuck and
      left out (other groups can compensate);
    - then approach-only line scans with shrinking ranges;
    - slope following: a top beyond the scan is followed (one range further out, up to `follow` times);
    - never end worse than the start: if the group finishes below its start by more than the noise, its axes go
      back.
    Problems are written to g.problems (axis -> text) for the operator's report."""
    g.problems = {}
    start = {n: axes[n].position() for n in g.axes}
    v0, s0 = g.objective(photons)
    r = g.range_hs
    last = None
    active = list(g.axes)
    for k in range(g.passes):
        for name in list(active):
            ax = axes[name]
            if k == 0 and ax.lash_hs is None:
                res: dict[str, Any] = {}
                for attempt in range(follow + 1):
                    res = bidir_scan(ax, g.objective, photons, ax.position(), r, g.n, log=log)
                    if res["flat"] and attempt == 0:
                        # flat both ways: a stuck optic, or a wide plateau (the tolerant mounts after the pinhole).
                        # Free it (out and back), then look 2.5x wider: a moving optic shows the plateau's edges
                        exercise(ax)
                        res = bidir_scan(
                            ax, g.objective, photons, ax.position(), 2.5 * r, g.n, log=log
                        )
                    if res["flat"] or not res["edge"]:
                        break
                    t = min(max(ax.position() + res["edge"] * r, ax.lo), ax.hi)
                    ax.move_to(int(t))
                if res["flat"]:
                    g.problems[name] = "does not move its optic (stuck mount or slipping coupling)"
                    active.remove(name)
                    ax.move_to(start[name])
                    continue
                if res["lash_hs"] is not None:
                    if res["lash_hs"] > STIFF_LASH_HS and not getattr(ax, "_worked_in", False):
                        # much more play than a fresh axis: old, stiff grease (or a loose coupling). Work the grease
                        # in (out and back, slowly), lower the speed (more torque), and measure again
                        ax._worked_in = True
                        if hasattr(ax, "set_speed"):
                            ax.set_speed(200)
                        exercise(ax, amount=int(2 * r + res["lash_hs"]), times=3)
                        res2 = bidir_scan(ax, g.objective, photons, ax.position(), r, g.n, log=log)
                        if not res2["flat"] and res2["lash_hs"] is not None:
                            # play does not go away by working the grease in: keep the larger measured value
                            res = {**res2, "lash_hs": max(res["lash_hs"], res2["lash_hs"])}
                    ax.lash_hs = res["lash_hs"]
                    ax.overshoot = int(max(ax.overshoot, 1.5 * res["lash_hs"] + 40))
                    if res["lash_hs"] > MAX_LASH_HS:
                        g.problems[name] = (
                            f"has {res['lash_hs']:.0f} half-steps of play (old grease, loose coupling "
                            "or worn gear): compensated"
                        )
                continue
            for _ in range(follow + 1):
                _, _, edge = line_scan(
                    ax,
                    g.objective,
                    photons,
                    ax.position(),
                    r,
                    g.n,
                    log=log,
                    lo=getattr(ax, "lo", None),
                    hi=getattr(ax, "hi", None),
                )
                if not edge:
                    break
                # re-centre one range further out (inside the soft limits) and scan again
                t = ax.position() + edge * r
                t = min(max(t, getattr(ax, "lo", -np.inf)), getattr(ax, "hi", np.inf))
                ax.move_to(int(t))
        if not active:
            break
        v, s = g.objective(photons)
        if last is not None and v - last[0] < 2 * s and r <= 2 * g.min_range_hs:
            break
        last = (v, s)
        r = max(g.min_range_hs, r / 2.5)
    v, s = g.objective(photons)
    if v < v0 - 2 * max(s, s0):
        for n, p in start.items():
            axes[n].move_to(p)
        if log is not None:
            log.append(
                ScanLog(g.name, [], [v0, v], [s0, s], -1, "reverted: worse than at the start")
            )
        return g.objective(photons)
    return v, s


# ASSUMED first ranges from the twin's sensitivity table (half-steps to 10 % signal loss): 3 x hs10, at least the lash
DEFAULT_GROUPS = [
    # excitation and the common path: all detectors count
    ("coupler", ["coupler_x", "coupler_y"], "rate", CHANNELS, 400),
    ("km_obj", ["km_obj_a", "km_obj_b"], "rate", CHANNELS, 300),
    ("dichroic", ["dichroic_a", "dichroic_b"], "rate", CHANNELS, 120),
    # detection before the pinhole
    ("side_mirror", ["side_mirror_a", "side_mirror_b"], "rate", CHANNELS, 200),
    # after the pinhole: each mount on the detectors it feeds
    ("pbs", ["pbs_a", "pbs_b"], "rate", ("s_short", "s_long"), 600),
    ("corner_mirror", ["corner_mirror_a", "corner_mirror_b"], "rate", ("p_short", "p_long"), 600),
    ("dmlp_s", ["dmlp_s_a", "dmlp_s_b"], "rate", ("s_short", "s_long"), 600),
    ("mirror_s", ["mirror_s_a", "mirror_s_b"], "rate", ("s_long",), 600),
    ("dmlp_p", ["dmlp_p_a", "dmlp_p_b"], "rate", ("p_short", "p_long"), 600),
    ("mirror_p", ["mirror_p_a", "mirror_p_b"], "rate", ("p_long",), 600),
]


def default_procedure(axes: dict, dwell=0.2, final_cpm=True, band="short"):
    """groups for the axes that exist (variants drop motors); then a final CPM pass on the sensitive mounts"""
    groups = []
    for name, ax, kind, chans, rng in DEFAULT_GROUPS:
        ax = [a for a in ax if a in axes]
        if ax:
            groups.append(Group(name, ax, RateObjective(tuple(chans), dwell), rng))
    if final_cpm:
        fin = [
            a for a in ("dichroic_a", "dichroic_b", "side_mirror_a", "side_mirror_b") if a in axes
        ]
        if fin:
            groups.append(
                Group("final_cpm", fin, CpmObjective(band, 3.0), 30, min_range_hs=8, n=7, passes=1)
            )
    return groups


@dataclass
class AlignResult:
    groups: list = field(default_factory=list)
    log: list = field(default_factory=list)
    seconds_measured: float = 0.0
    wall_s: float = 0.0


def run(axes: dict, photons: Photons, groups=None, before_each=None):
    """run the procedure; returns AlignResult (per group: final value and sigma)"""
    t0 = time.monotonic()
    groups = groups or default_procedure(axes)
    res = AlignResult()
    for g in groups:
        if before_each:
            before_each(g)
        v, s = align_group(g, axes, photons, res.log)
        res.groups.append(
            {"group": g.name, "value": v, "sigma": s, "objective": type(g.objective).__name__}
        )
    res.seconds_measured = photons.seconds
    res.wall_s = time.monotonic() - t0
    return res
