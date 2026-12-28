"""The rectangle of a fit on gridded data: PDA and MFD histograms, image correlations."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

from chisurf.core.data import DataCurve
from chisurf.emtk.fit_docks import AnalysisModel
from test.pipelines.program import Program

NY, NX = 20, 30


def _fit(planes=0):
    shape = (planes, NY, NX) if planes else (NY, NX)
    y = np.random.default_rng(0).poisson(50, shape).astype(float).ravel()
    data = DataCurve(x=np.arange(y.size, dtype=float), y=y, ey=np.sqrt(y + 1.0), name="grid")
    data.meta_data["grid"] = {"ndim": len(shape), "shape": shape, "order": "C", "size": y.size}
    program = Program()
    return program, program.fit(program.add("TCSPC", data), "Lifetime"), shape


def _panel(program, fit):
    """The range fields of the fit window, wired to the program."""
    docks = SimpleNamespace(
        set_grid_range=lambda *r: program.api.set_fit_grid_range(*r, fit_uid=fit),
        session=None,
        editor=SimpleNamespace(editor=None),
        busy=False,
    )
    panel = AnalysisModel(docks)
    panel.set_info(program.info(fit))
    return panel


@pytest.mark.parametrize("planes", [0, 3])
def test_one_edge_moves_and_the_others_stay(planes):
    """The first row started at the number of data points: one changed column left one row."""
    program, fit, shape = _fit(planes)
    panel = _panel(program, fit)
    fields = ("xmin", "xmin2", "xmax", "xmax2")  # columns from, to; rows from, to
    assert [getattr(panel, f) for f in fields] == [0, NX - 1, 0, NY - 1]

    panel.xmin = 3
    panel.range_changed()
    panel.set_info(program.info(fit))
    panel.xmax2 = 14
    panel.range_changed()
    panel.set_info(program.info(fit))
    assert [getattr(panel, f) for f in fields] == [3, NX - 1, 0, 14]

    mask = np.asarray(program.group(fit).grouped_fits[0].mask).reshape(shape)
    expected = np.zeros((NY, NX))
    expected[:15, 3:] = 1.0
    np.testing.assert_array_equal(mask, np.broadcast_to(expected, shape))


def test_edges_beyond_the_grid_are_drawn_in():
    program, fit, shape = _fit()
    assert program.api.set_fit_grid_range(-5, 500, 2, 500, fit_uid=fit)["ok"]
    assert program.info(fit)["grid_range"] == [0, NX - 1, 2, NY - 1]


def test_a_curve_has_no_rectangle():
    program = Program()
    data = DataCurve(x=np.arange(50.0), y=np.full(50, 9.0), ey=np.full(50, 3.0), name="curve")
    fit = program.fit(program.add("TCSPC", data), "Lifetime")
    assert program.info(fit)["grid_range"] is None
    assert not program.api.set_fit_grid_range(0, 1, 0, 1, fit_uid=fit)["ok"]
