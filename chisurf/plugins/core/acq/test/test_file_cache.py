"""The Record window's cached JSON files: a file the program has written is read again."""

from __future__ import annotations

import json
import os

import pytest

from chisurf.plugins.core.acq.live import file_cache


@pytest.mark.parametrize("read", [file_cache.read_json, file_cache.read_json_lines])
def test_two_writes_within_one_tick_of_the_clock_are_both_read(tmp_path, read):
    """Picking "ATTO 655 (COOH)" and at once "Alexa Fluor 647" (the same length) writes two files
    of equal size, on Linux often with the same modification time: the old pick came back."""
    path = tmp_path / "picks.json"

    def write(dye: str) -> None:
        path.write_text(json.dumps({"red_dye": dye}), encoding="utf-8")
        os.utime(path, ns=(10**18, 10**18))
        file_cache.forget(path)

    write("ATTO 655 (COOH)")
    before, size = read(path), path.stat().st_size
    write("Alexa Fluor 647")
    assert path.stat().st_size == size and path.stat().st_mtime_ns == 10**18
    after = read(path)
    if read is file_cache.read_json_lines:
        (before,), (after,) = before, after
    assert before == {"red_dye": "ATTO 655 (COOH)"}
    assert after == {"red_dye": "Alexa Fluor 647"}
