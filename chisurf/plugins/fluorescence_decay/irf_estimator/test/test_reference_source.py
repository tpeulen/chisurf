"""The window shows the IRF another tool extracted: a reference dye handed over is estimated at once,
the same way (``receive_irf_source``), with its lifetime, rotation and counts in the results."""

from __future__ import annotations

import time

import numpy as np
import pytest
from emtk.testing import Driver

from chisurf.plugins.fluorescence_decay.irf_estimator.core.extraction import irf_from_reference
from chisurf.plugins.fluorescence_decay.irf_estimator.gui.app import (
    IRFEstimatorApp,
    receive_irf_source,
)
from chisurf.plugins.fluorescence_decay.irf_estimator.gui.view_model import reference_dye_remarks

N, DT, OS = 500, 0.08, 16


def _reference(seed: int = 2, *, tau=4.0, rho=0.2, r0=0.38, widths=(0.2, 0.2)):
    t = (np.arange(N * OS) + 0.5) * DT / OS
    r = r0 * np.exp(-t / rho)
    halves, rng = [], np.random.default_rng(seed)
    for pol, width in zip((1 + 2 * r, 1 - r), widths):
        irf = np.exp(-0.5 * ((t - 3.0) / width) ** 2)
        d = (
            np.real(np.fft.ifft(np.fft.fft(irf) * np.fft.fft(pol * np.exp(-t / tau))))
            .reshape(N, OS)
            .sum(1)
        )
        halves.append(d)
    mean = sum(d.sum() for d in halves) / 2.0
    return [rng.poisson(d / mean * 5e5 + 200.0).astype(float) for d in halves]


def test_a_reference_dye_handed_over_is_extracted_and_shown():
    vv, vh = _reference()
    app = IRFEstimatorApp()
    app.model.advanced = False  # the window as it opens: Simple
    drv = Driver(app, (1200, 800))
    try:
        receive_irf_source(
            app,
            {
                "irf_source": {
                    "kind": "reference",
                    "vv": vv,
                    "vh": vh,
                    "dt_ns": DT,
                    "window": None,
                    "name": "Rh110.ptu",
                    "dye": "Rh110",
                    "listed_tau_ns": 4.0,
                    "detector": "G|G",
                    "origin": "Burst MLE",
                }
            },
        )
        assert app.future is not None and app.model.source == "reference" and app.model.vv_vh
        end = time.monotonic() + 60
        while app.future is not None and time.monotonic() < end:
            drv.draw(1)
            time.sleep(0.01)
        painter = drv.draw(3)
        m = app.model
        assert m.extraction is not None and not app.error
        expected = irf_from_reference(vv, vh, DT, listed_tau_ns=4.0, name="Rh110.ptu", dye="Rh110")
        np.testing.assert_allclose(np.asarray(m.result.irf), expected.irf)
        shown = " ".join(painter.strings)
        for label, text in m.result_rows():
            assert text in shown, label
        assert "Reference dye, Rh110: Rh110.ptu" in shown and "from its tail" in shown
        assert "Extracted IRF (scaled)" in shown
        # Simple: the source and the estimate, the extraction's settings behind Advanced
        assert "Source" in shown and "Advanced" in shown and "Lifetime (ns)" not in shown
    finally:
        app.close()


@pytest.mark.parametrize(
    "dye, says",
    [
        ({"widths": (0.2, 0.09)}, "respond with different widths"),
        ({}, None),
    ],
)
def test_the_window_says_when_the_detectors_respond_unequally(dye, says):
    vv, vh = _reference(**dye)
    app = IRFEstimatorApp()
    drv = Driver(app, (1200, 800))
    try:
        source = {"kind": "reference", "vv": vv, "vh": vh, "dt_ns": DT, "listed_tau_ns": 4.0}
        receive_irf_source(app, {"irf_source": source})
        end = time.monotonic() + 60
        while app.future is not None and time.monotonic() < end:
            drv.draw(1)
            time.sleep(0.01)
        shown = " ".join(" ".join(drv.draw(3).strings).split())
        assert "(r0 0.38)" in shown
        if says:
            assert says in shown
        else:
            assert "different widths" not in shown and "uncertain" not in shown
    finally:
        app.close()


def test_a_lower_initial_anisotropy_is_told():
    vv, vh = _reference(tau=1.0, rho=1.0, r0=0.15)
    got = irf_from_reference(vv, vh, DT, tau_ns=1.0, g_factor=1.0)
    assert got.info["r0"] == 0.15 and got.info["r0_from_data"]
    (told,) = reference_dye_remarks(got.info)
    assert f"{got.info['r0']:.2f} is used" in told
