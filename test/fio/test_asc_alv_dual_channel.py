"""A dual-channel ALV-7004 file (two AC + two CC curves) must be readable.

In mode ``a-ch0+1  c-ch0/1+1/0`` the reader collects one trace per
autocorrelation and a *pair* of traces per cross-correlation, so the trace list
is ragged. Packing it into `np.array` raised `ValueError: setting an array
element with a sequence` from NumPy 1.24 on, which made every FCCS measurement
from this instrument unopenable. The list must stay a plain Python list — that
is what `openASC_old` returns and what `read_asc` branches on.

The second half of the contract is that the traces come back in seconds *once*:
the autocorrelation branch of `read_asc` hands out a view into the reader's own
trace array, and the same array is reused for the cross-correlation curves, so
an in-place conversion would scale those by 1e-6 instead of 1e-3.
"""

from __future__ import annotations

import pathlib

import numpy as np

FCS_ASC = pathlib.Path(__file__).parent.parent / "data" / "fcs" / "asc"

DUAL_CHANNEL = FCS_ASC / "ALV-7004USB_ac01_cc01_10.ASC"

#: ``Duration [s] :	30.00000`` in the file header.
DURATION_S = 30.0


def test_dual_channel_file_opens():
    """The four-curve FCCS mode parses instead of raising on a ragged array."""
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import openASC

    d = openASC(DUAL_CHANNEL)

    assert d["Type"] == ["AC1", "AC2", "CC12", "CC21"]
    assert d["Duration"] == DURATION_S


def test_every_curve_has_the_count_rate_of_its_own_detector(tmp_path):
    """The file lists rates per detector; they were read by the number of the curve."""
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import read_asc

    curves = read_asc(DUAL_CHANNEL)
    rates = [c["mean_count_rate"] for c in curves]
    np.testing.assert_allclose(rates, [152.07173, 85.06638, 118.569055, 118.569055])
    assert {c["acquisition_time"] for c in curves} == {DURATION_S}

    # Without a correlation of the first detector, the second one's curve comes first.
    lines = DUAL_CHANNEL.read_text(encoding="latin-1").splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.strip().strip('"') == "Correlation")
    for i in range(start + 1, len(lines)):
        cells = lines[i].rstrip("\r\n").split("\t")
        if len(cells) != 5:
            break
        cells[1] = " 0.0"
        lines[i] = "\t".join(cells) + "\n"
    path = tmp_path / DUAL_CHANNEL.name
    path.write_text("".join(lines), encoding="latin-1")
    first = read_asc(path)[0]
    assert first["mean_count_rate"] == 85.06638

    # The detector that was used is the last one; its rate is not at the curve's place.
    (single,) = read_asc(FCS_ASC / "ALV-7004USB_ac3.ASC")
    assert (single["mean_count_rate"], single["acquisition_time"]) == (27.70182, 300.0)


def test_a_duration_in_milliseconds_is_read_as_such(tmp_path):
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import openASC

    text = DUAL_CHANNEL.read_text(encoding="latin-1")
    line = next(line for line in text.splitlines() if line.startswith("Duration"))
    path = tmp_path / DUAL_CHANNEL.name
    path.write_text(text.replace(line, "Duration [ms]   :\t30000"), encoding="latin-1")
    assert openASC(path)["Duration"] == DURATION_S


def test_trace_list_stays_a_list_of_ragged_entries():
    """Autocorrelations carry one trace, cross-correlations carry a pair."""
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import openASC

    traces = openASC(DUAL_CHANNEL)["Trace"]

    assert isinstance(traces, list)
    # `read_asc` dispatches on exactly this distinction.
    assert not isinstance(traces[0], list)
    assert not isinstance(traces[1], list)
    assert isinstance(traces[2], list) and len(traces[2]) == 2
    assert isinstance(traces[3], list) and len(traces[3]) == 2

    n_points = traces[0].shape[0]
    for pair in traces[2:]:
        for trace in pair:
            assert trace.shape == (n_points, 2)


def test_read_asc_returns_four_datasets_with_traces_in_seconds():
    """Every curve's trace spans the measurement, and none is scaled twice."""
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import read_asc

    datasets = read_asc(DUAL_CHANNEL)

    assert len(datasets) == 4
    for dataset in datasets:
        times = np.asarray(dataset["intensity_trace_times"])
        # A second in-place division would end the trace at 3e-2 s.
        assert 0.9 * DURATION_S < float(times.flat[-1]) <= DURATION_S
        assert float(times.flat[0]) > 0.0
        assert np.all(np.isfinite(dataset["correlation_amplitude_weights"]))

    # The two cross-correlations carry a trace per channel, the two
    # autocorrelations a single one.
    shapes = [np.asarray(d["intensity_trace_times"]).ndim for d in datasets]
    assert shapes == [1, 1, 2, 2]


def test_reader_does_not_mutate_its_own_trace_arrays():
    """Reading twice gives the same traces; the first read leaves no scaling behind."""
    from chisurf.plugins.core.formats.fluorescence.fcs.asc_alv import read_asc

    first = read_asc(DUAL_CHANNEL)
    second = read_asc(DUAL_CHANNEL)

    for a, b in zip(first, second):
        np.testing.assert_allclose(
            np.asarray(a["intensity_trace_times"]),
            np.asarray(b["intensity_trace_times"]),
        )
