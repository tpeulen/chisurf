"""Statistical process control of the references: I-chart limits, Western Electric rules, Cpk,
the verdict."""

import numpy as np

from chisurf.plugins.core.acq.live.spc import (
    assess,
    capability,
    individuals_limits,
    rule_violations,
)


def test_individuals_limits_from_the_moving_range():
    x = [10.0, 12.0, 11.0, 13.0, 12.0]
    lim = individuals_limits(x)
    assert lim["cl"] == 11.6
    mr = np.mean([2, 1, 2, 1])   # 1.5
    assert abs(lim["sigma"] - mr / 1.128) < 1e-12
    assert abs(lim["ucl"] - (11.6 + 3 * mr / 1.128)) < 1e-12
    assert individuals_limits([1.0, 2.0, 100.0], baseline_n=2)["cl"] == 1.5   # phase I baseline


def test_each_rule_fires_on_its_pattern():
    def hits(x):
        return {r for i, r in rule_violations(x, 0.0, 1.0) if i == len(x) - 1}

    assert 1 in hits([0, 0, 0, 3.5])
    assert 2 in hits([0, 2.5, 0.1, 2.4])
    assert 3 in hits([0, 1.5, 1.2, 0.2, 1.4, 1.3])
    assert 4 in hits([0.2] * 8) and 4 not in hits([0.2] * 7)
    assert 5 in hits([-1, -0.5, -0.2, 0.1, 0.3, 0.6])
    assert not hits([0.3, -0.4, 0.2, -0.1, 0.5, -0.3])


def test_capability_and_the_verdict():
    rng = np.random.default_rng(4)
    steady = list(10 + 0.2 * rng.standard_normal(12))
    a = assess(steady, lsl=8.0, usl=12.0)
    assert a["level"] == "green" and a["cpk"] > 1.33
    a = assess(steady[:-1] + [7.0], lsl=8.0, usl=12.0)          # a drop: beyond 3 sigma, out of spec
    assert a["level"] == "red" and "beyond 3σ" in a["why"] and "out of spec" in a["why"]
    a = assess(steady, lsl=9.6, usl=10.4)                        # tight spec: not capable
    assert a["level"] == "red" and a["cpk"] < 1
    assert assess(steady[:3])["level"] == "grey"                 # baseline still building
    assert capability([1, 2, 3], None, None, 1.0) is None
    assert capability([10.0], 8.0, None, 0.5) == (10 - 8) / 1.5
