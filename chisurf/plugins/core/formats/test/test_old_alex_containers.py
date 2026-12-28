"""A µs-ALEX measurement converted before 16 November 2026 names its micro-time channel 1 s wide.

The micro times are right (the phase of the laser alternation), so the period and the channel width
follow from the photons; opening the file corrects the header and says so.
"""

from __future__ import annotations

import numpy as np
import pytest
import tttrlib

from chisurf.core.fluorescence.excitation.alternation_fold import (
    alternation_fold_for,
    alternation_period_of,
)
from chisurf.core.fluorescence.simulation import pie_demo
from chisurf.plugins.core.formats.micro_time import channels_per_period, micro_time_resolution
from chisurf.plugins.core.formats.staging import open_tttr, open_tttr_joined
from chisurf.plugins.tttr.ptu_alex_creator import core as alex_creator

PERIOD, SHIFT, MACRO_S = 4000, 130, 12.5e-9


def _write(path, macro, micro, resolution, channels):
    stream = tttrlib.TTTR()
    routing = (np.arange(macro.size) % 2).astype(np.int8)
    stream.append_events(
        macro.astype(np.uint64), micro.astype(np.uint16), routing, np.zeros(macro.size, np.int8)
    )
    stream.header.set_macro_time_resolution(MACRO_S)
    stream.header.set_micro_time_resolution(resolution)
    stream.header.set_number_of_micro_time_channels(channels)
    assert stream.write(str(path), "PTU", stream.header)
    return path


def _photons(seed):
    """Photons of two lasers that alternate, with a dark gap before each switch."""
    rng = np.random.default_rng(seed)
    macro = np.sort(rng.integers(0, PERIOD * 5000, 30000))
    phase = macro % PERIOD
    return macro[(phase % 2000 > 100) & (phase % 2000 < 1900)]


@pytest.fixture
def old_container(tmp_path):
    def make(name, seed=1, shift=SHIFT, resolution=1.0, channels=1):
        macro = _photons(seed)
        return _write(tmp_path / name, macro, (macro + shift) % PERIOD, resolution, channels)

    return make


@pytest.mark.parametrize("resolution, channels", [(1.0, 1), (16e-12, 4096)])
def test_the_period_and_the_channel_width_come_from_the_photons(
    old_container, caplog, resolution, channels
):
    path = old_container("old_alex.ptu", resolution=resolution, channels=channels)
    assert tttrlib.TTTR(str(path)).header.micro_time_resolution == pytest.approx(resolution)
    tttr = open_tttr(path)
    assert tttr.header.micro_time_resolution == pytest.approx(MACRO_S)
    assert channels_per_period(tttr) == alternation_period_of(tttr) == PERIOD
    assert micro_time_resolution(tttr) == pytest.approx(MACRO_S)
    assert alternation_fold_for(tttr).period == PERIOD
    assert "old_alex.ptu" in caplog.text and "4000 channels" in caplog.text


def test_joined_files_with_phases_of_their_own(old_container):
    joined = open_tttr_joined([old_container("a.ptu"), old_container("b.ptu", 2, shift=900)])
    assert channels_per_period(joined) == PERIOD


def test_measured_micro_times_are_left_alone(tmp_path, caplog):
    path = pie_demo.make_demo(tmp_path)
    header = open_tttr(path).header
    assert header.micro_time_resolution == pytest.approx(pie_demo.RESOLUTION_S)
    macro = np.arange(5000) * 1000  # a regular grid with one micro time is no alternation
    path = _write(tmp_path / "grid.ptu", macro, np.full(macro.size, 7), 16e-12, 4096)
    assert open_tttr(path).header.micro_time_resolution == pytest.approx(16e-12)
    assert "alternation" not in caplog.text


def test_merged_files_say_their_period(tmp_path):
    sources = [
        str(_write(tmp_path / f"{seed}.ptu", _photons(seed), np.zeros(_photons(seed).size), 1.0, 1))
        for seed in (1, 2)
    ]
    merged = alex_creator.merge_files(sources, str(tmp_path / "merged.ptu"), PERIOD, 0)
    header = tttrlib.TTTR(merged).header
    assert header.micro_time_resolution == pytest.approx(MACRO_S)
    assert int(header.number_of_micro_time_channels) == PERIOD
