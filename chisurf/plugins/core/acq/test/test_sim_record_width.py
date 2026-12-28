"""The simulated card refuses more micro-time channels than its records hold."""

import numpy as np
import pytest

pytest.importorskip("tttrlib")

from chisurf.plugins.core.acq.tcspc_devices.simulation.core.algorithms import (
    generate_spc132_uint32,
)


def _records(channels):
    period = 13.596
    return generate_spc132_uint32(
        {
            "N_tac_channels": channels,
            "tac_dt": period / channels,
            "laser_period": period,
            "pulsed_exc": 1,
            "t_max": 1.0,
            "N_ph_max": 20_000,
            "decay_lifetimes": [[4.0]],
        }
    )


def test_channels_beyond_the_record_are_refused():
    """They came back at the start of the decay: 18 % of the photons with 8192 channels."""
    words = _records(4096)
    micro = 4095 - ((words[(words >> 31) == 0] >> 16) & 0xFFF)
    assert np.mean(micro >= 2048) == pytest.approx(
        np.exp(-13.596 / 2 / 4) / (1 + np.exp(-13.596 / 2 / 4)), abs=0.02
    )
    with pytest.raises(ValueError, match="4096 micro-time channels, not 8192"):
        _records(8192)
