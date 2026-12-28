"""Headless model and plot tests for the image-correlation view.

The image-correlation model is a catalogue of carpet equations
(``chisurf/core/models/ics/models.yaml``) viewed on BFF. A synthetic dataset
carries what the ICS reader records -- the carpet, its coordinates, its grid
and the pixel size -- so no file I/O is needed.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")


def _make_ics_data(n_lags: int = 3):
    """A DataCurve holding a synthetic carpet as the ICS reader would record it."""
    from chisurf.core.data import DataCurve
    from chisurf.core.experiments.ics.data import carpet_coordinates
    from chisurf.core.models.ics.models import image_correlation

    xi_axis = np.arange(-8, 9, dtype=float)
    psi_axis = np.arange(0, 16, dtype=float)
    pixel_shift, line_shift = np.meshgrid(xi_axis, psi_axis)
    frame_lags = np.arange(n_lags, dtype=float)
    carpet = image_correlation(
        pixel_shift[None, ...],
        line_shift[None, ...],
        frame_lags[:, None, None],
        n=2.0,
        diffusion_coefficient=1.5,
        offset=0.0,
        pixel_duration=11.1,
        line_duration=3.33,
        frame_duration=500.0,
        pixel_size=50.0,
        w_r=0.25,
        w_z=1.0,
    )
    carpet = np.broadcast_to(carpet, (n_lags,) + pixel_shift.shape).copy()
    y = carpet.ravel()
    ics = {
        "correlation": carpet,
        "pixel_shift": pixel_shift,
        "line_shift": line_shift,
        "frame_lags": frame_lags,
        "pixel_duration_us": 11.1,
        "line_duration_ms": 3.33,
        "frame_duration_ms": 500.0,
        "pixel_size_nm": 50.0,
    }
    meta = {
        "ics": ics,
        "coordinates": carpet_coordinates(ics),
        "grid": {"ndim": 3, "shape": carpet.shape, "order": "C", "size": int(y.size)},
        "parameter_defaults": {"pxl_size": 50.0},
    }
    return DataCurve(
        name="synthetic-ics",
        load_filename_on_init=False,
        y=y,
        ey=np.full(y.size, 1e-3),
        x=np.arange(y.size, dtype=float),
        meta_data=meta,
    )


def _make_ics_fit(n_lags: int = 3):
    import chisurf.core.fitting.fit as fit_mod
    from chisurf.core.models.ics.ics import ImageCorrelationModel

    fit = fit_mod.Fit(model_class=ImageCorrelationModel, data=_make_ics_data(n_lags))
    fit.xmin, fit.xmax = 0, int(np.asarray(fit.data.y).size)
    return fit


def _set(model, **values):
    problem = model.problem
    for name, value in values.items():
        port = problem.get_parameter(name)
        held = port.fixed
        port.fixed = False
        port.value = value
        port.fixed = held
    model.update()


def test_the_model_declares_the_image_plots():
    from chisurf.emtk.fit_pages.pages.residual_image import Residual2DPlot
    from chisurf.emtk.fit_pages.plots import model_plot_specs

    fit = _make_ics_fit()
    model = fit.model
    assert model.problem is not None, model.missing
    assert {"transport", "imaging"} <= set(model.view_spec().section_targets())

    res2d = [opts for cls, opts in model_plot_specs(model) if cls is Residual2DPlot]
    assert res2d, "residual2d plot not declared"
    opts = res2d[0]
    assert set(opts["sources"]) == {"Residual", "Data", "Model"}
    assert all(callable(s["accessor"]) for s in opts["sources"].values())
    assert callable(opts["max_frames_accessor"])


def test_image_accessors_follow_the_frame_slider():
    from chisurf.core.models.grid_images import (
        get_grid_data_image,
        get_grid_model_image,
        get_grid_n_frames,
        get_grid_residual_image,
    )

    fit = _make_ics_fit(n_lags=3)
    fit.model.update()
    assert get_grid_n_frames(fit) == 3
    first, _, _ = get_grid_data_image(fit, frame_index=0)
    last, _, _ = get_grid_data_image(fit, frame_index=2)
    assert not np.allclose(first, last), "the slider must change the shown slice"
    np.testing.assert_allclose(get_grid_data_image(fit, frame_index=99)[0], last)
    for accessor in (get_grid_model_image, get_grid_residual_image):
        img, x, y = accessor(fit, frame_index=1)
        assert img is not None and img.ndim == 2
        assert x.size == img.shape[1] and y.size == img.shape[0]


def test_the_model_matches_the_data_it_was_generated_from():
    fit = _make_ics_fit(n_lags=3)
    model = fit.model
    model.structure = "Image correlation (3D)"
    _set(model, N=2.0, D=1.5, w_r=0.25, w_z=1.0, offset=0.0)
    np.testing.assert_allclose(np.asarray(model.y), np.asarray(fit.data.y), rtol=1e-9, atol=1e-12)


def test_the_geometry_can_be_chosen_in_the_editor():
    """The membrane equation was there and nothing in the window chose it: N came out sqrt(2) small."""
    from chisurf.server.services.model_svc import model_editor, model_state_set
    from chisurf.server.session import SessionState

    fit, state = _make_ics_fit(), SessionState()
    state.fits.append(fit)
    choice = model_editor(state, fit_index=0)["editor"]["sections"][0]
    assert choice["type"] == "choice" and choice["value"] == "Image correlation (3D)"
    membrane = {label: value for value, label in choice["options"]}["2D (membrane)"]
    before = np.array(fit.model.y)
    assert model_state_set(state, {"structure": membrane}, fit_index=0)["ok"]
    assert fit.model.structure == "Image correlation (2D membrane)"
    assert not np.allclose(before, np.asarray(fit.model.y))


def test_the_fit_is_stable_for_every_equation():
    fit = _make_ics_fit()
    model = fit.model
    for key in list(model.problem.get_structure_keys()):
        model.structure = key
        fit.run()
        assert np.all(np.isfinite(np.asarray(model.y))), key


def test_optional_terms_change_the_carpet():
    fit = _make_ics_fit()
    model = fit.model
    model.structure = "Image correlation (3D)"
    model.update()
    base = np.array(model.y)
    for name, value in (("N_imm", 0.5), ("v_x", 200.0), ("aT", 0.4), ("alpha", 0.6)):
        original = model.problem.get_parameter(name).value
        _set(model, **{name: value})
        assert not np.allclose(base, model.y), f"{name} had no effect"
        _set(model, **{name: original})
    np.testing.assert_allclose(base, model.y)


def test_ics_compute_is_finite_for_adversarial_params():
    """The numpy reference the calibration uses stays finite for bad excursions."""
    from chisurf.core.models.ics.models import ics_gaussian_2d, image_correlation

    axis = np.arange(-6, 7, dtype=float)
    ps, ls = np.meshgrid(axis, axis)
    for kw in (
        dict(n=0.0, diffusion_coefficient=1.0),
        dict(n=-5.0, diffusion_coefficient=-2.0),
        dict(n=1e-9, diffusion_coefficient=0.0, w_r=0.0, w_z=0.0),
    ):
        for delta in (0.0, 3.0):
            for extra in (
                {},
                {"n_immobile": -2.0, "w_immobile": 0.0, "shift_x": 30.0},
                {"v_x": -50.0, "v_y": 1e4},
                {"tau_triplet": -1.0, "a_triplet": 1.5},
                {"n_immobile": -2.0, "two_d": True},
                {"alpha": 0.0},
                {"alpha": 2.0, "a_triplet": 0.999},
            ):
                assert np.all(np.isfinite(image_correlation(ps, ls, delta, **{**kw, **extra})))
    assert np.all(
        np.isfinite(ics_gaussian_2d(ls, ps, amplitude=-1.0, sigma_1=0.0, sigma_2=0.0, angle=9.0))
    )


def test_residual_2d_plot_draws_and_maps_the_roi():
    """A selection on the lag map becomes the fit range of exactly the bins under it.

    The model's declared plot carries the index accessor (each pixel's position in the
    fitted vector) and snaps the selection symmetric about zero lag.
    """
    from chisurf.emtk.fit_pages.pages.residual_image import Residual2DPlot
    from chisurf.emtk.fit_pages.plots import model_plot_specs

    fit = _make_ics_fit(n_lags=3)
    fit.model.update()
    options = next(o for c, o in model_plot_specs(fit.model) if c is Residual2DPlot)
    assert options.get("index_accessor") and options.get("symmetric_selection")
    plot = Residual2DPlot(fit=fit, **options)
    plot.update()
    assert plot._image is not None and plot._extent is not None, "no image to draw"
    for name in ("RdBu", "bwr", "viridis"):
        plot.colormap = name  # recolours without raising, as the settings form writes it
    plot.vmin = -2.0
    plot.vmax = 3.0
    assert plot.levels() == pytest.approx((-2.0, 3.0))
    seen = []
    plot.regionChanged.connect(lambda lo, hi: seen.append((lo, hi)))
    ny, nx = plot._image.shape
    # The axes are the lags the data recorded: pixel lag xi -8..8 along x, line lag psi 0..15.
    assert plot._x[0] == -8.0 and plot._x[-1] == 8.0 and plot._y[0] == 0.0
    # A selection from zero lag to one lag beyond it is snapped symmetric about zero lag:
    # xi -1..1, and psi from 0 (its axis starts at zero lag) to 1.
    plot._roi = [0.0, 0.0, 1.0, 1.0]
    plot._on_roi_changed()
    assert seen, "the ROI did not map to regionChanged"
    assert plot._roi == pytest.approx([-1.5, -0.5, 1.5, 1.5])
    indices = np.arange(np.size(fit.data.y)).reshape(-1, ny, nx)[0]
    window = indices[0:2, 7:10]  # psi 0..1, xi -1..1
    assert seen[-1] == (int(window.min()), int(window.max()))
    assert (fit.xmin, fit.xmax) == seen[-1], "the fit range follows the selection"


def test_dragging_one_edge_narrows_the_symmetric_selection():
    """The far edge kept its place, so every drag sprang back to the whole map."""
    from chisurf.emtk.fit_pages.pages.residual_image import Residual2DPlot
    from chisurf.emtk.fit_pages.plots import model_plot_specs

    fit = _make_ics_fit(n_lags=3)
    fit.model.update()
    options = next(o for c, o in model_plot_specs(fit.model) if c is Residual2DPlot)
    plot = Residual2DPlot(fit=fit, **options)
    plot.update()
    assert plot._roi == pytest.approx([-8.5, -0.5, 8.5, 15.5])
    plot._roi[2] = 5.0  # the right edge
    plot._on_roi_changed()
    assert plot._roi == pytest.approx([-5.5, -0.5, 5.5, 15.5])
    plot._roi[0] = -2.0  # then the left one
    plot._on_roi_changed()
    assert plot._roi == pytest.approx([-2.5, -0.5, 2.5, 15.5])
    plot._roi[3] = 3.0  # the upper one: line lags start at zero
    plot._on_roi_changed()
    assert plot._roi == pytest.approx([-2.5, -0.5, 2.5, 3.5])
    assert (fit.xmin, fit.xmax) != (0, np.size(fit.data.y) - 1)
