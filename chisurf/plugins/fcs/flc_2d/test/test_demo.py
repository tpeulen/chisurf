"""The 2D-FLCS tool's example: its own simulated stream, analysed end to end."""

import json

from chisurf.plugins.fcs.flc_2d.demo import DEMO, demo_folder, make_demo
from chisurf.plugins.fcs.flc_2d.gui.app import make_app


def test_make_demo_states_the_simulator_parameters():
    """The sidecar records the kinetics the simulated stream is built from."""
    path = make_demo()
    payload = json.loads(path.read_text())
    assert payload["sim"]["k12"] > 0 and payload["sim"]["k21"] > 0


def test_load_example_simulates_and_runs():
    """The affordance simulates the stream and runs the analysis on the worker."""
    from emtk.testing import Driver

    app = make_app()
    driver = Driver(app, (1100, 720))
    app.load_example()
    assert app.job.busy  # the click returns at once: the window stays alive
    driver.settle(300.0)
    model = app.model
    assert model.tttr is not None
    assert model.spectrum2d is not None
    assert demo_folder() / "flc_2d_demo.json" == make_demo()


def test_the_example_lasts_as_long_as_the_duration_says():
    """Load example wrote 10 s over the typed duration."""
    from emtk.testing import Driver

    app = make_app()
    assert app.model.sim_time_s == DEMO["sim_time_s"]
    driver = Driver(app, (1100, 720))
    app.model.sim_time_s = 2.0
    app.load_example()
    driver.settle(300.0)
    stream = app.model.tttr
    ticks = stream.macro_times
    seconds = float(ticks[-1] - ticks[0]) * stream.macro_time_resolution_s
    assert app.model.sim_time_s == 2.0 and 1.9 < seconds <= 2.0
