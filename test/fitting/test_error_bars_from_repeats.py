"""The points of a correlation curve vary together; the scatter of the merged curves gives the error bars."""

from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import chisurf.core.data
from chisurf.core.experiments.fcs import FCS
from chisurf.core.fitting.fit import Fit, covariance_matrix
from chisurf.core.fitting.repeats import repeats_of
from chisurf.core.fluorescence.fcs.merge import compute_average_correlations, save_mean_correlation
from chisurf.core.models.fcs.general import GeneralFCSModel

LAG = np.logspace(-3.0, 1.5, 60)  # ms


def _curves(rng, n=8, together=0.01, alone=0.002):
    """*n* curves of G = 1 + 1/(1 + t/0.1 ms); a slow fluctuation tilts each one as a whole."""
    truth = 1.0 + 1.0 / (1.0 + LAG / 0.1) / np.sqrt(1.0 + LAG / 1.6)
    tilt = np.tanh(np.log10(LAG / 0.1))
    common = rng.normal(0.0, together, (n, 1)) * tilt + rng.normal(0.0, together, (n, 1))
    return truth + common * (truth - 1.0) + rng.normal(0.0, alone, (n, LAG.size))


def _merged(curves):
    channel = {"counts": 1e5}
    return compute_average_correlations(
        [
            {"x": LAG, "y": y, "duration": 1.0, "channel_a": channel, "channel_b": channel}
            for y in curves
        ]
    )


def _fit(merged, repeats=True):
    data = chisurf.core.data.DataCurve(x=merged["x"], y=merged["y"], ey=merged["ey"])
    data.meta_data["points_vary_together"] = True
    if repeats:
        data.meta_data["repeats"] = np.asarray(merged["repeats"]).tolist()
    fit = Fit(model_class=GeneralFCSModel, data=data)
    fit.fit_range = (0, LAG.size)
    gauss = fit.model.gauss
    gauss._w_r.value, gauss._w_z.value, gauss._w_z.fixed, gauss._D.value = 200.0, 800.0, True, 130.0
    fit.run()
    return fit, gauss


def test_the_error_bars_are_the_scatter_of_repeated_measurements():
    """Truth D = 100 µm²/s. With independent points assumed the errors were several times too small."""
    rng = np.random.default_rng(3)
    found, stated, assumed = [], [], []
    for _ in range(40):
        merged = _merged(_curves(rng))
        _, gauss = _fit(merged)
        found.append([gauss.D, gauss.N])
        stated.append([gauss._D.error_estimate, gauss._N.error_estimate])
        _, gauss = _fit(merged, repeats=False)
        assumed.append(gauss._D.error_estimate)
    scatter = np.std(found, axis=0, ddof=1)
    assert np.mean(found, axis=0) == pytest.approx([100.0, 1.0], rel=0.02)
    assert np.sqrt(np.mean(np.square(stated), axis=0)) / scatter == pytest.approx(1.0, abs=0.3)
    assert np.mean(assumed) < 0.5 * scatter[0]


def test_independent_points_keep_their_error_bars():
    rng = np.random.default_rng(5)
    merged = _merged(_curves(rng, n=200, together=0.0))
    with_scatter, without = _fit(merged)[1], _fit(merged, repeats=False)[1]
    assert with_scatter._D.error_estimate == pytest.approx(without._D.error_estimate, rel=0.25)


def test_the_repeats_travel_with_the_file_and_only_with_it(tmp_path):
    merged = _merged(_curves(np.random.default_rng(7)))
    path = tmp_path / "mean.cor"
    settings = save_mean_correlation(merged, path)
    curve = FCS(experiment_reader="kristine").read(filename=str(path))[0]
    np.testing.assert_allclose(repeats_of(curve), merged["repeats"], rtol=1e-5)
    # the same .cor written again by another program: the settings file is of another curve
    path.write_text(path.read_text().replace("\n", " \n", 1))
    assert repeats_of(FCS(experiment_reader="kristine").read(filename=str(path))[0]) is None
    assert len(json.loads(settings.read_text(encoding="utf-8"))["repeats"]) == 8


def test_covariance_error_bar_and_note_say_the_same():
    fit, gauss = _fit(_merged(_curves(np.random.default_rng(9))))
    covariance, used = covariance_matrix(fit)
    names = [fit.model.parameter_names[i] for i in used]
    assert np.sqrt(covariance[names.index("D"), names.index("D")]) == pytest.approx(
        gauss._D.error_estimate, rel=0.05
    )
    assert "scatter of the 8 merged curves" in " ".join(fit.notes)
    few, _ = _fit(_merged(_curves(np.random.default_rng(9), n=3)))
    assert "too small" in " ".join(few.notes)
