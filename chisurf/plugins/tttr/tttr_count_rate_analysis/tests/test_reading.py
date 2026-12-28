"""The command line reads a file as its setup says, and an impossible rate is named."""

import numpy as np
import pytest
import tttrlib

from chisurf.plugins.core.formats.staging import save_tttr
from chisurf.plugins.tttr.tttr_count_rate_analysis.cli import calculate_count_rates
from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.view_model import CountRateViewModel

CHANNELS = {"all": [{"detector_chs": [0], "micro_time_range": None, "window_range": None}]}


@pytest.fixture
def photons(tmp_path):
    """1001 photons in 1 s that start 5 s into the measurement."""
    data = tttrlib.TTTR()
    n = 1001
    data.append_events(
        5_000_000 + np.arange(n, dtype=np.uint64) * 1000,
        np.full(n, 10, dtype=np.uint16),
        np.zeros(n, dtype=np.int8),
        np.zeros(n, dtype=np.int8),
    )
    data.header.set_macro_time_resolution(1e-6)
    data.header.set_micro_time_resolution(16e-12)
    data.header.set_number_of_micro_time_channels(4096)
    path = tmp_path / "part.ptu"
    save_tttr(data, path)
    return str(path)


def _window(path, clock=None):
    model = CountRateViewModel()
    model.add_files([path])
    model.channels_provider = lambda: CHANNELS
    model.macro_resolution_override = clock
    model.compute()
    return model


def test_a_part_of_a_measurement_has_the_length_of_the_part(photons):
    """The time was counted from zero: a sixth of the rate."""
    rates, _, times = calculate_count_rates([photons], CHANNELS)
    assert times[photons] == pytest.approx(1.0, rel=1e-3)
    assert rates[photons]["all"] == pytest.approx(1001, rel=1e-3)
    assert _window(photons).results_rows()[0]["mean_khz"] == pytest.approx(1.001, rel=1e-3)


def test_the_command_line_takes_the_clock_and_the_type_of_the_setup(photons, monkeypatch):
    from chisurf.plugins.core.formats import staging

    asked = []
    opened = staging.open_tttr
    monkeypatch.setattr(
        staging,
        "open_tttr",
        lambda path, routine=None, **more: asked.append(routine) or opened(path, routine, **more),
    )
    setup = {
        "detectors": {"all": {"chs": [0], "micro_time_ranges": []}},
        "windows": {},
        "tttr_reading": {
            "file_type": "PTU",
            "override_timing": True,
            "macro_time_resolution": 2000.0,
        },
    }
    rates, _, times = calculate_count_rates([photons], CHANNELS, setup=setup)
    assert asked == ["PTU"]
    assert times[photons] == pytest.approx(2.0, rel=1e-3)
    assert rates[photons]["all"] == pytest.approx(500.5, rel=1e-3)


def test_a_rate_no_detector_reaches_is_named(photons):
    clock = 1e-11  # as if the file named a wrong clock: 100 MHz
    model = _window(photons, clock)
    assert model.warnings == [
        "part.ptu: More than 10 MHz in all: check the file type of the setup."
    ]
    assert _window(photons).warnings == []
