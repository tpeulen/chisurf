"""The curve import dock: files cut into slices, one row per slice saying what it is."""

from __future__ import annotations

import pathlib
from typing import Any

import numpy as np

from chisurf.plugins.core.formats import curve_set as cs_mod
from chisurf.plugins.core.formats.core import curves as L
from chisurf.plugins.core.formats.curve_set import (
    KINDS,
    ROLES,
    CurveSetError,
    channel_polarization,
    write_curves_container,
)


def stored_setups() -> dict[str, dict]:
    """The detector setups of the store (MMFDB or JSON)."""
    try:
        from chisurf.core.data_io.detector_setups import load_detector_setups

        found = load_detector_setups()
    except Exception:  # noqa: BLE001 - no store is an empty list, not an error
        return {}
    setups = found.get("setups", found) if isinstance(found, dict) else {}
    return {str(k): v for k, v in setups.items() if isinstance(v, dict)}


class CurvesModel:
    #: The app that hosts the form, set by it (the workspace Input section's receive hook).
    workspace_input_app: Any

    def __init__(self) -> None:
        self.setups: dict[str, dict] = stored_setups()
        self.setup_name = next(iter(self.setups), "")
        self.info_path = ""
        self.layout = "auto"
        self.dx = 0.0
        self.output_path = ""
        self.rows: list[dict] = []
        self.slices: list[L.Slice] = []
        self.selected: dict | None = None
        #: Called with the path of every curve set written (the shell sends it on to the data list
        #: and to the tool the files were dropped on).
        self.on_written = None
        self.status_text = "Add curve files: pick them in Datasets or drop them here."

    # -- setup ---------------------------------------------------------------------------
    def setup_options(self) -> list[str]:
        return list(self.setups)

    @property
    def setup(self) -> dict:
        return self.setups.get(self.setup_name, {})

    def read_info_file(self, path: str = "") -> None:
        """Take the setup a Paris/Margarita info.txt states (*path*, else ``info_path``)."""
        self.info_path = str(path or self.info_path)
        name, setup = L.read_paris_info(self.info_path)
        self.setups[name] = setup
        self.setup_name = name
        self._check_rows()
        self.status_text = f"Setup {name!r} from {pathlib.Path(self.info_path).name}: " + ", ".join(
            f"{d} ch {d_['chs']}" for d, d_ in setup["detectors"].items()
        )

    def channel_choices(self) -> list[dict]:
        """Every channel of the setup, labelled with its detector and polarisation."""
        out = [{"value": "", "label": "—"}]
        for det, spec in (self.setup.get("detectors") or {}).items():
            for ch in spec.get("chs") or []:
                pol = channel_polarization(self.setup, det, ch)
                out.append({"value": f"{det}/{ch}", "label": f"{det} · ch {ch} · {pol}"})
        return out

    def columns(self) -> list[dict]:
        return [
            {"key": "use", "title": "Use", "width": 40, "editable": True},
            {"key": "file", "title": "File", "width": 180},
            {"key": "slice", "title": "Slice", "width": 90},
            {
                "key": "stated",
                "title": "File says",
                "width": 70,
                "tooltip": "The polarisation the file's layout states (VV/VH halves, a VV/VH footer).",
            },
            {
                "key": "kind",
                "title": "What it is",
                "width": 170,
                "editable": True,
                "choices": [{"value": k, "label": v.label} for k, v in KINDS.items()],
            },
            {
                "key": "channel",
                "title": "Channel",
                "width": 160,
                "editable": True,
                "choices": self.channel_choices(),
                "tooltip": "The setup channel the curve was recorded on; its polarisation follows from it.",
            },
            {
                "key": "channel2",
                "title": "Channel 2",
                "width": 160,
                "editable": True,
                "choices": self.channel_choices(),
                "tooltip": "The second channel of a curve recorded from two (an FCS cross-correlation; "
                "an anisotropy's VH).",
            },
            {
                "key": "role",
                "title": "Role",
                "width": 110,
                "editable": True,
                "choices": list(ROLES),
            },
            {"key": "sample", "title": "Sample", "width": 120, "editable": True},
            {
                "key": "window",
                "title": "PIE window",
                "width": 90,
                "editable": True,
                "choices": [""] + list(self.setup.get("windows") or {}),
            },
            {"key": "sum", "title": "Sum", "width": 90, "format": "%.0f"},
            {"key": "check", "title": "Check", "width": 240},
        ]

    # -- files ---------------------------------------------------------------------------
    def add_paths(self, paths) -> bool:
        added, problems = 0, []
        for path in [paths] if isinstance(paths, (str, pathlib.Path)) else list(paths or ()):
            try:
                cut = L.cut(path, "" if self.layout == "auto" else self.layout)
            except Exception as e:  # noqa: BLE001 - a file the layout cannot read is reported
                problems.append(f"{pathlib.Path(path).name}: {e}")
                continue
            for s in cut:
                self.slices.append(s)
                self.rows.append(
                    {
                        "id": len(self.rows),
                        "use": True,
                        "file": pathlib.Path(s.file).name,
                        "slice": s.label,
                        "stated": s.polarization,
                        "kind": "tcspc_decay",
                        "channel": "",
                        "channel2": "",
                        "role": "sample",
                        "sample": pathlib.Path(s.file).stem,
                        "window": "",
                        "sum": float(s.counts.sum()),
                        "check": "",
                        "detail": s.file,
                    }
                )
                added += 1
        self._check_rows()
        self.status_text = f"{added} curves added." + (
            " " + "; ".join(problems) if problems else ""
        )
        return added > 0

    def load_example(self) -> None:
        """A simulated decay with VV and VH in one column, cut and assigned, ready to be written."""
        from chisurf.core.settings import get_path
        from chisurf.plugins.core.formats import example

        curve, info = example.write_example(get_path("settings") / "demos" / "curve_import")
        self.clear()
        self.read_info_file(str(info))
        self.layout, self.dx = "halves", example.CHANNEL_WIDTH
        self.output_path = str(example.free_name(curve.parent))
        self.add_paths([curve])
        for row, channel in zip(self.rows, (example.PARALLEL, example.PERPENDICULAR)):
            row["channel"], row["sample"] = f"{example.DETECTOR}/{channel}", "example dye"
        self._check_rows()
        self.status_text = "Example: one file with two decays (VV, then VH) of a simulated dye."

    def recut(self) -> None:
        """Cut the files again under the chosen layout (the rows are reset)."""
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
        if not row.get("use"):
            return None
        channels = []
        for key in ("channel", "channel2"):
            if row.get(key):
                det, ch = str(row[key]).rsplit("/", 1)
                channels.append({"detector": det, "routing_channel": int(ch)})
        return {
            "kind": row["kind"],
            "sample": row.get("sample", ""),
            "role": row.get("role", ""),
            "channels": channels,
            "window": row.get("window", ""),
        }

    def _check_rows(self) -> None:
        valid = {c["value"] for c in self.channel_choices()}
        for row, s in zip(self.rows, self.slices):
            for key in ("channel", "channel2"):
                if row[key] and row[key] not in valid:
                    row[key] = ""
            m = self._mapping_of(row)
            if m is None:
                row["check"] = "not imported"
                continue
            try:
                one = L.import_curves(
                    [s],
                    [m],
                    self.setup_name,
                    self.setup,
                    {m["sample"]: ""} if m["sample"] else {},
                    dx=self.dx or None,
                )
            except CurveSetError as e:
                row["check"] = str(e).split(": ", 1)[-1]
                continue
            row["check"] = "ok" + "".join(f" {c['polarization']}" for c in one.curves[0].channels)

    def preview_series(self) -> list[dict]:
        rows = [self.selected] if self.selected else self.rows[:8]
        out = []
        for row in rows:
            s = self.slices[int(row["id"])]
            step = s.dt_ns or self.dx or 1.0
            out.append(
                {
                    "x": np.arange(s.counts.size) * step,
                    "y": np.maximum(s.counts, 0.5),
                    "name": f"{row['file']} {row['slice']}",
                }
            )
        return out

    # -- write ---------------------------------------------------------------------------
    def build(self) -> cs_mod.CurveSet:
        samples = {r["sample"]: r["sample"] for r in self.rows if r.get("use") and r.get("sample")}
        return L.import_curves(
            self.slices,
            [self._mapping_of(r) for r in self.rows],
            self.setup_name,
            self.setup,
            samples,
            dx=self.dx or None,
        )

    def enabled(self, name: str) -> bool:
        """The buttons that work on the listed curves wait for one."""
        if name in ("write", "recut", "clear"):
            return bool(self.slices)
        if name == "read_info_file":
            return bool(str(self.info_path).strip())
        return True

    def write(self) -> pathlib.Path | None:
        if not self.output_path:
            first = next((s.file for s in self.slices), "")
            self.output_path = str(pathlib.Path(first).with_suffix(".curves.pto")) if first else ""
        try:
            path = write_curves_container(self.output_path, self.build())
        except (CurveSetError, FileExistsError, ValueError) as e:
            self.status_text = f"Not written: {e}"
            return None
        self.status_text = f"Written: {path}"
        if callable(self.on_written):
            self.on_written(path)
        return path

    @staticmethod
    def layout_options() -> list[str]:
        return ["auto", *L.LAYOUTS]
