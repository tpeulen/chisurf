"""A scan's line and frame markers have routing channels that detectors use as well (1, 2, 4)."""

from __future__ import annotations

import numpy as np
import pytest

tttrlib = pytest.importorskip("tttrlib")

from chisurf.plugins.core.formats import photon_views
from chisurf.plugins.core.formats.photon_views import photon_mask, photons_only

N_LINES, PER_LINE, PERIOD_S, N_MICRO = 200, 100, 50e-9, 500


@pytest.fixture(scope="module")
def scan(tmp_path_factory):
    """200 lines with 100 photons each, on detectors 0 and 1; line start = 1, line stop = 2."""
    rng = np.random.default_rng(0)
    line = 20_000
    macro, micro, channel, event = [], [], [], []
    for i in range(N_LINES):
        ticks = np.sort(rng.integers(i * line + 1, (i + 1) * line - 1, PER_LINE))
        macro += [i * line, *ticks, (i + 1) * line - 1]
        micro += [0, *rng.integers(50, 450, PER_LINE), 0]
        channel += [1, *rng.integers(0, 2, PER_LINE), 2]
        event += [1, *([0] * PER_LINE), 1]
    stream = tttrlib.TTTR()
    stream.append_events(
        np.asarray(macro, np.uint64),
        np.asarray(micro, np.uint16),
        np.asarray(channel, np.int8),
        np.asarray(event, np.int8),
    )
    header = stream.header
    header.set_macro_time_resolution(PERIOD_S)
    header.set_micro_time_resolution(PERIOD_S / N_MICRO)
    header.set_number_of_micro_time_channels(N_MICRO)
    path = tmp_path_factory.mktemp("scan") / "scan.ptu"
    assert stream.write(str(path), "PTU", header)
    photons = np.asarray(event) == 0
    return path, np.asarray(channel)[photons], np.asarray(micro)[photons]


def test_photons_only_leaves_the_photons_and_their_clock(scan):
    path, channel, _ = scan
    stream = tttrlib.TTTR(str(path))
    kept = photons_only(stream)
    assert len(stream) == N_LINES * (PER_LINE + 2) and len(kept) == N_LINES * PER_LINE
    np.testing.assert_array_equal(kept.routing_channels, channel)
    assert kept.header.macro_time_resolution == pytest.approx(PERIOD_S)
    assert photons_only(kept) is kept


def test_event_types_nobody_wrote_are_not_taken_for_markers():
    """The .sm reader of tttrlib leaves arbitrary values in that column."""

    class Stream:
        event_types = np.array([0, 1, -112, 40, 1], dtype=np.int8)

        def __len__(self):
            return 5

    assert photon_mask(Stream()).all()


def test_decay_correlation_trace_and_count_rate_hold_photons_only(scan):
    from chisurf.core.experiments.tcspc.tttr_reader import TCSPCTTTRReader
    from chisurf.plugins.fcs.fcs_correlator.workflow import FcsWorkflow
    from chisurf.plugins.tttr.trace_browser.core.binning import bin_trace
    from chisurf.plugins.tttr.tttr_count_rate_analysis.gui.view_model import CountRateViewModel

    path, channel, micro = scan
    expected = np.count_nonzero(channel == 1)
    decay = TCSPCTTTRReader(channel_numbers=[1], reading_routine="PTU").read(str(path))[0]
    assert decay.y.sum() == expected
    assert not decay.y[:50].any(), "the markers were a peak in the first channel"

    workflow = FcsWorkflow()
    workflow.set_files([str(path)], False, False)
    ((_, stream),) = workflow.raw_pieces([str(path)])
    assert len(stream) == channel.size

    _, counts, _ = bin_trace(str(path), 1e-3, channels=[1])
    assert counts.sum() == expected

    rates = CountRateViewModel()
    rates.files = [str(path)]
    rates.channels_provider = lambda: {"d": [{"detector_chs": [1], "micro_time_ranges": []}]}
    rates.compute()
    assert rates._per_file_photons[str(path)]["d"] == expected


def test_burst_indices_still_count_every_event(scan):
    """A burst table numbers the events of the whole stream; the second line starts at 102."""
    from chisurf.plugins.fcs.fcs_correlator.workflow import FcsWorkflow

    path, channel, _ = scan
    workflow = FcsWorkflow()
    workflow.set_files([str(path)], False, False)
    workflow.set_burst_selection({str(path.resolve()): [(102, 203)]})
    ((_, stream),) = workflow.raw_pieces([str(path)])
    np.testing.assert_array_equal(stream.routing_channels, channel[PER_LINE : 2 * PER_LINE])


def test_an_irf_recorded_as_an_image_has_no_peak_of_markers(scan):
    from chisurf.core.fluorescence.imaging.pixel_maps import micro_time_histogram

    path, channel, _ = scan
    histogram = micro_time_histogram(tttrlib.TTTR(str(path)), [1])
    assert histogram.sum() == np.count_nonzero(channel == 1) and histogram[0] == 0


def test_joining_files_leaves_the_stream_of_the_first_file_alone(scan):
    """The joined stream was the handle every other reader of the first file holds: it grew."""
    from chisurf.plugins.core.formats.fluorescence.photons import Photons
    from chisurf.plugins.core.formats.staging import open_tttr

    path, _, _ = scan
    events = N_LINES * (PER_LINE + 2)
    assert len(open_tttr(str(path), "PTU")) == events
    joined = Photons([str(path), str(path)], reading_routine="PTU")
    assert joined.nPh == 2 * events
    assert len(open_tttr(str(path), "PTU")) == events


def test_a_container_converted_from_sm_holds_photons_only(tmp_path, monkeypatch, caplog):
    """tttrlib up to 0.26.2 wrote wrong event types into it: a .sm file has no markers."""
    n = 300
    event = np.zeros(n, dtype=np.int8)
    event[::3] = 1
    stream = tttrlib.TTTR()
    stream.append_events(
        np.arange(n, dtype=np.uint64) * 100,
        np.zeros(n, dtype=np.uint16),
        np.ones(n, dtype=np.int8),
        event,
    )
    stream.header.set_macro_time_resolution(12.5e-9)
    stream.header.tttr_container_type = 7  # SM
    path = tmp_path / "alex.pto"
    assert stream.write(str(path), "PTO")
    read = tttrlib.TTTR(str(path))
    assert np.count_nonzero(read.event_types) == n // 3
    monkeypatch.setattr(photon_views, "_warned_of_sm_types", False)
    assert photon_mask(read).all()
    assert photons_only(read) is read
    assert len([r for r in caplog.records if "Convert the .sm file again" in r.message]) == 1


def test_a_linearisation_table_is_computed_from_photons(scan):
    """The line starts were counted as photons of detector 1, at the micro time of a marker."""
    from chisurf.plugins.tttr.tttr_lut_tools.api.io import load_microtimes
    from chisurf.plugins.tttr.tttr_lut_tools.api.settings import corrected_histogram

    path, channel, micro = scan
    np.testing.assert_array_equal(load_microtimes([str(path)], channel=1), micro[channel == 1])
    counts, _ = corrected_histogram(str(path), 1, {})
    assert counts.sum() == np.count_nonzero(channel == 1)
