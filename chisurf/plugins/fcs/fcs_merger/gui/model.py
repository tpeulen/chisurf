"""Qt-free state of the FCS curve merger.

The curves of a correlation folder, which of them are used, the highlighted one, the
target file and the merge. Reading and averaging are the core's
(:mod:`chisurf.core.fluorescence.fcs.merge`); this model adds the screening table, the
lag-grid check the average needs, and the target name derived from the folder.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from emtk.i18n import tr

from chisurf.core.fluorescence.fcs.merge import _correlation_from_cor_array

from ..api import compute_average_correlations, save_mean_correlation


def target_for(folder) -> str:
    """The default target: ``<parent>/<sanitised folder name>.cor``."""
    folder = Path(folder)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", folder.stem)
    if not stem or stem in {".", "..", "_"}:
        stem = "correlation"
    return str(folder.parent / f"{stem}.cor")


def channel_rates(curve) -> tuple[float, float]:
    """CR A and CR B in kHz: a channel's counts over the duration (half the total rate as a fallback)."""
    duration = float(curve.get("duration", 0.0))
    try:
        if duration <= 0:
            return 0.0, 0.0
        return (
            float(curve["channel_a"]["counts"]) / duration / 1000.0,
            float(curve["channel_b"]["counts"]) / duration / 1000.0,
        )
    except (KeyError, TypeError):
        half = float(curve.get("count_rate", 0.0)) / 2.0
        return half, half


def read_folder(folder):
    """``(curves, paths, skipped)`` of a folder's ``*.json.gz`` then ``*.cor`` chunks, each group sorted by name."""
    from chisurf.plugins.core.formats.zipped import open_maybe_zipped

    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f"{folder} is not a folder.")
    curves, paths, skipped = read_files(
        sorted(folder.glob("*.json.gz")) + sorted(folder.glob("*.cor"))
    )
    if not curves:
        raise ValueError(f"No readable .cor or .json.gz curves in {folder}.")
    return curves, paths, skipped


def read_files(files):
    """``(curves, paths, skipped)`` of the ``.json.gz`` / ``.cor`` curve files *files*, in order."""
    from chisurf.plugins.core.formats.zipped import open_maybe_zipped

    curves, paths, skipped = [], [], []
    for path in (Path(f) for f in files):
        try:
            if path.name.endswith(".json.gz"):
                with open_maybe_zipped(path) as stream:
                    curve = json.load(stream)
            else:
                curve = _correlation_from_cor_array(np.loadtxt(str(path), delimiter="\t"))
        except Exception as exc:  # noqa: BLE001 - a bad chunk is listed, the rest load
            skipped.append(f"{path.name}: {exc}")
            continue
        curves.append(curve)
        paths.append(str(path))
    if curves:
        validate(curves)
    return curves, paths, skipped


def validate(curves):
    """Refuse curves the average cannot combine: unequal or non-finite lag grids."""
    axis = None
    for curve in curves:
        x = np.asarray(curve["x"], dtype=float)
        y = np.asarray(curve["y"], dtype=float)
        if x.ndim != 1 or y.ndim != 1 or len(x) != len(y) or len(x) < 2:
            raise ValueError(
                "Each correlation needs matching one-dimensional lag and correlation arrays."
            )
        if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            raise ValueError("Correlation data must contain finite lag times and values.")
        if axis is not None and (
            len(x) != len(axis) or not np.allclose(x, axis, rtol=1e-9, atol=0)
        ):
            raise ValueError("Curves must share the same lag grid; resample before averaging.")
        axis = x


#: What to do while there is no curve.
NO_CURVES = "No curves yet: select correlation curves above, or load the example."


class MergerModel:
    """The curves on screen and the merge of the used ones."""

    def __init__(self):
        self.correlations = []
        self.paths = []
        self.use = []
        self.selected = -1
        self.folder = ""
        self.output = ""
        self.status, self.status_tip = NO_CURVES, ""
        self.error = ""
        #: How the curves were computed (:mod:`chisurf.core.fluorescence.fcs.provenance`), handed on by the
        #: correlator; ``None`` for curves read from files, whose record names those files instead.
        self.provenance = None
        self._rows = []

    # -- curves ------------------------------------------------------------------------
    def set_correlations(self, correlations, source_folder=None, paths=None, provenance=None):
        """Show *correlations* (all used); a source folder sets the folder and the default target. *provenance* is the
        record of how they were computed (the correlator's), written with the merge as its settings file."""
        validate(correlations)
        self.provenance = provenance
        self.correlations = list(correlations)
        self.paths = (
            list(paths) if paths else [f"chnk-{i:04}" for i in range(len(self.correlations))]
        )
        self.use = [True] * len(self.correlations)
        self.selected = 0 if self.correlations else -1
        if source_folder:
            self.folder = str(source_folder)
            self.output = target_for(source_folder)
        self.status_tip = ""
        self.status = tr(
            "{n} curves. Untick those that do not belong, then press Add to ChiSurf."
        ).format(n=len(self.correlations))
        self._rebuild()

    def clear(self):
        self.correlations, self.paths, self.use, self.selected = [], [], [], -1
        self.provenance = None
        self.folder = self.output = self.error = ""
        self.status, self.status_tip = NO_CURVES, ""
        self._rebuild()

    @property
    def labels(self):
        return [Path(path).name for path in self.paths]

    @property
    def mean_correlation(self):
        """The average of the used curves; of all of them when none is used."""
        chosen = [c for c, used in zip(self.correlations, self.use) if used] or self.correlations
        return compute_average_correlations(chosen) if chosen else None

    def n_used(self):
        return sum(self.use) if any(self.use) else len(self.use)

    # -- the table ---------------------------------------------------------------------
    def _rebuild(self):
        rows = []
        for i, (curve, path) in enumerate(zip(self.correlations, self.paths)):
            rate_a, rate_b = channel_rates(curve)
            rows.append(
                {
                    "index": i,
                    "use": bool(self.use[i]),
                    "file": Path(path).stem,
                    "cr_a": rate_a,
                    "cr_b": rate_b,
                    "duration": float(curve.get("duration", 0.0)),
                    "path": str(path),
                    "muted": not self.use[i],
                }
            )
        self._rows = rows  # a new list: the table rebinds on its identity

    def curve_rows(self):
        return self._rows

    def cell_editable(self, record, key):
        return key == "use"

    def use_edited(self, record, key, value):
        if key == "use":
            self.use[record["index"]] = bool(value)
            self._rebuild()

    @property
    def selected_row(self):
        """The table row of the highlighted curve (``{}``: none), which the table marks."""
        return self._rows[self.selected] if 0 <= self.selected < len(self._rows) else {}

    @selected_row.setter
    def selected_row(self, record):
        self.select_curve(record)

    def select_curve(self, record):
        if isinstance(record, dict) and record:
            self.selected = record["index"]

    def toggle_curve(self, record):
        """A double click toggles a curve in or out of the merge."""
        if isinstance(record, dict):
            index = record["index"]
            self.use[index] = not self.use[index]
            self._rebuild()

    def remove_curve(self, record):
        if not isinstance(record, dict):
            return
        index = record["index"]
        for values in (self.correlations, self.paths, self.use):
            values.pop(index)
        self.selected = min(self.selected, len(self.correlations) - 1)
        self._rebuild()

    # -- output ------------------------------------------------------------------------
    def save(self, filename=None):
        mean = self.mean_correlation
        if mean is None:
            raise ValueError("Load curves before saving a merge.")
        target = Path(filename or self.output or "")
        if not str(filename or self.output or "").strip():
            raise ValueError("Set a target file first.")
        save_mean_correlation(mean, target, self.merge_record())
        return target

    def merge_record(self):
        """The settings record of the merge: the correlator's (which pieces were averaged added), or for curves read
        from files, those files."""
        from chisurf.core.fluorescence.fcs.provenance import complete_inputs, file_entry, new_record

        chosen = [i for i, used in enumerate(self.use) if used] or list(range(len(self.use)))
        merge = {
            "used": [i in chosen for i in range(len(self.use))],
            "chunks": [self.correlations[i].get("chunk", i) for i in chosen],
        }
        if self.provenance is not None:
            return complete_inputs({**self.provenance, "merge": merge})
        files = [Path(p) for p in self.paths if Path(p).is_file()]
        return new_record(
            "correlations" if files else "unknown",
            inputs=[file_entry(p) for p in files],
            merge=merge,
        )

    # -- persisted state ---------------------------------------------------------------
    def export_state(self):
        return {
            "folder": self.folder,
            "output": self.output,
            "use": list(self.use),
            "selected": self.selected,
        }
