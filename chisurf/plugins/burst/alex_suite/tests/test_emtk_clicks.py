"""The titration step operated with real input: Help opens its window, the table's cells take typed values."""

from __future__ import annotations

import pathlib

import pytest

from chisurf.plugins.burst.alex_suite.gui.step_apps import TitrationStepApp
from chisurf.plugins.emtk_layout import action_caption
from chisurf.plugins.emtk_test_input import Driver


def _write_burst_table(path, table):
    import numpy as np

    keys = list(table)
    lines = ["\t".join(keys)]
    rows = np.column_stack([table[k] for k in keys])
    lines += ["\t".join(f"{v:.10g}" for v in row) for row in rows]
    pathlib.Path(path).write_text("\n".join(lines) + "\n")


def _burst_table(n, e_true, *, s_true=0.5, size=200, seed=0):
    import numpy as np

    rng = np.random.default_rng(seed)
    total = rng.poisson(size, n).astype(float) + 20.0
    green = total * s_true
    i_da = rng.binomial(green.astype(int), e_true).astype(float)
    return {
        "Number of Photons (G|G)": green - i_da,
        "Number of Photons (R|G)": i_da,
        "Number of Photons (R|R)": total - green,
        "Duration (ms)": np.full(n, 1.0),
    }


@pytest.fixture
def app():
    return TitrationStepApp()


@pytest.fixture
def drv(app):
    return Driver(app, (800, 600))


def test_help_button_opens_the_help_window(app, drv):
    drv.draw(2)
    gui = app.titration_gui
    assert not gui.help_window.open
    drv.click_text(action_caption("help"), last=True)
    drv.draw(2)
    assert gui.help_window.open


def test_titration_cells_take_typing(app, drv, tmp_path):
    model = app.model
    p = tmp_path / "t1.bur"
    _write_burst_table(p, _burst_table(80, 0.3, seed=3))
    model.add_files([str(p)])
    drv.draw(2)
    # 'series_table' remembers the last item's rect (the file cell), so locate
    # the concentration cell by its drawn content: the '0' the input shows.
    x, y, w, h = drv.text_rect(drv.draw(2), "0", last=False)
    drv.click((x + 40.0, y - 2.0, 60.0, h + 4.0), fx=0.5, fy=0.5)
    assert drv.app.io.want_capture_keyboard, "the cell did not take the keyboard"
    drv.type("12.5")
    drv.enter()
    drv.draw(2)
    assert any(abs(float(r["concentration"]) - 12.5) < 1e-9 for r in model.rows)
