"""Calibration mode: steps from calibration_steps.json, Measure records the step's sample for
its duration, the step's analysis runs when the run ends and its result is stored."""

from __future__ import annotations

import json
import time

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.gui.record_calibration import load_steps
from chisurf.plugins.core.acq.live.calibration.live_steps import (ANALYSES, check_spec,
                                                                  run_analyses, run_analysis)
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SETUP = {"detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
         "windows": {"prompt": [0, 250], "delayed": [250, 500]}, "polarization_resolved": True}


def test_every_step_names_a_known_analysis():
    steps = load_steps()
    assert {s["id"] for s in steps} >= {"irf", "background", "dnl", "g_factor"}
    for s in steps:
        names = s.get("analyses") or [s["analysis"]]
        assert all(n in ANALYSES for n in names), s["id"]
        for path in s.get("spec") or {}:
            assert path.partition("/")[0] in names, (s["id"], path)
    routine = [s["id"] for s in steps if s.get("routine")]
    assert routine == ["dark", "background", "g_factor"]


def test_the_analyses_on_known_histograms():
    rng = np.random.default_rng(3)
    flat = rng.poisson(1000 * (1 + 0.02 * np.sin(np.arange(500) / 7.0))).astype(float)
    run = {"channel_decays": {0: flat}, "elapsed_s": 10.0, "micro_res_ns": 0.08, "setup": SETUP}
    out, summary = run_analysis("dnl", run, {"min_counts_per_bin": 100})
    lut = np.asarray(out["GVH (1)"]["lut"])
    assert abs(lut.mean() - 1.0) < 0.01 and 1.0 < out["GVH (1)"]["max_deviation_pct"] < 15
    t = np.arange(500) * 0.08
    decay = 1e4 * np.exp(-np.clip(t - 2.0, 0, None) / 4.0) * (t >= 2.0) + 1.0
    out, _ = run_analysis("tail_lifetime", {**run, "channel_decays": {3: decay}},
                          {"tail_start_ns": 1.0, "tail_span_ns": 8.0})
    assert abs(out["GVV (4)"]["tau_ns"] - 4.0) < 0.2
    out, _ = run_analysis("g_factor", {**run, "channel_decays": {3: np.full(500, 2.0),
                                                                   0: np.full(500, 1.0)}}, {})
    assert abs(out["G"]["g"] - 2.0) < 1e-6
    out, summary = run_analysis("background", {**run, "channel_decays": {1: np.full(500, 2.0)}}, {})
    assert out["RVH (2)"]["rate_hz"] == 100.0
    assert run_analysis("nonsense", run)[1].startswith("unknown analysis")


def test_a_calibration_step_is_measured_and_its_result_stored(tmp_path, monkeypatch):
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.ui_mode = "calibration"
        assert model.ui_mode_changed()
        ui.draw(3)
        assert app.docks.is_shown("calibration") and "calibration_measure" in app.form.rects
        model.calibration_step = "background"
        model._calibration_durations = {"background": 1.0}
        ui.click("calibration_measure")
        end = time.monotonic() + 120
        while model.running or getattr(model, "_calibrating", None) is not None:
            ui.draw(1)
            assert time.monotonic() < end
        stored = json.loads(model._calibration_path().read_text(encoding="utf-8"))
        assert stored["background"]["summary"].startswith("Background:")
        assert stored["background"]["recording"].endswith(".ptu")
        rows = model.calibration_rows()
        assert next(r for r in rows if r["id"] == "background")["result"].startswith("Background:")
    finally:
        app.close()


def test_spec_check_and_several_analyses_on_one_run():
    t = np.arange(500) * 0.08
    decay = 1e4 * np.exp(-np.clip(t - 2.0, 0, None) / 3.0) * (t >= 2.0) + 1.0
    run = {"channel_decays": {3: decay, 0: decay}, "elapsed_s": 10.0, "micro_res_ns": 0.08,
           "setup": SETUP}
    out, summary = run_analyses(["g_factor", "tail_lifetime"], run,
                                {"tail_lifetime": {"tail_start_ns": 1.0, "tail_span_ns": 8.0}})
    assert set(out) == {"g_factor", "tail_lifetime"} and "G(G)" in summary
    spec = {"g_factor/*.g": [0.7, 1.4], "tail_lifetime/*.tau_ns": [3.6, 4.4]}
    failures = check_spec(out, spec)
    assert failures and all(f.startswith("tail_lifetime") for f in failures)   # 3 ns: too short
    assert check_spec(out, {"g_factor/G.g": [0.9, 1.1]}) == []


def test_simple_mode_waits_for_the_references(tmp_path, monkeypatch):
    """Simple: Start is held until dark, buffer and reference dye are in spec; a reference
    button measures its sample, the result and a history line are kept; Override lets a
    measurement start anyway, and is logged."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.references_for_simulator = True
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.ui_mode = "simple"
        model.ui_mode_changed()
        ui.draw(3)
        assert not model.references_hidden and "ref_dark" in app.form.rects
        assert model.reference_verdict()[0] == "due"
        assert not model.enabled("start") and not model.start()
        assert model.status_text == "References needed"
        for step in model.routine_steps():   # all references 1 s
            step_id = step["id"]
            model._calibration_durations = {step_id: 1.0}
            ui.click(f"ref_{step_id}")
            end = time.monotonic() + 120
            while model.running or getattr(model, "_calibrating", None) is not None:
                ui.draw(1)
                assert time.monotonic() < end
        stored = json.loads(model._calibration_path().read_text(encoding="utf-8"))
        assert {"dark", "background", "g_factor"} <= set(stored)
        assert "failures" in stored["g_factor"] and stored["dark"]["recording"].endswith(".ptu")
        history = model._calibration_path().with_name("reference_history.jsonl")
        assert len(history.read_text().splitlines()) == 3
        level = model.reference_verdict()[0]
        assert model.enabled("start") == (level == "ok")
        if level != "ok":   # the simulator's dye is not Rh110: override
            ui.draw(1)
            ui.click("ref_override")
            assert model.references_override and model.enabled("start")
            assert '"override": true' in history.read_text().splitlines()[-1]
    finally:
        app.close()
