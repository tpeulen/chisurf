"""BinaryCIF burst tables using MMFDB dictionary categories.

The interoperable ``_mmfdb_burst`` category follows the T4L deposition format.
The current dictionary has no burst item for every detector and gated fit
column. To avoid losing them, the exact source columns are additionally kept
in a canonical ``_mmfdb_artifact.data_json`` record.
Readers that only understand ``_mmfdb_burst`` still see the standard fields;
:func:`read_burst_bcif` also reconstructs the complete original table. No
detector is renamed to green/red without an explicit dictionary mapping.

The caller supplies the real analysis provenance. It is embedded unchanged in
an artifact's metadata JSON; a canonical provenance-operation row is added when
an operation identity is provided. This preserves recorded provenance but does
not infer information absent from the source.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from chisurf.core.datastore import (
    as_store,
    column_names,
    column_values,
    row_count,
    store_from_arrays,
)

# Only mappings with identical meaning and units are automatic. All other
# columns, including arbitrary detector names, remain in their original form.
_SOURCE_ITEMS = {
    "First File": "file",
    "Last File": "last_file",
    "First Photon": "first_photon",
    "Last Photon": "last_photon",
    "Duration (ms)": "duration_ms",
    "Number of Photons": "n_photons",
}
_CANONICAL = (
    "file",
    "last_file",
    "first_photon",
    "last_photon",
    "mean_macro_time_ms",
    "duration_ms",
    "n_photons",
    "n_photons_green",
    "n_photons_red",
    *(f"n_photons_ch{i}" for i in range(8)),
    "tau_green",
    "gamma_green",
    "rho_green",
    "r_scatter_green",
    "r_experimental_green",
    "mle_fitted_green",
    "fret_efficiency",
)
_INTEGER = {
    "id",
    "first_photon",
    "last_photon",
    "n_photons",
    "n_photons_green",
    "n_photons_red",
    *(f"n_photons_ch{i}" for i in range(8)),
    "mle_fitted_green",
}


def _json(value: Any) -> str:
    # ASCII escapes preserve non-ASCII labels across BinaryCIF implementations
    # that count string offsets in bytes rather than Unicode code points.
    return json.dumps(
        value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")
    )


def _cif_number(value):
    """Keep recorded calibration precision in text and BinaryCIF writers."""
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Non-finite recorded calibration or resolution")
    return format(value, ".17g")


def _column_document(store, index: int) -> dict:
    """Encode values and validity without confusing missing values with NaN."""
    column = store[index]
    values = np.asarray(column_values(store, index, masked_as_nan=False))
    valid = np.asarray(column.mask_numpy(), dtype=bool) if column.has_mask() else None
    items, special = [], {}
    for i, original in enumerate(values):
        value = original.item() if isinstance(original, np.generic) else original
        if isinstance(value, float) and not math.isfinite(value):
            special[str(i)] = "nan" if math.isnan(value) else "+inf" if value > 0 else "-inf"
            value = None
        if value is not None and not isinstance(value, (str, bool, int, float)):
            raise TypeError(
                f"Unsupported value in column {column_names(store)[index]!r}: {type(value).__name__}"
            )
        items.append(value)
    return {
        "dtype": str(values.dtype),
        "values": items,
        "special": special,
        "valid": valid.tolist() if valid is not None else None,
    }


def _items(table) -> tuple[Any, dict[str, str]]:
    store = as_store(table)
    names = column_names(store)
    mapping = {}
    for name in names:
        target = _SOURCE_ITEMS.get(name, name if name in _CANONICAL else None)
        if target:
            if target in mapping:
                raise ValueError(f"Multiple source columns map to _mmfdb_burst.{target}")
            mapping[target] = name
    if not {"first_photon", "last_photon"} <= mapping.keys():
        raise ValueError("Burst tables require First Photon and Last Photon")
    return store, mapping


def write_burst_bcif(
    path, table, *, provenance: Mapping[str, Any], block: str = "bursts", _binary: bool = True
) -> Path:
    """Write one burst table and its recorded provenance to BinaryCIF.

    ``first_photon`` and ``last_photon`` are inclusive, zero-based source indices.
    The returned path is written only after the complete file has been encoded.
    """
    import io

    import ihm
    import ihm.format
    import ihm.format_bcif

    if not isinstance(provenance, Mapping):
        raise TypeError("provenance must be the recorded provenance mapping")
    provenance_json = _json(dict(provenance))
    store, mapping = _items(table)
    names = column_names(store)
    n = row_count(store)
    data = {name: _column_document(store, i) for i, name in enumerate(names)}
    for name in (mapping["first_photon"], mapping["last_photon"]):
        doc = data[name]
        if doc["special"] or (doc["valid"] is not None and not all(doc["valid"])):
            raise ValueError(f"Missing or non-finite photon index in {name}")
    first = data[mapping["first_photon"]]["values"]
    last = data[mapping["last_photon"]]["values"]
    first_files = data[mapping["file"]]["values"] if "file" in mapping else [None] * n
    last_files = data[mapping["last_file"]]["values"] if "last_file" in mapping else first_files

    def photon_index(value):
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return value >= 0
        return isinstance(value, float) and bool(
            np.isfinite(value) and 0 <= value <= 2**53 and int(value) == value
        )

    for row, (a, b, f, g) in enumerate(zip(first, last, first_files, last_files), start=1):
        if not photon_index(a) or not photon_index(b) or (f == g and b < a):
            raise ValueError(
                f"Invalid photon bounds at burst row {row}: {a!r}, {b!r} ({f!r}, {g!r})"
            )
    items = ["id", *mapping]
    columns = {item: data[name]["values"] for item, name in mapping.items()}
    for item in _INTEGER & columns.keys():
        source = data[mapping[item]]
        normalized: list[int | None] = []
        for index, value in enumerate(columns[item]):
            if (source["valid"] is not None and not source["valid"][index]) or str(index) in source[
                "special"
            ]:
                normalized.append(None)
            elif photon_index(value):
                normalized.append(int(value))
            else:
                raise ValueError(
                    f"Invalid integer value in {mapping[item]} at burst row {index + 1}: {value!r}"
                )
        columns[item] = normalized
    # BinaryCIF ByteArray has no int64. Encode large integers as decimal strings
    # so a standards-aware reader can parse the dictionary's integer item exactly.
    for item in _INTEGER & columns.keys():
        if any(isinstance(v, int) and not -(2**31) <= v < 2**31 for v in columns[item]):
            columns[item] = [str(v) if v is not None else None for v in columns[item]]
    output = io.BytesIO() if _binary else io.StringIO()
    writer = ihm.format_bcif.BinaryCifWriter(output) if _binary else ihm.format.CifWriter(output)
    writer.start_block(str(block))
    settings = provenance.get("settings") or {}
    detectors = settings.get("detectors") if isinstance(settings, dict) else None
    detector_ids = {}
    window_ids = {}
    windows: dict = {}
    if isinstance(detectors, dict) and detectors:
        setup_id = "burst_setup"
        with writer.loop("_mmfdb_setup", ["setup_id", "name"]) as loop:
            loop.write(
                setup_id=setup_id, name=str(settings.get("selected_setup") or "Recorded setup")
            )
        with writer.loop(
            "_mmfdb_setup_detector_channel",
            ["id", "setup_id", "name", "channels", "micro_time_ranges", "g_factor", "l1", "l2"],
        ) as loop:
            for detector_id, (name, detector) in enumerate(detectors.items(), start=1):
                if not isinstance(detector, dict):
                    raise ValueError(f"Invalid detector definition for {name!r}")
                channels = detector.get("chs", detector.get("channels"))
                ranges = detector.get("micro_time_ranges")
                detector_ids[str(name)] = detector_id
                loop.write(
                    id=detector_id,
                    setup_id=setup_id,
                    name=str(name),
                    channels=_json(channels) if channels is not None else None,
                    micro_time_ranges=_json(ranges) if ranges is not None else None,
                    g_factor=_cif_number(detector.get("g_factor")),
                    l1=_cif_number(detector.get("l1")),
                    l2=_cif_number(detector.get("l2")),
                )
        window_record = settings.get("windows") or settings.get("micro_time_windows") or {}
        windows = window_record.get("windows", {}) if isinstance(window_record, dict) else {}
        if isinstance(windows, dict) and windows:
            with writer.loop(
                "_mmfdb_setup_pie_window",
                ["id", "setup_id", "name", "start", "end", "micro_time_resolution"],
            ) as loop:
                for window_id, (name, bounds) in enumerate(windows.items(), start=1):
                    if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
                        raise ValueError(f"Invalid micro-time window for {name!r}")
                    start, stop = bounds
                    if not photon_index(start) or not photon_index(stop) or stop <= start:
                        raise ValueError(f"Invalid micro-time window for {name!r}")
                    # tttrlib uses [start, stop); this dictionary's end is inclusive.
                    window_ids[str(name)] = window_id
                    loop.write(
                        id=window_id,
                        setup_id=setup_id,
                        name=str(name),
                        start=int(start),
                        end=int(stop) - 1,
                        micro_time_resolution=_cif_number(
                            window_record.get("micro_time_resolution_ps")
                        ),
                    )
    with writer.loop("_mmfdb_burst", items) as loop:
        for i in range(n):
            burst = {item: values[i] for item, values in columns.items()}
            for item, name in mapping.items():
                doc = data[name]
                if (doc["valid"] is not None and not doc["valid"][i]) or str(i) in doc["special"]:
                    burst[item] = ihm.unknown
                elif not _binary and isinstance(burst[item], float):
                    # python-ihm's default text writer rounds floats to three
                    # decimals; preserve the measured value in the CIF item.
                    burst[item] = format(burst[item], ".17g")
            loop.write(id=i + 1, **burst)
    from chisurf.core.support.units import canonical
    from chisurf.plugins.core.formats.fluorescence.burst_folder_import import dictionary_columns

    terms = dictionary_columns()
    import re

    with writer.loop(
        "_mmfdb_column",
        ["name", "item", "units", "artifact_id", "detector_channel_id", "pie_window_id"],
    ) as loop:
        for name in names:
            term: str | None = next(
                (f"_mmfdb_burst.{k}" for k, v in mapping.items() if v == name), None
            )
            term = term or terms.get(name, {}).get("term")
            unit = canonical(terms.get(name, {}).get("units", "")) or None
            # Link only exact, unambiguous detector labels already present in
            # the setup. Never guess channel identity from a colour alias.
            matches = [
                identifier for label, identifier in detector_ids.items() if f"({label})" in name
            ]
            of_detector: int | None = matches[0] if len(matches) == 1 else None
            of_window: int | None = None
            gate = re.fullmatch(r"S (.+?) (.+?) \((?:photons|kHz)\) \| (\d+):(\d+)", name)
            if gate:
                gate_name, channel, start, stop = gate.groups()
                if (
                    gate_name in window_ids
                    and channel in detector_ids
                    and list(windows[gate_name]) == [int(start), int(stop)]
                ):
                    of_detector, of_window = detector_ids[channel], window_ids[gate_name]
            loop.write(
                name=name,
                item=term,
                units=unit,
                artifact_id="burst_table",
                detector_channel_id=of_detector,
                pie_window_id=of_window,
            )
    with writer.loop(
        "_mmfdb_artifact",
        [
            "artifact_id",
            "artifact_kind",
            "data_format",
            "row_grain",
            "storage_mode",
            "metadata_json",
            "data_json",
        ],
    ) as loop:
        # A single canonical artifact stores the entire original table, including
        # named columns not currently described by _mmfdb_burst.
        loop.write(
            artifact_id="burst_table",
            artifact_kind="burst_table",
            data_format="json",
            row_grain="burst",
            storage_mode="embedded_json",
            metadata_json=provenance_json,
            data_json=_json({"columns": [{"name": name, **data[name]} for name in names]}),
        )
    operation_id = provenance.get("operation_id")
    if operation_id is not None:
        with writer.loop(
            "_mmfdb_provenance_operation",
            [
                "ordinal",
                "operation_id",
                "operation_type",
                "software_package",
                "software_version",
                "algorithm",
                "settings_hash",
                "settings_json",
            ],
        ) as loop:
            loop.write(
                ordinal=1,
                operation_id=str(operation_id),
                operation_type=provenance.get("operation_type") or provenance.get("operation"),
                software_package=provenance.get("software_package"),
                software_version=provenance.get("software_version"),
                algorithm=provenance.get("algorithm"),
                settings_hash=provenance.get("settings_hash"),
                settings_json=_json(provenance.get("settings") or {}),
            )
    writer.flush()
    target = Path(path)
    if not _binary:
        target.write_text(str(output.getvalue()), encoding="utf-8")
        return target
    # python-ihm currently encodes all floating columns as float32. Preserve
    # the measured values as float64, as in the T4L BinaryCIF writer.
    import msgpack

    packed = msgpack.unpackb(output.getvalue(), raw=False)
    for data_block in packed.get("dataBlocks", []):
        for category in data_block.get("categories", []):
            for column in category.get("columns", []):
                for encoding in column.get("data", {}).get("encoding", []):
                    if encoding.get("kind") != "StringArray":
                        continue
                    # python-ihm writes Unicode string offsets as character
                    # positions, but BinaryCIF offsets address UTF-8 bytes.
                    offsets = ihm.format_bcif._decode(
                        encoding["offsets"], encoding["offsetEncoding"]
                    )
                    text = encoding["stringData"]
                    byte_offsets = [len(text[: int(offset)].encode("utf-8")) for offset in offsets]
                    encoding["offsets"] = np.asarray(byte_offsets, dtype="<i4").tobytes()
                    encoding["offsetEncoding"] = [{"kind": "ByteArray", "type": 3}]
            if category.get("name") != "_mmfdb_burst":
                continue
            for column in category.get("columns", []):
                item = column["name"]
                if item not in columns or item in _INTEGER or item in {"file", "last_file"}:
                    continue
                source = data[mapping[item]]
                values = [
                    0.0
                    if v is None
                    or str(i) in source["special"]
                    or (source["valid"] is not None and not source["valid"][i])
                    else float(v)
                    for i, v in enumerate(columns[item])
                ]
                column["data"] = {
                    "data": np.asarray(values, dtype="<f8").tobytes(),
                    "encoding": [{"kind": "ByteArray", "type": 33}],
                }
    target.write_bytes(msgpack.packb(packed, use_bin_type=True))
    return target


def write_burst_cif(path, table, *, provenance: Mapping[str, Any], block: str = "bursts") -> Path:
    """Write the same dictionary-defined burst data as text mmCIF."""
    return write_burst_bcif(path, table, provenance=provenance, block=block, _binary=False)


class _Rows:
    """IHM BinaryCIF category handler with explicit dictionary item names."""

    not_in_file = omitted = unknown = None

    def __init__(self, keys, integers=(), floats=()):
        self._keys = list(keys)
        self._int_keys, self._float_keys, self._bool_keys = (
            frozenset(integers),
            frozenset(floats),
            frozenset(),
        )
        self.rows = []

    def __call__(self, *values):
        self.rows.append(dict(zip(self._keys, values)))


def read_burst_bcif(path) -> tuple[Any, dict]:
    """Read a ChiSurf or T4L BinaryCIF burst table and its available provenance."""
    import ihm.format_bcif
    import msgpack

    artifact = _Rows(["artifact_id", "artifact_kind", "data_format", "metadata_json", "data_json"])
    keys = ["id", *_CANONICAL]
    # IHM's integer callback narrows to int32 and its string callback formats
    # floating-point arrays to six digits. Read numeric indices as doubles and
    # string-encoded indices as text, preserving both T4L and ChiSurf files.
    raw = msgpack.unpackb(Path(path).read_bytes(), raw=False)
    category: dict = next(
        (
            c
            for block in raw.get("dataBlocks", [])
            for c in block.get("categories", [])
            if c.get("name") == "_mmfdb_burst"
        ),
        {},
    )
    string_columns = {
        c["name"]
        for c in category.get("columns", [])
        if any(e.get("kind") == "StringArray" for e in c["data"].get("encoding", []))
    }
    numeric = set(keys) - {"file", "last_file"} - string_columns
    burst = _Rows(keys, floats=numeric)
    operation = _Rows(
        [
            "ordinal",
            "operation_id",
            "operation_type",
            "software_package",
            "software_version",
            "algorithm",
            "settings_json",
        ],
        integers=["ordinal"],
    )
    with Path(path).open("rb") as stream:
        reader = ihm.format_bcif.BinaryCifReader(
            stream,
            {
                "_mmfdb_burst": burst,
                "_mmfdb_artifact": artifact,
                "_mmfdb_provenance_operation": operation,
            },
        )
        while reader.read_file():
            pass
    if not burst.rows:
        raise ValueError("BinaryCIF contains no _mmfdb_burst rows")
    saved = next(
        (
            row
            for row in artifact.rows
            if row.get("artifact_id") == "burst_table" and row.get("data_json")
        ),
        None,
    )
    if saved:
        document = json.loads(saved["data_json"])
        columns: dict[str, Any] = {}
        for item in document["columns"]:
            values = list(item["values"])
            for i, value in item.get("special", {}).items():
                values[int(i)] = {"nan": np.nan, "+inf": np.inf, "-inf": -np.inf}[value]
            dtype = item["dtype"]
            columns[item["name"]] = np.asarray(values, dtype=object if dtype == "object" else dtype)
        store = store_from_arrays(columns)
        for i, item in enumerate(document["columns"]):
            if item.get("valid") is not None:
                store[i].set_mask(np.asarray(item["valid"], dtype=np.uint8))
        return store, json.loads(saved.get("metadata_json") or "{}")

    # T4L's public files carry standard _mmfdb_burst columns, with no extra payload.
    def integer(value):
        from decimal import Decimal

        number = Decimal(str(value))
        if number != number.to_integral_value():
            raise ValueError(f"Non-integer value in a burst-index column: {value!r}")
        return int(number)

    columns = {
        key: [
            (integer(row[key]) if key in _INTEGER and row[key] is not None else row[key])
            for row in burst.rows
        ]
        for key in keys
        if any(row[key] is not None for row in burst.rows)
    }
    return store_from_arrays(columns), {"operations": operation.rows} if operation.rows else {}
