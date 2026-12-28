"""The native flc-2d port: model, spec, drawing, workflow, no Qt."""

import json
import shutil
import time
from pathlib import Path

import numpy as np
import pytest
from emtk.testing import RecordingPainter

HERE = Path(__file__).parent
GUI = HERE.parent / "gui"
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
REAL_STREAM = REPO / "test" / "data" / "tttr" / "BH" / "132" / "BH_SPC132.spc"

#: The plugin's own simulator, whose answer is planted: two states with lifetimes 1 and 3 ns,
#: k12 = 30/s and k21 = 10/s (relaxation k12 + k21 = 40/s, 25 ms), 20 000 photons/s.
PLANTED = dict(tau_ns=(1.0, 3.0), rate_sum=40.0, cps=20000.0)


def _photons_as_planted(n, seconds):
    """The photon count is Poisson around the planted rate times the duration (5 sigma).

    1.2 % of the photons arrive after the window of 3127 x 0.004 ns and are not recorded.
    """
    recorded = 1.0 - np.dot((0.25, 0.75), np.exp(-3127 * 0.004 / np.array(PLANTED["tau_ns"])))
    expected = PLANTED["cps"] * seconds * recorded
    assert abs(n - expected) < 5 * np.sqrt(expected), (n, expected)


def settle(app, size=(1200, 800), limit=180.0):
    """Draw frames until the app's worker is done (the job is polled inside ``render``)."""
    start = time.time()
    while app.job.busy and time.time() - start < limit:
        time.sleep(0.02)
        app.draw(RecordingPainter(), 0, 0, *size)
    for _ in range(3):
        app.draw(RecordingPainter(), 0, 0, *size)
    assert not app.job.busy


def run_through_app(app, sim_time_s, mem=False, size=(1200, 800)):
    """Press Sim and Run the way the buttons do (``model.request_*``) and wait for each."""
    app.model.sim_time_s = sim_time_s
    app.model.run_1d_mem = mem
    app.model.load_example()
    settle(app, size)
    assert not app.model.error_text, app.model.error_text
    app.model.request_run()
    settle(app, size)
    assert not app.model.error_text, app.model.error_text


@pytest.fixture(scope="module")
def short_app():
    """An app that simulated and analysed the 10 s stream (1D-MEM on)."""
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()
    run_through_app(app, 10.0, mem=True)
    return app


@pytest.fixture(scope="module")
def long_app():
    """An app that simulated and analysed the 60 s stream (dynamics, default settings)."""
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()
    run_through_app(app, 60.0)
    return app


# 1. the model does the science without any GUI


def _assert_optional_mem_quality(model, monkeypatch):
    """Check the measured MEM spectrum and its optimized objective, independent of scale."""
    from chisurf.core.math import numerics
    from chisurf.plugins.fcs.flc_2d import api

    tau, amp = model._mem1d["tau"], model._mem1d["amp"]
    np.testing.assert_array_equal(tau, model._lifetime["tau"])
    assert np.all(np.isfinite(amp)) and np.all(amp > 0)
    # The MEM mode lies between the two planted lifetimes. The total amplitude depends on
    # outer-step stopping.
    lo, hi = PLANTED["tau_ns"]
    assert lo < tau[amp.argmax()] < hi
    calls = []
    provider = numerics.minimize

    def measured_minimize(fun, x0, *args, **kwargs):
        result = provider(fun, x0, *args, **kwargs)
        problem = kwargs["args"]
        assert result.success, result.message
        assert result.fun <= fun(x0, *problem)[0] + 1e-12
        calls.append((fun, np.array(x0), problem, result))
        return result

    resolution = model.tttr.micro_time_resolution_ns
    fdc = api.one_d_fdc(
        model.tttr.macro_times,
        model.tttr.micro_times,
        tMin=max(1, int(round(model.tmin_ns / resolution))),
        tMax=int(round(model.tmax_ns / resolution)),
        max_bins=400,
    )
    with monkeypatch.context() as context:
        context.setattr(numerics, "minimize", measured_minimize)
        result = api.lifetime_spectrum_mem(
            fdc["lin"],
            fdc["lin_t"].astype(float) * resolution,
            tau_range=(model.tau_min_ns, model.tau_max_ns),
            n_components=model.n_components,
            irf=model.irf,
            irf_time_ns=model.irf_time_ns,
            reg=model.mem_reg,
            mi_type=int(model.mem_mi_type),
        )
    np.testing.assert_array_equal(result.amplitudes, amp)
    assert len(calls) == 12
    fun, _, problem, fit = calls[-1]
    q, gradient = fun(fit.x, *problem)
    assert q == pytest.approx(result.estimator_q, rel=1e-12)
    # Reconstruct the same final objective at the initial flat spectrum: the fit
    # must improve the data-driven objective, rather than merely return finite A.
    assert q < fun(calls[0][1], *problem)[0]
    h = 1e-6
    numerical = np.array(
        [
            (fun(fit.x + h * axis, *problem)[0] - fun(fit.x - h * axis, *problem)[0]) / (2 * h)
            for axis in np.eye(fit.x.size)
        ]
    )
    np.testing.assert_allclose(gradient, numerical, rtol=2e-4, atol=1e-7)


def test_model_recovers_the_planted_sample(short_app, long_app, monkeypatch):
    m = short_app.model
    _photons_as_planted(m.tttr.n_photons, 10.0)
    image = m.spectrum_image()
    assert image.ndim == 2 and image.shape[0] == image.shape[1]
    assert np.all(image >= 0) and image.sum() > 0
    assert np.all(np.isfinite(m.residual_image()))
    # the lifetime grid: n_components points, log-spaced over the tau range
    tau, amp = m._lifetime["tau"], m._lifetime["amp"]
    np.testing.assert_allclose(tau, np.geomspace(m.tau_min_ns, m.tau_max_ns, m.n_components))
    assert np.all(amp >= 0)
    lo, hi = PLANTED["tau_ns"]
    mean = (tau * amp).sum() / amp.sum()
    assert lo < mean < hi  # the distribution lies between the two planted lifetimes
    assert amp[tau > 2 * hi].sum() == 0  # nothing far beyond the slow state
    # the L-curve: more regularisation, more residual and a smaller solution; the corner inside
    lcurve = m.lcurve_data()
    assert np.all(np.diff(lcurve.residual_norm) >= -1e-9)
    assert np.all(np.diff(lcurve.solution_norm) <= 1e-9)
    assert 0 < lcurve.corner_index < len(lcurve.residual_norm) - 1
    _assert_optional_mem_quality(m, monkeypatch)
    assert "gauss" in m._mem1d
    assert [s["name"] for s in m.irf_series()] == ["decay", "IRF"]
    # the 60 s stream: species correlation and the interconversion fit
    long = long_app.model
    _photons_as_planted(long.tttr.n_photons, 60.0)
    assert [s["name"] for s in long.correlation_series()] == ["auto 0", "auto 1", "cross 0-1"]
    rate = long.kinetics.relaxation_rates[0]
    assert rate == pytest.approx(PLANTED["rate_sum"], rel=0.2)
    assert long.kinetics.relaxation_times_s[0] == pytest.approx(1.0 / rate)
    status = long.status_text
    assert status.endswith(f"relaxation {1000.0 / rate:.1f} ms (k12+k21={rate:.1f}/s)"), status
    found = [float(t) for t in status.split("tau = ")[1].split(" ns")[0].split(", ")]
    assert found == pytest.approx(list(PLANTED["tau_ns"]), rel=0.15)


# 2. the model's actions
def test_actions_change_state_and_report_errors(tmp_path):
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app, receive_stream

    app = make_app()
    model = app.model
    events = []
    model.add_observer(events.append)
    assert not model.enabled("request_run")  # no stream yet
    assert model.enabled("load_example")
    assert not hasattr(model, "request_open")  # the stream and the IRF come from the workspace
    model.request_run()  # the app turns the announcement into work; with no stream it does nothing
    settle(app)
    assert "start_run" in events and model.spectrum_image() is None
    model.run()  # no stream: a no-op, not an exception
    assert model.spectrum_image() is None
    # a file that is not there: a readable error, the state is untouched
    with pytest.raises(RuntimeError, match="not found"):
        model.open_tttr(str(tmp_path / "missing.ptu"))
    assert model.tttr is None
    receive_stream(app, {"file": str(tmp_path / "missing.ptu")})
    settle(app)
    assert "not found" in model.error_text and model.status_line() == model.error_text
    assert model.tttr is None
    # a real stream picked from the workspace works and clears the error
    copy = Path(shutil.copy(REAL_STREAM, tmp_path / "stream.spc"))
    receive_stream(app, {"file": str(copy)})
    settle(app)
    assert model.error_text == "" and model.tttr is not None
    assert model.folder == str(tmp_path)
    assert model.enabled("request_run")
    # everything is greyed while a worker runs
    model.busy = True
    assert not model.enabled("request_run") and not model.enabled("load_example")
    model.busy = False
    # an unusable IRF file is an error, the IRF mode is not switched
    with pytest.raises(RuntimeError):
        model.open_irf(str(tmp_path / "no_irf.ptu"))
    assert model.irf_mode == "synthetic"


# 3. spec and model agree
def test_every_spec_key_exists_on_the_model():
    from chisurf.plugins.fcs.flc_2d.gui.model import FlcModel

    spec = json.loads((GUI / "flc_2d_emtk.view.json").read_text())
    model = FlcModel()

    def walk(sections):
        for s in sections:
            for key in ("attr", "source", "target"):
                if s.get(key):
                    assert hasattr(model, s[key]), s[key]
            if s.get("call"):
                assert callable(getattr(model, s["call"])), s["call"]
            for b in s.get("buttons", []):
                assert callable(getattr(model, b["action"])), b["action"]
            walk(s.get("sections", []))

    walk(spec["sections"])


def test_custom_sections_are_all_drawn_by_the_app():
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()
    spec = json.loads((GUI / "flc_2d_emtk.view.json").read_text())
    keys = set()

    def walk(sections):
        for s in sections:
            if s.get("type") == "custom":
                keys.add(s["key"])
            walk(s.get("sections", []))

    walk(spec["sections"])
    assert keys == {"image", "series_plot", "lcurve"}
    assert keys <= set(app.form.custom)


def test_the_two_specs_carry_the_same_fields():
    """The model's ``view_spec`` (flc_2d.view.json) and the drawn spec have the same attributes and ranges."""
    model_spec = json.loads((GUI / "flc_2d.view.json").read_text())
    native = json.loads((GUI / "flc_2d_emtk.view.json").read_text())

    def fields(node, out):
        for s in node:
            if s.get("attr"):
                out[s["attr"]] = (
                    s.get("kind"),
                    s.get("minimum"),
                    s.get("maximum"),
                    s.get("options"),
                )
            fields(s.get("sections", []), out)
        return out

    assert fields(model_spec["sections"], {}) == fields(native["sections"], {})
    assert len(fields(model_spec["sections"], {})) == 29


# 4. the app draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_app_draws_empty_and_populated(size, short_app):
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    empty = make_app()
    painter = RecordingPainter()
    for _ in range(3):
        painter = RecordingPainter()
        empty.draw(painter, 0, 0, *size)
    assert any(
        "Pick a photon stream in the Data tab, or load the example." in s for s in painter.strings
    )
    for title in ("Settings", "2D-FLCS map", "L-curve", "IRF"):
        assert any(title in s for s in painter.strings), title
    # the populated app: every result window, in front in turn
    seen = {}
    for key, expect in (
        ("settings", "Lifetime inversion"),
        ("spectrum_image", "Colormap"),
        ("residual_image", "Colormap"),
        ("lifetime_series", "1D-MEM"),
        ("correlation_series", "lag t_c (s)"),
        ("lcurve_data", "chosen"),
        ("irf_series", "IRF"),
    ):
        short_app.docks.focus(key)
        for _ in range(3):
            painter = RecordingPainter()
            short_app.draw(painter, 0, 0, *size)
        seen[key] = any(expect in s for s in painter.strings)
    assert all(seen.values()), seen
    assert any(short_app.model.status_text in s for s in painter.strings)


def _pick(app, name, path):
    """Put *path* in the Datasets workspace (as a drop does) and pick it in Input section *name*."""
    from chisurf.core.plugin.workspace_input import register_result

    named = app.inputs[name]
    register_result(str(path), kind="photons")
    rows = [r for r in named.workspace_input_rows() if r.get("address") == str(path)]
    assert rows, f"{path} is not offered by the {name!r} Input section"
    named.workspace_input_selected(rows[-1])
    assert not named.workspace_input_status.startswith("Could not"), named.workspace_input_status


# 5. the workflow through the UI path
def test_main_action_end_to_end(tmp_path):
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()
    # a real measurement picked in the Input section, as the workspace hands it over (a temp
    # copy: the run is read-only but the repository's test data is never the working copy)
    copy = Path(shutil.copy(REAL_STREAM, tmp_path / "BH_SPC132.spc"))
    _pick(app, "stream", copy)
    settle(app)
    m = app.model
    assert m.tttr is not None and m.tttr.n_photons == 183657
    assert m.tttr_path == str(copy)
    assert m.tmax_ns == 13.5  # 4096 channels x 3.2959 ps, set from the file
    assert m.status_text.startswith("Loaded BH_SPC132.spc: 183,657 photons")
    m.request_run()
    settle(app)
    assert not m.error_text, m.error_text
    assert m.spectrum_image().shape == (32, 32)
    assert m.status_text == "Resolved lifetimes: tau = 8.00 ns"
    assert m.lifetime_series() and m.irf_series()
    # opening an IRF switches the IRF source to the file, and the run then uses it
    irf_copy = Path(shutil.copy(REAL_STREAM, tmp_path / "irf.spc"))
    _pick(app, "irf", irf_copy)
    settle(app)
    assert m.irf_mode == "file" and m.irf_file.size == 4096
    assert m.status_text.startswith("Loaded IRF from irf.spc")
    m.request_run()
    settle(app)
    assert m.irf is not None and m.irf.size == 4096 and not m.error_text
    # the simulator path: a known answer, the model arrays feed the plots
    run_through_app(app, 10.0)
    assert m.tttr_path is None
    _photons_as_planted(m.tttr.n_photons, 10.0)
    series = m.lifetime_series()
    assert series[0]["name"] == "lifetime distribution"
    assert m.lcurve_data() is not None


# 6. no Qt, no chisurf.gui
def test_port_is_qt_free():
    from test.gui.emtk_port_parity import qt_free

    result = qt_free("flc-2d")
    assert result["ok"], result["output"]


# 7. every control has a tooltip
def test_every_control_has_a_tooltip():
    from test.gui.emtk_port_parity import build_emtk_app, emtk_inventory

    inv = emtk_inventory(build_emtk_app("flc-2d"))
    assert inv["controls_without_tooltip"] == []
    spec = json.loads((GUI / "flc_2d_emtk.view.json").read_text())

    def walk(sections):
        for s in sections:
            if s.get("type") in (
                "value",
                "choice",
                "toggle",
                "table",
                "data_table",
                "custom",
                "info",
                "button_row",
                "panel",
            ):
                assert s.get("description"), s.get("attr") or s.get("title") or s
            for c in s.get("columns", []):
                assert c.get("description"), c
            for b in s.get("buttons", []):
                assert b.get("description"), b
            walk(s.get("sections", []))

    walk(spec["sections"])


# 8. persistence round trip
def test_settings_round_trip():
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()
    m = app.model
    m.dT_ms, m.ddT_ms, m.max_bins = 7.5, 3.25, 64
    m.fit_mode, m.irf_mode, m.log10_reg = "mem", "detect", -2.5
    m.run_1d_mem, m.compute_dynamics, m.mem_mi_type = True, False, 2
    m.sim_k12, m.sim_time_s, m.colormap = 55.0, 12.0, "gray"
    m.folder = "/data/flc"
    state = json.loads(json.dumps(app.export_settings()))  # plain JSON
    other = make_app()
    other.restore_settings(state)
    o = other.model
    assert (o.dT_ms, o.ddT_ms, o.max_bins) == (7.5, 3.25, 64)
    assert (o.fit_mode, o.irf_mode, o.log10_reg) == ("mem", "detect", -2.5)
    assert o.run_1d_mem is True and o.compute_dynamics is False and o.mem_mi_type == 2
    assert (o.sim_k12, o.sim_time_s, o.colormap, o.folder) == (55.0, 12.0, "gray", "/data/flc")
    # unusable entries are ignored, not raised
    other.restore_settings({"dT_ms": "not a number", "max_bins": None, "folder": None})
    assert other.model.dT_ms == 7.5 and other.model.max_bins == 64 and other.model.folder == ""


# guide and help
def test_guide_targets_are_reachable_and_tour_waits_for_outcomes():
    from chisurf.plugins.fcs.flc_2d.gui.app import WINDOW_KEYS, make_app

    app = make_app()
    steps = json.loads((GUI / "guide.json").read_text())["steps"]
    assert len(steps) == 8
    tour = app.tour
    titles = {w["title"] for w in app.windows}
    # every target is a spec field, a toolbar button (Sim, Run), or a window's title
    known = set(app._settings_keys) | titles | {"load_example", "Run", "IRF", "Open"}
    keys = [tour._target_key(s.get("target")) for s in steps if tour._target_key(s.get("target"))]
    assert [k for k in keys if k not in known] == []
    # each step, in turn, finds a rect for its target after the tour brought the window forward
    for i, step in enumerate(steps):
        key = tour._target_key(step.get("target"))
        tour.start(i)
        for _ in range(4):
            app.draw(RecordingPainter(), 0, 0, 1200, 800)
        if key:
            assert app.item_rects.get(key) or app.form.rects.get(key), (i, key)
    tour.stop()
    assert len(WINDOW_KEYS) == len(app.windows) == 8
    # the Sim step waits for the stream to be there, not for the press alone
    sim_step = next(
        i for i, s in enumerate(steps) if tour._target_key(s.get("target")) == "load_example"
    )
    tour.start(sim_step)
    assert tour.awaiting
    app.model.sim_time_s = 1.0
    app.model.load_example()
    assert tour.awaiting
    settle(app)
    assert not tour.awaiting
    # the step texts name controls of this app (no emoji labels)
    text = json.dumps(steps, ensure_ascii=False)
    assert "📈" not in text and "QAction" not in text


def test_help_window_shows_from_the_button():
    from chisurf.plugins.fcs.flc_2d.gui.app import make_app

    app = make_app()

    def draw():
        for _ in range(3):
            painter = RecordingPainter()
            app.draw(painter, 0, 0, 1200, 800)
        return painter

    def press(name):
        draw()
        x, y, w, h = app.item_rects[name]
        app.press(x + w / 2, y + h / 2)
        draw()
        app.release()
        return draw()

    press("help")
    assert app.help_window.open
    assert any("2D-FLCS" in s for s in draw().strings)
    app.help_window.close()
    press("guide")
    assert app.tour.active


def test_optional_mem_restores_real_analysis_completion(short_app):
    """Actual seeded MEM and Gaussian output leave a truthful completed analysis status."""
    model = short_app.model
    assert model._mem1d is not None and "gauss" in model._mem1d
    assert not short_app.job.busy
    assert model.status_text.startswith("tau = ") or model.status_text.startswith(
        "Resolved lifetimes: tau = "
    )
    assert "Building" not in model.status_text


def test_optional_mem_reports_failure_without_losing_completed_analysis(monkeypatch):
    """A caught optional-stage failure preserves the usable main result and names the error."""
    from chisurf.plugins.fcs.flc_2d import api
    from chisurf.plugins.fcs.flc_2d.gui.model import FlcModel

    model = FlcModel()
    model.run_1d_mem = True
    model.status_text = "Resolved lifetimes: tau = 1.00, 3.00 ns"

    def fail_fdc(*args, **kwargs):
        raise RuntimeError("Measured decay unavailable")

    monkeypatch.setattr(api, "one_d_fdc", fail_fdc)
    model.run_optional_mem(api, np.array([], dtype=int), np.array([], dtype=int), 1, 2, 0.004)
    assert model._mem1d is None
    assert model.status_text == (
        "Resolved lifetimes: tau = 1.00, 3.00 ns; 1D-MEM failed: Measured decay unavailable"
    )


def test_disabled_optional_mem_keeps_main_completion():
    """Skipping optional MEM makes no false success claim or progress announcement."""
    from chisurf.plugins.fcs.flc_2d import api
    from chisurf.plugins.fcs.flc_2d.gui.model import FlcModel

    model = FlcModel()
    model.run_1d_mem = False
    model.status_text = "Resolved lifetimes: tau = 1.00, 3.00 ns"
    model.run_optional_mem(api, np.array([], dtype=int), np.array([], dtype=int), 1, 2, 0.004)
    assert model._mem1d is None
    assert model.status_text == "Resolved lifetimes: tau = 1.00, 3.00 ns"
