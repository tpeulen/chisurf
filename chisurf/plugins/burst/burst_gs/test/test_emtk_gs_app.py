"""The native photon-by-photon kinetics app: fit, progress, errors, export, guide, drawing.

The fit runs on the tool's own simulation, whose rates and FRET efficiencies are planted, so the fit is
checked against the simulated truth.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).parent
REPO = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
sys.path.insert(0, str(REPO))
from emtk.testing import PixelPainter, RecordingPainter  # noqa: E402

from chisurf.plugins.burst.burst_gs.gui.app import create_app  # noqa: E402
from test.gui.emtk_port_parity import (  # noqa: E402
    build_emtk_app,
    emtk_inventory,
    opens_in_fresh_process,
)


def _app(simulate=True, **settings):
    app = create_app()
    app.model.use_simulation = simulate
    for key, value in settings.items():
        setattr(app.model, key, value)
    return app


def _draw(app, size=(1200, 800), n=2, painter=RecordingPainter):
    out = None
    for _ in range(n):
        out = painter(*size) if painter is PixelPainter else painter()
        app.draw(out, 0, 0, *size)
    return out


def _settle(app, timeout=120.0):
    end = time.monotonic() + timeout
    while app.controller.running:
        assert time.monotonic() < end, "the fit did not finish"
        time.sleep(0.05)
        _draw(app, n=1)
    _draw(app, n=1)


# 1. the fit recovers the simulated rates and efficiencies; status line and report state them
def test_a_fit_recovers_the_simulated_rates_and_reports_them():
    app = _app()
    try:
        m = app.model
        app.controller.run()
        _settle(app)
        fit = m.analysis.fit
        k12, k21 = fit.rate_matrix[1, 0], fit.rate_matrix[0, 1]
        assert k12 == pytest.approx(m.sim_k_forward, rel=0.15)
        assert k21 == pytest.approx(m.sim_k_backward, rel=0.15)
        assert sorted(np.asarray(fit.efficiencies).ravel()) == pytest.approx(
            sorted([m.sim_e1, m.sim_e2]), abs=0.03
        )
        assert app.controller.status == (
            f"logL = {fit.log_likelihood:,.1f}, k(1→2) = {k12:,.0f} /s, k(2→1) = {k21:,.0f} /s"
        )
        report = m.results_text
        n = m.sim_n_bursts
        assert report.startswith(f"{n} bursts, {n * m.sim_photons_per_burst:,} photons, 2 states")
        assert f"k(1 -> 2) = {k12:12,.1f}" in report and f"k(2 -> 1) = {k21:12,.1f}" in report
        relaxation_us = 1e6 / (k12 + k21)
        assert f"Relaxation time(s): {relaxation_us:.1f} µs" in report
    finally:
        app.close()


# 4. the rates plot names its transitions and shows the simulated truth
def test_the_rates_plot_names_each_transition_and_the_truth(monkeypatch):
    from emtk import implot

    ticks, scatters = [], []
    tik, sca = implot.setup_axis_ticks, implot.plot_scatter
    monkeypatch.setattr(
        implot,
        "setup_axis_ticks",
        lambda axis, values, n_ticks=None, labels=None, *a, **k: (
            ticks.append(labels),
            tik(axis, values, n_ticks, labels, *a, **k),
        )[1],
    )
    monkeypatch.setattr(
        implot,
        "plot_scatter",
        lambda name, x, y, *a, **k: (scatters.append((name, list(y))), sca(name, x, y, *a, **k))[1],
    )
    app = _app()
    try:
        app.controller.run()
        _settle(app)
        labels, rates, truth = app.gs_gui.rate_bars()
        assert labels == ["k(1→2)", "k(2→1)"]
        assert rates == pytest.approx(
            [app.model.analysis.fit.rate_matrix[1, 0], app.model.analysis.fit.rate_matrix[0, 1]]
        )
        ticks.clear(), scatters.clear()
        strings = _draw(app, n=1).strings
        assert labels in ticks and ("simulated", [3000.0, 1000.0]) in scatters
        assert "rate (1/s)" in strings and "Parameter / Time" not in strings
        from emtk import implot_internal as I  # the drawn axis holds the simulated 3000 with room

        seen = {}
        end = implot.end_plot

        def record():
            plot = I.gp.current_plot
            if plot is not None:
                seen[plot.title] = (plot.axes[I.AXIS_Y1].range_min, plot.axes[I.AXIS_Y1].range_max)
            return end()

        monkeypatch.setattr(implot, "end_plot", record)
        _draw(app, n=2)
        assert seen["Fitted rates"][1] > 1.05 * 3000.0
    finally:
        app.close()


# 2. actions, progress and errors
def test_progress_is_shown_and_frames_requested_while_fitting(monkeypatch):
    import threading

    from chisurf.plugins.burst.burst_gs.gui import view_model

    gate = threading.Event()
    original = view_model.BurstGsViewModel.compute

    def compute(self, progress=None):
        progress(0.4, "Optimising rates…")
        assert gate.wait(10)
        return original(self, progress=progress)

    monkeypatch.setattr(view_model.BurstGsViewModel, "compute", compute)
    app = _app()
    try:
        app.controller.run()
        end = time.monotonic() + 30
        while app.controller.progress_text != "Optimising rates…":
            assert time.monotonic() < end
            time.sleep(0.02)
        strings = _draw(app).strings
        assert "Optimising rates…" in strings
        assert app.next_frame_in() is not None
        app.controller.stop()
        gate.set()
        _settle(app)
        assert app.controller.status == "Kinetics fit cancelled."
    finally:
        gate.set()
        app.close()


def test_errors_and_the_no_result_case(monkeypatch):
    app = _app(simulate=False)
    try:
        app.controller.run()
        assert (
            app.controller.status
            == "Pick a burst run in the Input section, or tick Use Simulation Mode."
        )
        app.controller.browse("export")
        assert app.controller.status == "Run a fit first." and app.controller.dialog is None
        from chisurf.plugins.burst.burst_gs.gui import view_model

        app.model.use_simulation = True
        monkeypatch.setattr(
            view_model.BurstGsViewModel, "compute", lambda self, progress=None: False
        )
        app.controller.run()
        _settle(app)
        assert app.controller.status == "The fit did not produce a result — see the report."
        monkeypatch.setattr(
            view_model.BurstGsViewModel,
            "compute",
            lambda self, progress=None: (_ for _ in ()).throw(ValueError("singular Hessian")),
        )
        app.controller.run()
        _settle(app)
        assert app.controller.status == "The fit failed: singular Hessian"
        assert "The fit failed: singular Hessian" in " ".join(_draw(app).strings)
    finally:
        app.close()


def test_export_after_a_fit_suggests_a_name_beside_the_measurement(tmp_path):
    app = _app()
    try:
        # A run of the measurement's container (the workspace's address); the fit is simulated.
        (tmp_path / "m000.pto").write_bytes(b"")  # the container exists, as in a session
        app.model.bur_files = [str(tmp_path / "m000.pto" / "runBursts#1")]
        app.controller.run()
        _settle(app)
        app.controller.browse("export")
        assert app.controller.dialog.title == "Export photon-by-photon kinetics"
        assert app.controller.dialog.filename == "m000.gs.csv"
        out = tmp_path / "m000.gs.csv"
        app.controller.dialog.draw = lambda: [str(out)]
        end = time.monotonic() + 30
        while app.controller.dialog is not None:
            assert time.monotonic() < end
            _draw(app, n=1)
        assert out.exists() and out.read_text().strip()
        assert app.controller.status == f"Wrote {out}"
    finally:
        app.close()


def test_the_burst_run_comes_from_the_workspace_not_a_drop(tmp_path):
    """The input is a workspace burst run (the shell's drop is the one entry point), so the window has
    no drop hook."""
    from chisurf.plugins.burst.burst_gs.gui.app import receive_bursts

    stray = tmp_path / "notes.txt"
    stray.write_text("x")
    app = _app(simulate=False)
    try:
        assert not hasattr(app, "on_paths_dropped") and not hasattr(app, "files_dropped")
        with pytest.raises(ValueError, match="not a burst run"):
            receive_bursts(app, {"folder": str(stray), "datasets": ["x"]})
    finally:
        app.close()


# 3. every guide target is drawn
def test_every_guide_target_is_drawn():
    app = _app()
    try:
        app.controller.run()
        _settle(app)
        keys = {app.gs_gui.tour._target_key(s.get("target")) for s in app.gs_gui.tour.steps} - {""}
        drawn = set(app.item_rects) | set(
            app.gs_gui.form_state.rects
        )  # buttons, and the spec's fields
        assert keys and keys <= drawn, keys - drawn
    finally:
        app.close()


# 5. the guide's action steps wait for the real control and a press releases them
def test_the_simulate_and_fit_steps_wait_for_their_controls():
    app = _app(simulate=False)
    size = (800, 600)
    try:
        _draw(app, size, painter=PixelPainter)

        def press(key):
            x, y, w, h = app.item_rects[key]
            app.pointer_move(x + w / 2, y + h / 2)
            _draw(
                app, size, n=2, painter=PixelPainter
            )  # a frame between the tour's overlay going and the press, as a host has
            app.press(x + 8, y + h / 2)
            _draw(app, size, n=1, painter=PixelPainter)
            app.release()
            _draw(app, size, n=1, painter=PixelPainter)

        steps = app.gs_gui.tour.steps
        simulate = next(
            i for i, st in enumerate(steps) if st.get("target", {}).get("attr") == "use_simulation"
        )
        app.gs_gui.tour.start(simulate)
        assert app.gs_gui.tour.awaiting
        press("use_simulation")
        assert app.model.use_simulation and not app.gs_gui.tour.awaiting
        fit = next(i for i, st in enumerate(steps) if st.get("target", {}).get("action") == "Fit")
        app.gs_gui.tour.start(fit)
        assert app.gs_gui.tour.awaiting
        press("Fit")
        assert not app.gs_gui.tour.awaiting and (
            app.controller.running or app.model.analysis is not None
        )
        _settle(app)
    finally:
        app.close()


# 4. draws, empty and populated, at both sizes
@pytest.mark.parametrize("size", [(1200, 800), (800, 600)])
def test_draws_empty_and_populated(size):
    app = _app()
    try:
        assert "Use Simulation Mode" in _draw(app, size).strings
        app.controller.run()
        _settle(app)
        strings = _draw(app, size).strings
        assert (
            "Fitted rates" in strings and "1 → 2" in strings and "Transition" in strings
        )  # the spec's rates table
    finally:
        app.close()


# 6/7. clean start, tooltips
def test_the_window_opens_in_a_fresh_process():
    result = opens_in_fresh_process("burst_gs")
    assert result["ok"], result["output"]


def test_every_control_has_a_tooltip():
    app = build_emtk_app("burst_gs")
    try:
        assert emtk_inventory(app)["controls_without_tooltip"] == []
    finally:
        app.close()
