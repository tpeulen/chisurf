"""One writer at a time, per container, across processes.

Nothing stopped two processes opening the same container for writing at once.
Both succeeded instantly, neither was told, and the last to commit decided what
the file said. A running ChiSurf and a script reaching the same measurement is
not an exotic case — it is what happens when someone re-runs an analysis while
the app that produced it is still open.

Readers are deliberately unaffected: a viewer must not be locked out by an
analysis, and reading a container mid-write is the pre-existing behaviour that
the commit-on-exit design already accounts for.
"""

from __future__ import annotations

import multiprocessing as mp
from pathlib import Path

import pytest

from chisurf.plugins.core.formats.pto import Measurement

DATA = (
    Path(__file__).resolve().parents[2]
    / "chisurf"
    / "plugins"
    / "burst"
    / "burst_selection"
    / "tests"
    / "data"
    / "bh_spc132_sm_dna"
)
SPC = DATA / "m000.spc"

pytestmark = pytest.mark.skipif(not SPC.exists(), reason="no BH SPC test data")


@pytest.fixture
def container(tmp_path: Path) -> Path:
    from chisurf.plugins.core.tttr_to_pto import api as pto_api

    source = tmp_path / SPC.name
    source.write_bytes(SPC.read_bytes())
    return pto_api.convert(source)


def _open_writable(path, queue):
    """Open for writing in a *separate process*, and report what happened."""
    try:
        from chisurf.plugins.core.formats.pto import Measurement as M

        with M.open(path, writable=True):
            queue.put(("ok", ""))
    except Exception as exc:  # noqa: BLE001
        queue.put((type(exc).__name__, str(exc)))


def test_a_second_writer_is_refused_and_told_who_has_it(container: Path):
    """And refused soon: a writer that waits for long looks like one that hung."""
    ctx = mp.get_context("spawn")
    queue = ctx.Queue()

    with Measurement.open(container, writable=True):
        process = ctx.Process(target=_open_writable, args=(str(container), queue))
        process.start()
        process.join(60)
        assert not process.is_alive(), "the second writer blocked instead of failing"
        kind, message = queue.get(timeout=10)

    assert kind == "PtoMfdbError", f"expected a refusal, got {kind}: {message}"
    assert "open for writing by" in message
    assert "pid" in message, "the refusal must name the holder"


def test_a_reader_is_never_locked_out(container: Path):
    """A viewer must not be blocked by an analysis writing beside it."""
    with Measurement.open(container, writable=True):
        with Measurement.open(container, writable=False) as reader:
            assert reader.artifacts()


def test_embedding_in_a_project_waits_for_the_writer(container: Path, tmp_path: Path):
    """A project that takes data out of a container half way through a commit waits for the commit."""
    import threading
    import time

    import tttrlib

    from chisurf.core.project.pto import _local_source
    from chisurf.plugins.core.formats.address import join_address

    with Measurement.open(container) as reader:
        name = next(o.name for o in reader._f.objects())
    whole = container.read_bytes()
    lock = tttrlib.PtoWriteLock(str(container))
    lock.acquire()
    container.write_bytes(whole[:40])  # what a reader sees while the writer is at it

    def finish():
        time.sleep(0.4)
        container.write_bytes(whole)
        lock.release()

    writer = threading.Thread(target=finish)
    writer.start()
    try:
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        assert _local_source(str(join_address(container, name)), scratch).stat().st_size > 0
    finally:
        writer.join()


def test_the_lock_is_released_when_the_writer_finishes(container: Path):
    """A lock outliving its handle blocks the next writer for the process's life."""
    with Measurement.open(container, writable=True):
        pass
    with Measurement.open(container, writable=True):
        pass  # would raise if the first had not released

    assert not Path(str(container) + ".lock").exists(), "the sidecar was left behind"


def test_the_lock_is_released_when_the_writer_raises(container: Path):
    """The failure path is the one that strands a lock."""
    with pytest.raises(RuntimeError):
        with Measurement.open(container, writable=True):
            raise RuntimeError("boom")

    with Measurement.open(container, writable=True):
        pass


def test_two_analyses_of_one_measurement_do_not_race(container: Path):
    """The case this came from: a re-run while the first is still writing."""
    import numpy as np

    from chisurf.core.datastore import store_from_arrays

    with Measurement.open(container, writable=True) as first:
        first.put_table(
            "probe",
            store_from_arrays({"n": np.arange(10, dtype=np.int64)}),
            artifact_kind="burst_table",
            operation_type="burst_selection",
            row_grain="burst",
        )
        ctx = mp.get_context("spawn")
        queue = ctx.Queue()
        process = ctx.Process(target=_open_writable, args=(str(container), queue))
        process.start()
        process.join(60)
        kind, _message = queue.get(timeout=10)
    assert kind == "PtoMfdbError"

    # And the first writer's own result survived, which is the point.
    with Measurement.open(container, writable=False) as reader:
        assert reader.get_store("probe") is not None


def _write_many(path, who: str, count: int, begin=None, failed=None) -> None:
    """Write *count* small results into the container at *path*, each with a writable open of its own."""
    import numpy as np

    from chisurf.core.datastore import store_from_arrays

    if begin is not None:
        begin.wait(60)
    for i in range(count):
        try:
            with Measurement.open(path, writable=True) as m:
                m.put_table(
                    f"{who}_{i}",
                    store_from_arrays({"n": np.full(3, i, dtype=np.int64)}),
                    artifact_kind="burst_table",
                    operation_type="burst_selection",
                    row_grain="burst",
                )
        except Exception as exc:  # noqa: BLE001 - the test shows them all
            failed.put(f"{who}_{i}: {type(exc).__name__}: {exc}")


def test_writers_of_the_program_take_turns_and_lose_nothing(tmp_path: Path):
    """Threads and worker processes that write many small results into one container.

    tttrlib's refusal does not always name the writer: between the lock and the number written into
    it, it says "another process". The second writer then took it for another program and gave up.
    """
    import threading

    path = tmp_path / "m000.pto"
    with Measurement.create_empty(path):
        pass
    count = 12
    ctx = mp.get_context("spawn")
    failed, begin = ctx.Queue(), ctx.Event()
    writers = [
        threading.Thread(target=_write_many, args=(path, f"thread{k}", count, begin, failed))
        for k in range(3)
    ] + [
        ctx.Process(target=_write_many, args=(path, f"process{k}", count, begin, failed))
        for k in range(2)
    ]
    for writer in writers:
        writer.start()
    begin.set()
    for writer in writers:
        writer.join(240)
        assert not writer.is_alive()
    lost = []
    while not failed.empty():
        lost.append(failed.get())
    assert not lost
    with Measurement.open(path) as reader:
        names = {o.name.split(".")[0] for o in reader._f.objects()}
    expected = {f"thread{k}_{i}" for k in range(3) for i in range(count)}
    expected |= {f"process{k}_{i}" for k in range(2) for i in range(count)}
    assert not expected - names
    assert not Path(f"{path}.lock").exists()


@pytest.mark.parametrize("unnamed", [0, 5, None])
def test_a_refusal_without_a_name_is_asked_again(monkeypatch, tmp_path: Path, unnamed):
    """*unnamed* refusals say "another process", as while the holder writes its number: the writer
    asks again. A holder that never gives its number is refused after the time of another program."""
    import os
    import time

    from chisurf.plugins.core.formats import pto

    path = tmp_path / "m000.pto"
    with Measurement.create_empty(path):
        pass
    tttrlib = pto._tttrlib()
    asked = []

    class Lock(tttrlib.PtoWriteLock):
        def acquire(self):
            asked.append(time.monotonic())
            if unnamed is None or len(asked) <= unnamed:
                raise tttrlib.PtoLockedError(f"{path} is open for writing by another process.")
            if len(asked) <= unnamed + 3:
                raise tttrlib.PtoLockedError(f"{path} is open for writing by pid {os.getpid()}.")
            return super().acquire()

    monkeypatch.setattr(tttrlib, "PtoWriteLock", Lock)
    # Eight refusals take a busy computer longer than the half second.
    monkeypatch.setattr(pto, "FOREIGN_WRITER_S", 0.5 if unnamed is None else 60.0)
    if unnamed is None:
        with pytest.raises(pto.PtoMfdbError, match="another process"):
            Measurement.open(path, writable=True)
        assert 0.4 < asked[-1] - asked[0] < 5.0
    else:
        with Measurement.open(path, writable=True):
            pass


def test_another_program_is_named_after_a_short_time(tmp_path: Path):
    """A script that holds the container is reported with its number and its name, not waited for."""
    import subprocess
    import sys
    import time

    from chisurf.plugins.core.formats.pto import PtoMfdbError

    path = tmp_path / "m000.pto"
    with Measurement.create_empty(path):
        pass
    script = tmp_path / "other_program.py"
    script.write_text(
        "import sys, tttrlib\n"
        "with tttrlib.PtoWriteLock(sys.argv[1]):\n"
        "    print('held', flush=True)\n"
        "    sys.stdin.readline()\n",
        encoding="utf-8",
    )
    other = subprocess.Popen(
        [sys.executable, str(script), str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    try:
        assert other.stdout.readline().strip() == b"held"
        start = time.monotonic()
        with pytest.raises(PtoMfdbError, match=f"pid {other.pid}"):
            Measurement.open(path, writable=True)
        assert time.monotonic() - start < 10.0
    finally:
        other.communicate(b"\n", timeout=60)
    with Measurement.open(path, writable=True):  # free again
        pass
