"""A read-only open that meets a writer half way through a commit waits for it, then reads.

Readers take no lock, so a reader in one thread (or process) opening a container another is
committing to read it as damaged ("an element at ... could not be read") -- Burst Analysis's
background steps did exactly that on a second measurement. ``Measurement.open`` now waits for the
writer's lock and opens again under it; a file that still cannot be opened raises as before.
"""

from __future__ import annotations

import threading
import time
import types

import pytest

from chisurf.plugins.core.formats import pto


class _Lock:
    held = threading.Event()

    def __init__(self, path):
        self.path = path

    def acquire(self):
        if _Lock.held.is_set():
            raise _Fake.PtoLockedError("locked")

    def release(self):
        pass


class _Fake(types.SimpleNamespace):
    class PtoLockedError(RuntimeError):
        pass


def _fake(fail_first: int, opened: list):
    class _File:
        calls = 0

        def open(self, path, writable):
            _File.calls += 1
            opened.append(time.monotonic())
            return _File.calls > fail_first

        def error(self):
            return "damaged: an element at 20622 could not be read"

    return _Fake(PtoFile=_File, PtoWriteLock=_Lock, PtoLockedError=_Fake.PtoLockedError)


def test_a_reader_waits_for_the_writer_and_opens(monkeypatch):
    opened: list = []
    fake = _fake(1, opened)
    monkeypatch.setattr(pto, "_tttrlib", lambda: fake)
    monkeypatch.setattr(pto, "_primary_uid", lambda handle: 0)
    _Lock.held.set()
    release_at = time.monotonic() + 0.3
    threading.Timer(0.3, _Lock.held.clear).start()
    m = pto.Measurement.open("x.pto")
    assert m is not None and len(opened) == 2
    assert opened[1] >= release_at - 0.01  # the second open came after the writer let go


def test_a_damaged_file_still_raises(monkeypatch):
    opened: list = []
    fake = _fake(10, opened)
    monkeypatch.setattr(pto, "_tttrlib", lambda: fake)
    _Lock.held.clear()
    with pytest.raises(pto.PtoMfdbError, match="damaged"):
        pto.Measurement.open("x.pto")
    assert len(opened) == 2  # once, and once more under the lock


def test_writers_queue_only_inside_queue_writers(monkeypatch):
    """A second writer is refused at once (test_container_writer_lock); inside
    ``queue_writers`` it waits for the first one instead."""
    opened: list = []
    fake = _fake(0, opened)
    monkeypatch.setattr(pto, "_tttrlib", lambda: fake)
    monkeypatch.setattr(pto, "_primary_uid", lambda handle: 0)
    _Lock.held.set()
    with pytest.raises(pto.PtoMfdbError):
        pto.Measurement.open("x.pto", writable=True)
    threading.Timer(0.3, _Lock.held.clear).start()
    start = time.monotonic()
    with pto.queue_writers(5.0):
        m = pto.Measurement.open("x.pto", writable=True)
    assert m is not None and time.monotonic() - start >= 0.25


def test_a_writer_of_this_process_is_waited_for_another_is_refused(monkeypatch):
    """Two threads of one process take turns on a container; a writer of another process is
    refused at once (test_container_writer_lock)."""
    import os

    holder = {"pid": os.getpid()}

    class _Locked(_Lock):
        def acquire(self):
            if _Lock.held.is_set():
                raise _Fake.PtoLockedError(f"x.pto is open for writing by pid {holder['pid']}.")

    opened: list = []
    fake = _fake(0, opened)
    fake.PtoWriteLock = _Locked
    monkeypatch.setattr(pto, "_tttrlib", lambda: fake)
    monkeypatch.setattr(pto, "_primary_uid", lambda handle: 0)
    _Lock.held.set()
    threading.Timer(0.3, _Lock.held.clear).start()
    assert pto.Measurement.open("x.pto", writable=True) is not None  # waited for this process
    holder["pid"] = os.getpid() + 1
    _Lock.held.set()
    try:
        with pytest.raises(pto.PtoMfdbError):
            pto.Measurement.open("x.pto", writable=True)
    finally:
        _Lock.held.clear()


def test_a_queued_writer_also_waits_for_the_container_itself(tmp_path):
    """The lock beside the container is a file its holder unlocks, then removes, so of three
    writers two can hold one each for a moment; the container refuses the second of them. Burst
    Analysis's background steps lost the burst variance that way."""
    path = tmp_path / "m000.pto"
    with pto.Measurement.create_empty(path):
        pass
    first = pto._tttrlib().PtoFile()
    assert first.open(str(path), True), first.error()  # a writer, and the lock is free
    try:
        with pytest.raises(pto.PtoMfdbError, match="open for writing elsewhere"):
            pto.Measurement.open(path, writable=True)  # not queued: refused at once
        with pytest.raises(pto.PtoMfdbError, match="open for writing elsewhere"):
            with pto.queue_writers(0.3):
                pto.Measurement.open(path, writable=True)
        closing = threading.Timer(0.3, first.close)
        closing.start()
        start = time.monotonic()
        with pto.queue_writers(30.0), pto.Measurement.open(path, writable=True) as m:
            assert time.monotonic() - start >= 0.25
            assert m is not None
        closing.join()
    finally:
        first.close()


def _without_tags(raw: bytes) -> bytes:
    """The container *raw* inside a commit: its newest Tags element already given up (a Void)."""
    at = raw.rindex(b"\x12\x54\xc3\x67")
    width = 9 - raw[at + 4].bit_length()  # octets of the element's size field
    size = int.from_bytes(raw[at + 4 : at + 4 + width], "big") & ((1 << 7 * width) - 1)
    rest = 4 + width + size - 9
    return raw[:at] + b"\xec\x01" + rest.to_bytes(7, "big") + raw[at + 9 :]


def test_a_reader_inside_a_commit_does_not_take_the_tags_for_missing(tmp_path):
    """A commit gives the old tags up before it writes the new ones. A reader in between got every
    object and no word about them: Burst variance then said the search "holds no burst table"."""
    import numpy as np

    from chisurf.core.datastore import store_from_arrays

    path = tmp_path / "m000.pto"
    with pto.Measurement.create_empty(path) as m:
        uid = m.put_table(
            "run/bi4_bur/m000.bur",
            store_from_arrays({"First Photon": np.arange(5.0)}),
            artifact_kind="burst_table",
            operation_type="burst_selection",
            row_grain="burst",
            parameters={},
        )
    whole = path.read_bytes()
    path.write_bytes(_without_tags(whole))
    start = time.monotonic()
    with pto.Measurement.open(path) as m:  # nobody writes: a file without tags is read as it is
        assert "run/bi4_bur/m000.bur" in [a.name for a in m.artifacts()]
        assert not m.tag(uid, "_mmfdb_operation.operation_type")
    assert time.monotonic() - start < 2.0

    writer = pto._tttrlib().PtoWriteLock(str(path))
    writer.acquire()

    def finish():
        path.write_bytes(whole)
        writer.release()

    done = threading.Timer(0.3, finish)
    done.start()
    with pto.Measurement.open(path) as m:
        assert m.tag(uid, "_mmfdb_operation.operation_type") == "burst_selection"
    done.join()

    # the writer goes on after its commit: the tags are read as soon as they are there
    path.write_bytes(_without_tags(whole))
    writer.acquire()
    done = threading.Timer(0.3, path.write_bytes, (whole,))
    done.start()
    start = time.monotonic()
    try:
        with pto.Measurement.open(path) as m:
            assert m.tag(uid, "_mmfdb_operation.operation_type") == "burst_selection"
        assert time.monotonic() - start < 5.0
    finally:
        done.join()
        writer.release()
