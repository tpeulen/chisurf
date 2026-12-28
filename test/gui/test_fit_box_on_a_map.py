"""A box dragged on a map of a fit: exactly the bins under it are fitted.

The lag map of an image correlation and the residual map of an MFD histogram are fitted as one
flat vector. The box used to become the range from its smallest to its largest place in that
vector, so everything between them was fitted too: for 5 x 4 bins over 3 frame lags 55 points,
36 of them outside the box.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")

import emtk
from emtk.testing import RecordingPainter

from chisurf.emtk.fit_pages.pages.residual_image import Residual2DPlot
from chisurf.emtk.fit_pages.plots import model_plot_specs
from test.gui.test_ics_model_editor import _make_ics_data
from test.pipelines.program import Program

LAGS, NY, NX = 3, 16, 17  # line lags 0..15 along y, pixel lags -8..8 along x


class Page:
    """The page of a fit, drawn, with a mouse."""

    def __init__(self, fit, symmetric=None):
        options = dict(next(o for c, o in model_plot_specs(fit.model) if c is Residual2DPlot))
        if symmetric is not None:
            options["symmetric_selection"] = symmetric
        self.plot = Residual2DPlot(fit=fit, **options)
        self.plot.update()
        self.io = emtk.IO()
        self.io.wall_clock = False
        self.storage: dict = {}
        for _ in range(3):
            self.move(-10, -10)

    def frame(self):
        with emtk.frame(RecordingPainter(), (0, 0, 800, 600), io=self.io, storage=self.storage):
            emtk.begin("w")
            self.plot.emtk_draw(None)
            emtk.end()
        self.io.mouse_clicked[0] = self.io.mouse_released[0] = False

    def move(self, x, y):
        self.io.mouse_pos = (float(x), float(y))
        self.frame()

    def pixel(self, x, y):
        """Where the point (*x*, *y*) of the map is on the screen."""
        left, top, width, height = self.plot.panel.box
        x0, x1, y0, y1 = self.plot._view
        return left + width * (x - x0) / (x1 - x0), top + height * (y1 - y) / (y1 - y0)

    def drag(self, start, end):
        start, end = self.pixel(*start), self.pixel(*end)
        self.move(*start)
        self.move(*start)
        self.io.mouse_down[0] = self.io.mouse_clicked[0] = True
        self.io.mouse_clicked_pos[0] = start
        self.frame()
        for part in (0.5, 1.0, 1.0):
            self.move(*(a + part * (b - a) for a, b in zip(start, end)))
        self.io.mouse_down[0], self.io.mouse_released[0] = False, True
        self.frame()
        self.frame()

    def edge(self, name, to):
        """Drag one edge of the box to *to*, held at its middle."""
        x0, y0, x1, y1 = self.plot._roi
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        start = {"left": (x0, y), "right": (x1, y), "low": (x, y0), "high": (x, y1)}[name]
        end = (to, y) if name in ("left", "right") else (x, to)
        self.drag(start, end)


def _correlation():
    program = Program()
    uid = program.fit(
        program.add("Image correlation", _make_ics_data(LAGS)),
        "Image correlation (RICS/STICS/TICS/iMSD)",
    )
    return program, uid


def _fitted(program, uid):
    """The fitted points as ``[frame lag, line lag, pixel lag]``: by the mask and by the residuals.

    The last point of the vector takes part in no fit of the program (``Fit.xmax``).
    """
    member = program.group(uid).grouped_fits[0]
    model = member.model
    model.parameters_all_dict["N"].value = 5.0  # off the data: a fitted point has a residual
    model.update()
    residuals = np.asarray(member.get_wres())
    assert (member.xmin, member.xmax) == (0, LAGS * NY * NX - 1)
    used = np.asarray(member.mask) > 0
    np.testing.assert_array_equal(residuals != 0, used[:-1])
    assert model.n_points == np.count_nonzero(used[:-1])
    return used.reshape(LAGS, NY, NX)


def _box(columns, rows):
    expected = np.zeros((LAGS, NY, NX), dtype=bool)
    expected[:, rows[0] : rows[1] + 1, columns[0] : columns[1] + 1] = True
    return expected


def test_exactly_the_bins_under_the_dragged_box_are_fitted():
    program, uid = _correlation()
    page = Page(program.group(uid))
    assert _fitted(program, uid).all()

    page.edge("right", 2.4)  # inside the bin of pixel lag 2; the left edge follows
    page.edge("high", 3.3)  # inside the bin of line lag 3
    assert page.plot._roi == pytest.approx([-2.5, -0.5, 2.5, 3.5])
    used = _fitted(program, uid)
    np.testing.assert_array_equal(used, _box((6, 10), (0, 3)))
    assert np.count_nonzero(used) == 5 * 4 * LAGS
    assert program.info(uid)["grid_range"] == [6, 10, 0, 3]

    # A second box after the first, wider in one direction and narrower in the other.
    page.edge("right", 4.2)
    page.edge("high", 1.2)
    np.testing.assert_array_equal(_fitted(program, uid), _box((4, 12), (0, 1)))


def test_what_is_outside_the_box_changes_nothing():
    results = []
    for spoiled in (0.0, 0.05):
        program, uid = _correlation()
        member = program.group(uid).grouped_fits[0]
        y = np.array(member.data.y).reshape(LAGS, NY, NX)
        outside = ~_box((6, 10), (0, 3))
        y[outside] += spoiled * np.sin(np.arange(np.count_nonzero(outside)))
        member.data.y = y.ravel()
        page = Page(program.group(uid))
        page.edge("right", 2.4)
        page.edge("high", 3.3)
        parameters = program.parameters(uid)
        parameters["N"].value, parameters["D"].value = 3.0, 1.0
        info = program.run(uid)
        free = [p.value for p in parameters.values() if not p.fixed]
        results.append([*free, info["chi2r"]])
    np.testing.assert_allclose(results[0], results[1], rtol=1e-9)


def test_a_box_at_the_edge_of_the_map_reaches_the_last_bin():
    program, uid = _correlation()
    page = Page(program.group(uid), symmetric=False)
    page.edge("left", 5.6)
    page.edge("low", 12.7)
    used = _fitted(program, uid)
    np.testing.assert_array_equal(used, _box((14, 16), (13, 15)))
    page.edge("left", -30.0)  # dragged out of the map
    page.edge("low", -30.0)
    assert _fitted(program, uid).all()


def test_the_box_follows_the_range_fields_of_the_fit_window():
    program, uid = _correlation()
    page = Page(program.group(uid))
    assert program.api.set_fit_grid_range(5, 11, 0, 6, fit_uid=uid)["ok"]
    page.plot.update()
    assert page.plot._roi == pytest.approx([-3.5, -0.5, 3.5, 6.5])


def test_a_range_set_before_does_not_cut_the_box():
    program, uid = _correlation()
    assert program.api.set_fit_range(100, 200, fit_uid=uid)["ok"]
    page = Page(program.group(uid))
    page.edge("right", 2.4)
    rows = program.info(uid)["grid_range"][2:]
    np.testing.assert_array_equal(_fitted(program, uid), _box((6, 10), rows))


def test_a_saved_project_opens_with_the_same_box(tmp_path):
    program, uid = _correlation()
    page = Page(program.group(uid))
    page.edge("right", 2.4)
    page.edge("high", 3.3)
    box, used = list(page.plot._roi), _fitted(program, uid)

    assert program.api.save_project(str(tmp_path / "p.cs.pto"))["ok"]
    again = Program()
    assert again.api.load_project(str(tmp_path / "p.cs.pto"))["ok"]
    np.testing.assert_array_equal(_fitted(again, uid), used)
    assert Page(again.group(uid)).plot._roi == pytest.approx(box)
