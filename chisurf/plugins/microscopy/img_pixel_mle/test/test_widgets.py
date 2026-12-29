"""Tests of the model behind the pixel-wise MLE window."""

import json
from pathlib import Path

import pytest

PLUGIN = Path(__file__).parents[1]


def test_view_model_binds_settings():
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import PixelMleViewModel

    vm = PixelMleViewModel()
    # Scalar bindings proxy the API settings.
    vm.tau = 3.0
    assert vm.settings.tau == 3.0
    vm.channels_parallel_text = "0 4"
    vm.channels_perpendicular_text = "1, 5"
    assert vm.settings.detector_chs_p == [0, 4]
    assert vm.settings.detector_chs_s == [1, 5]
    vm.micro_time_start, vm.micro_time_stop = 5, 200
    assert vm.settings.micro_time_start == 5
    assert vm.settings.micro_time_stop == 200
    # Engine / worker bindings.
    vm.engine = "fast"
    assert vm.settings.engine == "fast"
    vm.n_workers = 0
    assert vm.settings.n_workers is None
    vm.n_workers = 4
    assert vm.settings.n_workers == 4
    # No results yet → empty accessors.
    assert vm.tau_map_image() is None
    assert vm.result_file_names() == []
    ok, reason = vm.can_run()
    assert not ok and reason


def test_can_run_guards_channels_and_window():
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import PixelMleViewModel

    vm = PixelMleViewModel()
    vm.files = ["a.ptu"]
    vm.irf_files = ["irf.ptu"]
    vm.micro_time_start, vm.micro_time_stop = 100, 50  # empty window
    ok, reason = vm.can_run()
    assert not ok and "window" in reason.lower()
    vm.micro_time_start, vm.micro_time_stop = 0, 256
    ok, _ = vm.can_run()
    assert ok


def test_apply_calibration_carries_irf_and_window():
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import PixelMleViewModel

    vm = PixelMleViewModel()
    vm.apply_calibration(
        {
            "Green": {
                "irf": ["irf.ptu"],
                "bg_vv": 2.0,
                "bg_vh": 1.0,
                "conv_start": 10,
                "conv_stop": 300,
            },
        }
    )
    assert vm.irf_files == ["irf.ptu"]
    assert vm.settings.use_bg is True
    assert vm.settings.bg_p == 2.0 and vm.settings.bg_s == 1.0
    assert vm.settings.micro_time_start == 10
    assert vm.settings.micro_time_stop == 300


def test_apply_setup_settings_carries_polarisation_corrections():
    # Regression: g_factor/l1/l2 from the shared detector setup used to be
    # dropped, so the fit silently ran at g=1, l1=l2=0.
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import PixelMleViewModel

    vm = PixelMleViewModel()
    vm.apply_setup_settings(
        {
            "detectors": {
                "green": {
                    "chs": [0, 1],
                    "mtr": [(5, 200)],
                    "g_factor": 1.2,
                    "l1": 0.03,
                    "l2": 0.05,
                }
            }
        }
    )
    assert vm.settings.detector_chs_p == [0]
    assert vm.settings.detector_chs_s == [1]
    assert vm.settings.micro_time_start == 5 and vm.settings.micro_time_stop == 200
    assert vm.settings.g_factor == pytest.approx(1.2)
    assert vm.settings.l1 == pytest.approx(0.03)
    assert vm.settings.l2 == pytest.approx(0.05)


def test_a_region_file_confines_the_fit(tmp_path):
    """A region saved elsewhere (CLSM Draw, Cellpose) restricts this fit.

    The path field is the whole interface: setting it loads the region, an
    unreadable file says so in the status line instead of raising, and clearing
    it goes back to the whole frame.
    """
    from chisurf.core.roi import RectangleROI
    from chisurf.core.roi.io import save_rois
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import PixelMleViewModel

    vm = PixelMleViewModel()
    assert vm.roi is None

    path = tmp_path / "cell.json"
    save_rois([RectangleROI(0, 0, 10, 10, name="cell")], str(path))
    vm.roi_path = str(path)
    assert vm.roi is not None
    assert vm.roi.to_mask((20, 20)).sum() == 100

    vm.roi_path = ""
    assert vm.roi is None

    vm.roi_path = str(tmp_path / "missing.json")
    assert vm.roi is None
    assert "Could not read region" in vm.status_text


def _param_value_attrs(model):
    """The value fields of the parameter panel the window shows for *model*."""
    spec = json.loads((PLUGIN / "gui" / "pixel_mle.view.json").read_text(encoding="utf-8"))
    attrs = []

    def walk(sections):
        for s in sections:
            if s.get("title") == f"Fit parameters ({model})":
                assert s["hidden_when"] == {"attr": "fit_model", "not_equals": model}
                attrs.extend(r["attr"] for r in s["sections"] if r["type"] == "value")
            walk(s.get("sections", []))

    walk(spec["sections"])
    return attrs


def test_fit_model_selector_rebuilds_parameter_rows():
    # Switching the fit model shows exactly that model's free parameters, and
    # editing a slot writes into the active model's start vector.
    from chisurf.core.fluorescence.mle.decay_mle import DecayMLEModel, parameter_names_of
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import (
        PixelMleViewModel,
    )

    vm = PixelMleViewModel()
    events: list[str] = []
    vm.add_observer(events.append)

    # default fit23 → four parameter rows (tau, gamma, r0, rho)
    assert vm.fit_model == "fit23"
    assert len(_param_value_attrs(vm.fit_model)) == len(parameter_names_of(DecayMLEModel.FIT23))

    # selecting fit25 shows five rows
    vm.set_fit_model("fit25")
    assert "rebuild" in events
    assert vm.fit_model == "fit25"
    assert len(_param_value_attrs(vm.fit_model)) == len(parameter_names_of(DecayMLEModel.FIT25))

    # editing slot 3 (tau4) writes into the fit25 start vector, and each model
    # keeps its own edits independently
    vm.p3_value = 6.5
    x0_25, _ = vm._ensure_model_params("fit25")
    assert x0_25[3] == 6.5
    vm.set_fit_model("fit24")
    vm.p3_value = 0.7  # fit24 slot 3 is A2
    x0_24, _ = vm._ensure_model_params("fit24")
    assert x0_24[3] == 0.7
    assert vm._ensure_model_params("fit25")[0][3] == 6.5  # fit25 untouched


def test_run_settings_carry_the_selected_model(monkeypatch):
    # The run path must forward the chosen model + its start vector/fixed mask to
    # the core (not the fit23 tau/gamma/r0/rho fields).
    from chisurf.plugins.microscopy.img_pixel_mle.gui.view_model import (
        PixelMleViewModel,
    )

    captured = {}

    def fake_fit(path, core_settings, progress=None):
        captured["settings"] = core_settings
        raise RuntimeError("stop after capture")  # skip the real (file-less) fit

    vm = PixelMleViewModel()
    vm.files = ["/does/not/matter.ptu"]
    vm.irf_files = ["/does/not/matter.ptu"]
    vm.settings.detector_chs_p = [0]
    vm.settings.detector_chs_s = [1]
    vm.settings.micro_time_start, vm.settings.micro_time_stop = 0, 32
    vm.set_fit_model("fit24")
    vm.p0_value = 3.14  # tau1 initial

    import numpy as np

    # Stub IRF prep + core fit so run() reaches the settings assembly without a file.
    monkeypatch.setattr(
        "chisurf.plugins.microscopy.img_pixel_mle.backend.services._build_irf_vv_vh",
        lambda *a, **k: np.zeros(2 * 32),
    )
    monkeypatch.setattr(
        "chisurf.plugins.microscopy.img_pixel_mle.core.fit_pixel_lifetimes_from_file",
        fake_fit,
    )
    monkeypatch.setattr(PixelMleViewModel, "_period_ns", staticmethod(lambda *a, **k: 40.0))

    vm.run()
    s = captured["settings"]
    assert s.fit_model == "fit24"
    assert list(s.initial_values)[0] == 3.14
    assert len(s.initial_values) == 5 and len(s.fixed_flags) == 5


#: A two-colour setup; the red detector lists its perpendicular channel first.
TWO_COLOURS = {
    "detectors": {
        "green": {"chs": [0, 1], "micro_time_ranges": [[1500, 20000]], "g_factor": 1.1},
        "red": {
            "chs": [5, 4],
            "ch_p": [4],
            "ch_s": [5],
            "micro_time_ranges": [[0, 31250]],
            "g_factor": 0.8,
        },
    }
}
IRFS = {
    "green": {"irf": ["green.ptu"], "bg_vv": 1.0, "conv_start": 1500, "conv_stop": 20000},
    "red": {"irf": ["red.ptu"], "bg_vv": 3.0, "conv_start": 200, "conv_stop": 30001},
}


@pytest.mark.parametrize("tool", ["img_pixel_mle", "region_mle"])
def test_one_detector_of_the_setup_is_fitted(tool):
    """The channels of all detectors went into one fit: green and red photons, one lifetime."""
    import importlib

    module = importlib.import_module(f"chisurf.plugins.microscopy.{tool}.gui.view_model")
    vm = (module.PixelMleViewModel if tool == "img_pixel_mle" else module.RegionMleViewModel)()

    def channels():
        if tool == "region_mle":
            return vm.settings.detector_chs[0::2], vm.settings.detector_chs[1::2]
        return vm.settings.detector_chs_p, vm.settings.detector_chs_s

    assert vm.one_detector and vm.detector_names() == []
    vm.apply_setup_settings(TWO_COLOURS)
    vm.apply_calibration(IRFS)
    assert vm.detector_names() == ["green", "red"] and not vm.one_detector
    assert (vm.detector, *channels()) == ("green", [0], [1])
    assert vm.settings.g_factor == 1.1 and vm.irf_files == ["green.ptu"]
    assert vm._fit_window == (1500, 20000)

    vm.select_detector("red")
    assert channels() == ([4], [5])
    assert vm.settings.g_factor == 0.8 and vm.irf_files == ["red.ptu"]
    assert vm._fit_window == (200, 30001)

    # A setup that no longer has the detector: the first one of it.
    vm.apply_setup_settings({"detectors": {"blue": {"chs": [2, 3]}}})
    assert (vm.detector, *channels()) == ("blue", [2], [3]) and vm.one_detector


@pytest.mark.parametrize("tool", ["img_pixel_mle", "region_mle"])
def test_a_window_of_the_setup_is_converted_to_binned_channels(tool):
    """1500 to 20000 is a range in channels of the file; the fit counts bins of 128."""
    import importlib

    module = importlib.import_module(f"chisurf.plugins.microscopy.{tool}.gui.view_model")
    vm = (module.PixelMleViewModel if tool == "img_pixel_mle" else module.RegionMleViewModel)()
    vm.micro_time_binning = 128
    vm.apply_setup_settings(TWO_COLOURS)
    assert vm._fit_window == (1500 // 128, 157)  # 20000 / 128 = 156.25
    vm.micro_time_binning = 1
    assert vm._fit_window == (1500, 20000)
    vm.micro_time_binning = 10
    assert vm._fit_window == (150, 2000)
    # A window typed since then is the user's.
    vm._fit_window = (20, 500)
    vm.micro_time_binning = 20
    assert vm._fit_window == (20, 500)


def test_a_window_outside_the_binned_axis_is_named():
    from chisurf.plugins.microscopy.mle_common.base import check_fit_window

    with pytest.raises(ValueError, match="32768 channels in bins of 128 are 256 channels"):
        check_fit_window(1500, 20000, 128, 32768)
    check_fit_window(0, 20000, 128, 32768)


def test_bifl_scatter_is_used_only_by_the_models_that_have_the_term():
    """tttrlib refuses the switch for fit24; left on from fit23 it must not stop the fit."""
    from chisurf.plugins.microscopy.img_pixel_mle.gui.model import PixelMleModel

    vm = PixelMleModel()
    vm.bifl_scatter = True
    for model, used in (("fit23", True), ("fit24", False), ("fit25", True)):
        vm.set_fit_model(model)
        assert (vm.uses_bifl_scatter, vm.enabled("bifl_scatter")) == (used, used), model
    assert vm.enabled("twoi_star")
