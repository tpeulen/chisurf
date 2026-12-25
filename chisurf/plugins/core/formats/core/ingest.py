"""What a dropped file is, before anything reads it: the formats plugin's sorting of drops.

Every path becomes an :class:`Item` -- its workspace kind, its data type, the metadata the file
itself states, and whether it needs mapping first. A curve that is not in a curve set states no
setup channels; a Paris/Margarita info file is a setup; everything else
ChiSurf already reads is passed on with what was learned about it. A curve ChiSurf can read but
that states no setup channels is passed on too (``channels_stated`` false): the receiving tool
decides -- one that takes only curve sets gets it mapped first. A file whose format cannot be told
needs mapping. A curve set states what each curve is; its summary is the item's metadata.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass, field

from chisurf.plugins.core.formats.core.curves import is_paris_info, read_paris_info, sniff_layout


@dataclass
class Item:
    path: str
    kind: str
    data_type: str = ""
    metadata: dict = field(default_factory=dict)
    needs_mapping: bool = False
    reason: str = ""
    channels_stated: bool = True

    @property
    def ready(self) -> bool:
        return not self.needs_mapping and self.kind != "setup_file"


def _curve_set_summary(path: str) -> dict:
    from chisurf.plugins.core.formats.curve_set import read_curves_container

    cs = read_curves_container(path)
    return {
        "setup": cs.setup_name,
        "samples": dict(cs.samples),
        "curves": [
            {
                "kind": c.kind,
                "sample": c.sample,
                "role": c.role,
                "channels": c.channels,
                "x_units": c.x_units,
                "y_units": c.y_units,
                "description": c.description,
            }
            for c in cs.curves
        ],
    }


def ingest_one(path: str | pathlib.Path) -> Item:
    from chisurf.core.registry.data_types import data_type
    from chisurf.plugins.core.formats.classify import classify, curve_reader

    path = str(path)
    found = data_type(path)
    type_id = found.id if found else ""
    kind = classify(path)
    if found is not None and getattr(found, "pto_profile", "") == "ChiSurf.CurveSet":
        try:
            return Item(path, "curve_set", type_id, _curve_set_summary(path))
        except Exception as e:  # noqa: BLE001 - a broken set is reported, not passed on
            return Item(path, "curve_set", type_id, needs_mapping=True, reason=str(e))
    if kind != "curve":
        return Item(path, kind, type_id)
    if is_paris_info(path):
        name, setup = read_paris_info(path)
        return Item(path, "setup_file", type_id, {"setup_name": name, "setup": setup})
    reader = curve_reader(path)
    if reader is not None and reader[0] != "TCSPC":
        return Item(
            path,
            kind,
            type_id,
            {"experiment": reader[0], "file_type": reader[1], "settings": reader[2]},
        )
    meta: dict = {"layout": sniff_layout(path)}
    if reader is None:
        return Item(
            path,
            "curve",
            type_id,
            meta,
            needs_mapping=True,
            reason="format not recognised",
            channels_stated=False,
        )
    meta.update(experiment=reader[0], file_type=reader[1], settings=reader[2])
    return Item(
        path, "decay", type_id, meta, reason="a curve without setup channels", channels_stated=False
    )


def ingest(paths) -> list[Item]:
    """One :class:`Item` per path, in order."""
    return [ingest_one(p) for p in ([paths] if isinstance(paths, (str, pathlib.Path)) else paths)]
