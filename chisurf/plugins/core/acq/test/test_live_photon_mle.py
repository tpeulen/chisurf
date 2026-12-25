"""The simulated live acquisition keeps raw photons while fitting bursts."""

import numpy as np
import pytest
import tttrlib

from chisurf.plugins.core.acq.live.session import RecordSession
from chisurf.plugins.core.acq.live.setups import Experiment
from chisurf.plugins.core.acq.live.sources import SimulatedPieSource


@pytest.mark.parametrize("duration_likelihood", [False, True])
def test_live_photon_mle_uses_configured_calibration_without_losing_recorded_events(
    tmp_path, duration_likelihood
):
    source = SimulatedPieSource(duration_s=2.0, realtime=False, seed=21)
    binning = 32
    n = (source.info.n_micro + binning - 1) // binning
    dt = source.info.micro_res_s * 1e9 * binning
    t = np.arange(n)
    irf = np.exp(-0.5 * ((t - 8) / 2.0) ** 2)
    bg = np.ones(2 * n) / (2 * n)
    # A synthetic calibration exercises the data path; it is not a physical accuracy claim.
    config = dict(
        n=n,
        binning=binning,
        dt=dt,
        period=n * dt,
        irf=np.r_[irf, irf].tolist(),
        background=bg.tolist(),
        x0=[3.0, 0.1, 0.38, 1.0],
        min_photons=5,
    )
    if duration_likelihood:
        config.update(background_rate_khz=1.0, background_duration_likelihood=True)
    setup = dict(detectors={"D": {"chs": [0, 1]}}, windows={}, photon_mle={"D": config})
    session = RecordSession(
        source,
        Experiment(setup, "single_color"),
        duration_s=2.0,
        ptu_path=tmp_path / "live.ptu",
        name="live-photonmle",
    )
    session.start()
    result = session.wait(120)
    assert result is not None and not session.error
    assert result.photons == len(tttrlib.TTTR(str(result.ptu)))
    assert session.dropped == 0
    assert result.bursts > 0
    assert result.analysis_complete, session.snapshot().get("analysis_warning")
    assert "PhotonMLE tau (D) (ns)" in result.table
    assert np.isfinite(result.table["PhotonMLE tau (D) (ns)"]).any()
    snapshot = session.snapshot()
    assert snapshot["photon_mle_status"] == "active"
    assert "PhotonMLE tau (D) (ns)" in snapshot["photon_mle_latest"]


def test_live_analysis_waits_for_calibration_instead_of_inventing_an_irf():
    source = SimulatedPieSource(duration_s=0.1, realtime=False, seed=31)
    setup = dict(detectors={"D": {"chs": [0, 1]}}, windows={})
    session = RecordSession(source, Experiment(setup, "single_color"), duration_s=0.1)
    assert session.snapshot()["photon_mle_status"] == "awaiting_irf"


def test_invalid_photon_calibration_is_rejected_before_shutters_open(tmp_path, monkeypatch):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    source = SimulatedPieSource(duration_s=0.1, realtime=False, seed=31)
    setup = dict(
        detectors={"D": {"chs": [0, 1]}},
        windows={},
        photon_mle={"D": dict(background=[0.0, 0.0], period=1.0)},
    )
    model = RecordModel(output_dir=tmp_path, realtime=False)
    calls = []
    monkeypatch.setattr(model, "make_source", lambda: source)
    monkeypatch.setattr(model, "make_experiment", lambda *args: Experiment(setup, "single_color"))
    monkeypatch.setattr(model, "_set_shutters", lambda values: calls.append(values))
    monkeypatch.setattr(model, "set_shutter", lambda *args: calls.append(args))
    monkeypatch.setattr(model, "_run_shutters", lambda value: calls.append(value))
    assert not model.start()
    assert "IRF" in model.status_detail
    assert calls == []


def test_mismatched_irf_resolution_is_rejected_before_shutters_open(tmp_path, monkeypatch):
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    source = SimulatedPieSource(duration_s=0.1, realtime=False, seed=31)
    n = 128
    irf = np.zeros(2 * n)
    irf[5] = irf[n + 5] = 1
    cfg = dict(
        irf=irf.tolist(),
        background=np.full(2 * n, 1 / (2 * n)).tolist(),
        period=20.0,
        dt=2 * source.info.micro_res_s * 1e9,
    )
    setup = dict(detectors={"D": {"chs": [0, 1]}}, windows={}, photon_mle={"D": cfg})
    model = RecordModel(output_dir=tmp_path, realtime=False)
    calls = []
    monkeypatch.setattr(model, "make_source", lambda: source)
    monkeypatch.setattr(model, "make_experiment", lambda *args: Experiment(setup, "single_color"))
    monkeypatch.setattr(model, "_set_shutters", lambda values: calls.append(values))
    monkeypatch.setattr(model, "set_shutter", lambda *args: calls.append(args))
    monkeypatch.setattr(model, "_run_shutters", lambda value: calls.append(value))
    assert not model.start()
    assert "bin width" in model.status_detail
    assert calls == []


def test_failed_session_start_closes_run_shutters(tmp_path, monkeypatch):
    import chisurf.plugins.core.acq.gui.record_app as record_module
    from chisurf.plugins.core.acq.gui.record_app import RecordModel

    class FailingSession:
        def __init__(self, *args, **kwargs):
            pass

        def start(self):
            raise RuntimeError("simulated start failure")

    source = SimulatedPieSource(duration_s=0.1, realtime=False, seed=31)
    model = RecordModel(output_dir=tmp_path, realtime=False)
    calls = []
    monkeypatch.setattr(model, "make_source", lambda: source)
    monkeypatch.setattr(
        model,
        "make_experiment",
        lambda *args: Experiment(
            dict(detectors={"D": {"chs": [0, 1]}}, windows={}), "single_color"
        ),
    )
    monkeypatch.setattr(model, "_run_shutters", calls.append)
    monkeypatch.setattr(record_module, "RecordSession", FailingSession)
    assert not model.start()
    assert calls == [True, False]
    assert model.session is None and model.saved_path is None
