"""PhotonMLE has one score: *2I\\*: P+2S* and *BIFL scatter* are Fit23's and stop no PhotonMLE fit."""

from __future__ import annotations

import pytest
import tttrlib

from chisurf.plugins.burst.burst_mle_analysis import engine

from .test_mle_restored_inputs import fresh_session, inputs, set_window  # noqa: F401 - fixture

pytestmark = pytest.mark.skipif(
    not tttrlib.decay_fit_is_registered("photonmle"), reason="tttrlib without PhotonMLE"
)
SCORES = ("p2s_twoIstar", "BIFL_scatter")


def _session(inputs, model, **scores):  # noqa: F811 - the fixture
    session = fresh_session(inputs["bur"])
    session.set_binning(1)
    session.set_pattern_files("irf", "synthetic", [inputs["irf"]])
    session.set_pattern_files("bg", "synthetic", [inputs["bg"]])
    set_window(session)
    for st in (session.settings, *session.det_settings.values()):
        st.model = model
        st.background_prior = False
        for name in SCORES:
            setattr(st, name, bool(scores.get(name)))
    session.build_decay()
    return session


@pytest.mark.parametrize("name", SCORES)
def test_a_fit23_score_left_on_does_not_stop_photonmle(inputs, name):  # noqa: F811
    plain = _session(inputs, "photonmle")
    ticked = _session(inputs, "photonmle", **{name: True})
    want, got = plain.fit(), ticked.fit()  # the preview
    assert got is not None, ticked.status
    assert got.x == pytest.approx(want.x)
    rows, expected = ticked.run_batch(max_workers=1), plain.run_batch(max_workers=1)  # Fit bursts
    assert not ticked.status
    tau = next(k for k in expected[0] if k.lower().startswith("tau"))
    assert [r[tau] for r in rows] == pytest.approx([r[tau] for r in expected], nan_ok=True)
    det = ticked.current_detector
    assert ticked.batch_config(det)[name] is False, "the results table names the score used"


def test_fit23_keeps_both_scores(inputs):  # noqa: F811
    session = _session(inputs, "fit23", p2s_twoIstar=True, BIFL_scatter=True)
    cfg = session.batch_config(session.current_detector)
    assert cfg["p2s_twoIstar"] is True and cfg["BIFL_scatter"] is True


def test_the_window_greys_them_with_photonmle():
    from chisurf.plugins.burst.burst_mle_analysis.gui.model import MleViewModel

    model = MleViewModel()
    model.session.settings.model = "photonmle"
    assert not any(model.enabled(name) for name in SCORES)
    model.session.settings.model = "fit23"
    assert all(model.enabled(name) for name in SCORES)
    assert engine.fit_model_specs()["fit23"]
