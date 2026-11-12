"""The decay import dock: files cut into slices, one mapping row per slice."""

from __future__ import annotations

import pathlib
from typing import Any

from chisurf.core.fio.fluorescence.decay_set import (
    ROLES, DecaySetError, channel_polarization, write_decay_set,
)
from chisurf.plugins.core.formats.core import decays as L

INFO_FILE = "(setup of an info file)"


def stored_setups() -> dict[str, dict]:
    """The detector setups of the store (MMFDB or JSON)."""
    try:
        from chisurf.core.data_io.detector_setups import load_detector_setups

        found = load_detector_setups()
    except Exception:  # noqa: BLE001 - no store is an empty list, not an error
        return {}
    setups = found.get("setups", found) if isinstance(found, dict) else {}
    return {str(k): v for k, v in setups.items() if isinstance(v, dict)}


class DecaysModel:
    def __init__(self) -> None:
        self.setups: dict[str, dict] = stored_setups()
        self.setup_name = next(iter(self.setups), "")
        self.info_path = ""
        self.layout = "auto"
        self.dt_ns = 0.0
        self.output_path = ""
        self.rows: list[dict] = []
        self.slices: list[L.Slice] = []
        self.selected: dict | None = None
        self.status_text = "Add decay files: pick them in Datasets or drop them here."

    # -- setup ---------------------------------------------------------------------------
    def setup_options(self) -> list[str]:
        return list(self.setups)

    @property
    def setup(self) -> dict:
        return self.setups.get(self.setup_name, {})

    def read_info_file(self) -> None:
        """Take the setup a Paris/Margarita info.txt states (``info_path``)."""
        name, setup = L.read_paris_info(self.info_path)
        self.setups[name] = setup
        self.setup_name = name
        self._check_rows()
        self.status_text = (f"Setup {name!r} from {pathlib.Path(self.info_path).name}: "
                            + ", ".join(f"{d} ch {d_['chs']}" for d, d_ in setup["detectors"].items()))

    def channel_choices(self) -> list[dict]:
        """Every channel of the setup, labelled with its detector and polarisation."""
        out = [{"value": "", "label": "— not imported —"}]
        for det, spec in (self.setup.get("detectors") or {}).items():
            for ch in spec.get("chs") or []:
                pol = channel_polarization(self.setup, det, ch)
                out.append({"value": f"{det}/{ch}", "label": f"{det} · ch {ch} · {pol}"})
        return out

    def window_choices(self) -> list[str]:
        return [""] + list(self.setup.get("windows") or {})

    def columns(self) -> list[dict]:
        return [
            {"key": "file", "title": "File", "width": 200},
            {"key": "slice", "title": "Decay", "width": 90},
            {"key": "stated", "title": "File says", "width": 70,
             "tooltip": "The polarisation the file's layout states (VV/VH halves, a VV/VH footer)."},
            {"key": "channel", "title": "Detector channel", "width": 170, "editable": True,
             "choices": self.channel_choices(),
             "tooltip": "The setup channel this decay was recorded on; its polarisation follows from it."},
            {"key": "role", "title": "Role", "width": 110, "editable": True, "choices": list(ROLES)},
            {"key": "sample", "title": "Sample", "width": 120, "editable": True},
            {"key": "window", "title": "PIE window", "width": 90, "editable": True,
             "choices": self.window_choices()},
            {"key": "counts", "title": "Counts", "width": 90, "format": "%.0f"},
            {"key": "check", "title": "Check", "width": 220},
        ]

    # -- files ---------------------------------------------------------------------------
    def add_paths(self, paths) -> bool:
        added = 0
        problems = []
        for path in [paths] if isinstance(paths, (str, pathlib.Path)) else list(paths or ()):
            try:
                cut = L.cut(path, "" if self.layout == "auto" else self.layout)
            except Exception as e:  # noqa: BLE001 - a file the layout cannot read is reported
                problems.append(f"{pathlib.Path(path).name}: {e}")
                continue
            for s in cut:
                self.slices.append(s)
                self.rows.append({"id": len(self.rows), "file": pathlib.Path(s.file).name,
                                  "slice": s.label, "stated": s.polarization, "channel": "",
                                  "role": "sample", "sample": pathlib.Path(s.file).stem, "window": "",
                                  "counts": float(s.counts.sum()), "check": "", "detail": s.file})
                added += 1
        self._check_rows()
        self.status_text = f"{added} decays added." + (" " + "; ".join(problems) if problems else "")
        return added > 0

    def recut(self) -> None:
        """Cut the files again under the chosen layout (the mapping of their rows is reset)."""
        files = list(dict.fromkeys(s.file for s in self.slices))
        self.rows, self.slices = [], []
        self.add_paths(files)

    def clear(self) -> None:
        self.rows, self.slices, self.selected = [], [], None
        self.status_text = "Cleared."

    # -- table ---------------------------------------------------------------------------
    def edited(self, record: dict, key: str, value: Any) -> None:
        self.rows[int(record["id"])][key] = value
        self._check_rows()

    def select(self, record: dict | None) -> None:
        self.selected = record

    def _mapping_of(self, row: dict) -> dict | None:
        if not row.get("channel"):
            return None
        det, ch = str(row["channel"]).rsplit("/", 1)
        return {"sample": row.get("sample", ""), "role": row.get("role", ""), "detector": det,
                "routing_channel": int(ch), "window": row.get("window", "")}

    def _check_rows(self) -> None:
        valid = {c["value"] for c in self.channel_choices()}
        for row, s in zip(self.rows, self.slices):
            if row["channel"] and row["channel"] not in valid:
                row["channel"] = ""
            m = self._mapping_of(row)
            if m is None:
                row["check"] = "not imported"
                continue
            pol = channel_polarization(self.setup, m["detector"], m["routing_channel"])
            if s.polarization and s.polarization != pol:
                row["check"] = f"file says {s.polarization}, channel is {pol}"
            elif not m["sample"]:
                row["check"] = "no sample"
            else:
                row["check"] = f"ok ({pol})"

    def preview_series(self) -> list[dict]:
        import numpy as np

        rows = [self.selected] if self.selected else self.rows[:8]
        out = []
        for row in rows:
            s = self.slices[int(row["id"])]
            dt = s.dt_ns or self.dt_ns or 1.0
            out.append({"x": np.arange(s.counts.size) * dt, "y": np.maximum(s.counts, 0.5),
                        "name": f"{row['file']} {row['slice']}"})
        return out

    # -- write ---------------------------------------------------------------------------
    def build(self):
        samples = {r["sample"]: r["sample"] for r in self.rows if r.get("channel") and r.get("sample")}
        return L.import_decays(self.slices, [self._mapping_of(r) for r in self.rows], self.setup_name,
                               self.setup, samples, dt_ns=self.dt_ns or None)

    def write(self) -> pathlib.Path | None:
        if not self.output_path:
            first = next((s.file for s in self.slices), "")
            self.output_path = str(pathlib.Path(first).with_suffix(".decays.pto")) if first else ""
        try:
            path = write_decay_set(self.output_path, self.build())
        except (DecaySetError, FileExistsError, ValueError) as e:
            self.status_text = f"Not written: {e}"
            return None
        self.status_text = f"Written: {path}"
        return path


def layout_options() -> list[str]:
    return ["auto", *L.LAYOUTS]


DecaysModel.layout_options = staticmethod(layout_options)
