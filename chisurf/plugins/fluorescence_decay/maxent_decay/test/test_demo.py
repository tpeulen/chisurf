"""The maximum-entropy tool's example: a seeded bi-exponential decay."""

import numpy as np

from chisurf.plugins.fluorescence_decay.maxent_decay.demo import (
    LIFETIMES_NS,
    WEIGHTS,
    demo_folder,
    make_demo,
)
from chisurf.plugins.fluorescence_decay.maxent_decay.gui.app import make_app


def test_make_demo_writes_a_two_column_decay():
    """The demo decay is the two-column text the model's load_file reads."""
    path = make_demo()
    table = np.loadtxt(path)
    assert table.shape[1] == 2
    assert table[:, 1].max() > 1000
    assert demo_folder() / "maxent_demo.dat" == path


def test_load_example_reconstructs():
    """The affordance loads the decay and reconstructs a lifetime spectrum."""
    app = make_app()
    model = app.model
    model.load_example()
    assert model.result is not None
    result = model.result
    pick = (
        (lambda key: result[key])
        if isinstance(result, dict)
        else (lambda key: getattr(result, key))
    )
    amplitudes = np.asarray(pick("p"), dtype=float)
    taus = np.asarray(pick("tau"), dtype=float)
    short, long = (taus > 0.05) & (taus < 2.5), taus >= 2.5
    found = [np.average(taus[part], weights=amplitudes[part]) for part in (short, long)]
    np.testing.assert_allclose(found, LIFETIMES_NS, rtol=0.05)
    share = amplitudes[short].sum() / amplitudes[short | long].sum()
    np.testing.assert_allclose(share, WEIGHTS[0], atol=0.03)
    assert 0.7 < float(pick("chisq")) < 1.3
