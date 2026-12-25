"""Native G calibration uses canonical formulas and complete batch export."""

import json
from pathlib import Path

import numpy as np
import pytest

from chisurf.plugins.vv_vh_g_factor.core.calculations import calculate_g_factor_core
from chisurf.plugins.vv_vh_g_factor.gui.model import GFactorModel


def decay(tmp_path, name="fast.dat"):
    time = np.arange(100)
    vh = 1000 * np.exp(-time / 20) + 5
    vv = 2 * vh
    path = tmp_path / name
    np.savetxt(path, np.concatenate([vv, vh]))
    return path, vv, vh


def test_native_matches_current_core_g_not_historical_defaults(tmp_path):
    path, vv, vh = decay(tmp_path)
    model = GFactorModel()
    model.load(path)
    expected = calculate_g_factor_core(
        vv,
        vh,
        model.region,
        decay_shift=0,
        use_bg=False,
        bg_region_bounds=model.background_region,
        flip=False,
    )
    assert model.result == expected
    assert model.g_factor == pytest.approx(expected["g_factor"])
    model.manual_g = True
    model.g_override = 1.25
    model.compute()
    assert model.g_factor == 1.25


def test_native_slow_reference_manual_mixing_and_batch_export(tmp_path):
    path, _, _ = decay(tmp_path)
    slow, _, _ = decay(tmp_path, "slow.dat")
    model = GFactorModel()
    model.load(slow, slow=True)
    assert model.slow is not None and model.fast is None
    model.load(path)
    model.manual_l = True
    model.l_override = 0.1
    model.compute()
    assert model.fp_result["l1"] == 0.1 and model.fp_result["l2"] == 0.1
    model.batch_files = [str(path)]
    model.compute_batch()
    assert len(model.batch_results) == 1 and model.batch_results[0]["error"] == ""
    output = tmp_path / "batch.tsv"
    model.export_batch(output)
    assert "r_inf" in output.read_text()
    metadata = tmp_path / "calibration.json"
    model.save_results(metadata)
    assert json.loads(metadata.read_text())["settings"]["manual_l"] is True


def test_native_archive_uses_current_scientific_snapshot(tmp_path):
    from chisurf.plugins.vv_vh_g_factor.gui.app import create_app

    path, _, _ = decay(tmp_path)
    seen = {}

    class Client:
        def archive_g_factor(self, path, parameters):
            seen.update(parameters)
            return {"ok": True, "calibration_id": "test-calibration"}

    app = create_app(client=Client())
    app.model.load(path)
    assert app.archive()
    app.job.future.result(timeout=5)
    app.job.poll()
    assert seen["g_factor"] == app.model.g_factor
    assert seen["region_min"] == min(app.model.region)
    assert "test-calibration" in app.model.message
    app.close()


def test_native_no_data_reference_does_not_fabricate_anisotropy(tmp_path):
    slow, _, _ = decay(tmp_path, "slow_only.dat")
    model = GFactorModel()
    model.load(slow, slow=True)
    assert model.g_factor is None
    assert np.all(np.isnan(model.decay_series(slow=True)["r_corrected"]))


def test_native_all_controls_and_populated_plots_have_tooltips(tmp_path, monkeypatch):
    from emtk import im
    from emtk.pil_painter import PilPainter

    from chisurf.plugins.vv_vh_g_factor.gui.app import create_app

    path, _, _ = decay(tmp_path)
    app = create_app()
    app.model.load(path)
    app.model.manual_g = True
    app.model.manual_tau = True
    app.model.manual_rs = True
    app.model.manual_l = True
    tips = []
    monkeypatch.setattr(im, "set_item_tooltip", lambda text: tips.append(text))
    app.draw(PilPainter(1200, 800), 0, 0, 1200, 800)
    # the form fields take their tooltips from the spec descriptions (audited by test_emtk_vv_vh_g_factor)
    assert len(tips) > 10 and all(tips)
    app.close()


def test_load_example_recovers_the_simulated_g_and_mixing(tmp_path):
    """The demo's references carry a known G (1.2) and asymmetric polarisation mixing; the calculator finds both."""
    from chisurf.plugins.vv_vh_g_factor.demo import DEMO, make_demo

    files = make_demo(tmp_path)
    stamp = files["fast"].stat().st_mtime_ns
    assert make_demo(tmp_path)["fast"].stat().st_mtime_ns == stamp  # cached, not rewritten
    model = GFactorModel()
    model.load_example(tmp_path)
    assert model.fast_file == str(files["fast"]) and model.slow_file == str(files["slow"])
    assert model.g_factor == pytest.approx(DEMO["g_factor"], rel=0.05)
    assert model.result["g_factor_stddev_corrected"] > abs(model.g_factor - DEMO["g_factor"])
    # both errors are shown: the scatter between the channels and the uncertainty of G
    shown = next(row["error"] for row in model.parameter_rows() if row["key"] == "g")
    scatter, sem = model.result["g_factor_stddev_corrected"], model.result["g_factor_sem"]
    assert shown == f"± {scatter:.4g} (SD), ± {sem:.2g} (SE)"
    assert (
        model.fp_result["l1"] is not None
        and abs(model.fp_result["l1"] - DEMO.get("l1", 0.0)) < 0.05
    )
    assert (
        model.fp_result["l2"] is not None
        and abs(model.fp_result["l2"] - DEMO.get("l2", 0.0)) < 0.05
    )
    # batch1 is a slow reference and the sample shown; loading it as the sample took the reference away
    references = {Path(d["path"]).name for d in model.decays if d["role"] == "slow"}
    assert references == {"gfactor_slow.dat", "gfactor_batch1.dat", "gfactor_batch2.dat"}
    assert model.sample_file == str(files["batch1"])
    assert len(model.batch_files) == 2
    model.compute_batch()
    r_fast_rotor, r_slow_rotor = (row["r_inf"] for row in model.batch_results)
    assert r_fast_rotor < r_slow_rotor  # rho 8 ns depolarises more than rho 30 ns by the tail


def test_the_quoted_errors_are_the_scatter_of_repeated_calibrations(monkeypatch):
    """G, l1 and l2 of 60 simulated calibrations scatter by the errors that are quoted.

    The error of l1 and l2 was the scatter between the references: 0.001 where repeats
    of the example scatter by 0.03 (l1) and 0.013 (l2), or 0.002 with l1 = l2.
    """
    from chisurf.plugins.vv_vh_g_factor import demo
    from chisurf.plugins.vv_vh_g_factor.core.calculations import (
        calculate_g_factor_core,
        mixing_factor_errors,
        perrin_steady_state_anisotropy,
        solve_mixing_factors,
    )

    names, rotation = ("batch1", "batch2", "slow"), (8.0, 30.0, 16.0)
    r = np.array([perrin_steady_state_anisotropy(4.0, rho, 0.38) for rho in rotation])
    values, errors = [], []
    for seed in range(60):
        monkeypatch.setitem(demo.DEMO, "seed", seed)
        decays = demo.simulate()
        result = calculate_g_factor_core(
            *decays["fast"], [200.0, 350.0], use_bg=True, bg_region_bounds=[25.0, 76.0]
        )
        g, g_error = result["g_factor"], result["g_factor_sem"]
        counts = np.array([[x.sum() for x in decays[k]] for k in names])
        level = np.array([[x[25:76].mean() for x in decays[k]] for k in names])
        n = len(decays["fast"][0])
        sums, variances = counts - n * level, counts + n**2 * level / 51
        value, error = [g], [g_error]
        for separate in (True, False):
            value += solve_mixing_factors(sums, r, g, separate)
            error += mixing_factor_errors(sums, variances, r, g, g_error, separate)
        values.append(value)
        errors.append(error)
    # 60 repeats fix a standard deviation to 9 %
    np.testing.assert_allclose(np.mean(errors, axis=0), np.std(values, axis=0, ddof=1), rtol=0.3)


def test_the_tour_waits_for_load_example_and_a_real_click_releases_it(tmp_path):
    """Guide 91 is walkable without user files: the first step points at Load example and waits."""
    from emtk.testing import Driver

    from chisurf.plugins.vv_vh_g_factor.gui.app import create_app

    app = create_app()
    app.example_folder = tmp_path
    ui = Driver(app)
    ui.draw()
    app.guide.start(1)
    ui.draw()
    assert app.guide.awaiting
    rect = app.item_rects["load_example"]
    ui.click(rect)
    app.job.future.result(timeout=30)
    app.job.poll()
    ui.draw()
    assert not app.guide.awaiting
    assert app.model.g_factor is not None and app.model.slow is not None
    app.close()
