"""A fit window opens in a fresh interpreter, and every page class resolves there.

A local TCSPC lifetime fit is opened as the shell opens one
(:class:`chisurf.emtk.fit_window.FitWindow`), every page is built and drawn, and the
Code face is turned over (:mod:`chisurf.emtk.fit_pages`, pages in
:mod:`chisurf.emtk.fit_pages.pages`).
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

OPEN_WINDOW = """
import numpy as np
import chisurf.core.fitting.fit as fit_mod
from chisurf.core.data import DataCurve
from chisurf.core.models.description import tcspc_lifetime

x = np.linspace(0.05, 25, 256)
fit = fit_mod.Fit(model_class=tcspc_lifetime, data=DataCurve(x=x, y=np.exp(-x / 4.0) + 1.0))
from chisurf.emtk.fit_window import FitWindow
from emtk.testing import Driver
window = FitWindow("guard", fit, "guard")
driver = Driver(window.app, size=(900, 600))
driver.frame(2)
for index in range(len(window.specs)):
    window.page(index)
    driver.frame()
assert window.names, "the fit window has no pages"
window.show_code(True)
driver.frame(2)
print("DRAWN", len(window.names))
"""


def _run(code: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert result.returncode == 0, result.stderr[-4000:]
    return result.stdout


def test_every_shipped_page_class_resolves():
    """Every key of ``PLOT_CLASSES`` (not only a lifetime fit's pages) names a class."""
    out = _run(
        """
        from chisurf.emtk.fit_pages.plots import PLOT_CLASSES, get_plot_class
        for key in PLOT_CLASSES:
            assert isinstance(get_plot_class(key), type), key
        print(len(PLOT_CLASSES))
        """
    )
    assert int(out.strip().splitlines()[-1]) >= 22, out


def test_a_fit_window_opens_and_draws_every_page():
    out = _run(OPEN_WINDOW)
    assert "DRAWN" in out, out
