"""The distance axis of the FRET distribution models: spacing, range and number of points."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from chisurf.core.fitting.fit import Fit
from chisurf.core.math.functions import rdf
from chisurf.core.models.description import for_family
from chisurf.core.project.session import capture_session, restore_session

R = np.linspace(1.0, 130.0, 20001)
R0 = 52.0
FAMILIES = (
    "tcspc_fret_gaussian",
    "tcspc_fret_worm_like_chain",
    "tcspc_fret_saw_nu",
    "tcspc_fret_ising_chain",
)


def _fit(family):
    t = np.arange(512) * 0.05
    irf = DataCurve(x=t, y=np.round(1e4 * np.exp(-0.5 * ((t - 2.0) / 0.1) ** 2)))
    data = DataCurve(x=t, y=np.full(512, 100.0), ey=np.full(512, 10.0), name="decay")
    data.meta_data["excitation_period_ns"] = 50.0
    fit = Fit(data=data, model_class=for_family(family))
    fit.model.set_dataset("response", irf)
    by_id = {p.canonical_id: p for p in fit.model.parameters_all}
    by_id["fret.forster_radius"].value = R0
    fit.model.update()
    return fit


def _efficiency(density, linear):
    """E of one donor lifetime whose distances have *density*, by the spacing of the axis."""
    weight = density if linear else density / R
    return float(np.sum(weight / (1.0 + (R / R0) ** 6)) / np.sum(weight))


@pytest.mark.parametrize(
    ("family", "density"),
    [
        ("tcspc_fret_gaussian", lambda: np.exp(-0.5 * ((R - 50.0) / 6.0) ** 2)),
        ("tcspc_fret_saw_nu", lambda: rdf.saw_nu(R, r_rms=55.0, nu=0.588)),
        ("tcspc_fret_ising_chain", lambda: rdf.ising_chain(R, 40, 4.0, 8.0, 1.5, 0.0)),
    ],
)
def test_the_axis_decides_how_the_distribution_is_weighted(family, density):
    model = _fit(family).model
    p = np.nan_to_num(density())
    assert not model.distance_axis.linear, "the default is the logarithmic axis"
    before = np.array(model.y)
    assert model.fret_parameters.fret_efficiency == pytest.approx(_efficiency(p, False), abs=2e-3)
    model.distance_axis.linear = True
    model.update()
    assert model.fret_parameters.fret_efficiency == pytest.approx(_efficiency(p, True), abs=2e-3)
    assert np.max(np.abs(np.array(model.y) - before)) > 1e-3 * before.max()


@pytest.mark.parametrize("family", FAMILIES)
def test_a_saved_fit_keeps_the_axis(family):
    fit = _fit(family)
    axis = fit.model.distance_axis
    axis.linear = True
    rows = {row.name: row for row in axis.parameters_all}
    rows["Rmin"].value, rows["Rmax"].value, rows["nR"].value = 5.0, 110.0, 200.0
    fit.model.update()
    distances = fit.model.distance_distribution[0][1]
    assert (distances.min(), distances.max()) == pytest.approx((5.0, 110.0), rel=1e-6)
    assert np.ptp(np.diff(distances)) < 1e-6, "evenly spaced in R"
    restored = restore_session(capture_session([fit.data], [fit])).fits[0].model
    assert restored.distance_axis.linear
    assert [row.value for row in restored.distance_axis.parameters_all] == [5.0, 110.0, 200.0]
    np.testing.assert_allclose(restored.y, fit.model.y, rtol=1e-9)


def test_an_impossible_axis_is_not_accepted():
    axis = _fit("tcspc_fret_gaussian").model.distance_axis
    low, high, points = axis.parameters_all
    low.value = 500.0
    assert 0.0 < low.value < high.value
    low.value, high.value = -3.0, -5.0
    assert 0.0 < low.value < high.value, "the logarithm needs distances above zero"
    points.value = 0
    assert points.value == axis.POINTS[0]


@pytest.mark.parametrize("family", [*FAMILIES, "tcspc_pddem"])
def test_the_editor_offers_the_axis(family):
    text = repr(_fit(family).model.view_spec())
    assert "Linear distance axis" in text and text.count("'distance_axis'") == 2


def test_single_distances_have_no_axis():
    model = _fit("tcspc_fret_discrete").model
    if "rda_linear" in model.scalar_names():
        pytest.skip("this IMP.bff still declares the unused scalar")
    assert model.distance_axis.parameters_all == []
