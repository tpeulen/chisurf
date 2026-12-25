"""The ChiSurf burst path sends measured-rate duration fits to PhotonMLE."""

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.burst import fused_pipeline
from chisurf.plugins.burst.burst_mle_analysis.engine import MleSession, MleSettings
from test.core.test_fused_fit_chunks import BINNING, _configs, _session

pytestmark = pytest.mark.skipif(
    not tttrlib.decay_fit_is_registered("photonmle"), reason="tttrlib without registered PhotonMLE"
)


def test_registered_photon_model_is_default_and_duration_reaches_native_fit(monkeypatch):
    assert MleSettings().model == "photonmle"
    session, n = _session(n_bursts=20)
    configs = _configs()
    for cfg in configs.values():
        cfg.update(
            model="photonmle", p2s_twoIstar=False, duration_background=True, background_rate_khz=0.1
        )
    seen = []
    original = fused_pipeline._photon_mle_config

    def inspect(*args):
        value = original(*args)
        seen.append(value)
        return value

    monkeypatch.setattr(fused_pipeline, "_photon_mle_config", inspect)
    rows = fused_pipeline.fit_session(session, configs, ["G|G"], BINNING, threads=1)
    assert len(rows) == n and seen
    assert seen[0]["background_duration_likelihood"] is True
    assert seen[0]["background_rate_khz"] == pytest.approx(0.1)
    assert seen[0]["fit_mode"] == "photon"
    assert any(np.isfinite(row["Tau (G|G)"]) for row in rows)


def test_duration_rate_uses_measured_buffer_in_selected_window(monkeypatch):
    session = MleSession(detectors={"G|G": {"chs": [0, 1], "micro_time_ranges": [[2, 6]]}})
    st = session.settings_of("G|G")
    st.duration_background = True
    st.fix_gamma = False
    st.shift = 1
    session.irf_np["G|G"] = np.ones(16)
    session.buffer_np["G|G"] = np.arange(16, dtype=float) * 1000
    session.bg_files["G|G"] = ["buffer.ptu"]
    monkeypatch.setattr(session, "current_tttr", lambda: None)
    monkeypatch.setattr(session, "timing_ns", lambda *_: (0.1, 0.8))
    monkeypatch.setattr(session, "background_of", lambda *_: None)
    cfg = session.batch_config("G|G")
    # The perpendicular half is shifted by one bin before selecting bins 2..5.
    assert cfg["background_rate_khz"] == pytest.approx((2 + 3 + 4 + 5) + (9 + 10 + 11 + 12))
    assert cfg["fit_window"] == (2, 6)
    session.detectors["G|G"]["chs"] = [0]
    assert session.batch_config("G|G")["background_rate_khz"] == pytest.approx(
        cfg["background_rate_khz"] / 2
    )
    session.detectors["G|G"]["chs"] = [0, 1]
    st.fix_gamma = True
    with pytest.raises(ValueError, match="free background"):
        session.batch_config("G|G")
    st.fix_gamma = False
    session.bg_files.clear()
    with pytest.raises(ValueError, match="measured buffer"):
        session.batch_config("G|G")


def test_scalar_photon_fit_reaches_native_without_anisotropy(monkeypatch):
    session, n = _session(n_bursts=20)
    configs = _configs()
    for cfg in configs.values():
        cfg.update(model="photonmle", p2s_twoIstar=False, polarization_resolved=False)
    seen = []
    original = fused_pipeline._photon_mle_config

    def inspect(*args):
        entry = original(*args)
        seen.append(entry)
        return entry

    monkeypatch.setattr(fused_pipeline, "_photon_mle_config", inspect)
    rows = fused_pipeline.fit_session(session, configs, ["G|G"], BINNING, threads=1)
    assert len(rows) == n and seen[0]["polarization_resolved"] is False
    assert any(np.isfinite(row["Tau (G|G)"]) for row in rows)
    assert not any("r0 (G|G)" in row for row in rows)  # no anisotropy, no column for it


def test_scalar_histogram_models_use_scalar_facade():
    session, _ = _session(n_bursts=2)
    configs = _configs()
    for cfg in configs.values():
        cfg["polarization_resolved"] = False
    assert fused_pipeline.fit_session(session, configs, ["G|G"], BINNING, threads=1) is None
