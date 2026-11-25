"""The Record tool's user modes, read from ``user_modes.json``.

A mode is data: what it shows (instrument detail, the expert docks, extra docks) and what a run
does in it (writes photons, drives the laser, may only be switched between runs, runs the
guided wizard). The code asks these properties, never a mode's name -- a new mode is a new entry
in the JSON file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILE = HERE / "user_modes.json"


@dataclass(frozen=True)
class UserMode:
    """One user mode (see the JSON file's ``_comment`` for each property)."""

    key: str
    title: str = ""
    description: str = ""
    instrument_detail: bool = True
    expert: bool = False
    writes_photons: bool = True
    laser_follows_run: bool = False
    laser_on_at_start: bool = True
    modal: bool = False
    wizard: bool = False
    live_edit: bool = False
    docks: tuple = field(default_factory=tuple)
    calibration: str = ""
    badge: str = ""
    requires_references: bool = False
    requires_operator: bool = False
    alignment: bool = False


@lru_cache(maxsize=4)
def _load(path: str) -> tuple[tuple[str, ...], dict[str, UserMode]]:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    known = {f.name for f in fields(UserMode)} - {"key"}
    modes = {}
    for key, spec in (doc.get("modes") or {}).items():
        values = {k: v for k, v in (spec or {}).items() if k in known}
        values["docks"] = tuple(values.get("docks") or ())
        modes[str(key)] = UserMode(key=str(key), **values)
    order = tuple(k for k in doc.get("order") or modes if k in modes)
    return order, modes


def modes(path: Path = FILE) -> dict[str, UserMode]:
    return _load(str(path))[1]


def order(path: Path = FILE) -> tuple[str, ...]:
    return _load(str(path))[0]


def get(key: str, path: Path = FILE) -> UserMode:
    """The mode *key*; the first mode for an unknown key."""
    all_modes = modes(path)
    return all_modes.get(key) or all_modes[order(path)[0]]


__all__ = ["FILE", "UserMode", "get", "modes", "order"]
