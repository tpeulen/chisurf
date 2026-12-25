"""Export analysis results (tables) and their measurement into one ``.pto`` container.

The other writers of this plugin start from other software's files (curves, legacy burst
folders). This one starts from results that already exist as tables -- a burst table a script
wrote as CSV, a column mapping in memory -- and writes them into a container with what makes
them reproducible: the dictionary terms of each table (artifact kind, operation type, row
grain, algorithm), the complete settings of the operation, the units and mmCIF items of the
columns, the lineage from the photon stream, and optionally the sample metadata.

The raw files of the measurement are referenced as sidecars by default (``raw_data="sidecar"``):
the container sits beside them and records their names, sizes and sha256; ``"embed"`` copies
them in.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

__all__ = ["read_csv_columns", "tables_to_pto"]

#: what a table entry of :func:`tables_to_pto` may hold
TABLE_KEYS = {
    "name",
    "path",
    "table",
    "artifact_kind",
    "operation_type",
    "row_grain",
    "algorithm",
    "parameters",
    "units",
    "items",
    "derived_from_previous",
}


def read_csv_columns(path: str | Path) -> dict[str, np.ndarray]:
    """``{column: array}`` of a CSV file with a header line; numeric columns as float64
    (int64 when every value is integral), the others as str."""
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"{path}: no rows")
    out: dict[str, np.ndarray] = {}
    for col in rows[0]:
        vals = [r[col] for r in rows]
        try:
            arr = np.array([float(v) for v in vals])
        except ValueError:
            out[col] = np.array(vals, dtype=str)
            continue
        if (
            np.all(np.isfinite(arr))
            and np.all(arr == np.round(arr))
            and all("." not in v for v in vals)
        ):
            out[col] = arr.astype(np.int64)
        else:
            out[col] = arr
    return out


def tables_to_pto(
    out: str | Path,
    tables: Sequence[Mapping[str, Any]],
    *,
    raw: Iterable[str | Path] = (),
    raw_data: str = "sidecar",
    title: str = "",
    metadata: Mapping[str, Any] | str | None = None,
) -> Path:
    """Write *tables* (and the measurement *raw*) into the container *out*.

    Parameters
    ----------
    out : str or Path
        The container to write (``.pto``). An existing file is replaced.
    tables : sequence of mappings
        One per table: ``name``; ``path`` (a CSV file) or ``table`` (anything
        ``Measurement.put_table`` takes); ``artifact_kind``, ``operation_type`` and
        ``row_grain`` (dictionary terms, required); optionally ``algorithm``,
        ``parameters`` (the complete settings), ``units`` and ``items`` (per column)
        and ``derived_from_previous`` (link the table to the one before it rather than
        to the photon stream).
    raw : iterable of paths, optional
        The instrument files of the measurement (split files in name order). Without
        them the container holds the results only.
    raw_data : {"sidecar", "embed"}
        How the raw files are carried.
    title : str, optional
        Human title of the container.
    metadata : mapping or str, optional
        Sample/measurement metadata (``Measurement.put_metadata``).

    Returns
    -------
    Path
        The written container.
    """
    from chisurf.plugins.core.formats.pto import Measurement

    out = Path(out)
    for t in tables:
        unknown = set(t) - TABLE_KEYS
        if unknown:
            raise ValueError(f"table {t.get('name', '?')}: unknown keys {sorted(unknown)}")
        for key in ("name", "artifact_kind", "operation_type", "row_grain"):
            if not t.get(key):
                raise ValueError(f"table {t.get('name', '?')}: '{key}' is required")
        if ("path" in t) == ("table" in t):
            raise ValueError(f"table {t['name']}: give exactly one of 'path' and 'table'")
    raw = [Path(r) for r in raw]
    if out.exists():
        out.unlink()
    if raw:
        m = Measurement.create(raw, out_dir=out.parent, title=title or out.stem, raw_data=raw_data)
    else:
        m = Measurement.create_empty(out, title=title or out.stem)
    written = Path(m.path)
    try:
        previous = getattr(m, "_instrument_uid", None)
        for t in tables:
            data = read_csv_columns(t["path"]) if "path" in t else t["table"]
            parent = (
                previous if t.get("derived_from_previous") else getattr(m, "_instrument_uid", None)
            )
            uid = m.put_table(
                t["name"],
                data,
                artifact_kind=t["artifact_kind"],
                operation_type=t["operation_type"],
                row_grain=t["row_grain"],
                algorithm=t.get("algorithm", ""),
                parameters=t.get("parameters"),
                derived_from=parent,
                units=t.get("units"),
                items=t.get("items"),
            )
            previous = uid
        if metadata:
            m.put_metadata(metadata)
        m.commit()
    finally:
        m.close()
    if written != out:
        written.replace(out)
    return out
