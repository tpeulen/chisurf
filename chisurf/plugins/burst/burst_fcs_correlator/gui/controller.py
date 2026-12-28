"""Native burst FCS orchestration, settings and result browser."""

import copy
import json
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from threading import Event
from typing import Any

import numpy as np

from chisurf.core.support.messages import error_line
from chisurf.plugins.core.formats.address import canonical_address
from chisurf.plugins.core.pto_inspector.core import RunPickerMixin

from ..core import algorithms as core
from .view_model import _BurstFcsModel

#: The schema this tool's saved settings and pairs files carry (setups of the Datasets workspace).
SETTINGS_SCHEMA = "chisurf.tool/burst_fcs_correlator/1"


class BurstFcsController(RunPickerMixin):
    """Files, pairs and computation of the window.

    A ``.pto`` among the inputs is a measurement container: the Runs table lists its burst searches and the one
    picked is the burst table that is correlated (:meth:`select_run`); the photons are the container's own.
    """

    run_picker_attr = "run_container"
    #: The correlation curves of the last run, as exported (one dict per curve).
    _curves: list[dict[str, Any]]

    @property
    def run_container(self) -> str:
        """The first input that is a ``.pto`` (or a run in one); the Runs table lists its runs."""
        from chisurf.plugins.core.formats.analysis_path import is_container_path

        return next((p for p in self.files if is_container_path(p)), "")

    def select_run(self, row) -> None:
        """Correlate the run picked in the Runs table: it replaces the container's entry among the inputs."""
        if self.running:
            return
        super().select_run(row)
        if not self.run_path:
            return
        from chisurf.plugins.core.formats.analysis_path import (
            is_container_path,
            split_container_path,
        )

        container = split_container_path(self.run_path)[0]
        for i, path in enumerate(self.files):
            if is_container_path(path) and split_container_path(path)[0] == container:
                if path != self.run_path:
                    if path in self.unchecked:
                        self.unchecked.discard(path)
                        self.unchecked.add(self.run_path)
                    self.files[i] = self.run_path
                    self._curves, self._model._selected = [], None
                    self.status = f"Run {Path(self.run_path).name} selected."
                break

    def __init__(self):
        self._model = _BurstFcsModel()
        self.files = []
        self._curves = []
        self._pair_presets = [
            {
                "pair_name": "donor_ACF",
                "chs_a": [0, 8],
                "chs_b": [0, 8],
                "micro_a": [],
                "micro_b": [],
            }
        ]
        self.enabled_pairs = {"donor_ACF"}
        self.pairs_text = json.dumps(self._pair_presets, indent=2)
        self.unchecked: set[str] = set()
        self.progress = 0.0
        self.selected_file = None
        self.status = "Choose burst files and channel pairs, then Run FCS."
        self.running = False
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="burst-fcs")
        self._future = None
        self._cancel = Event()
        self.selection_ranges: dict[str, list[tuple[int, int]]] = {}
        self.selection_label = ""
        self.selection_artifact = None

    def add_files(self, paths):
        for path in map(canonical_address, paths):
            if path not in self.files:
                self.files.append(path)
                self.unchecked.discard(path)

    def checked_files(self):
        """The listed inputs that are ticked."""
        return [p for p in self.files if p not in self.unchecked]

    def check_all(self):
        self.unchecked.clear()

    def check_none(self):
        self.unchecked = set(self.files)

    def remove_files(self, paths):
        for path in list(paths):
            if path in self.files:
                self.files.remove(path)
            self.unchecked.discard(path)
            self.selection_ranges.pop(str(path), None)

    def clear(self):
        """Forget the inputs and every curve."""
        self.files, self._curves, self._model._selected = [], [], None
        self.unchecked = set()
        self.selection_ranges.clear()
        self.selection_label = ""
        self.selection_artifact = None
        self.status = "Inputs and results cleared."

    def pairs_from_setup(self, setup_name, detectors):
        """Channel pairs of a detector setup: its saved FCS pairs, else one auto-correlation per detector."""
        from chisurf.core.fluorescence.fcs.channel_setups import load_fcs_channel_setups

        detectors = detectors or {}
        saved = []
        try:
            block = (load_fcs_channel_setups().get("setups", {}) or {}).get(setup_name or "", {})
            saved = block.get("pairs", []) if isinstance(block, dict) else []
        except Exception:  # a missing store is the same as no saved pairs
            saved = []
        pairs = []
        for pair in saved:
            a, b = str(pair.get("channel_a", "")), str(pair.get("channel_b", ""))
            da, db = detectors.get(a, {}), detectors.get(b, {}) or detectors.get(a, {})
            chs_a, chs_b = (
                list(da.get("chs", []) or []),
                list(db.get("chs", []) or da.get("chs", []) or []),
            )
            if not chs_a or not chs_b:
                continue
            name = str(pair.get("name", "")) or (f"{a}x{b}" if a != b else f"{a}_ACF")
            pairs.append(
                {
                    "pair_name": name,
                    "chs_a": chs_a,
                    "chs_b": chs_b,
                    "micro_a": list(da.get("micro_time_ranges", []) or []),
                    "micro_b": list(db.get("micro_time_ranges", []) or []),
                }
            )
        if not pairs:
            pairs = [
                {
                    "pair_name": f"{n}_ACF",
                    "chs_a": list(d.get("chs", [])),
                    "chs_b": list(d.get("chs", [])),
                    "micro_a": list(d.get("micro_time_ranges", []) or []),
                    "micro_b": list(d.get("micro_time_ranges", []) or []),
                }
                for n, d in detectors.items()
                if d.get("chs")
            ]
        return pairs

    def adopt_setup(self, setup_name, detectors):
        """Use the pairs of a detector setup (replaces the list)."""
        pairs = self.pairs_from_setup(setup_name, detectors)
        if not pairs:
            self.status = "The detector setup has no detector with routing channels."
            return False
        return self.apply_pairs(json.dumps(pairs))

    def set_pair_enabled(self, name, enabled):
        (self.enabled_pairs.add if enabled else self.enabled_pairs.discard)(name)

    @property
    def has_curves(self) -> bool:
        """Whether the inputs have been correlated."""
        return bool(self._curves)

    def curve_label(self, curve):
        return f"{curve.get('file', '')} - b{curve.get('burst_index', 0)} - {curve.get('pair_name', '')}"

    def save_pairs(self, path):
        # The schema makes the file a setup row the workspace hands back to this tool.
        data = {"schema": SETTINGS_SCHEMA, "fcs_pairs": self._pair_presets}
        Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.status = f"Channel pairs saved: {path}"

    def apply_pairs(self, text):
        try:
            data = json.loads(text)
            if isinstance(data, dict) and "fcs_pairs" in data and "detectors" not in data:
                data = data["fcs_pairs"]  # a pairs file saved by this tool
            elif isinstance(data, dict) and "detectors" in data:
                detectors = data["detectors"]
                configured = data.get("fcs") or data.get("fcs_pairs")
                if configured:
                    data = configured
                else:
                    data = [
                        {
                            "pair_name": f"{name}_ACF",
                            "chs_a": det["chs"],
                            "chs_b": det["chs"],
                            "micro_a": det.get("micro_time_ranges", []),
                            "micro_b": det.get("micro_time_ranges", []),
                        }
                        for name, det in detectors.items()
                    ]
            if not isinstance(data, list) or not data:
                raise ValueError("Provide a nonempty list of named channel pairs.")
            result = []
            for value in data:
                pair = core.PairConfig.from_dict(value)
                if (
                    not pair.pair_name
                    or not pair.chs_a
                    or not pair.chs_b
                    or any(not isinstance(ch, int) or ch < 0 for ch in pair.chs_a + pair.chs_b)
                ):
                    raise ValueError(
                        "Each pair needs a name and nonnegative channel lists chs_a/chs_b."
                    )
                if any(
                    len(gate) != 2 or gate[0] < 0 or gate[1] <= gate[0]
                    for gate in pair.micro_a + pair.micro_b
                ):
                    raise ValueError("Use increasing microtime ranges.")
                from dataclasses import asdict

                result.append(asdict(pair))
            self._pair_presets = result
            self.enabled_pairs = {p["pair_name"] for p in result}
            self.pairs_text = json.dumps(result, indent=2)
            self.status = "Channel pairs applied."
            return True
        except (ValueError, TypeError, KeyError) as exc:
            self.status = f"Invalid channel pairs: {exc}"
            return False

    def resolve_files(self):
        results = []
        self._resolved_roots = []
        self._resolved_indices = []
        self._resolved_counts = []
        from chisurf.plugins.core.formats.analysis_path import (
            is_container_path,
            resolve_run,
            run_path,
        )
        from chisurf.plugins.core.formats.fluorescence.burst_tree import OPERATION

        for entry in self.checked_files():
            path = Path(entry)
            candidates = []
            if is_container_path(path):
                raw, ranges = core.parse_burst_container(path)
                if raw is not None and ranges:
                    ranges, indices, count = self._selected_ranges(entry, ranges)
                    if not ranges:
                        continue
                    results.append((raw, ranges))
                    self._resolved_indices.append(indices)
                    self._resolved_counts.append(count)
                    # The search read is the "burst folder": the rows carry it,
                    # so the result is derived from it and not from whichever
                    # search of the container is newest when it is written.
                    self._resolved_roots.append(
                        Path(run_path(raw, resolve_run(path, operation=OPERATION)))
                    )
                continue
            if path.is_dir():
                # Folders hold containers; the legacy .bur/.bst layouts are
                # reached through the legacy import/export plugins, never here.
                candidates.extend(sorted(path.glob("*.pto")))
            else:
                candidates.append(path)
            for candidate in candidates:
                if candidate.suffix.lower() != ".pto":
                    continue
                raw, ranges = core.parse_burst_container(candidate)
                if raw is not None and ranges:
                    ranges, indices, count = self._selected_ranges(str(candidate), ranges)
                    if not ranges:
                        continue
                    results.append((raw, ranges))
                    self._resolved_indices.append(indices)
                    self._resolved_counts.append(count)
                    self._resolved_roots.append(Path(candidate))
        return results

    def _selected_ranges(self, path, ranges):
        """Retain the original row index when correlating a gated subset."""
        # By the address: as text of a Path the run was not found on Windows, and every burst of
        # it was correlated instead of the selected ones.
        selected = self.selection_ranges.get(canonical_address(path))
        count = len(ranges)
        if selected is None:
            return ranges, list(range(count)), count
        from collections import Counter

        available, wanted = Counter(map(tuple, ranges)), Counter(map(tuple, selected))
        if any(
            n > available[pair] or (available[pair] > 1 and n != available[pair])
            for pair, n in wanted.items()
        ):
            raise ValueError("Selected burst ranges do not uniquely match the source burst run.")
        indices = [i for i, pair in enumerate(ranges) if tuple(pair) in wanted]
        return [ranges[i] for i in indices], indices, count

    def check_cancel(self):
        if self._cancel.is_set():
            raise CancelledError()

    def _compute(self, files, pairs, settings, roots, parameters, indices, total_counts):
        curves, rows, counts = [], [], {}
        for done, ((raw, ranges), root, source_indices, count) in enumerate(
            zip(files, roots, indices, total_counts)
        ):
            self.check_cancel()
            self.progress = done / max(len(files), 1)
            produced = core.correlate_burst_file(
                raw, ranges, pairs, settings, cancel_check=self.check_cancel
            )
            for curve in produced:
                curve["burst_index"] = source_indices[int(curve["burst_index"])]
            curves.extend(produced)
            counts[(str(root), Path(raw).stem)] = count
            from ..core.export import RESULT_COLUMNS

            for curve in produced:
                rows.append(
                    {
                        "First File": str(raw),
                        "Burst Folder": canonical_address(root),
                        "Burst Index": curve["burst_index"],
                        "pair_name": curve["pair_name"],
                        **{
                            feature["source"]: curve.get(feature["curve"], float("nan"))
                            for feature in RESULT_COLUMNS
                        },
                    }
                )
        self.check_cancel()
        from ..core.export import write_fcs_results_container

        paths = write_fcs_results_container(
            rows, counts, parameters=parameters, cancel_check=self.check_cancel
        )
        self.progress = 1.0
        return curves, paths

    def _on_run(self):
        if self.running:
            return
        self.progress = 0.0
        pairs = [
            core.PairConfig.from_dict(p)
            for p in self._pair_presets
            if p["pair_name"] in self.enabled_pairs
        ]
        if not pairs:
            self.status = "Select at least one channel pair."
            return
        try:
            files = self.resolve_files()
        except ValueError as exc:
            self.status = f"Invalid selection: {exc}"
            return
        if not files:
            self.status = "No usable BUR/BST photon ranges were found in the selected inputs."
            return
        try:
            settings = self._model.to_settings()
            if settings.n_bins < 1 or settings.n_casc < 1 or settings.padding_ms < 0:
                raise ValueError("Use positive bins/cascades and nonnegative padding.")
            if settings.tmin_fit and settings.tmax_fit and settings.tmin_fit >= settings.tmax_fit:
                raise ValueError("Fit minimum lag must be below the maximum.")
            if (
                settings.maxent_td_min
                and settings.maxent_td_max
                and settings.maxent_td_min >= settings.maxent_td_max
            ):
                raise ValueError("Minimum diffusion time must be below the maximum.")
        except (ValueError, OverflowError) as exc:
            self.status = f"Invalid settings: {exc}"
            return
        self._cancel.clear()
        self.running = True
        self.status = "Computing burst FCS …"
        self._run_parameters = settings.to_dict()
        if self.selection_ranges:
            self._run_parameters["selection"] = self.selection_label
            self._run_parameters["selection_artifact"] = copy.deepcopy(self.selection_artifact)
            self._run_parameters["selected_burst_indices"] = {
                canonical_address(root): ids
                for root, ids in zip(self._resolved_roots, self._resolved_indices)
            }
        self._run_parameters["pairs"] = [
            {
                "name": p.pair_name,
                "chs_a": p.chs_a,
                "chs_b": p.chs_b,
                "micro_a": p.micro_a,
                "micro_b": p.micro_b,
                "n_bins": settings.n_bins,
                "n_casc": settings.n_casc,
                "make_fine": settings.make_fine,
            }
            for p in pairs
        ]
        self._future = self._executor.submit(
            self._compute,
            files,
            copy.deepcopy(pairs),
            settings,
            list(self._resolved_roots),
            copy.deepcopy(self._run_parameters),
            copy.deepcopy(self._resolved_indices),
            list(self._resolved_counts),
        )

    def poll(self):
        if self._future is None or not self._future.done():
            return
        future, self._future = self._future, None
        try:
            curves, paths = future.result()
            self.output_paths = paths
            self._curves = curves
            self._model._selected = curves[0] if curves else None
            self.status = f"Computed {len(curves)} burst correlation curves."
        except CancelledError:
            self.status = "Burst FCS cancelled."
        except Exception as exc:
            self.status = error_line(exc)
        finally:
            self.running = False

    def stop(self):
        if self.running:
            if self._future is not None and self._future.done():
                self.poll()
                return
            self._cancel.set()
            self.status = "Stopping burst FCS …"

    def save_settings(self, path):
        data = {"schema": SETTINGS_SCHEMA, **self._model.to_settings().to_dict()}
        Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.status = "Settings saved."

    def load_settings(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        settings = core.BurstFcsSettings.from_dict(data)
        if (
            settings.n_bins < 1
            or settings.n_casc < 1
            or settings.padding_ms < 0
            or settings.maxent_reg <= 0
            or settings.fit_mode not in ("simple", "maxent", "none")
        ):
            raise ValueError("Invalid correlation settings.")
        for key, value in settings.to_dict().items():
            if key == "maxent_reg":
                self._model.maxent_log10_reg = float(np.log10(value))
            else:
                setattr(
                    self._model,
                    key,
                    value or 0
                    if key in ("tmin_fit", "tmax_fit", "maxent_td_min", "maxent_td_max")
                    else value,
                )
        self.status = "Settings loaded."

    def export_curves(self, path):
        Path(path).write_text(json.dumps(self._curves, indent=2), encoding="utf-8")
        self.status = f"Correlation curves exported: {path}"

    def export_to_workspace(self):
        """Export computed FCS correlation curves to the ChiSurf Workspace Datasets panel."""
        if not self._curves:
            self.status = "No correlation curves to export: run correlation first."
            return
        import chisurf as cs
        from chisurf.core.data import DataCurve, DataGroup
        from chisurf.core.experiments import types as experiment_types
        from chisurf.core.experiments.bootstrap import ensure_experiments_registered
        from chisurf.core.plugin.workspace_input import register_result, resolve_dataset

        try:
            ensure_experiments_registered()
            fcs_exp = cs.experiment.get("FCS") or experiment_types.get("fcs")
        except Exception:
            fcs_exp = experiment_types.get("fcs")

        # Resolve parent source dataset if available
        first_file = self.files[0] if self.files else ""
        source_ds = resolve_dataset(str(first_file)) if first_file else None
        parent_uid = str(getattr(source_ds, "unique_identifier", "") or "")

        curves = []
        for c in self._curves:
            tau = np.asarray(c.get("tau_raw") or c.get("tau") or [], dtype=float)
            g = np.asarray(c.get("g_raw") or c.get("g") or [], dtype=float)
            if len(tau) == 0 or len(g) == 0:
                continue
            pair_name = c.get("pair_name") or f"pair_{c.get('pair_index', 0)}"
            file_stem = Path(c.get("file", "")).stem or "bursts"
            burst_idx = c.get("burst_index")
            suffix = f"b{burst_idx}" if burst_idx is not None else ""
            name = f"FCS {file_stem} {pair_name} {suffix}".strip()
            dc = DataCurve(x=tau, y=g, ey=np.ones_like(g), name=name)
            dc.data_kind = "correlation"
            dc.experiment = fcs_exp
            dc.result_of = parent_uid
            curves.append(dc)

        if not curves:
            self.status = "No valid correlation points to export."
            return

        ds = DataGroup(curves, name="FCS (bursts)") if len(curves) > 1 else curves[0]
        ds.data_kind = "correlation"
        ds.experiment = fcs_exp
        ds.result_of = parent_uid
        registered = register_result(ds, kind="correlation", result_of=parent_uid, name=ds.name)
        if registered is not None:
            registered.data_kind = "correlation"
            registered.experiment = fcs_exp
            registered.result_of = parent_uid
        self.status = f"Exported {len(curves)} correlation curve(s) to Workspace Datasets."

    def close(self):
        self.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
