"""The micro-time shifter demonstration stream drives the real plugin layer with known answers.

The photons come from the shared generator (``chisurf.plugins.tttr.demo_lib``):
a deterministic µs-ALEX measurement — donor (routing 0) and acceptor (routing 1)
detectors, single-molecule bursts over a weak background, micro times from
per-channel exponential decays that begin 500 bins apart on the two channels (donor 400, acceptor 900) — so every assertion below
is a property the generator put there on purpose.
"""

from __future__ import annotations

import time

import numpy as np
import pytest
import tttrlib
from emtk.testing import RecordingPainter

from chisurf.plugins.tttr.tttr_microtime_shifter.api.shift import shift_file
from chisurf.plugins.tttr.tttr_microtime_shifter.demo import make_demo


def _rise(micro: np.ndarray) -> int:
    """The bin where a decay begins: the largest step over eight bins of its histogram."""
    counts = np.bincount(micro, minlength=4096).astype(float)
    before = np.convolve(counts, np.ones(8), "valid")
    return int(np.argmax(before[8:] - before[:-8])) + 8


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    """Generate the demonstration stream once for this module."""
    path = make_demo(tmp_path_factory.mktemp("shifter-demo"))
    src = tttrlib.TTTR(str(path), "SPC-130")
    micro = np.asarray(src.micro_times)
    routing = np.asarray(src.routing_channels)
    offset = _rise(micro[routing == 1]) - _rise(micro[routing == 0])
    out, applied = shift_file(
        str(path),
        channel_shifts={1: -offset},
        filetype="SPC-130",
        output_dir=str(path.parent / "shifted"),
    )
    n_source = len(src)
    return offset, applied, out, n_source


def test_the_channel_offset_is_the_generator_rise_difference(example):
    """The acceptor decay starts 500 bins after the donor's."""
    offset, _, _, _ = example
    assert abs(offset - 500) <= 3


def test_no_bin_stands_out_of_the_decays(tmp_path):
    """Late photons fold into the next period; in the last bin they hid both decays."""
    src = tttrlib.TTTR(str(make_demo(tmp_path)), "SPC-130")
    micro, routing = np.asarray(src.micro_times), np.asarray(src.routing_channels)
    for channel in (0, 1):
        counts = np.bincount(micro[routing == channel], minlength=4096)
        assert counts.max() < 2 * np.percentile(counts, 98)


def test_auto_align_brings_the_decays_of_the_example_together(tmp_path):
    """What the guide lets a user do: load the example, press Auto align."""
    from chisurf.plugins.tttr.tttr_microtime_shifter.gui.app import create_app

    app = create_app()
    try:
        app.load_files([make_demo(tmp_path)])
        deadline = time.monotonic() + 60
        while app.job.running or not app.n_mt:
            assert time.monotonic() < deadline
            time.sleep(0.02)
            app.draw(RecordingPainter(), 0, 0, 1200, 800)
        app.auto_align()
        shift = (app.channel_shifts[0] - app.channel_shifts[1]) % 4096
        assert abs(shift - 500) <= 10
    finally:
        app.close()


def test_shifting_aligns_the_channels_without_losing_photons(example):
    """After the shift both channels' decays begin at the same bin."""
    offset, applied, out, n_source = example
    fixed = tttrlib.TTTR(str(out), "SPC-130")
    micro = np.asarray(fixed.micro_times)
    routing = np.asarray(fixed.routing_channels)
    assert applied[1] % 4096 == (4096 - offset) % 4096
    assert len(fixed) == n_source
    assert abs(_rise(micro[routing == 1]) - _rise(micro[routing == 0])) <= 3
