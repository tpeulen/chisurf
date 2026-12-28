"""A new container appears under its name with the first commit, and complete.

Written under its own name, a container that was just being made was read as one without photons, or
with a part of them: the ALEX suite then said that a measurement had no background.
"""

from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from chisurf.core.datastore import store_from_arrays
from chisurf.plugins.core.formats import pto
from chisurf.plugins.core.formats.fluorescence.burst_container import open_measurement
from chisurf.plugins.core.formats.pto import Measurement
from chisurf.plugins.core.formats.staging import open_tttr

TABLE = {
    "artifact_kind": "background_data",
    "operation_type": "background_correction",
    "row_grain": "curve_point",
}


def _put(measurement, name, n=5):
    measurement.put_table(name, store_from_arrays({"x": np.arange(float(n))}), **TABLE)


@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    from chisurf.plugins.tttr.tttr_splitter.demo import make_demo

    return make_demo(tmp_path_factory.mktemp("recording"))


def _names(folder):
    return sorted(path.name for path in folder.iterdir())


def test_nothing_is_there_before_the_first_commit(recording, tmp_path):
    path = tmp_path / "x.pto"
    measurement = Measurement.create(recording, path=path)
    uid = measurement.instrument_uid
    assert not path.exists()
    _put(measurement, "first")
    measurement.commit()
    assert len(open_tttr(path, cache=False)) == len(open_tttr(recording, cache=False))
    _put(measurement, "second")  # the same measurement goes on
    measurement.commit()
    measurement.close()
    with Measurement.open(path) as stored:
        assert stored.instrument_uid == uid and not stored.verify()
        assert stored._f.find("first") and stored._f.find("second")
    assert _names(tmp_path) == ["x.pto"]


@pytest.mark.parametrize("empty", [False, True])
def test_an_exception_leaves_the_container_that_was_there(recording, tmp_path, empty):
    path = tmp_path / "x.pto"
    with Measurement.create(recording, path=path) as measurement:
        _put(measurement, "kept")
    before = path.read_bytes()
    make = Measurement.create_empty if empty else lambda p: Measurement.create(recording, path=p)
    with pytest.raises(ValueError, match="stopped"), make(path):
        raise ValueError("stopped")
    assert path.read_bytes() == before and _names(tmp_path) == ["x.pto"]


def test_a_file_that_cannot_be_put_in_leaves_nothing_behind(recording, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise pto.PtoMfdbError("no space left")

    monkeypatch.setattr(Measurement, "_add_instrument", fail)
    with pytest.raises(pto.PtoMfdbError, match="no space"):
        Measurement.create(recording, out_dir=tmp_path)
    assert _names(tmp_path) == []


def test_a_reader_finds_all_photons_or_no_file(recording, tmp_path):
    """While the container is made again and again."""
    path = tmp_path / "x.pto"
    stop, made = threading.Event(), []

    def make():
        while not stop.is_set():
            with Measurement.create(recording, path=path) as measurement:
                _put(measurement, "t", 200_000)
            made.append(1)

    thread = threading.Thread(target=make)
    thread.start()
    seen, reads, end = set(), 0, time.monotonic() + 60.0
    try:
        while (len(made) < 8 or reads < 40) and time.monotonic() < end:
            try:
                seen.add(len(open_tttr(path, cache=False)))
                reads += 1
            except FileNotFoundError:
                time.sleep(0.002)
    finally:
        stop.set()
        thread.join()
    assert seen == {len(open_tttr(recording, cache=False))} and reads >= 40


def test_two_that_make_the_same_container_both_keep_their_results(recording, tmp_path):
    first = open_measurement(recording, tmp_path)
    done = []

    def second():
        with open_measurement(recording, tmp_path) as measurement:
            _put(measurement, "second")
        done.append(1)

    thread = threading.Thread(target=second)
    thread.start()
    time.sleep(0.3)
    assert not done  # it waits for the one that is making it
    with first:
        _put(first, "first")
    thread.join(60.0)
    with Measurement.open(tmp_path / f"{recording.stem}.pto") as stored:
        assert stored._f.find("first") and stored._f.find("second")
