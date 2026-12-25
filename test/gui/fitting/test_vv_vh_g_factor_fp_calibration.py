import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

_MODULE_PATH = (
    Path(__file__).resolve().parents[3] / "chisurf" / "plugins" / "vv_vh_g_factor" / "__init__.py"
)
_SPEC = importlib.util.spec_from_file_location("chisurf_plugins_vv_vh_g_factor", _MODULE_PATH)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
sys.modules[_SPEC.name] = _MOD
_SPEC.loader.exec_module(_MOD)

from chisurf.plugins.vv_vh_g_factor.core.calculations import (
    estimate_lifetime_first_moment,
    solve_linked_l_from_steady_state,
)


def test_solve_linked_l_from_steady_state_recovers_reference() -> None:
    sp = 1000.0
    ss = 620.0
    g = 1.17
    l_ref = 0.034

    # physical G convention: r = (Ip - G Is) / (Ip + 2 G Is - 3 l (Ip + G Is))
    num = sp - g * ss
    den = (sp + 2.0 * g * ss) - 3.0 * l_ref * (sp + g * ss)
    r_target = num / den

    l_est = solve_linked_l_from_steady_state(
        sp=sp,
        ss=ss,
        g_factor=g,
        r_target=r_target,
    )
    assert l_est == pytest.approx(l_ref, rel=1e-12, abs=1e-12)


@pytest.mark.parametrize("window_ns", [12.5, 25.0, 50.0])
def test_the_lifetime_estimate_leaves_out_the_pulse_delay_and_the_window_end(window_ns) -> None:
    """4 ns behind a pulse at 5 ns; the mean over the whole window gave 8.85 ns."""
    dt = 0.05
    t = np.arange(round(window_ns / dt)) * dt
    pulse = np.exp(-0.5 * ((t - 5.0) / 0.1) ** 2)
    decay = np.convolve(pulse, np.exp(-t / 4.0))[: t.size]

    assert estimate_lifetime_first_moment(t, decay) == pytest.approx(4.0, rel=0.02)


def test_a_signal_that_does_not_decay_has_no_lifetime() -> None:
    assert np.isnan(estimate_lifetime_first_moment(np.arange(50.0), np.full(50, 3.0)))
    assert np.isnan(estimate_lifetime_first_moment(np.arange(50.0), np.zeros(50)))
