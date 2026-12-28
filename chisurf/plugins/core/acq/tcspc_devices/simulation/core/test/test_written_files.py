"""A simulated SPC file holds the photons and the time that were simulated."""

from __future__ import annotations

import queue
import threading

import numpy as np
import pytest

from chisurf.plugins.core.acq.services import simulation_run
from chisurf.plugins.core.acq.tcspc_devices.simulation.core.algorithms import (
    build_engine,
    tttrlib_available,
)
from chisurf.plugins.core.acq.tcspc_devices.simulation.core.streaming import TttrlibSimulator

pytestmark = pytest.mark.skipif(not tttrlib_available(), reason="tttrlib SimEngine not available")

PARAMS = {"N_ph_max": 5000, "dt": 0.01, "laser_period": 13.596}


def _simulated_seconds() -> float:
    engine = build_engine(PARAMS)
    engine.run()
    return float(np.max(engine.photons()["macro_window"])) * PARAMS["dt"] * 1e-3


def _check(path) -> None:
    import tttrlib

    photons = tttrlib.TTTR(str(path))
    assert len(photons) == PARAMS["N_ph_max"]
    seconds = photons.macro_times[-1] * photons.header.macro_time_resolution
    assert seconds == pytest.approx(_simulated_seconds(), rel=2e-3)


def test_the_file_of_the_rpc_call(tmp_path):
    simulation_run({**PARAMS, "spc_output_path": str(tmp_path / "a.spc")})
    _check(tmp_path / "a.spc")


def test_the_file_of_the_stream(tmp_path):
    simulator, chunks = TttrlibSimulator(), queue.Queue()
    params = {**PARAMS, "spc_output_path": str(tmp_path)}
    assert simulator.simulate_photons_streaming(params, chunks, threading.Event())
    simulator.generation_thread.join()
    _check(tmp_path / "m000.spc")
