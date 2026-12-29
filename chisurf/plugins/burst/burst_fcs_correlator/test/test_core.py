"""Foundation tests: GUI-free core, RPC services and manifest."""

import pathlib

import numpy as np
import pytest


def _synthetic_curve(td_true: float = 1.0):
    tau = np.logspace(-3, 2, 60)
    s = 3.5
    g = 0.5 * (1.0 / (1.0 + tau / td_true)) / np.sqrt(1.0 + tau / (td_true * s**2)) + 1.0
    return tau, g


def test_core_simple_fit_recovers_diffusion_time():
    from chisurf.plugins.burst.burst_fcs_correlator.core import BurstFcsSettings, fit_curve

    tau, g = _synthetic_curve(1.0)
    res = fit_curve(tau, g, BurstFcsSettings(fit_mode="simple"))
    assert res["fit_mode"] == "simple"
    assert 0.5 < res["td_mean"] < 2.0  # recovers ~1 ms on the coarse grid
    assert len(res["tau"]) == len(res["g"])


def test_settings_roundtrip():
    from chisurf.plugins.burst.burst_fcs_correlator.core import BurstFcsSettings

    s = BurstFcsSettings(n_bins=5, n_casc=25, make_fine=True, fit_mode="maxent")
    s2 = BurstFcsSettings.from_dict(s.to_dict())
    assert s2 == s


def test_the_services_fit_a_curve():
    from chisurf.core.plugin.client import InProcessClient
    from chisurf.plugins.burst.burst_fcs_correlator.backend.services import register_services
    from chisurf.server.dispatcher import ServiceDispatcher
    from chisurf.server.session import SessionState

    dispatcher = ServiceDispatcher(SessionState())
    register_services(dispatcher)
    client = InProcessClient(dispatcher)
    tau, g = _synthetic_curve(1.0)
    curve = {"tau": tau.tolist(), "g": g.tolist()}
    r = client.call("burst_fcs.fit_simple", curve)
    assert r.get("ok") is True
    assert 0.5 < r["result"]["td"] < 2.0

    r2 = client.call("burst_fcs.fit_curve", {**curve, "settings": {"fit_mode": "simple"}})
    assert r2.get("ok") is True
    assert r2["result"]["fit_mode"] == "simple"


def test_manifest_loads_with_rpc_methods():
    from chisurf.core.plugin import load_manifest

    here = pathlib.Path(__file__).resolve().parent.parent
    m = load_manifest(here / "manifest.json")
    assert m is not None
    assert m.id == "burst_fcs_correlator"
    names = {rpc.name for rpc in m.rpc_methods}
    assert {"burst_fcs.correlate_file", "burst_fcs.fit_simple"} <= names


def test_the_simple_fit_is_finer_than_its_grid():
    """Diffusion times 7 % apart come back as such; a grid alone put them onto steps of 30 %."""
    from chisurf.plugins.burst.burst_fcs_correlator.core import fit_simple_diffusion

    tau = np.logspace(-3, 2, 60)
    for td in 0.4 * 1.07 ** np.arange(6):
        g = 1.0 + 2.0 / (1.0 + tau / td) / np.sqrt(1.0 + tau / td / 3.5**2)
        assert fit_simple_diffusion(tau, g)[0] == pytest.approx(td, rel=0.01)


def _curve(tau, td):
    return 1.0 + 0.5 / (1.0 + tau / td) / np.sqrt(1.0 + tau / td / 3.5**2)


def test_a_curve_without_a_decay_gives_no_diffusion_time():
    """The end of the search range or a rising curve was reported as a diffusion time."""
    from chisurf.plugins.burst.burst_fcs_correlator.core.algorithms import fit_simple_diffusion

    tau = np.logspace(-3, 1, 60)
    assert fit_simple_diffusion(tau, _curve(tau, 0.2))[0] == pytest.approx(0.2, rel=0.02)
    assert np.isnan(fit_simple_diffusion(tau, 2.0 - _curve(tau, 0.2))[0])  # rises
    noise = np.random.default_rng(3).normal(1.0, 0.01, tau.size)
    noise[0] = 3.0  # one high first point: the fit runs to the shortest time
    assert np.isnan(fit_simple_diffusion(tau, noise)[0])


def test_a_burst_has_no_correlation_beyond_its_own_duration():
    """20 of 61 lags lay beyond a 1.2 ms burst, each 0, and set the fitted diffusion time."""
    import tttrlib

    from chisurf.plugins.burst.burst_fcs_correlator.core.algorithms import correlate_single_burst

    rng = np.random.default_rng(1)
    n = 1500
    macro = np.sort(rng.integers(0, 38000, n)).astype(np.uint64)
    burst = tttrlib.TTTR(
        macro, np.zeros(n, np.uint16), np.zeros(n, np.int8), np.zeros(n, np.int8), False
    )
    burst.header.set_macro_time_resolution(31.25e-9)
    duration_ms = float(np.ptp(macro)) * 31.25e-6
    tau, g = correlate_single_burst(burst, [0], [0], [], [], 3, 20, False)
    assert tau.max() <= duration_ms
    assert tau.max() > 0.5 * duration_ms
    assert np.all(g[tau > 0.0] > 0.0)
