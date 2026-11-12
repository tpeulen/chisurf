"""The formats plugin's API: what scripts and other tools call."""

from __future__ import annotations

import pathlib

from chisurf.core.fio.fluorescence.decay_set import DecaySet, write_decay_set
from chisurf.plugins.core.formats.core.decays import LAYOUTS, Slice, cut, import_decays, read_paris_info

__all__ = ["DECAY_LAYOUTS", "cut", "decays_to_pto", "formats", "import_decays", "read_setup"]

DECAY_LAYOUTS = LAYOUTS

#: Setup files of other software, by reader name.
SETUP_READERS = {"paris_info": read_paris_info}


def formats() -> dict[str, dict[str, str]]:
    """What the plugin reads: ``{"decay layouts": {name: description}, "setup files": {...}}``."""
    return {"decay layouts": dict(LAYOUTS),
            "setup files": {"paris_info": read_paris_info.__doc__.strip().splitlines()[0]}}


def read_setup(path: str | pathlib.Path, reader: str = "paris_info") -> tuple[str, dict]:
    """``(name, setup)`` of a setup file of other software, as a ChiSurf detector setup."""
    return SETUP_READERS[reader](path)


def decays_to_pto(files: list[str | pathlib.Path], mapping: list[dict | None], out: str | pathlib.Path,
                  setup: tuple[str, dict], samples: dict[str, str] | None = None, layout: str = "",
                  dt_ns: float | None = None) -> pathlib.Path:
    """Cut *files* (``layout``; sniffed when empty), place the slices by *mapping* (one entry per
    slice, files in order) and write the decay set *out*."""
    slices: list[Slice] = [s for f in files for s in cut(f, layout)]
    samples = samples or {m["sample"]: m["sample"] for m in mapping if m}
    ds: DecaySet = import_decays(slices, mapping, *setup, samples, dt_ns=dt_ns)
    return write_decay_set(out, ds)
