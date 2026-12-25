import numpy as np
import pytest

from chisurf.plugins.pch.backend.services import _fit_handler, register_services
from chisurf.server.dispatcher import ServiceDispatcher
from chisurf.server.session import SessionState


def test_register_services():
    state = SessionState()
    dispatcher = ServiceDispatcher(state)
    register_services(dispatcher)
    assert dispatcher.has_method("pch.load_tttr")
    assert dispatcher.has_method("pch.compute")
    assert dispatcher.has_method("pch.fit")


def test_fit_handler_simple():
    state = SessionState()
    dispatcher = ServiceDispatcher(state)
    register_services(dispatcher)

    k_vals = list(range(10))
    p_exp = [0.5, 0.3, 0.1, 0.05, 0.03, 0.01, 0.005, 0.003, 0.001, 0.001]

    result = dispatcher.dispatch(
        "pch.fit",
        {
            "k_vals": k_vals,
            "p_exp": p_exp,
            "n_components": 1,
            "initial_epsilons": [2.0],
            "initial_Ns": [3.0],
            "fit_low": 0,
            "fit_high": 9,
        },
    )
    assert result.get("ok", True)
    r = result.get("result", {})
    assert "epsilons" in r
    assert "avg_Ns" in r
    assert len(r["epsilons"]) == 1
    assert r["chi2"] >= 0


def test_fit_handler_refuses_starting_values_that_do_not_match_n_components():
    """Too few starting values must fail loudly, not fit a degenerate model.

    The handler concatenates ``initial_epsilons + initial_Ns`` into one vector
    and splits the optimiser's answer at *n_components*.  With one ε and one
    ⟨N⟩ but ``n_components=2`` that split used to hand the ⟨N⟩ over as a second
    ε and leave the occupancy list empty, so ``pch_mixture`` convolved nothing
    and ``p_fit`` came back as a delta at k = 0 under ``ok: True``.
    """
    k_vals = list(range(10))
    p_exp = [0.5, 0.3, 0.1, 0.05, 0.03, 0.01, 0.005, 0.003, 0.001, 0.001]
    base = {"k_vals": k_vals, "p_exp": p_exp, "fit_low": 0, "fit_high": 9}

    for name in ("initial_epsilons", "initial_Ns"):
        params = dict(base, n_components=2, initial_epsilons=[2.0, 2.0], initial_Ns=[3.0, 3.0])
        params[name] = [1.0]
        result = _fit_handler(**params)
        assert result["ok"] is False
        assert name in result["error"]
        assert "result" not in result

    assert _fit_handler(**base, n_components=0)["ok"] is False


def test_pch_mixture_refuses_unequal_parameter_lists():
    """A mismatched (ε, ⟨N⟩) pairing raises instead of returning a delta."""
    from chisurf.plugins.pch.api.algorithms import pch_mixture

    k_vals = np.arange(10, dtype=float)
    with pytest.raises(ValueError):
        pch_mixture(k_vals, [3.0, 8.0], [2.0])


def test_the_fit_is_poisson_weighted_and_its_chi2_is_meaningful():
    """Counts drawn from one species: the fit finds it and chi2_r is of order one.

    The unweighted fit let P(0)/P(1) decide and its Pearson chi^2 over expected counts
    of ~1e-14 in the empty tail gave chi2_r ~1e20 on real data (found 2026-10-11).
    """
    import numpy as np

    from chisurf.plugins.pch.api.algorithms import pch_mixture

    k = np.arange(25, dtype=float)
    p = pch_mixture(k, [1.5], [0.8])
    p = p / p.sum()
    n = 1_000_000
    counts = np.random.default_rng(1).multinomial(n, p)
    r = _fit_handler(
        k.tolist(), (counts / n).tolist(), hist_counts=counts.tolist(), total_bins=n, n_components=1
    )
    assert r["ok"], r
    res = r["result"]
    assert res["epsilons"][0] == pytest.approx(1.5, rel=0.03)
    assert res["avg_Ns"][0] == pytest.approx(0.8, rel=0.03)
    assert 0.2 < res["reduced_chi2"] < 3.0, res["reduced_chi2"]
    assert res["dof"] == int((counts > 0).sum()) - 2, "empty bins carry no degree of freedom"


def test_selected_bursts_count_complete_bins_without_gaps(monkeypatch):
    from types import SimpleNamespace

    import numpy as np

    from chisurf.plugins.core.formats import staging
    from chisurf.plugins.pch.backend.services import _compute_handler

    class Stream:
        macro_times = np.array([0, 1, 2, 3, 100, 101, 102, 103], dtype=np.uint64)
        micro_times = np.zeros(8, dtype=np.uint16)
        routing_channels = np.ones(8, dtype=np.int8)
        header = SimpleNamespace(macro_time_resolution=1.0)

        def __len__(self):
            return len(self.macro_times)

    monkeypatch.setattr(staging, "open_tttr", lambda _: Stream())
    result = _compute_handler("selected.ptu", bin_time_us=1e6, ranges=[[0, 3], [4, 7]])
    assert result["ok"], result
    assert result["result"]["total_bins"] == 6
    assert result["result"]["hist_counts"] == [0, 6]
    assert result["result"]["settings"]["selected_bursts"] is True


def test_selected_bursts_with_no_complete_bins_report_error(monkeypatch):
    from types import SimpleNamespace

    import numpy as np

    from chisurf.plugins.core.formats import staging
    from chisurf.plugins.pch.backend.services import _compute_handler

    class Stream:
        macro_times = np.array([0, 1], dtype=np.uint64)
        micro_times = np.zeros(2, dtype=np.uint16)
        routing_channels = np.zeros(2, dtype=np.int8)
        header = SimpleNamespace(macro_time_resolution=1.0)

        def __len__(self):
            return 2

    monkeypatch.setattr(staging, "open_tttr", lambda _: Stream())
    result = _compute_handler("selected.ptu", bin_time_us=2e6, ranges=[[0, 1]])
    assert not result["ok"] and "reduce the bin time" in result["error"]
