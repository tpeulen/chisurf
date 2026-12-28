"""Correlation of species and foci: gates, lifetime filters, two foci, the window and the command.

Simulated molecules (:mod:`test.pipelines.simulated`) with known diffusion coefficient and number.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("IMP.bff")
pytest.importorskip("tttrlib")

import tttrlib
from click.testing import CliRunner

from chisurf.core.data import DataCurve
from chisurf.core.experiments.globalfit import GlobalFitSetup
from chisurf.core.fluorescence.fcs.filtered import calc_ffcs_filters
from chisurf.plugins.fcs.fcs_correlator.cli import cli
from test.pipelines import simulated
from test.pipelines.program import Program
from test.pipelines.simulated import Focus
from test.pipelines.test_one_photon_file import FCS_MODEL, _correlated, _reader


class Fast(Focus):
    diffusion, molecules, lifetime, rate = 150.0, 0.6, 1.0, 60e3


class Slow(Focus):
    diffusion, molecules, lifetime, rate = 20.0, 0.6, 4.0, 60e3


def _command(path, output, *options):
    result = CliRunner().invoke(
        cli, [str(path), "-o", str(output), "--reading", "SPC-130", *options]
    )
    assert result.exit_code == 0, result.output
    return output


def _fit(program, curve, separation=0.0):
    """A diffusion fit of the curve, the focus known."""
    data = _reader("FCS", "Seidel Kristine").read(filename=str(curve))
    fit = program.fit(program.add_read(data), FCS_MODEL)
    q = program.parameters(fit)
    q["w_r"].value, q["w_z"].value, q["w_z"].fixed = Focus.w_r, Focus.w_z, True
    q["D"].value, q["diam"].value = 50.0, separation
    member = program.group(fit).grouped_fits[0]
    member.fit_range = tuple(int(i) for i in np.searchsorted(member.data.x, (5e-3, 50.0)))
    program.run(fit)
    return fit


def _near(parameter, truth, floor):
    """Within three error bars; the simulation's own finite length adds *floor* (relative)."""
    assert abs(parameter.value - truth) < 3.0 * np.hypot(parameter.error_estimate, floor * truth)


@pytest.fixture(scope="module")
def mixture(tmp_path_factory):
    folder = tmp_path_factory.mktemp("species")
    rng = np.random.default_rng(2)
    path = simulated.write_streams(
        folder / "mixture.spc",
        rng,
        [
            (times, species.lifetime, rng.integers(0, 2, times.size))
            for species in (Fast, Slow)
            for times in simulated.arrivals(rng, 4.0, species)
        ],
    )
    return path


def _patterns(rng):
    period = simulated.PERIOD * 1e9
    for species in (Fast, Slow):
        delay = rng.normal(simulated.PULSE, 0.1, 10**6) + rng.exponential(species.lifetime, 10**6)
        channel = ((delay % period) / period * simulated.CHANNELS).astype(int)
        yield np.bincount(channel, minlength=simulated.CHANNELS)


def test_the_command_writes_the_curve_of_the_window(mixture, tmp_path):
    window = np.loadtxt(_correlated(mixture, tmp_path))
    command = np.loadtxt(_command(mixture, tmp_path / "c.cor", "-a", "0", "-b", "1"))
    np.testing.assert_array_equal(command, window)


def test_a_late_gate_and_the_lifetime_filters_separate_two_species(mixture, tmp_path):
    program = Program()
    late = _command(
        mixture,
        tmp_path / "late.cor",
        "-a",
        "0",
        "-b",
        "1",
        "--gate-a",
        "820-3500",
        "--gate-b",
        "820-3500",
    )
    q = program.parameters(_fit(program, late))
    _near(q["D"], Slow.diffusion, 0.05)
    _near(q["N"], Slow.molecules, 0.03)

    photons = tttrlib.TTTR(str(mixture), "SPC-130")
    total = np.bincount(np.asarray(photons.micro_times), minlength=simulated.CHANNELS)
    filters = calc_ffcs_filters(total, list(_patterns(np.random.default_rng(5))))[0]
    np.savez(tmp_path / "filters.npz", filters=filters, labels=["fast", "slow"])
    for row, species in enumerate((Fast, Slow)):
        curve = _command(
            mixture,
            tmp_path / f"{row}.cor",
            "--filters",
            str(tmp_path / "filters.npz"),
            "--species",
            str(row),
            str(row),
        )
        q = program.parameters(_fit(program, curve))
        _near(q["D"], species.diffusion, 0.05)
        _near(q["N"], species.molecules, 0.03)
    cross = np.loadtxt(
        _command(
            mixture,
            tmp_path / "x.cor",
            "--filters",
            str(tmp_path / "filters.npz"),
            "--species",
            "0",
            "1",
        )
    )
    lags = (cross[:, 0] > 5e-3) & (cross[:, 0] < 1.0)
    assert abs(cross[lags, 1].mean() - 1.0) < 0.05  # the amplitudes of the species are 1.7


def test_two_foci_measure_the_diffusion_without_a_known_radius(tmp_path):
    """Auto- and cross-correlation fitted together; only the distance of the foci is given."""
    rng = np.random.default_rng(3)
    one, two = simulated.arrivals(rng, 6.0, Focus, (-200.0, 200.0))
    path = simulated.write_streams(
        tmp_path / "foci.spc",
        rng,
        [(one, 4.0, rng.integers(0, 2, one.size)), (two, 4.0, rng.integers(2, 4, two.size))],
    )
    program = Program()
    auto = _fit(program, _command(path, tmp_path / "auto.cor", "-a", "0", "-b", "1"))
    cross = _fit(program, _command(path, tmp_path / "cross.cor", "-a", "0,1", "-b", "2,3"), 400.0)
    together = program.fit(
        program.add_read(GlobalFitSetup(name="Global-Fit").get_data(name="Global Dataset")),
        "Global fit",
    )
    model = program.group(together).model
    for _ in (auto, cross):
        model.selected_candidate_fit = model.candidate_fit_names[0]
        model.add_selected_fit()
    leader, follower = program.parameters(auto), program.parameters(cross)
    leader["w_r"].fixed, leader["w_r"].value = False, 260.0
    for name in ("D", "w_r", "N"):
        assert program.api.link_parameter(
            follower[name].unique_identifier, leader[name].unique_identifier, fit_uid=cross
        )["ok"]
    assert program.run(together)["chi2r"] < 2.0
    _near(leader["w_r"], Focus.w_r, 0.03)
    _near(leader["D"], Focus.diffusion, 0.05)
    _near(leader["N"], Focus.molecules, 0.03)


def test_a_command_that_cannot_work_says_why(mixture, tmp_path):
    out = ["-o", str(tmp_path / "x.cor"), "--reading", "SPC-130"]
    for options, words in (
        ([], "--channel-a"),
        (["-a", "7"], "empty"),
        (["-a", "0", "--setup", "no such"], "no detector setup"),
    ):
        result = CliRunner().invoke(cli, [str(mixture), *out, *options])
        assert result.exit_code != 0 and words in result.output, result.output
    assert not (tmp_path / "x.cor").exists()


def test_two_species_in_the_maximum_entropy_distribution():
    """40 % diffuse in 0.05 ms and 60 % in 3 ms; the entropy pulls the slow time 3 % down."""
    x, s = np.logspace(-4, 3, 180), 5.0  # ms
    y = 1.0 + 0.5 * sum(
        share / (1.0 + x / td) / np.sqrt(1.0 + x / td / s**2)
        for share, td in ((0.4, 0.05), (0.6, 3.0))
    )
    error = np.full(x.size, 0.005)
    y = y + np.random.default_rng(3).normal(0.0, error)
    program = Program()
    fit = program.fit(program.add("FCS", DataCurve(x=x, y=y, ey=error, name="two")), "FCS MaxEnt")
    program.parameters(fit)["s"].value = s
    assert program.run(fit)["chi2r"] < 1.4
    share, td = program.model(fit).maxent_tauD_distribution
    fast = td < 0.4
    assert share.sum() == pytest.approx(0.5, rel=0.02)
    assert share[fast].sum() / share.sum() == pytest.approx(0.4, abs=0.03)  # 12 runs: 0.007
    for part, time, tolerance in ((fast, 0.05, 0.012), (~fast, 3.0, 0.4)):
        mean = np.exp((share * np.log(td))[part].sum() / share[part].sum())
        assert mean == pytest.approx(time, abs=tolerance)
