"""Statistical process control for the instrument's references, as on a production line.

Each tracked quantity (a dye's brightness, its diffusion time, the G factor, the IRF width ...)
is a series of individual measurements, one per reference run. Its control chart is
Shewhart's individuals chart (I chart): the centre line is the mean of a baseline (the first
``baseline_n`` points -- phase I), the process sigma is estimated from the average moving
range, sigma = MR-bar / d2 (d2 = 1.128 for ranges of two), and the control limits are the
centre line +- 3 sigma.

The run rules are the Western Electric rules (Nelson's 1-3, 5, 6): a point beyond 3 sigma;
2 of 3 beyond 2 sigma on one side; 4 of 5 beyond 1 sigma on one side; 8 in a row on one side
of the centre; 6 in a row steadily rising or falling (a drift). Capability against spec limits
(LSL, USL) is Cpk = min(USL - mean, mean - LSL) / (3 sigma).

The verdict of a series is its latest point's: red when it breaks rule 1 or the process is not
capable (Cpk < 1), yellow when it breaks another rule or is barely capable (Cpk < 1.33), green
otherwise; grey while the baseline is still being built (fewer than ``min_n`` points).

References
----------
W. A. Shewhart (1931), Economic Control of Quality of Manufactured Product.
Western Electric Company (1956), Statistical Quality Control Handbook.
L. S. Nelson (1984), The Shewhart control chart -- tests for special causes,
J. Qual. Technol. 16, 237-239.
D. C. Montgomery (2019), Introduction to Statistical Quality Control, 8th ed., ch. 6.
"""

from __future__ import annotations

from typing import Any

import numpy as np

#: d2 for moving ranges of two consecutive points
D2 = 1.128

#: rule id -> what the user reads
RULES = {
    1: "beyond 3σ",
    2: "2 of 3 beyond 2σ",
    3: "4 of 5 beyond 1σ",
    4: "8 in a row on one side",
    5: "6 in a row rising or falling",
}


def individuals_limits(values, baseline_n: int | None = None) -> dict[str, float]:
    """Centre line, sigma (moving range / d2) and the 3-sigma limits of an I chart, from the
    first *baseline_n* values (all when None or more than there are)."""
    x = np.asarray(values, float)
    x = x[np.isfinite(x)]
    base = x[:baseline_n] if baseline_n else x
    if base.size == 0:
        return {"cl": float("nan"), "sigma": float("nan"), "ucl": float("nan"), "lcl": float("nan")}
    cl = float(np.mean(base))
    mr = np.abs(np.diff(base))
    sigma = float(np.mean(mr) / D2) if mr.size else 0.0
    return {"cl": cl, "sigma": sigma, "ucl": cl + 3 * sigma, "lcl": cl - 3 * sigma}


def rule_violations(values, cl: float, sigma: float) -> list[tuple[int, int]]:
    """``(index, rule)`` for every point that completes a Western Electric rule."""
    x = np.asarray(values, float)
    out: list[tuple[int, int]] = []
    if not (np.isfinite(cl) and np.isfinite(sigma) and sigma > 0):
        return out
    z = (x - cl) / sigma
    for i in range(len(z)):
        if abs(z[i]) > 3:
            out.append((i, 1))
        for side in (1, -1):
            w = side * z[max(0, i - 2) : i + 1]
            if len(w) == 3 and side * z[i] > 2 and np.sum(w > 2) >= 2:
                out.append((i, 2))
                break
        for side in (1, -1):
            w = side * z[max(0, i - 4) : i + 1]
            if len(w) == 5 and side * z[i] > 1 and np.sum(w > 1) >= 4:
                out.append((i, 3))
                break
        w = z[max(0, i - 7) : i + 1]
        if len(w) == 8 and (np.all(w > 0) or np.all(w < 0)):
            out.append((i, 4))
        w = x[max(0, i - 5) : i + 1]
        if len(w) == 6:
            d = np.diff(w)
            if np.all(d > 0) or np.all(d < 0):
                out.append((i, 5))
    return out


def capability(values, lsl: float | None, usl: float | None, sigma: float) -> float | None:
    """Cpk of the series against the spec limits (one-sided with one limit); None without
    limits or sigma."""
    x = np.asarray(values, float)
    x = x[np.isfinite(x)]
    if not x.size or not sigma or sigma <= 0 or (lsl is None and usl is None):
        return None
    mean = float(np.mean(x))
    sides = []
    if usl is not None:
        sides.append((usl - mean) / (3 * sigma))
    if lsl is not None:
        sides.append((mean - lsl) / (3 * sigma))
    return float(min(sides))


def assess(
    values,
    *,
    baseline_n: int = 8,
    min_n: int = 5,
    lsl: float | None = None,
    usl: float | None = None,
) -> dict[str, Any]:
    """The control chart of a series and its verdict: limits, the rule hits, the latest
    point's z score, Cpk and ``level`` (green, yellow, red, grey) with the reason."""
    x = np.asarray([v for v in values if v is not None], float)
    out: dict[str, Any] = {"n": int(x.size), "values": x}
    # the latest reference is judged against the ones before it, never part of its own baseline
    base_n = min(int(baseline_n), x.size - 1) if x.size > 1 else x.size
    out["baseline_n"] = base_n
    lim = individuals_limits(x, base_n)
    out.update(lim)
    hits = rule_violations(x, lim["cl"], lim["sigma"])
    out["violations"] = hits
    out["last"] = float(x[-1]) if x.size else float("nan")
    out["z"] = (
        float((x[-1] - lim["cl"]) / lim["sigma"])
        if x.size and lim["sigma"] and np.isfinite(lim["sigma"]) and lim["sigma"] > 0
        else None
    )
    out["cpk"] = capability(x, lsl, usl, lim["sigma"])
    out["lsl"], out["usl"] = lsl, usl
    last = {rule for i, rule in hits if i == x.size - 1}
    reasons = [RULES[r] for r in sorted(last)]
    out_of_spec = x.size and (
        (lsl is not None and x[-1] < lsl) or (usl is not None and x[-1] > usl)
    )
    if x.size < min_n:
        level, why = "grey", f"baseline: {x.size} of {min_n} references"
    elif 1 in last or out_of_spec or (out["cpk"] is not None and out["cpk"] < 1.0):
        level = "red"
        why = "; ".join(
            reasons
            + (["out of spec"] if out_of_spec else [])
            + ([f"Cpk {out['cpk']:.2f} < 1"] if out["cpk"] is not None and out["cpk"] < 1 else [])
        )
    elif last or (out["cpk"] is not None and out["cpk"] < 1.33):
        level = "yellow"
        why = "; ".join(
            reasons
            + (
                [f"Cpk {out['cpk']:.2f} < 1.33"]
                if out["cpk"] is not None and out["cpk"] < 1.33
                else []
            )
        )
    else:
        level, why = "green", "in control"
    out["level"], out["why"] = level, why
    return out


__all__ = ["D2", "RULES", "assess", "capability", "individuals_limits", "rule_violations"]
