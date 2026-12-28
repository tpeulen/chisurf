"""Headless tests for the Qt-free pixel-wise FLIM MLE core.

Driven by a real confocal FLIM TTTR image from the ``tttr-data`` collection.
Skips cleanly when tttrlib or the external test image is unavailable.
"""

from __future__ import annotations

import os
import pathlib
from typing import Any

import numpy as np
import pytest

from chisurf.core.datastore import column_names, numeric_column, row_count

tttrlib = pytest.importorskip("tttrlib")

from chisurf.core.fluorescence.mle import assemble_vv_vh
from chisurf.plugins.microscopy.img_pixel_mle.core import (
    PixelMleResult,
    PixelMleSettings,
    fit_pixel_lifetimes_from_file,
)

_DATA = pathlib.Path(os.environ.get("TTTRLIB_DATA", pathlib.Path.home() / "dev" / "tttr-data"))
_FLIM_PTU = _DATA / "imaging" / "pq" / "Microtime200_HH400" / "beads.ptu"

pytestmark = pytest.mark.skipif(not _FLIM_PTU.exists(), reason="tttr-data FLIM image not available")

_BINNING = 8
#: The file: 32768 channels of 16 ps, of which one laser period of 25 ns (40 MHz) is filled.
_PERIOD = 25.0
_WINDOW = int(_PERIOD / 0.016) // _BINNING


def _settings(**overrides: Any) -> PixelMleSettings:
    n_ch = _WINDOW
    window = n_ch
    irf1 = np.exp(-0.5 * ((np.arange(window) - 8) / 2.0) ** 2)
    irf1 /= irf1.sum()
    irf = assemble_vv_vh(irf1, irf1)
    # the test's defaults; a test overrides any field by keyword
    kwargs: dict[str, Any] = dict(
        channels_parallel=[0],
        channels_perpendicular=[1],
        irf=irf,
        period=_PERIOD,
        micro_time_stop=_WINDOW,
        binning_factor=_BINNING,
        min_photons=20,
        tau=2.0,
        fix_gamma=True,
        fix_r0=True,
        fix_rho=True,
    )
    kwargs.update(overrides)
    return PixelMleSettings(**kwargs)


def test_core_fits_flim_image_headlessly():
    result = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings())
    assert isinstance(result, PixelMleResult)

    df = result.dataframe
    # One row per pixel of the 50x50 image.
    assert row_count(df) == 50 * 50
    assert result.tau.shape == (1, 50, 50)

    expected_cols = {
        "Y pixel",
        "X pixel",
        "Pixel Number",
        "Number of Photons (fit window)",
        "tau",
        "gamma",
        "r0",
        "rho",
        "BIFL scatter fit?",
        "2I*: P+2S?",
        "rS",
        "rE",
        "2I*",
    }
    assert expected_cols.issubset(set(column_names(df)))

    fitted = numeric_column(df, "Number of Photons (fit window)") > 0
    assert result.n_pixels_fit == int(fitted.sum())
    assert result.n_pixels_fit > 50  # a meaningful number of pixels were fit

    # Fitted lifetimes are finite and physically plausible for the image.
    tau = numeric_column(df, "tau")[fitted]
    assert np.all(np.isfinite(tau))
    assert np.all(tau > 0.0)
    assert 0.1 < np.median(tau) < 30.0
    # tau map is nonzero exactly on the fitted pixels.
    assert int((result.tau > 0).sum()) == result.n_pixels_fit


def test_a_region_confines_the_fit_to_part_of_the_frame():
    """Fitting every pixel of an empty field is wasted work.

    A region restricts the fit to the pixels that matter — one cell, one
    illuminated patch — and the pixels outside it come back unfitted while
    those inside are unchanged from the full-frame run.
    """
    from chisurf.core.roi import RectangleROI

    full = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings())
    # (x0, y0, x1, y1) — the top-left quadrant of the 50x50 image.
    quadrant = RectangleROI(0, 0, 25, 25, name="patch")
    gated = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(roi=quadrant))

    assert 0 < gated.n_pixels_fit < full.n_pixels_fit
    outside = gated.tau[:, 25:, :]
    assert not np.any(outside > 0)  # nothing beyond the region was fitted

    # Inside the region the numbers are identical: the region selects, it does
    # not change the fit.
    inside = slice(0, 25)
    np.testing.assert_allclose(gated.tau[:, inside, inside], full.tau[:, inside, inside])

    # The serialised form travels through RPC and means the same thing.
    as_dict = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(roi=quadrant.to_dict()))
    assert as_dict.n_pixels_fit == gated.n_pixels_fit


@pytest.mark.parametrize(
    "model, init, fixed, extra_cols",
    [
        (
            "fit24",
            [2.0, 0.0, 2.0, 0.0, 0.0],
            [0, 1, 1, 1, 1],
            {"tau1", "gamma", "tau2", "A2", "offset"},
        ),
        (
            "fit25",
            [0.5, 1.0, 2.0, 4.0, 0.0],
            [1, 1, 1, 1, 1],
            {"tau1", "tau2", "tau3", "tau4", "gamma"},
        ),
    ],
)
def test_core_fits_non_fit23_models(model, init, fixed, extra_cols):
    # The pixel core runs every MLE decay model through the threaded batch kernel,
    # not just fit23. Each non-fit23 model yields a tau map (x[0]) plus its own
    # registry parameter columns and drops the fit23-only anisotropy columns.
    settings = _settings(fit_model=model, initial_values=init, fixed_flags=fixed)
    result = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), settings)

    df = result.dataframe
    assert row_count(df) == 50 * 50
    assert result.tau.shape == (1, 50, 50)
    assert {"tau", "2I*"} <= set(column_names(df))
    assert extra_cols <= set(column_names(df))
    # fit23-only columns are gone for the other models
    assert not {"rS", "rE", "r0"} & set(column_names(df))

    assert result.n_pixels_fit > 0
    tau = numeric_column(df, "tau")[numeric_column(df, "Number of Photons (fit window)") > 0]
    assert np.all(np.isfinite(tau))
    assert np.all(tau > 0.0)
    assert int((result.tau > 0).sum()) == result.n_pixels_fit


def test_fast_and_loop_engines_are_equivalent():
    # Sorting the photons at once and asking every pixel for its photons must
    # produce identical per-pixel lifetimes.
    r_loop = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(engine="loop", n_workers=1))
    r_fast = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(engine="fast", n_workers=1))
    assert r_loop.n_pixels_fit == r_fast.n_pixels_fit
    tl = numeric_column(r_loop.dataframe, "tau")
    tf = numeric_column(r_fast.dataframe, "tau")
    assert np.allclose(tl, tf, equal_nan=True)


def test_blocks_of_histograms_give_the_result_of_one_matrix(monkeypatch):
    """The histograms are fitted a block at a time, so that they need not all fit in memory."""
    from chisurf.plugins.microscopy.img_pixel_mle.core import pixel_mle as pm

    whole = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(n_workers=1))
    monkeypatch.setattr(pm, "_BLOCK_ELEMENTS", 7 * 2 * _WINDOW)
    parts = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(n_workers=1))
    np.testing.assert_array_equal(parts.tau, whole.tau)


_SCAN = pathlib.Path(__file__).resolve().parents[5] / "test/data/clsm/PQ_Olympus_MFIS.ht3"


@pytest.mark.skipif(not _SCAN.exists(), reason="the 40-frame scan is not in this checkout")
def test_a_long_scan_is_fitted_at_full_time_resolution():
    """40 frames of 256 x 256 pixels at 32768 channels: 172 GB as a dense stack of histograms.

    A frame holds one or two photons per pixel, so nothing is fitted until the frames are
    summed. The scan's decay falls with 2.5 ns onto a flat background of about 5 %.
    """
    import tracemalloc

    from chisurf.core.roi import RectangleROI
    from chisurf.plugins.microscopy.img_pixel_mle.core import fit_pixel_lifetimes

    tttr = tttrlib.TTTR(str(_SCAN))

    def fit(binning, **overrides):
        window = 31000 // binning
        irf1 = np.exp(-0.5 * ((np.arange(window) * binning - 650.0) / 60.0) ** 2)
        settings = dict(
            irf=assemble_vv_vh(irf1 / irf1.sum(), irf1 / irf1.sum()),
            background=np.full(2 * window, 1.0 / window),
            gamma=0.05,
            fix_gamma=False,
            binning_factor=binning,
            micro_time_stop=window,
            period=31.25,
            min_photons=150,
            roi=RectangleROI(100, 100, 106, 106, name="patch"),
            n_workers=1,
        )
        return fit_pixel_lifetimes(tttr, _settings(**{**settings, **overrides}))

    tracemalloc.start()
    single = fit(1)
    summed = fit(1, stack_frames=True)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert single.tau.shape == (40, 256, 256)
    assert summed.tau.shape == (1, 256, 256)
    assert single.n_pixels_fit == 0
    assert summed.n_pixels_fit == 6 * 6
    assert peak < 1.5e9
    fitted = summed.tau > 0
    assert 2.0 < np.median(summed.tau[fitted]) < 3.0
    binned = fit(32, stack_frames=True)
    np.testing.assert_allclose(summed.tau[fitted], binned.tau[fitted], rtol=0.03)


def test_threaded_matches_serial():
    # Threaded batch fitting must give bit-identical results to single-thread.
    from chisurf.plugins.microscopy.img_pixel_mle.core import pixel_mle as pm

    orig = pm._MIN_ROWS_FOR_THREADS
    pm._MIN_ROWS_FOR_THREADS = 100  # force the multi-thread path on the small image
    try:
        r_ser = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(n_workers=1))
        r_par = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(n_workers=2))
    finally:
        pm._MIN_ROWS_FOR_THREADS = orig
    ts = numeric_column(r_ser.dataframe, "tau")
    tp = numeric_column(r_par.dataframe, "tau")
    assert r_ser.n_pixels_fit == r_par.n_pixels_fit
    assert np.allclose(ts, tp, equal_nan=True)


def test_min_photons_threshold_controls_fit_count():
    few = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(min_photons=200))
    many = fit_pixel_lifetimes_from_file(str(_FLIM_PTU), _settings(min_photons=20))
    assert few.n_pixels_fit < many.n_pixels_fit


def test_irf_length_mismatch_raises():
    bad = _settings()
    bad.irf = np.zeros(10)  # not 2*window
    with pytest.raises(ValueError):
        fit_pixel_lifetimes_from_file(str(_FLIM_PTU), bad)


def test_backend_analyze_writes_csv(tmp_path):
    from chisurf.plugins.microscopy.img_pixel_mle.backend.services import _handle_analyze

    params = {
        "files": [str(_FLIM_PTU)],
        "irf_file": str(_FLIM_PTU),
        "output_dir": str(tmp_path),
        "settings": {
            "detector_chs_p": [0],
            "detector_chs_s": [1],
            "micro_time_start": 0,
            "micro_time_stop": 2048 // _BINNING,
            "micro_time_binning": _BINNING,
            "min_photons": 20,
            "tau": 2.0,
            "fix_r0": True,
        },
    }
    resp = _handle_analyze(params)
    assert resp.get("ok", resp.get("success", True)) is not False
    payload = resp.get("result", resp.get("data", resp))
    out_paths = payload["output_paths"]
    assert len(out_paths) == 1
    out = pathlib.Path(out_paths[0])
    assert out.exists()
    import pandas as pd

    df = pd.read_csv(out)
    assert "tau" in df.columns
    assert len(df) == 50 * 50
