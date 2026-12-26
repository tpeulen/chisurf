"""Read a JSON (or JSON-lines) file again only when it changed.

The Record window draws many times a second and its reference panels look at a handful of
small files -- the steps, the calibration results, the reference dyes, the run history. Reading
and parsing them on every look cost milliseconds a frame (tens on the instrument PC, which made
the window stutter during a run). The parsed content is kept with the file's modification time
and size and read again only when either changes. What it returns is shared: callers that
change it copy it first.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

_CACHE: dict[tuple[str, str], tuple[tuple[int, int], Any]] = {}


#: how long a file's stamp is taken as current: a stat costs ~80 us on Windows and the window
#: asks a few dozen times a frame; a change shows within this
STAMP_TTL_S = 0.5
_STAMPS: dict[str, tuple[float, tuple[int, int] | None]] = {}


def _stamp(path: Path) -> tuple[int, int] | None:
    import time

    now = time.monotonic()
    hit = _STAMPS.get(str(path))
    if hit is not None and now - hit[0] < STAMP_TTL_S:
        return hit[1]
    try:
        st = path.stat()
        value = (st.st_mtime_ns, st.st_size)
    except OSError:
        value = None
    _STAMPS[str(path)] = (now, value)
    return value


def forget(path) -> None:
    """Read *path* again at the next look (after writing it).

    The parsed content goes too, not only the stamp: two writes within one tick of the file
    system's clock leave the same time, and with content of the same length the same stamp.
    """
    name = str(Path(path))
    _STAMPS.pop(name, None)
    for key in [k for k in _CACHE if k[0] == name]:
        _CACHE.pop(key, None)


def _cached(path, kind: str, parse: Callable[[str], Any], default: Any) -> Any:
    path = Path(path)
    stamp = _stamp(path)
    if stamp is None:
        return default
    key = (str(path), kind)
    hit = _CACHE.get(key)
    if hit is not None and hit[0] == stamp:
        return hit[1]
    try:
        value = parse(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    _CACHE[key] = (stamp, value)
    return value


def read_json(path, default: Any = None) -> Any:
    """The parsed JSON of *path* (shared, do not change it), or *default*."""
    return _cached(path, "json", json.loads, default)


def read_json_lines(path) -> list:
    """The parsed lines of a JSON-lines file (unreadable lines left out; shared)."""

    def parse(text: str) -> list:
        out = []
        for line in text.splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    return _cached(path, "jsonl", parse, [])


def stamp(path) -> tuple[int, int] | None:
    """The file's (modification time, size): a key for what was computed from it."""
    return _stamp(Path(path))


__all__ = ["forget", "read_json", "read_json_lines", "stamp"]
