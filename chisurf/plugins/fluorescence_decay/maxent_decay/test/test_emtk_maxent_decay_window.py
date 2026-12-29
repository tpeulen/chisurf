"""The MaxEnt MEM window, every control operated with real input events.

Hermetic through ``conftest.py`` (HOME, chisurf/MMFDB folders in a temp folder); the last test proves the
user's real ``~/.chisurf`` is untouched. The window is fed a stub live fit whose answer is planted: a decay of
0.6 x 1.1 ns + 0.4 x 3.6 ns reconvolved with a Gaussian IRF (sigma 0.12 ns) over 256 channels of 0.0323 ns.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from chisurf.plugins.emtk_hermetic import assert_untouched, snapshot
from chisurf.plugins.emtk_layout import action_caption, help_close_caption
from chisurf.plugins.emtk_test_input import SIZE, SMALL, Driver
from chisurf.plugins.fluorescence_decay.maxent_decay.gui.app import make_app
from chisurf.plugins.fluorescence_decay.maxent_decay.gui.model import MEMModel, execute_job
from chisurf.plugins.fluorescence_decay.maxent_decay.test.test_solver_contract import _problem

PLUGIN = Path(__file__).parent.parent


REAL_BEFORE = snapshot()


def stub_fit():
    y, lamp, dt, t = _problem(n=256)
    data = SimpleNamespace(x=t, y=y, name="two_lifetimes.dat", dx=np.array([dt]))
    irf = SimpleNamespace(x=t, y=lamp, name="IRF.dat")
    return SimpleNamespace(
        name="Fit 1",
        data=data,
        xmin=20,
        xmax=255,
        model=SimpleNamespace(
            convolve=SimpleNamespace(
                irf=irf, unnormalized_irf=irf, timeshift=0.0, lamp_background=0.0
            ),
            generic=SimpleNamespace(background=5.0, scatter=0.0),
        ),
    )


class UI(Driver):
    def settle(self, timeout=120.0):
        end = time.monotonic() + timeout
        self.draw(1)
        while self.app.jobs.process is not None and time.monotonic() < end:
            time.sleep(0.02)
            self.draw(1)
        self.draw(3)
        assert self.app.jobs.process is None
        return self.app.model


@pytest.fixture
def ui():
    app = make_app()
    driver = UI(app)
    driver.draw()
    yield driver
    app.close()


@pytest.fixture
def fitted(ui):
    m = ui.app.model
    m.load_fit(stub_fit())
    m.settings.tau_bins = 32
    m.settings.tau_max = 8.0
    ui.draw(3)
    return ui


def run(ui):
    ui.click_text("Run MEM")
    return ui.settle()


def field(ui, panel, name):
    ui.draw()
    return ui.app.forms[panel].rects[name]


def reveal(ui, label, steps=-4.0):
    """Scroll the controls window with the wheel until the text *label* is drawn."""
    for _ in range(12):
        hits = [t[:4] for t in ui.draw().texts if t[5] == label]
        if hits and 40 < hits[-1][1] < ui.size[1] - 16:
            return
        ui.wheel(120, 400, steps)
    raise AssertionError(f"{label!r} never scrolled into view")


def open_more(ui):
    """Open the collapsed L-curve section (once), scrolling it into view."""
    if "lcurve" not in ui.app.plot_info.get("opened", ()):
        reveal(ui, "> L-curve span")
        ui.click_text("> L-curve span")
        ui.app.plot_info.setdefault("opened", set()).add("lcurve")
    ui.draw(2)


def scroll_to(ui, panel, name):
    for _ in range(12):
        ui.draw(2)
        rect = ui.app.forms[panel].rects.get(name)
        if rect and 0 < rect[1] < ui.size[1] - 30:
            return
        ui.wheel(120, 400, -3.0)


def type_into_field(ui, panel, name, text):
    for _ in range(12):
        ui.draw(2)
        rect = ui.app.forms[panel].rects.get(name)
        if rect and 0 < rect[1] < ui.size[1] - 30:
            break
        ui.wheel(120, 400, -3.0)
    ui.type_into(ui.app.forms[panel].rects[name], text)


def type_value(ui, panel, name, text):
    if panel == "lcurve":
        open_more(ui)
    type_into_field(ui, panel, name, text)
    return ui.app.model


def write_decay(path, t, y):
    np.savetxt(path, np.column_stack((t, y)))
    return str(path)


# ───────────────────────────── numbers: the planted decay ───────────────────────────── #


DT = 0.0323  # the stub's channel width (ns)
IRF_SIGMA = 0.12  # the stub's Gaussian IRF (ns)


def test_refreshing_from_a_live_fit_takes_its_range_background_and_irf_width():
    """Background, shift, IRF background and range come from the fit; tau_min is the IRF's HWHM, the period
    the time window."""
    m = MEMModel()
    m.load_fit(stub_fit())
    hwhm = np.sqrt(2.0 * np.log(2.0)) * IRF_SIGMA  # of the planted Gaussian
    assert m.settings.tau_min == pytest.approx(hwhm, abs=DT)  # measured on the channel grid
    assert m.settings.period == pytest.approx(round(255 * DT, 2))  # 256 channels span 255 widths
    assert m.settings.background == 5.0 and m.settings.timeshift == 0.0
    assert (m.settings.irf_background or 0.0) == 0.0
    assert m.fitrange == (20, 255)
    assert "two_lifetimes.dat" in m.source and "IRF.dat" in m.irf_source


def test_the_mem_run_recovers_the_planted_lifetimes():
    m = MEMModel()
    m.load_fit(stub_fit())
    m.settings.tau_bins, m.settings.tau_max = 32, 8.0
    result = m.run()
    tau, p = np.asarray(result["tau"]), np.asarray(result["p"])
    step = tau[1] - tau[0]
    np.testing.assert_allclose(tau, np.linspace(m.settings.tau_min, 8.0, 32))
    assert 0.8 < float(result["chisq"]) < 1.2  # Poisson noise: chi2r near one
    short, long_ = tau < 2.3, tau > 2.3
    assert abs(tau[np.argmax(p * short)] - 1.1) <= step
    assert abs(tau[np.argmax(p * long_)] - 3.6) <= step
    assert p[short].sum() / p.sum() == pytest.approx(
        0.6, abs=0.05
    )  # the planted amplitudes 0.6 / 0.4


def test_the_lcurve_sweeps_nu_around_the_setting_and_trades_fit_for_norm():
    m = MEMModel()
    m.load_fit(stub_fit())
    m.settings.tau_bins, m.settings.tau_max = 16, 8.0
    curve = execute_job({"kind": "lcurve", "snapshot": m.snapshot()})
    center = np.log10(m.settings.nu)
    np.testing.assert_allclose(
        curve["log10_nu"], np.linspace(center - m.lcurve_left, center + m.lcurve_right, 16)
    )
    # more regularisation: chi2 never improves, the solution norm never grows
    assert np.all(np.diff(curve["chi2r"]) >= -1e-9 * curve["chi2r"][0])
    assert np.all(np.diff(curve["sol_norm"]) <= 1e-9 * curve["sol_norm"][0])


# ───────────────────────────────────── data input ───────────────────────────────────── #


def test_an_empty_window_asks_for_data_and_greys_the_actions(ui):
    strings = [t[5] for t in ui.draw().texts]
    assert "Select a decay or use a live fit." in strings
    m = ui.app.model
    ui.click_text("Run MEM")
    assert ui.app.jobs.process is None and m.result is None
    ui.click_text(action_caption("save"))
    assert ui.app.dialog is None


def test_the_decay_and_irf_picked_in_the_workspace_then_run(ui):
    from test.gui.curve_workspace import add_curve, pick

    y, lamp, dt, t = _problem(n=128)
    decay = add_curve(t, y, name="decay.dat")
    irf = add_curve(t, lamp, name="irf.dat")
    ui.draw()
    assert ui.drawn("decay.dat") and ui.drawn("irf.dat")
    pick(ui.app.inputs["decays"], decay, irf)  # the second one picked is the IRF
    m = ui.app.model
    assert m.source == "decay.dat" and len(m.decay) == 128 and m.dt == pytest.approx(dt)
    assert m.irf_source == "irf.dat" and m.irf is not None
    assert ui.app.source_uid == str(decay.unique_identifier)
    m.settings.tau_bins = 16
    m.settings.tau_max = 8.0
    m = run(ui)
    assert m.result is not None and np.isfinite(m.result["p"]).all()
    ui.click_text("Clear IRF")
    assert m.irf is None and m.result is None


def test_the_window_says_when_a_pulse_stands_for_the_response(ui):
    """Without a response the tool still runs, and says what it assumes."""

    def said():
        return any("No response is loaded" in str(text[5]) for text in ui.draw().texts)

    y, lamp, dt, t = _problem(n=64)
    ui.app.model.set_data(t, y, "sample")
    assert said() and ui.app.model.lamp()[0] == 1.0
    ui.app.model.select_irf(SimpleNamespace(x=t, y=lamp, name="prompt"))
    assert not said()
    ui.click_text("Clear IRF")
    assert said()


def test_a_curve_named_irf_is_the_response_whatever_the_order(ui):
    from test.gui.curve_workspace import add_curve, pick

    y, lamp, dt, t = _problem(n=64)
    irf = add_curve(t, lamp, name="prompt")
    decay = add_curve(t, y, name="sample")
    pick(ui.app.inputs["decays"], irf, decay)
    m = ui.app.model
    assert m.source == "sample" and m.irf_source == "prompt"


def test_only_decays_are_offered_and_a_file_that_is_not_one_is_reported(ui, tmp_path):
    from chisurf.plugins.fluorescence_decay.maxent_decay.gui.app import receive_decays
    from test.gui.curve_workspace import add_curve

    t = np.arange(10) * 0.1
    add_curve(t, t, name="a correlation", kind="correlation")
    assert not ui.app.inputs["decays"].workspace_input_rows()
    (tmp_path / "bad.dat").write_text("just text\n")
    receive_decays(ui.app, {"decays": [str(tmp_path / "bad.dat")]})
    assert ui.app.model.decay is None and ui.app.model.status.startswith("Error:")
    assert any(ui.app.model.status[:30] in t[5] for t in ui.draw().texts)


def test_a_prior_and_a_donor_spectrum_come_from_the_workspace(ui):
    from test.gui.curve_workspace import add_curve, pick

    grid = np.linspace(0.1, 10.0, 32)
    prior = add_curve(grid, np.exp(-grid), name="prior", kind="histogram")
    pick(ui.app.inputs["prior"], prior)
    m = ui.app.model
    x, values = m.priors[m.settings.mode]
    assert np.allclose(x, grid) and values[0] == pytest.approx(np.exp(-0.1))
    donor = add_curve([4.0, 1.0], [0.6, 0.4], name="donor only", kind="histogram")
    pick(ui.app.inputs["donor"], donor)
    assert list(m.donor) == [0.6, 4.0, 0.4, 1.0]  # amplitude/lifetime pairs


def test_refresh_lists_the_live_fits_and_fit_takes_one(ui, monkeypatch):
    import chisurf

    fit = stub_fit()
    monkeypatch.setattr(chisurf, "fits", [fit])
    m = ui.app.model
    assert not ui.drawn("Fit")
    ui.click_text("Refresh")
    assert ui.drawn("Fit") and not ui.drawn("Use as decay")
    ui.click_text("Fit")
    assert m.source == "two_lifetimes.dat" and m.fit is fit and m.settings.background == 5.0


# ───────────────────────────────────── settings forms ───────────────────────────────────── #


@pytest.mark.parametrize(
    "panel,name,typed,expected",
    [
        ("mode", "nu", "0.01", 0.01),
        ("mode", "nu", "5", 1.0),
        ("mode", "max_iter", "50", 50),
        ("lifetime", "tau_min", "0.2", 0.2),
        ("lifetime", "tau_max", "7", 7.0),
        ("lifetime", "tau_bins", "24", 24),
        ("lifetime", "tau_bins", "1", 2),
        ("instrument", "timeshift", "0.5", 0.5),
        ("instrument", "timeshift", "500", 100.0),
        ("instrument", "background", "3.5", 3.5),
        ("instrument", "irf_background", "0.2", 0.2),
        ("instrument", "lamp_scatter", "0.01", 0.01),
        ("lcurve", "lcurve_left", "1.5", 1.5),
        ("lcurve", "lcurve_right", "9", 6.0),
    ],
)
def test_each_setting_takes_typed_values_clamped_to_its_range(ui, panel, name, typed, expected):
    m = type_value(ui, panel, name, typed)
    value = getattr(m.settings, name) if hasattr(m.settings, name) else getattr(m, name)
    assert value == pytest.approx(expected)


@pytest.mark.parametrize(
    "panel,name,step",
    [
        ("mode", "nu", 1e-3),
        ("lifetime", "tau_bins", 1),
        ("instrument", "background", 1.0),
        ("lcurve", "lcurve_left", 0.5),
    ],
)
def test_the_arrows_step_each_kind_of_field(ui, panel, name, step):
    m = ui.app.model
    holder = m.settings if hasattr(m.settings, name) else m
    if panel == "lcurve":
        open_more(ui)
    setattr(holder, name, getattr(holder, name) + 10 * step)  # away from the lower limit
    ui.draw(2)
    scroll_to(ui, panel, f"{name}.stepper")
    ui.click(field(ui, panel, f"{name}.stepper"), fy=0.25)
    after_up = getattr(holder, name)
    ui.click(field(ui, panel, f"{name}.stepper"), fy=0.75)
    ui.click(field(ui, panel, f"{name}.stepper"), fy=0.75)
    assert after_up - getattr(holder, name) == pytest.approx(2 * step, rel=1e-3)


def test_the_mode_choice_switches_the_grid_panel_and_resets_results(fitted):
    ui = fitted
    run(ui)
    assert (
        ui.app.model.result is not None
        and ui.drawn("Lifetime grid")
        and not ui.drawn("Distance grid")
    )
    ui.click(field(ui, "mode", "mode"))
    ui.click_text("FRET")
    m = ui.app.model
    assert m.settings.mode == "fret" and m.result is None
    assert ui.drawn("Distance grid") and not ui.drawn("Lifetime grid")
    ui.click(field(ui, "mode", "mode"))
    ui.click_text("Lifetime")
    assert m.settings.mode == "lifetime"


def test_the_fret_fields_and_the_donor_gate(fitted, tmp_path):
    ui = fitted
    ui.click(field(ui, "mode", "mode"))
    ui.click_text("FRET")
    m = ui.app.model
    for name, typed, expected in (
        ("tau0", "3.5", 3.5),
        ("R0", "60", 60.0),
        ("r_min_frac", "0.2", 0.2),
        ("r_max_frac", "2.5", 2.5),
        ("r_bins", "12", 12),
        ("x_donly", "0.1", 0.1),
    ):
        type_value(ui, "fret", name, typed)
        assert getattr(m.settings, name) == pytest.approx(expected), name
    ui.click_text("Run MEM")
    assert ui.app.jobs.process is None  # greyed: FRET needs a donor spectrum
    assert any("required in FRET mode" in t[5] for t in ui.draw().texts)
    from test.gui.curve_workspace import add_curve, pick

    pick(ui.app.inputs["donor"], add_curve([4.1], [1.0], name="donor only", kind="histogram"))
    assert m.donor is not None and "1 components" in " ".join(t[5] for t in ui.draw().texts)
    ui.click_text("Fix donor-only fraction")
    assert m.fix_x_donly is True
    m.settings.r_bins = 8
    reveal(ui, "Run MEM", steps=4.0)  # the Input sections made the panel taller: scroll back up
    m = run(ui)
    assert m.result is not None, m.status
    assert "R" in m.result and len(m.result["p"]) == 8


def test_the_period_field_is_greyed_until_periodic_convolution_is_ticked(ui):
    m = ui.app.model
    assert not ui.app.mform.enabled("period")
    ui.click_text("Periodic convolution")
    assert m.use_periodic is True and ui.app.mform.enabled("period")
    type_value(ui, "period", "period", "12.5")
    assert m.settings.period == 12.5
    ui.click_text("Periodic convolution")
    assert m.use_periodic is False


@pytest.mark.parametrize(
    "label,attr",
    [
        ("Fit time shift and backgrounds", "optimize_nuisance"),
        ("Fix time shift", "fix_timeshift"),
        ("Fix background", "fix_background"),
        ("Fix IRF background", "fix_irf_background"),
    ],
)
def test_every_switch_is_clicked(ui, label, attr):
    m = ui.app.model
    holder = m.settings if hasattr(m.settings, attr) else m
    before = bool(getattr(holder, attr))
    reveal(ui, label)
    ui.click_text(label)
    assert bool(getattr(holder, attr)) is (not before)
    ui.click_text(label)
    assert bool(getattr(holder, attr)) is before


def test_fixed_nuisance_values_reach_the_solver(fitted):
    ui = fitted
    m = ui.app.model
    type_value(ui, "instrument", "timeshift", "0.37")
    type_value(ui, "instrument", "background", "7.5")
    type_value(ui, "instrument", "irf_background", "0.1")
    ui.click_text("Fit time shift and backgrounds")
    for label in ("Fix time shift", "Fix background", "Fix IRF background"):
        ui.click_text(label)
    m = run(ui)
    assert m.result["timeshift"] == pytest.approx(0.37) and m.result["background"] == pytest.approx(
        7.5
    )
    assert m.result["irf_background"] == pytest.approx(0.1)


# ───────────────────────────────────── run, plots, jobs ───────────────────────────────────── #


def test_run_gives_the_solver_result_and_draws_all_four_plots(fitted):
    ui = fitted
    m = run(ui)
    # The status names the fit quality (the guide's figure caption quotes it); before 2026-10-11 it read
    # only "run completed." and chi2 was nowhere in the window.
    assert m.result is not None and m.status.startswith("MEM done: χ² = ")
    assert f"{m.result['chisq']:.4g}" in m.status
    reference = MEMModel()
    reference.load_fit(stub_fit())
    reference.settings.tau_bins, reference.settings.tau_max = 32, 8.0
    np.testing.assert_allclose(m.result["p"], reference.run()["p"], rtol=1e-6)
    strings = [t[5] for t in ui.draw().texts]
    for label in (
        "Time (ns)",
        "Counts",
        "Observed",
        "IRF scaled",
        "MEM fit",
        "Lifetime (ns)",
        "Amplitude",
        "MEM",
        "w.res.",
        "Chi-square",
        "Solution norm",
    ):
        assert label in strings or any(label in s for s in strings), label
    assert "Lifetime grid" in strings


def test_run_is_cancelled_by_the_cancel_button(fitted):
    ui = fitted
    ui.app.model.settings.tau_bins = 400
    ui.app.model.settings.max_iter = 100000
    ui.app.model.settings.tol = 1e-12
    ui.click_text("Run MEM")
    assert ui.app.jobs.process is not None
    ui.click_text("Cancel job")
    ui.settle()
    assert (
        ui.app.model.result is None
        and "cancelled" in ui.app.model.status
        or "failed" in ui.app.model.status
    )


def test_the_lcurve_button_sweeps_and_sets_nu_and_a_click_on_a_point_picks_its_nu(fitted):
    ui = fitted
    ui.click_name("lcurve")
    m = ui.settle()
    assert m.lcurve is not None and len(m.lcurve["log10_nu"]) == 16
    # The corner the sweep wrote into nu is said and drawn; the worker's JSON progress records are
    # not shown as text (they printed as '{"done": 16, "total": 16}' under the status).
    assert "L-curve corner at ν = " in m.status  # the field is called ν, not nu
    strings = [t[5] for t in ui.draw(3).texts]
    assert "Corner" in strings
    assert not any(text.startswith('{"done"') for text in strings)
    assert not any(line.startswith('{"done"') for line in ui.app.jobs.output)
    points = ui.app.plot_info["lcurve"]
    index = 3
    ui.click((points[index][0] - 3, points[index][1] - 3, 6, 6))
    assert m.settings.nu == pytest.approx(10.0 ** m.lcurve["log10_nu"][index], rel=1e-6)
    assert m.status.startswith("ν = ") and "from the L-curve" in m.status
    drawn = [t[5] for t in ui.draw(2).texts]  # nowhere is it called nu: the field says ν
    assert "ν values" in drawn and not any(re.search(r"\bnu\b", text) for text in drawn)


def test_dragging_the_fit_range_box_in_the_decay_plot_changes_the_range(fitted):
    ui = fitted
    ui.draw(3)
    m = ui.app.model
    info = ui.app.plot_info["decay"]
    before = tuple(m.fitrange)
    (x, y) = info["left"]
    ui.drag((x, y), (x + 60, y))
    assert m.fitrange[0] > before[0] and m.fitrange[1] == before[1]


def test_the_wheel_zooms_the_decay_plot(fitted):
    ui = fitted
    ui.draw(3)
    (px, py), (sx, sy) = ui.app.plot_info["decay"]["pos"], ui.app.plot_info["decay"]["size"]
    before = [t[5] for t in ui.draw().texts]
    ui.wheel(px + sx * 0.5, py + sy * 0.5, -3.0)
    assert [t[5] for t in ui.draw().texts] != before


def test_save_writes_the_result_folder_with_its_errors(fitted, tmp_path):
    ui = fitted
    run(ui)
    ui.app.last_dir = str(tmp_path)
    out = tmp_path / "result"
    out.mkdir()
    ui.click_text(action_caption("save"))
    assert ui.app.dialog is not None
    ui.click_text("result")
    ui.click_text("Choose")
    assert {p.name for p in out.iterdir()} == {
        "distribution.txt",
        "decay_fit.txt",
        "irf.txt",
        "wres.txt",
        "meta.json",
    }
    m = ui.app.model
    saved = np.loadtxt(out / "distribution.txt")
    np.testing.assert_allclose(saved[:, 1:], np.column_stack((m.result["p"], m.result["p_sd"])))
    assert (
        json.loads((out / "meta.json").read_text(encoding="utf-8"))["derived"]
        == (m.result["derived"])
    )


def test_a_run_shows_the_errors_of_mean_and_width_and_what_they_hold(fitted):
    """The table names the numbers to report; the note says what their errors leave out."""
    ui = fitted
    run(ui)
    reveal(ui, "Width (standard deviation)")
    texts = " ".join(t[5] for t in ui.draw(2).texts)
    m = ui.app.model
    assert m.result_rows[0]["quantity"] == "Mean lifetime"
    assert m.result_rows[0]["value"] in texts
    assert "one standard deviation from the photon noise" in " ".join(m.result_notes)
    m.result["chisq"] = 11.0
    assert "does not describe the decay" in m.result_notes[0]


# ───────────────────────────────────── json, help, guide ───────────────────────────────────── #


def test_the_json_editor_applies_valid_preferences_and_reports_invalid_ones(ui):
    m = ui.app.model
    ui.click_text("JSON")
    assert ui.app.edit_settings
    data = json.loads(ui.app.settings_text)
    data["settings"]["tau_max"] = 11.0
    ui.app.settings_text = json.dumps(data)
    ui.click_text("Apply settings")
    assert m.settings.tau_max == 11.0 and not ui.app.edit_settings
    ui.click_text("JSON")
    ui.app.settings_text = "{broken"
    ui.click_text("Apply settings")
    assert m.status.startswith("Error:") and m.settings.tau_max == 11.0
    ui.click_text("JSON")
    ui.click_text("Close settings")
    assert not ui.app.edit_settings


def test_help_opens_with_live_links_and_closes(ui):
    ui.click_text(action_caption("help"))
    assert ui.app.help_window.open
    ui.click_text(help_close_caption())
    assert not ui.app.help_window.open
    import re

    repo = next(p for p in PLUGIN.parents if (p / "pyproject.toml").exists())
    links = re.findall(r"\]\((docs/[^)#]+)", (PLUGIN / "gui" / "help.md").read_text())
    assert links and all((repo / link).is_file() for link in links)


def test_the_tour_waits_for_the_example_refresh_run_and_lcurve(fitted, monkeypatch):
    import chisurf

    monkeypatch.setattr(chisurf, "fits", [stub_fit()])
    monkeypatch.setattr(chisurf, "imported_datasets", [])
    ui = fitted
    ui.click_text(action_caption("guide"))
    tour = ui.app.tour
    assert tour.active
    ui.click_text("Next ►")
    assert tour.step_idx == 1 and tour.awaiting
    ui.click_text("Next ►")
    assert tour.step_idx == 1
    ui.click_name("load_example")
    ui.settle()
    assert not tour.awaiting
    ui.click_text("Next ►")
    assert tour.step_idx == 2 and not tour.awaiting  # the user's own data: nothing to wait for
    from test.gui.curve_workspace import add_curve, pick

    y, lamp, dt, t = _problem(n=64)
    pick(ui.app.inputs["decays"], add_curve(t, y, name="sample"), add_curve(t, lamp, name="irf"))
    ui.click_text("Next ►")
    assert tour.step_idx == 3 and tour.awaiting
    ui.click_text("Run MEM")
    ui.settle()
    assert not tour.awaiting
    ui.click_text("Next ►")
    assert tour.step_idx == 4 and tour.awaiting
    ui.click_name("lcurve")
    ui.settle()
    assert not tour.awaiting
    ui.click_text("Next ►")
    ui.click_text("Close Tour")
    assert not tour.active


def test_every_tour_target_is_drawn(fitted):
    ui = fitted
    run(ui)  # the last step points at the table of a result
    for index, step in enumerate(ui.app.tour.steps):
        key = ui.app.tour._target_key(step.get("target"))
        if not key:
            continue
        ui.app.tour.start(index)
        ui.draw(3)
        assert ui.app.tour.get_target_rect(key), key
        ui.app.tour.stop()


# ───────────────────────────── settings, sizes, tooltips, hygiene ─────────────────────────────  #


def test_settings_round_trip(ui):
    m = ui.app.model
    m.settings.tau_max = 9.0
    m.settings.nu = 0.02
    m.use_periodic = True
    ui.app.last_dir = "/somewhere"
    saved = json.loads(json.dumps(ui.app.export_settings()))
    other = make_app()
    other.restore_settings(saved)
    assert other.model.settings.tau_max == 9.0 and other.model.settings.nu == 0.02
    assert other.model.use_periodic is True and other.last_dir == "/somewhere"
    other.close()


@pytest.mark.parametrize("size", [SIZE, SMALL, (500, 500)])
def test_the_window_draws_empty_and_populated_at_every_size(fitted, size):
    ui = fitted
    ui.resize(size)
    run(ui)
    ui.resize(size)
    ui.app.model.lcurve = execute_job({"kind": "lcurve", "snapshot": ui.app.model.snapshot()})
    ui.draw(3)


def test_no_text_runs_past_the_window_edge_in_the_small_window(fitted):
    ui = fitted
    ui.resize(SMALL)
    for x, y, w, h, align, string, *_ in ui.draw(3).texts:
        assert x + w <= SMALL[0] + 1, (x, w, string)


def test_every_control_has_a_tooltip(fitted):
    from test.gui.emtk_port_parity import emtk_inventory

    missing = set(emtk_inventory(fitted.app, SIZE)["controls_without_tooltip"])
    fitted.app.model.settings.mode = "fret"
    missing |= set(emtk_inventory(fitted.app, SIZE)["controls_without_tooltip"])
    assert not missing, sorted(missing)


def test_every_spec_field_exists_on_the_form_object_and_is_described():
    form = __import__(
        "chisurf.plugins.fluorescence_decay.maxent_decay.gui.model", fromlist=["x"]
    ).MEMForm(MEMModel())
    spec = json.loads((PLUGIN / "gui" / "maxent.view.json").read_text())["panels"]

    def walk(sections):
        for s in sections:
            if s.get("type") in ("value", "toggle", "choice"):
                assert hasattr(form, s["attr"]), s["attr"]
                assert s.get("description"), s["attr"]
            if s.get("type") == "panel":
                assert s.get("description"), s.get("title")
            walk(s.get("sections", []))

    for panel in spec.values():
        walk(panel["sections"])


def test_the_window_opens_in_a_fresh_process():
    from test.gui.emtk_port_parity import opens_in_fresh_process

    result = opens_in_fresh_process("maxent_decay")
    assert result["ok"], result["output"]


def test_zzz_the_real_chisurf_folder_was_not_touched():
    assert_untouched(REAL_BEFORE)
