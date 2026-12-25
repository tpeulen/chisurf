"""The IRF estimator's example: a seeded VV/VH decay with a known IRF start."""

import numpy as np
import pytest

from chisurf.plugins.fluorescence_decay.irf_estimator.core.estimation import estimate_irf
from chisurf.plugins.fluorescence_decay.irf_estimator.demo import (
    BIN_NS,
    LIFETIMES_NS,
    N_BINS,
    TRUE_IRF,
    WEIGHTS,
    demo_folder,
    make_demo,
    synthetic_decay,
)
from chisurf.plugins.fluorescence_decay.irf_estimator.gui.app import make_app


def test_make_demo_writes_a_vvvh_decay():
    """The demo decay loads in the VV/VH format and carries counts."""
    from chisurf.plugins.core.formats.vv_vh import read_vv_vh

    path = make_demo()
    data = read_vv_vh(str(path), split=True)
    vv = data["VV"] if isinstance(data, dict) else data[0]
    assert np.asarray(vv, dtype=float).max() > 100
    assert demo_folder() / "irf_demo_vvvh.dat" == path


def test_load_example_estimates_the_irf():
    """The affordance loads the decay and estimates it: both lifetimes, their shares, the
    background, and a decay that describes the data.

    One exponential was fitted before, to a part of the rise and the tail: 1.1 ns came out for
    the mixture, the 3.9 ns component as a background of 1165 counts (it is 2), χ²ᵣ 205.
    """
    app = make_app()
    model = app.model
    model.load_example()
    result = model.result
    assert result is not None
    assert result.lifetimes_ns == pytest.approx(LIFETIMES_NS, rel=0.05)
    assert result.fractions == pytest.approx(WEIGHTS, abs=0.03)
    assert result.lifetime_ns == pytest.approx(np.dot(WEIGHTS, LIFETIMES_NS), rel=0.03)
    assert result.offset < 25.0
    assert 0.8 < result.chi2r < 1.25
    assert model.status


def test_the_example_does_not_owe_its_answer_to_one_lucky_seed():
    """The same decay with other photons gives the same lifetimes."""
    for seed in range(6):
        result = estimate_irf(synthetic_decay(seed), BIN_NS)
        assert result.lifetimes_ns == pytest.approx(LIFETIMES_NS, rel=0.08), seed
        assert result.fractions == pytest.approx(WEIGHTS, abs=0.05), seed


def test_the_estimated_irf_recovers_the_demos_known_irf():
    """The estimate lands on the Gaussian IRF the demo was simulated with: centre and width."""
    app = make_app()
    try:
        model = app.model
        model.load_example()
        x = np.asarray(model.channel_axis)
        irf = np.asarray(model.result.irf)
        assert abs(float(x[np.argmax(irf)]) - TRUE_IRF["center_ns"]) < 0.06
        half = x[irf >= irf.max() / 2.0]
        assert abs(float(half.max() - half.min()) - TRUE_IRF["fwhm_ns"]) < 0.06
        # the time axis line states the demo's own sampling
        text = model.time_axis_text()
        assert f"dt = {BIN_NS:.4f} ns" in text and f"{N_BINS} pts" in text
        # every result row is a number with its unit; the lifetime and the rate agree
        rows = dict(model.result_rows())
        assert set(rows) == {"Lifetime (τ)", "Decay Rate (k)", "Amplitude (A)", "Offset (C)"}
        assert rows["Decay Rate (k)"].endswith(" ns⁻¹")
        rates = [float(part) for part in rows["Decay Rate (k)"].split(" ns")[0].split(" + ")]
        assert [1.0 / k for k in rates] == pytest.approx(model.result.lifetimes_ns, rel=1e-3)
        for tau in model.result.lifetimes_ns:
            assert f"{tau:.2f}" in rows["Lifetime (τ)"]
    finally:
        app.close()
