"""The maximum-entropy tool's example: a seeded bi-exponential decay and its response."""

from types import SimpleNamespace

import numpy as np
import pytest

from chisurf.plugins.fluorescence_decay.maxent_decay.demo import (
    LIFETIMES_NS,
    PHOTONS,
    WEIGHTS,
    demo_folder,
    make_demo,
    synthetic_example,
)
from chisurf.plugins.fluorescence_decay.maxent_decay.gui.app import make_app
from chisurf.plugins.fluorescence_decay.maxent_decay.gui.model import MEMModel


def _found(result) -> tuple[float, float, float, float]:
    """The maxima below and above the middle of the two lifetimes, the short share, chi2r."""
    tau, mass = np.asarray(result["tau"], float), np.asarray(result["p"], float)
    short = tau < np.sqrt(LIFETIMES_NS[0] * LIFETIMES_NS[1])
    return (
        tau[short][mass[short].argmax()],
        tau[~short][mass[~short].argmax()],
        mass[short].sum() / mass.sum(),
        float(result["chisq"]),
    )


def test_make_demo_writes_the_decay_and_its_response():
    """Two-column texts that load_file reads; the pulse lies away from the first channel."""
    paths = make_demo()
    assert paths == (demo_folder() / "maxent_demo.dat", demo_folder() / "maxent_demo_irf.dat")
    decay, response = (np.loadtxt(path) for path in paths)
    assert decay.shape == response.shape == (400, 2)
    assert decay[:, 1].sum() == pytest.approx(PHOTONS, rel=0.01)
    assert not response[:10, 1].any() and 30 < response[:, 1].argmax() < 50


def test_the_example_of_an_earlier_version_is_replaced(tmp_path):
    """A stored decay without a response was simulated without one."""
    old = tmp_path / "maxent_demo.dat"
    old.write_text("0 5000\n1 10\n")
    decay, response = make_demo(tmp_path)
    assert len(np.loadtxt(decay)) == len(np.loadtxt(response)) == 400


def test_the_example_gives_back_its_truth():
    app = make_app()
    app.load_example()
    assert app.model.source == "maxent_demo" and app.model.irf_source == "maxent_demo_irf"
    assert not app.model.pulse_assumed
    short, long, share, chi2r = _found(app.model.result)
    assert short == pytest.approx(LIFETIMES_NS[0], rel=0.05)
    assert long == pytest.approx(LIFETIMES_NS[1], rel=0.05)
    assert share == pytest.approx(WEIGHTS[0], abs=0.03)
    assert 0.8 < chi2r < 1.2


@pytest.mark.slow
def test_the_example_is_not_one_lucky_draw():
    """The median over the noise is the truth; single draws scatter by about 0.4 ns and 0.05."""
    found = []
    for seed in range(1, 32):
        t, counts, response = synthetic_example(seed)
        model = MEMModel()
        model.set_data(t, counts)
        model.select_irf(SimpleNamespace(x=t, y=response, name="response"))
        found.append(_found(model.run()))
    short, long, share, chi2r = np.median(found, axis=0)
    assert short == pytest.approx(LIFETIMES_NS[0], rel=0.05)
    assert long == pytest.approx(LIFETIMES_NS[1], rel=0.05)
    assert share == pytest.approx(WEIGHTS[0], abs=0.03)
    assert chi2r == pytest.approx(1.0, abs=0.05)


def test_the_response_of_the_example_does_not_stay_for_other_data():
    model = make_app().model
    model.load_example()
    assert model.irf is not None
    t = np.arange(64) * 0.1
    model.set_data(t, 1e4 * np.exp(-t / 2.0), "my decay")
    assert model.irf is None and model.pulse_assumed

    model.select_irf(SimpleNamespace(x=t, y=np.exp(-t / 0.1), name="my prompt"))
    model.set_data(t, 1e4 * np.exp(-t / 3.0), "my second decay")
    assert model.irf_source == "my prompt", "a response the user picked stays"
