"""PDA of a burst run whose detectors and gates are not the reader's defaults."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("tttrlib")
pytest.importorskip("mmfdb")

import tttrlib

from chisurf.core.experiments.pda2c import Pda2cReader
from chisurf.core.experiments.pda2c.inputs import PdaInputError, burst_run_slices
from chisurf.core.experiments.pda2c.settings import PdaReaderSettings
from chisurf.plugins.core.formats.analysis_path import split_container_path
from test.pipelines.conftest import search
from test.pipelines.truth import Truth, simulate

TRUTH = Truth(excitation="pie", polarised=True, swap=True, seconds=6.0, seed=4)
LIMITS = {
    "minimum_number_of_photons": 20,
    "minimum_time_window_length": 1e-3,
    "maximum_number_of_photons": 300,
}


@pytest.fixture(scope="module")
def measured(tmp_path_factory):
    """The run, and the photons of its bursts counted here: donor and acceptor after the donor pulse."""
    folder = tmp_path_factory.mktemp("swapped")
    photons = simulate(TRUTH)
    (run,) = search([photons.write(folder / "m.ptu")], TRUTH.setup("swapped"))
    container, name = split_container_path(run)
    ((_stream, bursts),) = burst_run_slices(container, name).items()
    inside = np.zeros(photons.macro.size, bool)
    for start, stop in bursts:
        inside[start:stop] = True
    prompt = photons.micro < TRUTH.windows["prompt"][1]
    counts = [
        np.count_nonzero(inside & prompt & np.isin(photons.channel, chs))
        for chs in (TRUTH.donor, TRUTH.acceptor)
    ]
    return run, counts


def _ratio(data) -> float:
    """Acceptor photons over all in the histogram."""
    s1s2 = np.asarray(data.pda["s1s2"], float)
    donor, acceptor = np.indices(s1s2.shape)
    return float((s1s2 * acceptor).sum() / (s1s2 * (donor + acceptor)).sum())


def test_the_run_brings_its_channels_and_gates(measured):
    run, (donor, acceptor) = measured
    reader = Pda2cReader(**LIMITS)
    before = [list(c) for c in reader.channels]
    (data,) = reader.read(run)
    assert [tuple(c) for c in data.pda["channels"]] == [TRUTH.donor, TRUTH.acceptor]
    assert _ratio(data) == pytest.approx(acceptor / (donor + acceptor), abs=0.02)
    assert [list(c) for c in reader.channels] == before  # the next file is read as before

    start, stop = TRUTH.windows["prompt"]
    (same,) = Pda2cReader(
        channels=[list(TRUTH.donor), list(TRUTH.acceptor)],
        micro_time_ranges=[[start, stop - 1]] * 2,
        **LIMITS,
    ).read(run)
    np.testing.assert_array_equal(data.pda["s1s2"], same.pda["s1s2"])


def test_given_channels_are_the_ones_read(measured):
    run, _counts = measured
    chosen = {"channels": [[0], [1]], "micro_time_ranges": [[0, 4095]] * 2}
    (data,) = Pda2cReader(**chosen, **LIMITS).read(run)
    assert data.pda["channels"] == [[0], [1]]


def test_the_form_shows_the_detectors_of_the_run(measured):
    run, _counts = measured
    other = {"last": {"detectors": {"G|G": {"chs": [0]}, "R|G": {"chs": [1]}}}}
    reader = Pda2cReader(**LIMITS)
    form = PdaReaderSettings(reader, setups=other, last_used="last", routines=["PTU"])
    assert form.channels_text(0) == "0"
    assert form.add_paths([run]) == 1
    assert [form.channels_text(row) for row in (0, 1)] == ["1, 9", "0, 8"]
    start, stop = TRUTH.windows["prompt"]
    assert form.window_text(0).replace(" ", "") == f"{start}:{stop - 1}"
    form.set_channels_text(0, "9")  # still the person's to change
    reader.tw_configs = None
    (data,) = reader.read(form.load_filename())
    assert data.pda["channels"][0] == [9]


def test_every_gate_of_a_detector_counts(measured):
    run, _counts = measured
    middle = TRUTH.windows["prompt"][1] // 4
    end = TRUTH.windows["prompt"][1] - 1
    channels = [list(TRUTH.donor), list(TRUTH.acceptor)]

    def histogram(gate):
        (data,) = Pda2cReader(channels=channels, micro_time_ranges=[gate] * 2, **LIMITS).read(run)
        return data.pda["s1s2"]

    halves = [[0, middle], [middle + 1, end]]
    np.testing.assert_array_equal(histogram(halves), histogram([0, end]))
    assert histogram([halves[0]]).sum() < histogram(halves).sum()


def test_runs_with_different_detectors_are_not_mixed(measured, tmp_path):
    run, _counts = measured
    other = Truth(excitation="pie", polarised=True, seconds=3.0, seed=5)
    (second,) = search([simulate(other).write(tmp_path / "n.ptu")], other.setup("other"))
    with pytest.raises(PdaInputError, match="different detectors"):
        Pda2cReader(**LIMITS).read([run, second])


@pytest.mark.parametrize("segmentation", ["burst", "time-bins"])
def test_the_fitted_share_is_that_of_the_donor(tmp_path, segmentation):
    """Bursts of 0.75 donor photons; the histogram of the burst search was mirrored: 0.25, 1 - E."""
    import chisurf
    from test.pipelines.program import Program

    rng = np.random.default_rng(0)
    times, channel = [], []
    for burst in range(3000):  # 30 photons per ms for 2 ms, every 20 ms
        n = rng.poisson(60)
        times.append(burst * 400_000 + np.sort(rng.integers(0, 40_000, n)))
        channel.append((rng.random(n) > 0.75).astype(np.int8))
    macro, channel = np.concatenate(times).astype(np.uint64), np.concatenate(channel)
    stream = tttrlib.TTTR()
    stream.append_events(
        macro, np.ones(macro.size, np.uint16), channel, np.zeros(macro.size, np.int8)
    )
    stream.header.set_macro_time_resolution(50e-9)
    stream.header.set_micro_time_resolution(12e-12)
    stream.header.set_number_of_micro_time_channels(4096)
    assert stream.write(str(tmp_path / "a.spc"), "SPC-130", stream.header)

    program = Program()
    reader = Pda2cReader(
        channels=[[0], [1]],
        micro_time_ranges=[[0, 4095]] * 2,
        reading_routine="SPC-130",
        segmentation=segmentation,
        **{**LIMITS, "maximum_number_of_photons": 120},
    )
    data = reader.read(str(tmp_path / "a.spc"))
    for item in (data, *data):
        item.experiment = chisurf.experiment["PDA"]
    assert _ratio(data[0]) == pytest.approx(0.25, abs=0.005)
    fit = program.fit(program.add_read(data), "PDA2c-discrete")
    q = program.parameters(fit)
    q["bg0"].fixed = q["bg1"].fixed = True
    q["p01"].value = 0.5
    program.run(fit)
    assert q["p01"].value == pytest.approx(0.75, abs=0.01)
