"""Calibration mode: steps from calibration_steps.json, Measure records the step's sample for
its duration, the step's analysis runs when the run ends and its result is stored."""

from __future__ import annotations

import json
import time

import numpy as np

from chisurf.plugins.core.acq.gui.record_app import RecordApp, RecordModel
from chisurf.plugins.core.acq.gui.record_calibration import load_steps
from chisurf.plugins.core.acq.live.calibration.live_steps import (
    ANALYSES,
    check_spec,
    run_analyses,
    run_analysis,
)
from chisurf.plugins.microscopy.imaging_emtk.testing import Driver, hermetic_env

SETUP = {
    "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
    "windows": {"prompt": [0, 250], "delayed": [250, 500]},
    "polarization_resolved": True,
}


def test_every_step_names_a_known_analysis():
    steps = load_steps()
    assert {s["id"] for s in steps} >= {"irf", "background", "dnl", "g_factor"}
    for s in steps:
        names = s.get("analyses") or [s["analysis"]]
        assert all(n in ANALYSES for n in names), s["id"]
        for path in s.get("spec") or {}:
            assert path.partition("/")[0] in names, (s["id"], path)
    routine = [s["id"] for s in steps if s.get("routine")]
    assert routine == [
        "g_factor",
        "red_dye",
        "irf",
        "g_factor_user",
        "red_dye_user",
    ]  # setup, then yours
    for s in steps:
        if s.get("routine"):
            assert s.get("prepare") and s.get("until"), s["id"]  # led step by step, watched


def test_the_analyses_on_known_histograms():
    rng = np.random.default_rng(3)
    flat = rng.poisson(1000 * (1 + 0.02 * np.sin(np.arange(500) / 7.0))).astype(float)
    run = {"channel_decays": {0: flat}, "elapsed_s": 10.0, "micro_res_ns": 0.08, "setup": SETUP}
    out, summary = run_analysis("dnl", run, {"min_counts_per_bin": 100})
    lut = np.asarray(out["GVH (1)"]["lut"])
    assert abs(lut.mean() - 1.0) < 0.01 and 1.0 < out["GVH (1)"]["max_deviation_pct"] < 15
    t = np.arange(500) * 0.08
    decay = 1e4 * np.exp(-np.clip(t - 2.0, 0, None) / 4.0) * (t >= 2.0) + 1.0
    out, _ = run_analysis(
        "tail_lifetime",
        {**run, "channel_decays": {3: decay}},
        {"tail_start_ns": 1.0, "tail_span_ns": 8.0},
    )
    assert abs(out["GVV (4)"]["tau_ns"] - 4.0) < 0.2
    out, _ = run_analysis(
        "g_factor", {**run, "channel_decays": {3: np.full(500, 2.0), 0: np.full(500, 1.0)}}, {}
    )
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
    run = {
        "channel_decays": {3: decay, 0: decay},
        "elapsed_s": 10.0,
        "micro_res_ns": 0.08,
        "setup": SETUP,
    }
    out, summary = run_analyses(
        ["g_factor", "tail_lifetime"],
        run,
        {"tail_lifetime": {"tail_start_ns": 1.0, "tail_span_ns": 8.0}},
    )
    assert set(out) == {"g_factor", "tail_lifetime"} and "G(G)" in summary
    spec = {"g_factor/*.g": [0.7, 1.4], "tail_lifetime/*.tau_ns": [3.6, 4.4]}
    failures = check_spec(out, spec)
    assert failures and all(f.startswith("tail_lifetime") for f in failures)  # 3 ns: too short
    assert check_spec(out, {"g_factor/G.g": [0.9, 1.1]}) == []


def _fcs_snap(n_focus: float, tau_d_s: float = 3e-4) -> dict:
    tau = np.logspace(-7, 0, 120)
    g = (1.0 / n_focus) / (1.0 + tau / tau_d_s)
    return {"correlations": {"G": {"tau_s": tau, "g": g}}}


def _decay(peak: float) -> np.ndarray:
    t = np.arange(500) * 0.08
    return peak * np.exp(-np.clip(t - 2.0, 0, None) / 4.0) * (t >= 2.0) + 1.0


def _dye_decays(rate_khz: float, elapsed_s: float) -> dict:
    """Decays holding rate_khz x elapsed_s photons."""
    shape = _decay(1.0)
    return {0: shape * (rate_khz * 1e3 * elapsed_s / shape.sum())}


def _watch(step, snap, rate_khz, seconds=20):
    """The watch after *seconds* of a sample: never stopped by a light."""
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    w = ReferenceWatch(step, 0.08)
    for k in range(1, seconds // 2 + 1):
        w.look(snap, _dye_decays(rate_khz, 2.0 * k), elapsed_s=2.0 * k)
    return w


def _light(w, label):
    return next((level, text) for level, name, text in w.lights if name == label)


def test_a_too_concentrated_dye_is_a_red_light_with_how_much_to_dilute():
    step = next(s for s in load_steps() if s["id"] == "g_factor")
    w = _watch(step, _fcs_snap(60.0), rate_khz=600.0)  # 10 kHz per molecule
    level, text = _light(w, "Concentration")
    assert level == "red" and w.metrics["dilute"] in (12, 13)  # N 60 -> 5
    assert f"dilute {w.metrics['dilute']}×" in text
    assert w.state == "running" and w.progress < 1.0  # never stopped, never done while red


def test_an_empty_coverslip_is_not_too_concentrated():
    """Reflected light (no fluctuation): a tiny correlation reads as thousands of molecules;
    their brightness, ~0 per molecule, says it is no dye at all."""
    step = next(s for s in load_steps() if s["id"] == "g_factor")
    flat = {"correlations": {"G": {"tau_s": np.logspace(-7, 0, 120), "g": np.full(120, 2e-5)}}}
    w = _watch(step, flat, rate_khz=50.0)
    assert _light(w, "Molecules")[0] == "red" and _light(w, "Concentration")[0] == "green"
    assert _light(w, "Molecules")[1].startswith("No dye molecules seen")
    w = _watch(step, flat, rate_khz=1.0)  # dark counts only
    assert _light(w, "Dye signal")[0] == "red" and _light(w, "Concentration")[0] == "green"


def test_too_dilute_needs_dye():
    step = next(s for s in load_steps() if s["id"] == "g_factor")
    w = _watch(step, _fcs_snap(0.1), rate_khz=4.0)  # 40 kHz per molecule
    level, text = _light(w, "Concentration")
    assert level == "red" and "add dye" in text


def test_the_red_dye_reads_its_own_cross_correlation():
    """The red dye: the red detectors' rate and the red pair's cross-correlation."""
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    step = next(s for s in load_steps() if s["id"] == "red_dye")
    setup = {
        "detectors": {"G|G": {"chs": [3, 0]}, "R|G": {"chs": [2, 1]}},
        "polarization_resolved": True,
    }
    tau = np.logspace(-7, 0, 120)
    snap = {
        "correlations": {
            "G": {"tau_s": tau, "g": np.full(120, 2e-5)},
            "GVV × GVH": {"tau_s": tau, "g": np.full(120, 2e-5)},
            "R": {"tau_s": tau, "g": 0.5 / (1 + tau / 3e-4) + 0.3},  # afterpulsing
            "RVV × RVH": {"tau_s": tau, "g": 0.25 / (1 + tau / 3e-4)},
        }
    }
    w = ReferenceWatch(step, 0.08, setup=setup)
    shape = _decay(1.0)
    decays = {
        0: shape * 1e6 / shape.sum(),
        2: shape * 2e5 / shape.sum(),
        1: shape * 2e5 / shape.sum(),
    }
    w.look(snap, decays, elapsed_s=4.0)
    assert abs(w.metrics["rate_khz"] - 100.0) < 1.0  # red inputs 2 and 1 only
    assert abs(w.metrics["fcs_n"] - 4.0) < 0.5  # the cross-correlation's amplitude
    assert abs(w.metrics["g_factor"] - 1.0) < 1e-9  # RVV (2) / RVH (1), live
    assert dict(w.shown())["G factor"] == "1.000"


def test_the_buffer_background_is_taken_off_the_dye():
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    step = next(s for s in load_steps() if s["id"] == "g_factor")
    # 5 molecules at 20 kHz each (100 kHz) on 100 kHz background: the amplitude drops 4x
    w = ReferenceWatch(step, 0.08, background_khz=100.0)
    w.look(_fcs_snap(20.0), _dye_decays(200.0, 4.0), elapsed_s=4.0)
    assert abs(w.metrics["fcs_n"] - 5.0) < 0.6 and abs(w.metrics["cpm_khz"] - 20.0) < 3.0


def test_the_watch_measures_until_the_quality_is_good():
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    step = next(s for s in load_steps() if s["id"] == "g_factor")
    w = ReferenceWatch(step, 0.08)
    progress, k = [], 0
    while not w.look(_fcs_snap(5.0), _dye_decays(100.0, 2.0 * (k + 1)), elapsed_s=2.0 * (k + 1)):
        progress.append(w.progress)
        k += 1
        assert k < 100
    assert w.state == "done" and w.progress == 1.0 and 0.0 < min(progress) < 1.0
    assert all(met for _, met in w.lines())
    # a stalled stream (the same measured time) adds no look: no false "stable"
    w2 = ReferenceWatch(step, 0.08)
    for _ in range(10):
        w2.look(_fcs_snap(5.0), _dye_decays(100.0, 2.0), elapsed_s=2.0)
    assert w2.metrics["fcs_tau_d_spread"] is None


def _quick(model):
    """The open reference's watch, fast for the simulator: a second, no quality rule."""
    model.ref_flow["step"] = {
        **model.ref_flow["step"],
        "until": {"every_s": 0.5, "min_s": 1.0, "max_s": 5.0, "done": [], "abort": []},
    }


def test_simple_mode_waits_for_the_references(tmp_path, monkeypatch):
    """Simple: Start is held until IRF, buffer and reference dye are in spec. A reference button
    leads the user: what to prepare, Start, the progress, the result; the result and a history
    line are kept. Stop of a running reference stores nothing; Override lets a measurement
    start anyway, and is logged."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.references_for_simulator = True
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.ui_mode = "simple"
        model.ui_mode_changed()
        model.operator_name = "Test operator"  # Standard: who measures, first
        ui.draw(3)
        assert not model.references_hidden and "ref_irf" in app.form.rects
        assert model.reference_verdict()[0] == "due"
        assert not model.enabled("start") and not model.start()
        assert model.status_text == "References needed"
        history = model._calibration_path().with_name("reference_history.jsonl")
        # Stop during a reference: nothing stored
        ui.click("ref_irf")
        ui.draw(1)
        assert model.ref_flow["phase"] == "prepare" and "ref_flow_start" in app.form.rects
        ui.click("ref_flow_start")
        ui.draw(1)
        assert model.ref_flow["phase"] == "running" and "ref_flow_progress" in app.form.rects
        ui.click("ref_flow_stop")
        end = time.monotonic() + 60
        while model.running or model.ref_flow["phase"] == "running":
            ui.draw(1)
            assert time.monotonic() < end
        assert model.ref_flow["phase"] == "result" and not model.ref_flow["ok"]
        assert "irf" not in model.calibration_results()
        ui.draw(1)
        ui.click("ref_flow_done")
        assert model.ref_flow is None
        for step in model.routine_steps():
            ui.draw(1)
            ui.click(f"ref_{step['id']}")
            _quick(model)
            ui.draw(1)
            ui.click("ref_flow_start")
            end = time.monotonic() + 120
            while model.running or model.ref_flow["phase"] == "running":
                ui.draw(1)
                assert time.monotonic() < end
            assert model.ref_flow["phase"] == "result" and model.ref_flow.get("kind") == "spec"
            ui.draw(1)
            ui.click("ref_flow_done")
        stored = model.calibration_results()
        assert {"irf", "g_factor", "red_dye", "g_factor_user", "red_dye_user"} <= set(stored)
        assert "failures" in stored["g_factor"] and stored["irf"]["recording"].endswith(".ptu")
        lines = history.read_text().splitlines()
        assert len(lines) == 6 and '"stopped": "abort"' in lines[0]
        level = model.reference_verdict()[0]
        assert model.enabled("start") == (level == "ok")
        if level != "ok":  # the simulator's sample is not Rh110: override
            ui.draw(1)
            ui.click("ref_override")
            assert model.references_override and model.enabled("start")
            assert '"override": true' in history.read_text().splitlines()[-1]
    finally:
        app.close()


def test_irf_shapes_per_detector_and_pie_window():
    """Two lasers (PIE): an IRF in each window of each used detector, the dark-count offset
    taken off first; a side peak (reflection) and a broadened IRF show against the reference;
    a used detector with no IRF is named."""
    from chisurf.plugins.core.acq.live.calibration.live_steps import irf_shapes

    res = 0.016
    t = np.arange(1000) * res

    def irf(centre, sigma, side=0.0):
        g = np.exp(-0.5 * ((t - centre) / sigma) ** 2)
        g += side * np.exp(-0.5 * ((t - centre - 2.5) / sigma) ** 2)
        return 1e4 * g

    setup = {
        "detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}, "X|G": {"chs": [2]}},
        "windows": {"prompt": [0, 500], "delayed": [500, 1000]},
    }
    good = irf(2.0, 0.1) + irf(10.0, 0.1) + 30.0  # offset: 30 dark counts per bin
    run = {
        "channel_decays": {
            0: good,
            1: irf(2.0, 0.1, side=0.2) + irf(10.0, 0.1) + 30.0,
            2: np.full(1000, 30.0),
        },
        "micro_res_ns": res,
        "setup": setup,
    }
    out, missing = irf_shapes(run)
    assert set(out) == {"G (1) prompt", "G (1) delayed", "R (2) prompt", "R (2) delayed"}
    assert missing == ["X (3)"]
    fwhm = 2.3548 * 0.1
    assert all(abs(r["fwhm_ns"] - fwhm) < 0.02 for r in out.values())
    assert abs(out["G (1) prompt"]["offset_per_bin"] - 30.0) < 1.0
    assert out["R (2) prompt"]["side_peak"] > 0.15 and out["G (1) prompt"]["side_peak"] < 0.02
    broad = {**run, "channel_decays": {0: irf(2.05, 0.2) + irf(10.0, 0.1) + 30.0}}
    out2, _ = irf_shapes(broad, reference=out)
    assert (
        out2["G (1) prompt"]["shape_dev"] > 0.15
        and abs(out2["G (1) prompt"]["shift_ns"] - 0.05) < 0.02
    )
    assert out2["G (1) delayed"]["shape_dev"] < 0.05


def test_bursts_are_a_light_not_a_stop():
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    step = next(s for s in load_steps() if s["id"] == "irf")
    w = ReferenceWatch(step, 0.08)
    for k, n in enumerate((2, 20, 200), 1):
        counts = np.full(1000, 2.0)
        counts[:n] += 60
        w.look(
            {"live_trace": {"streams": [{"counts": counts}]}}, {0: _decay(100.0)}, elapsed_s=4.0 * k
        )
        assert w.state == "running"
        assert _light(w, "Bursts")[0] == {2: "green", 20: "yellow", 200: "red"}[n]


def test_bursts_are_relative_to_the_light_level():
    """Water's scatter at 500 kHz (500 photons a millisecond) is no burst; a few molecules
    crossing a dim buffer are."""
    from chisurf.plugins.core.acq.live.calibration.reference_watch import burst_bins

    rng = np.random.default_rng(1)
    bright = {"streams": [{"counts": rng.poisson(500.0, 1000)}]}
    assert burst_bins(bright) == 0
    dim = rng.poisson(2.0, 1000).astype(float)
    dim[[100, 400, 401, 750]] += 40
    trace = {"streams": [{"counts": dim * 0.6}, {"counts": -dim * 0.4}]}  # signed streams
    assert burst_bins(trace) == 4
    assert burst_bins(None) is None


def test_the_user_picks_the_reference_dye(tmp_path, monkeypatch):
    """A dye step's list: the pick sets title, sample and the lifetime spec (the dye database's
    lifetime +- 10 %), is remembered, and a result measured with another dye is due again."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        red = next(s for s in model.routine_steps() if s["id"] == "red_dye")
        assert model.reference_dye(red) == "Alexa Fluor 647"
        step = model.dye_step(red)
        assert (
            step["spec"]["tail_lifetime/*.tau_ns"] == [0.9, 1.1]
            and step["title"] == "Red dye (Alexa Fluor 647)"
        )
        model.set_reference_dye("red_dye", "ATTO 655 (COOH)")
        step = model.dye_step(red)
        assert (
            step["spec"]["tail_lifetime/*.tau_ns"] == [1.62, 1.98] and "ATTO 655" in step["sample"]
        )
        import chisurf.plugins.core.acq.gui.record_calibration as rc

        monkeypatch.setattr(rc, "_dye_entry", lambda name: {})  # no lifetime known: not checked
        assert "tail_lifetime/*.tau_ns" not in model.dye_step(red)["spec"]
        monkeypatch.undo()
        hermetic_env(tmp_path, monkeypatch)
        everything = model.calibration_results()
        everything["red_dye"] = {
            "time": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
            "dye": "Alexa Fluor 647",
            "summary": "",
            "failures": [],
        }
        model._calibration_path().write_text(json.dumps(everything))
        model.set_reference_dye("red_dye", "ATTO 655 (COOH)")
        assert model.reference_state(red)[0] == "due"  # measured with Alexa 647, ATTO 655 picked
        model.set_reference_dye("red_dye", "Alexa Fluor 647")
        assert model.reference_state(red)[0] == "ok"
        # the popup: the pick on the prepare page
        model.measure_reference("red_dye")
        ui = Driver(app, (1500, 950))
        ui.draw(2)
        assert "Alexa Fluor 647" in model.ref_flow["step"]["title"]
        # any dye in either channel (green and red name the FRET channels): a chip per dye, by
        # emission wavelength; Rhodamine B (orange) picked by its chip for the red channel
        from chisurf.plugins.core.acq.gui.record_calibration import step_dyes

        names = step_dyes(red)
        assert {"Rhodamine 110", "Rhodamine B", "Alexa Fluor 647", "ATTO 655 (COOH)"} <= set(names)
        assert names == [
            "Rhodamine 110",
            "Rhodamine 6G",
            "Rhodamine B",
            "Rhodamine 101",
            "Alexa Fluor 647",
            "ATTO 655 (COOH)",
        ]  # reference_dyes.json
        assert (
            names.index("Rhodamine 110")
            < names.index("Rhodamine B")
            < names.index("Alexa Fluor 647")
        )
        ui.click(f"ref_dye_{names.index('Rhodamine B')}")
        assert model.ref_flow["step"]["dye_name"] == "Rhodamine B"
        assert (
            model.ref_flow["step"]["dye_info"]["em_nm"] == 583
            and model.ref_flow["step"]["dye_info"]["tau_ns"] == 1.74
        )
    finally:
        model.ref_flow = None
        app.close()


def test_a_wavelength_has_its_colour():
    from chisurf.plugins.core.acq.gui.record_calibration import wavelength_rgb

    green, orange, red = wavelength_rgb(521), wavelength_rgb(600), wavelength_rgb(665)
    assert green[1] > 0.99 and green[0] < 0.1 and green[2] < 0.1
    assert orange[0] > 0.99 and 0.2 < orange[1] < 0.6 and orange[2] < 0.05
    assert red[0] > 0.99 and red[1] < 0.05
    assert wavelength_rgb(None) == (0.45, 0.45, 0.45)


def test_standard_needs_an_operator_and_keeps_the_names(tmp_path, monkeypatch):
    """Standard on a real instrument measures nothing without an operator; operators and
    projects are offered from the names used before, a new one is kept."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    model.references_for_simulator = True  # the gates as on a device
    model.references_override = True  # the references are their own test
    app = RecordApp(model)
    try:
        ui = Driver(app, (1500, 950))
        model.load_example()
        model.ui_mode = "simple"
        model.ui_mode_changed()
        ui.draw(2)
        assert model.operator_missing and not model.enabled("start") and not model.start()
        assert model.status_text == "Operator needed"
        assert not model.measure_reference("irf")
        model.operator_name = "Anna"
        model.remember_operator()
        model.remember_project("Lysozyme FRET")
        model.remember_operator("Ben")
        assert [v for v, _ in model.operator_options()] == ["Ben", "Anna"]  # most recent first
        assert [v for v, _ in model.project_options()] == ["Lysozyme FRET"]
        assert not model.operator_missing and model.enabled("start")
        again = RecordModel(output_dir=model.output_dir, realtime=False)  # kept on disk
        assert [v for v, _ in again.operator_options()] == ["Ben", "Anna"]
        again.close()
        model.ui_mode = "advanced"
        model.ui_mode_changed()
        model.operator_name = ""
        assert not model.operator_missing  # Advanced: not required
    finally:
        app.close()


def test_the_dyes_at_the_users_power_follow_the_power(tmp_path, monkeypatch):
    """The setup's dyes run at the standard power; the same dyes 'at your power' take the power
    set now, keep it, and are due again when the power changes; both share the dye pick."""
    hermetic_env(tmp_path, monkeypatch)
    model = RecordModel(output_dir=tmp_path / "rec", realtime=False)
    app = RecordApp(model)
    try:
        steps = {s["id"]: s for s in model.routine_steps()}
        assert (
            steps["g_factor"]["power_uw"] == 20.0
            and steps["g_factor_user"]["power_uw"] == "current"
        )
        model.set_reference_dye("g_factor_user", "Rhodamine 6G")
        assert model.reference_dye(steps["g_factor"]) == "Rhodamine 6G"  # one pick for both
        now = {"uw": 35.0}
        monkeypatch.setattr(type(model), "reference_power_now", lambda self, step: now["uw"])
        everything = model.calibration_results()
        everything["g_factor_user"] = {
            "time": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
            "dye": "Rhodamine 6G",
            "failures": [],
            "summary": "",
            "live": {"power_uw": 35.0, "cpm_khz": 70.0, "cpm_per_uw": 2.0},
        }
        model._calibration_path().write_text(json.dumps(everything))
        assert model.reference_state(steps["g_factor_user"])[0] == "ok"
        now["uw"] = 50.0
        state, why = model.reference_state(steps["g_factor_user"])
        assert state == "due" and "35" in why and "50" in why
        level, text = model.reference_power_state(model.dye_step(steps["g_factor"]))
        assert level == "red" and "20 µW" in text  # the setup's standard power, not yours
    finally:
        app.close()


def test_brightness_is_normalised_by_the_power():
    from chisurf.plugins.core.acq.gui.setup_quality import _per
    from chisurf.plugins.core.acq.live.calibration.reference_watch import ReferenceWatch

    step = next(s for s in load_steps() if s["id"] == "g_factor")
    w = ReferenceWatch(step, 0.08)
    w.power_uw = 20.0
    w.look(_fcs_snap(5.0), _dye_decays(100.0, 4.0), elapsed_s=4.0)
    assert abs(w.metrics["cpm_per_uw"] - w.metrics["cpm_khz"] / 20.0) < 1e-12
    metric = {"field": "brightness_cps", "per": "power_uw"}
    assert _per({"brightness_cps": 40000.0, "power_uw": 20.0}, metric) == 2000.0
    assert _per({"brightness_cps": 40000.0, "power_uw": 0.0}, metric) is None
