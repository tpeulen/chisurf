"""PDA from a photon file with one species of known efficiency to every axis the window shows."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("IMP.bff")

import tttrlib

import chisurf.core.fitting.fit as fitting
from chisurf.core.experiments.bootstrap import ensure_experiments_registered
from chisurf.core.experiments.pda2c.reader import Pda2cReader
from chisurf.core.models.pda2c.common import get_pda_distribution
from chisurf.core.models.pda2c.pdagauss import Pda2cGaussianDistanceModel

E = 0.2  # so 80 % of the photons are green
R0 = 52.0
R = R0 * (1.0 / E - 1.0) ** (1.0 / 6.0)
BLUE, GREEN, RED = 2, 0, 1


def _write(path, shares, micro_time=None):
    """Bursts of 60 to 200 photons, 40 per second; *shares* of them in each (channel, period)."""
    rng = np.random.default_rng(5)
    resolution = 12.5e-9
    centres = np.sort(rng.uniform(0.01, 29.99, 1200))
    sizes = rng.integers(60, 200, centres.size)
    time = np.repeat(centres, sizes) + rng.normal(0.0, 0.4e-3, sizes.sum())
    kind = rng.choice(len(shares), time.size, p=[share for share, _, _ in shares])
    order = np.argsort(time)
    channel = np.array([c for _, c, _ in shares], dtype=np.int8)[kind][order]
    micro = np.array([m for _, _, m in shares], dtype=np.uint16)[kind][order]
    stream = tttrlib.TTTR()
    macro = np.round(time[order] / resolution).astype(np.uint64)
    stream.append_events(macro, micro, channel, np.zeros(macro.size, dtype=np.int8))
    header = stream.header
    header.set_macro_time_resolution(resolution)
    header.set_micro_time_resolution(resolution / 4096)
    assert stream.write(str(path), "SPC-130", header)
    return path


@pytest.fixture(scope="module")
def one_species(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pda")
    return _write(folder / "one.spc", [(1.0 - E, GREEN, 100), (E, RED, 100)])


@pytest.fixture(params=["time-bins", "burst"])
def fit(request, one_species):
    ensure_experiments_registered()
    (data,) = Pda2cReader(
        channels=[[GREEN], [RED]],
        micro_time_ranges=[[0, 4095]] * 2,
        reading_routine="SPC-130",
        maximum_number_of_photons=200,
        minimum_number_of_photons=20,
        minimum_time_window_length=1e-3,
        segmentation=request.param,
    ).read(filename=str(one_species))
    fit = fitting.Fit(model_class=Pda2cGaussianDistanceModel, data=data)
    nuisance = fit.model.nuisance
    nuisance.QYD = nuisance.QYA = 1.0
    nuisance.cRD = nuisance.BG = nuisance.BR = 0.0
    fit.model.fret_parameters.forster_radius = R0
    fit.model.distances._sigmas[0].value = 1.0
    return fit


def test_the_data_are_described_by_the_true_distance(fit):
    distances = R + np.arange(-30.0, 31.0, 5.0)
    deviance = []
    for distance in distances:
        fit.model.distances._means[0].value = distance
        fit.model.update()
        deviance.append(float(np.sum(np.square(fit.model.get_wres(fit)))))
    assert distances[np.argmin(deviance)] == pytest.approx(R)


@pytest.mark.parametrize(
    ("axis", "expected", "width"),
    [("S1/(S0+S1)", E, 0.04), ("E", E, 0.04), ("S0/S1", (1.0 - E) / E, 0.8), ("R", R, 3.0)],
)
def test_every_axis_shows_the_true_value(fit, axis, expected, width):
    """The axis functions took the row, which is green, as red: 0.8 for 0.2 and 41 A for 65 A."""
    fit.model.distances._means[0].value = R
    fit.model.update()
    (data, x), (model, model_x) = get_pda_distribution(fit, {"histogram": axis})[:2]
    for y, position in ((data, x), (model, model_x)):
        y, position = np.asarray(y), np.asarray(position)
        middle = position[np.searchsorted(np.cumsum(y), 0.5 * y.sum())]  # the median cell
        assert middle == pytest.approx(expected, abs=width)


def test_three_colours_count_every_channel_in_its_period(tmp_path):
    """Blue excitation in the first half of the period: 50 % blue, 20 % green, 10 % red."""
    shares = [(0.5, BLUE, 100), (0.2, GREEN, 100), (0.1, RED, 100)]
    shares += [(0.15, GREEN, 3000), (0.05, RED, 3000)]
    (data,) = Pda2cReader(
        channels=[[BLUE], [GREEN], [RED]],
        micro_time_ranges=[[0, 2047], [2048, 4095]],
        reading_routine="SPC-130",
        maximum_number_of_photons=200,
        minimum_number_of_photons=20,
        minimum_time_window_length=1e-3,
        n_colors=3,
    ).read(filename=str(_write(tmp_path / "three.spc", shares)))
    table = np.hstack([data.pda3c["blue"], data.pda3c["green"]])
    np.testing.assert_allclose(
        table.sum(axis=0) / table.sum(), [s for s, _, _ in shares], atol=0.01
    )
    y, x = (
        np.asarray(data.y).reshape(3, -1),
        (np.arange(data.y.size // 3) + 0.5) / (data.y.size // 3),
    )
    means = (y * x).sum(axis=1) / y.sum(axis=1)  # BG and BR over blue, GR over green
    np.testing.assert_allclose(means, [0.25, 0.125, 0.25], atol=0.02)
