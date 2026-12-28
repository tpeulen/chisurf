import numpy as np
import pytest

from chisurf.plugins.burst.burst_mle_analysis.engine import MleSession


@pytest.mark.parametrize(
    "channels,explicit,want", [([0], None, False), ([0, 1], None, True), ([0, 1], False, False)]
)
def test_scalar_detection_selection_and_parameter_constraints(channels, explicit, want):
    info = {"chs": channels}
    if explicit is not None:
        info["polarization_resolved"] = explicit
    session = MleSession(detectors={"G|G": info}, current_detector="G|G")
    assert session.polarization_resolved() is want
    names, values, fixed = session.settings.parameter_state()
    if not want:
        assert values[names.index("r0")] == 0
        assert fixed[names.index("r0")] and fixed[names.index("rho")]


def test_scalar_parameter_table_hides_anisotropy_and_perpendicular_shifts(monkeypatch):
    from chisurf.core.registry import catalog
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    monkeypatch.setattr(catalog, "prefetch", lambda: True)
    session = MleSession(detectors={"G|G": {"chs": [0]}}, current_detector="G|G")
    model = MleViewModel(session)
    names = [row["name"] for row in model.parameter_records()]
    assert "tau" in names and "gamma" in names
    assert not {"r0", "rho", "IRF shift VH", "Shift VV/VH"}.intersection(names)


def test_scalar_facade_uses_one_native_channel_and_counts_once():
    from chisurf.core.fluorescence.mle.decay_mle import DecayMLE, DecayMLEModel, DecayMLESettings

    n = 64
    irf = np.zeros(2 * n)
    irf[3] = irf[n + 3] = 1
    settings = DecayMLESettings(
        dt=0.1, period=6.4, irf=irf, background=np.ones(2 * n), polarization_resolved=False
    )
    fitter = DecayMLE(settings, DecayMLEModel.FIT23)
    data = np.zeros(2 * n)
    data[5] = 40
    data[n + 8] = 60
    fitter.fit(data, [2, 0.1, 0.38, 1], fixed=[1, 1, 1, 1], include_model=True)
    assert fitter._problem.n_channels == 1
    assert np.asarray(fitter._problem.data).sum() == 100


def test_scalar_burst_columns_omit_anisotropy_and_parallel_perp():
    from chisurf.plugins.burst.burst_mle_analysis._mp_worker import _record
    from chisurf.plugins.burst.burst_mle_analysis.engine import (
        burst_result_columns,
        state_result_columns,
    )

    cols = burst_result_columns(
        "G|G", "fit23", ["tau", "gamma", "r0", "rho"], polarization_resolved=False
    )
    assert "Tau (G|G)" in cols
    assert "gamma (G|G)" in cols
    assert "Ng-p-all" not in cols
    assert "Ng-s-all" not in cols
    assert "r0 (G|G)" not in cols
    assert "rho (G|G)" not in cols
    assert "r Scatter (G|G)" not in cols
    assert "r Experimental (G|G)" not in cols
    assert "2I*  (G|G)" not in cols
    assert "BIFL scatter? (G|G)" not in cols
    assert "2I*: P+2S? (G|G)" not in cols

    state_cols = state_result_columns(
        "G|G", "fit23", ["tau", "gamma", "r0", "rho"], 2, polarization_resolved=False
    )
    assert not [c for c in state_cols if c.startswith("Ng-")]
    assert "r0 S0 (G|G)" not in state_cols
    assert "Tau S0 (G|G)" in state_cols
    assert "2I* S0 (G|G)" not in state_cols

    cfg = {
        "model": "fit23",
        "polarization_resolved": False,
        "p2s_twoIstar": False,
        "BIFL_scatter": False,
    }
    rec = _record("foo.ptu", "G|G", "G|G", cfg, np.array([2.5, 0.05, 0.0, 1.0]), 100.0, 50, 0)
    assert "Ng-p-all" not in rec
    assert "Ng-s-all" not in rec
    assert "r0 (G|G)" not in rec
    assert "rho (G|G)" not in rec
    assert "r Scatter (G|G)" not in rec
    assert "r Experimental (G|G)" not in rec
    assert "2I*  (G|G)" not in rec
    assert "BIFL scatter? (G|G)" not in rec
    assert "2I*: P+2S? (G|G)" not in rec
    assert rec["Tau (G|G)"] == pytest.approx(2.5)
