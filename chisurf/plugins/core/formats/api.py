"""The formats plugin's API: what scripts and other tools call."""

from __future__ import annotations

import pathlib

from chisurf.plugins.core.formats.core.curves import (
    LAYOUTS,
    Slice,
    cut,
    import_curves,
    read_paris_info,
)
from chisurf.plugins.core.formats.core.ingest import Item, ingest
from chisurf.plugins.core.formats.curve_set import CurveSet, write_curves_container
from chisurf.plugins.core.formats.pto_export import read_csv_columns, tables_to_pto

__all__ = [
    "CURVE_LAYOUTS",
    "Item",
    "curves_to_pto",
    "cut",
    "formats",
    "import_curves",
    "ingest",
    "read_csv_columns",
    "read_setup",
    "tables_to_pto",
]

CURVE_LAYOUTS = LAYOUTS

#: Setup files of other software, by reader name.
SETUP_READERS = {"paris_info": read_paris_info}


def formats() -> dict[str, dict[str, str]]:
    """What the plugin reads: ``{"curve layouts": {name: description}, "setup files": {...}}``."""
    return {
        "curve layouts": dict(LAYOUTS),
        "setup files": {"paris_info": (read_paris_info.__doc__ or "Paris").strip().splitlines()[0]},
    }


def read_setup(path: str | pathlib.Path, reader: str = "paris_info") -> tuple[str, dict]:
    """``(name, setup)`` of a setup file of other software, as a ChiSurf detector setup."""
    return SETUP_READERS[reader](path)


def curves_to_pto(
    files: list[str | pathlib.Path],
    mapping: list[dict | None],
    out: str | pathlib.Path,
    setup: tuple[str, dict],
    samples: dict[str, str] | None = None,
    layout: str = "",
    dx: float | None = None,
) -> pathlib.Path:
    """Cut *files* (``layout``; sniffed when empty), say what each slice is by *mapping* (one
    entry per slice, files in order; see :func:`import_curves`) and write the curve set *out*."""
    slices: list[Slice] = [s for f in files for s in cut(f, layout)]
    samples = samples or {m["sample"]: m["sample"] for m in mapping if m}
    cs: CurveSet = import_curves(slices, mapping, *setup, samples, dx=dx)
    return write_curves_container(out, cs)
