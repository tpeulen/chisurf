"""Burst MLE holds a free background fraction at the background the rate predicts.

``batch_config`` hands the fit the background rate (the buffer's, else the burst pipeline's
estimate) and ``background_prior``. The native fit then gives each burst's background photons a
Poisson prior with mean rate x burst duration: PhotonMLE through ``background_count_prior``,
fit23 through soft BIFL with the burst's expected count (``background_counts``). The burst table
records the expected background and the prior's share of the objective.
"""

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.burst import fused_pipeline
from test.core.test_fused_fit_chunks import BINNING, _configs, _session


def _with_durations(session, ms=1.0):
    n = len(session.df_bursts["First Photon"])
    session.df_bursts = dict(session.df_bursts, **{"Duration (ms)": np.full(n, ms)})
    return session, n


def _gammas(rows, det="G|G"):
    return np.array([r[f"gamma ({det})"] for r in rows if r[f"Fit rejected ({det})"] == 0])


def test_fit23_gamma_follows_the_rate_and_the_table_records_the_expected_background():
    session, n = _with_durations(*(_session(n_bursts=60)[:1]))
    free = fused_pipeline.fit_session(session, _configs(), ["G|G"], BINNING, threads=1)
    held = {}
    for rate in (2.0, 20.0):
        configs = _configs()
        for cfg in configs.values():
            cfg.update(p2s_twoIstar=False, background_prior=True, background_rate_khz=rate)
        held[rate] = fused_pipeline.fit_session(session, configs, ["G|G"], BINNING, threads=1)
        expected = [
            r["Expected background (G|G)"] for r in held[rate] if r["Fit rejected (G|G)"] == 0
        ]
        np.testing.assert_allclose(expected, rate * 1.0)
    assert np.median(_gammas(held[20.0])) > np.median(_gammas(held[2.0]))
    assert all(np.isnan(r["Expected background (G|G)"]) for r in free)


def test_the_prior_needs_a_rate_and_a_free_gamma():
    assert (
        fused_pipeline.background_prior_rate(
            {
                "background_prior": True,
                "background_rate_khz": 1.5,
                "model": "fit23",
                "fixed": [0, 0, 1, 1],
            }
        )
        == 1.5
    )
    for change in (
        {"background_rate_khz": None},
        {"background_prior": False},
        {"fixed": [0, 1, 1, 1]},
        {"model": "fit24"},
        {"duration_background": True},
    ):
        cfg = {
            "background_prior": True,
            "background_rate_khz": 1.5,
            "model": "fit23",
            "fixed": [0, 0, 1, 1],
            **change,
        }
        assert fused_pipeline.background_prior_rate(cfg) is None, change


@pytest.mark.skipif(
    not tttrlib.decay_fit_is_registered("photonmle"), reason="tttrlib without registered PhotonMLE"
)
def test_photonmle_gets_the_count_prior(monkeypatch):
    session, n = _with_durations(*(_session(n_bursts=20)[:1]))
    configs = _configs()
    for cfg in configs.values():
        cfg.update(
            model="photonmle", p2s_twoIstar=False, background_prior=True, background_rate_khz=3.0
        )
    seen = []
    original = fused_pipeline._photon_mle_config

    def inspect(*args):
        value = original(*args)
        seen.append(value)
        return value

    monkeypatch.setattr(fused_pipeline, "_photon_mle_config", inspect)
    rows = fused_pipeline.fit_session(session, configs, ["G|G"], BINNING, threads=1)
    assert len(rows) == n and seen[0]["background_count_prior"] is True
    assert seen[0]["background_rate_khz"] == pytest.approx(3.0)
    fitted = [r for r in rows if r["Fit rejected (G|G)"] == 0]
    assert fitted and all(np.isfinite(r["Expected background (G|G)"]) for r in fitted)
