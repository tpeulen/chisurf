"""Tests for TTTR simulation, correlation, and FCS fitting agent tools."""

from __future__ import annotations

import pathlib

import pytest

from chisurf.core.agent.context import AgentContext
from chisurf.core.agent.tools.data import simulate_tttr_and_correlate
from chisurf.core.agent.tools.decay import plot_fit
from chisurf.core.agent.tools.fitting import create_fit, resolve_model_name, run_fit


def test_resolve_model_name_fcs_aliases():
    """Common model aliases like 'fcs' or 'diffusion' resolve to the canonical FCS model."""
    canonical = "FCS (general: diffusion + bunching/anticorr)"
    for alias in ("fcs", "fcs diffusion", "diffusion", "gauss", "fcs general"):
        assert resolve_model_name(alias) == canonical


def test_simulate_tttr_correlate_and_fit_end_to_end(tmp_path, monkeypatch):
    """The agent can simulate TTTR data, correlate it into an FCS curve, fit it, and plot it."""
    monkeypatch.chdir(tmp_path)
    ctx = AgentContext(working_directory=str(tmp_path))

    # 1. Simulate & correlate
    sim_result = simulate_tttr_and_correlate(
        ctx,
        diffusion_coefficients=[50.0],
        lifetimes=[3.5],
        n_photons=100_000,
        dataset_name="sim_test",
        seed=123,
    )
    assert sim_result["ok"] is True
    assert sim_result["n_photons"] > 0
    assert sim_result["n_points"] > 0
    assert (tmp_path / "sim_test.csv").exists()

    # 2. Create fit with alias 'fcs'
    fit_result = create_fit(ctx, model_name="fcs")
    assert fit_result["ok"] is True
    assert len(fit_result["fits"]) == 1
    assert "FCS" in fit_result["fits"][0]["model"]

    # 3. Run fit
    run_result = run_fit(ctx)
    assert run_result["ok"] is True
    assert len(run_result["results"]) == 1
    assert "chi2r" in run_result["results"][0]

    # The number that was simulated comes back, in its unit (the lag was written in s, not ms).
    fit = ctx.fits[-1]
    values = {p.name: p.value for p in getattr(fit, "selected_fit", fit).model.parameters_all}
    assert values["D"] == pytest.approx(50.0, rel=0.3), values

    # 4. Plot fit
    plot_path = tmp_path / "test_fit.png"
    plot_result = plot_fit(ctx, path=str(plot_path))
    assert plot_result["ok"] is True
    assert plot_path.exists()
    assert plot_path.stat().st_size > 0
