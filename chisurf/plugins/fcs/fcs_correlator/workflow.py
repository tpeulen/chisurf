"""The FCS correlator workflow, Qt-free: what each step hands the next.

Channel definitions → files → (photon/burst filter) → correlator → (merger). The native workflow (:mod:`chisurf.plugins.fcs.fcs_correlator.gui.app`)
keep one :class:`FcsWorkflow` and call it when a step is opened; neither re-implements the hand-over.
"""

from __future__ import annotations

import pathlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from chisurf.plugins.core.formats.photon_views import photons_only

from .regions import TimeRegions

#: Files the Files step accepts.
#: Photon-stream inputs: the container first, then the vendor stream files the
#: container is packed from. Legacy .bst/.bur layouts are reached through the
#: legacy import/export plugins, never loaded here.
FILE_EXTENSIONS = (".pto", ".spc", ".ht3", ".ptu", ".hdf", ".h5")
#: The photon files a folder in the Files step stands for (burst lists are added one by one).
FOLDER_EXTENSIONS = (".spc", ".ht3", ".ptu", ".hdf", ".h5", ".pto")


@dataclass
class FcsWorkflowContext:
    detector_settings: dict[str, Any] = field(default_factory=dict)
    channel_defs: dict[str, Any] = field(default_factory=dict)
    file_paths: list[pathlib.Path] = field(default_factory=list)
    expanded_files: list[str] = field(default_factory=list)
    use_photon_filter: bool = False
    use_fcs_merger: bool = True
    #: Several files: correlate each on its own (the merger then averages their curves) instead of stacking their
    #: photons into one stream first.
    per_file: bool = False
    #: Optional micro-time coarsening factor shared with downstream tools (Filter
    #: Calculator) so lifetime filters use the same micro-time axis as the
    #: correlation. The micro-time *resolution* itself comes from the loaded data.
    microtime_binning: int = 1


def setup_context(setup_name: str, setups: dict) -> tuple[dict, dict]:
    """``(detector_settings, channel_defs)`` of a detector setup, as the channel-definition step hands them on.

    No detector-setup step: the container type is auto-detected per file (``tttr_reading`` empty) and the logical
    channels are built from the setup's windows and detectors.
    """
    from chisurf.core.fluorescence.fcs.channel_setups import build_channels_from_setup

    setup = setups.get(setup_name, {}) if isinstance(setups, dict) else {}
    detectors = setup.get("detectors", {}) if isinstance(setup, dict) else {}
    windows = setup.get("windows", {}) if isinstance(setup, dict) else {}
    channels = build_channels_from_setup(windows or {}, detectors or {})
    return {
        "setup_name": setup_name or "",
        "detectors": detectors or {},
        "tttr_reading": {},
    }, channels


#: Why a photon file is missing from a result when nothing could be read from it.
NOT_READ = (
    "no photons read; if its format is not recognised, choose the container type "
    "in the channel definition"
)


def expand_paths(paths) -> list[str]:
    """*paths* with each folder replaced by the TTTR files in it (sorted), all resolved.

    A folder's photon files are recognised by extension; tttrlib's container *names* (``SPC-130``, ``PHOTON-HDF5``)
    are not extensions, and matching against them silently dropped every ``.spc`` and ``.h5`` file in a folder.
    """
    expanded: list[str] = []
    for p_str in paths:
        p = pathlib.Path(p_str).resolve()
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file() and child.suffix.lower() in FOLDER_EXTENSIONS:
                    expanded.append(str(child.resolve()))
        else:
            expanded.append(str(p))
    return expanded


def filter_step_allowed(files) -> bool:
    """The photon filter step needs photons: it is always allowed -- inputs are
    photon streams (containers or vendor files), never burst-ID tables."""
    return True


def _selected_windows(times, intervals, selected_mask):
    """Return half-open tick windows only when every boundary tick is complete.

    Photon-index selections can split a group of photons sharing a macro-time
    tick. Such a selection is not representable as time windows, so an
    exposure correction based on those windows would count unobserved photons.
    """
    windows = []
    for first, last in sorted(intervals):
        if first < 0 or last < first or last >= len(times):
            raise ValueError("Invalid selected photon range")
        if (first > 0 and times[first - 1] == times[first] and not selected_mask[first - 1]) or (
            last + 1 < len(times) and times[last + 1] == times[last] and not selected_mask[last + 1]
        ):
            return None
        start, stop = int(times[first]), int(times[last]) + 1
        if windows and start <= windows[-1][1]:
            windows[-1] = (windows[-1][0], max(windows[-1][1], stop))
        else:
            windows.append((start, stop))
    return windows


class FcsWorkflow:
    """The workflow context and the hand-over between the steps."""

    def __init__(self) -> None:
        self.context = FcsWorkflowContext()
        #: The time regions drawn per file in Files & Steps; only photons inside them are filtered and correlated.
        self.regions = TimeRegions()
        #: Optional exact, inclusive source-photon bounds from an ndX selection.
        #: A missing key never means "use the full file" when this is nonempty.
        self.burst_ranges: dict[str, list[tuple[int, int]]] = {}
        self.selection_artifact: dict | None = None
        self.selection_label = ""
        self._selected_tick_windows: dict[str, list[tuple[int, int]]] = {}
        #: Files that gave no photons at the last hand-over, with the reason.
        self.left_out: dict[str, str] = {}

    def set_burst_selection(self, ranges, artifact=None, label="") -> None:
        """Keep source photon bounds, preserving timestamps and file identity."""
        selected = {}
        for path, intervals in (ranges or {}).items():
            key = str(pathlib.Path(path).resolve())
            pairs = [(int(a), int(b)) for a, b in intervals]
            if not pairs or any(a < 0 or b < a for a, b in pairs):
                raise ValueError(f"Invalid or empty selected photon ranges for {path}")
            selected[key] = pairs
        if not selected:
            raise ValueError("No selected photon ranges were provided")
        self.burst_ranges = selected
        self.selection_artifact = artifact
        self.selection_label = str(label or "")

    def _remember_burst_windows(self, path, tt) -> bool:
        """Record the selection's macro-time windows on the full stream.

        False when a photon-index boundary splits one macro-time tick: those
        windows would count photons the selection did not keep. A drawn time
        region already limits the stream, so it needs no second window.
        """
        if not self.burst_ranges or self.regions.get(path):
            return True
        key = str(pathlib.Path(path).resolve())
        ranges = self.burst_ranges.get(key)
        if not ranges:
            return True
        windows = _selected_windows(
            np.asarray(tt.macro_times), ranges, self._burst_mask(path, len(tt))
        )
        if windows is None:
            self._selected_tick_windows.pop(key, None)
            return False
        self._selected_tick_windows[key] = windows
        return True

    def _burst_mask(self, path, n: int):
        if not self.burst_ranges:
            return None
        key = str(pathlib.Path(path).resolve())
        intervals = self.burst_ranges.get(key)
        if intervals is None:
            raise ValueError(f"No burst selection for {path}")
        mask = np.zeros(n, dtype=bool)
        for first, last in intervals:
            if last >= n:
                raise ValueError(f"Selected photon index {last} exceeds {path}'s {n} photons")
            mask[first : last + 1] = True
        return mask

    # ── inputs ────────────────────────────────────────────────────────────

    def set_setup(self, setup_name: str, setups: dict) -> None:
        self.context.detector_settings, self.context.channel_defs = setup_context(
            setup_name, setups
        )

    def set_files(
        self, checked: list, use_filter: bool, use_merger: bool, per_file: bool = False
    ) -> None:
        self.context.file_paths = [pathlib.Path(p) for p in checked]
        self.context.use_photon_filter = bool(use_filter) and filter_step_allowed(checked)
        self.context.use_fcs_merger = bool(use_merger)
        self.context.per_file = bool(per_file)

    # ── files and photons ─────────────────────────────────────────────────

    def expanded_files(self) -> list[str]:
        """The checked files, a folder replaced by the TTTR files in it."""
        return expand_paths(self.context.file_paths)

    @property
    def file_type(self) -> str:
        """The container type of the detector step (``tttr_reading.file_type``), empty to auto-detect."""
        return str(
            self.context.detector_settings.get("tttr_reading", {}).get("file_type", "") or ""
        )

    def lut_open_kwargs(self) -> dict:
        """LUT/shift ``open_tttr`` kwargs for the currently selected setup."""
        from chisurf.core.data_io.detector_setups import setup_lut_open_kwargs

        try:
            return setup_lut_open_kwargs(self.context.detector_settings)
        except Exception:  # noqa: BLE001 - a setup without LUTs reads plainly
            return {}

    @staticmethod
    def read_tttr(path: str, filetype: str, lut_kwargs: dict | None = None):
        """Read a TTTR file, preferring ``filetype`` but auto-detecting on failure.

        ``tttrlib.TTTR(path, "")`` (or a wrong container type) can return an *empty* object without raising, so an
        empty result also triggers the filename-based auto-detection. With *lut_kwargs* (the setup's LUT/shift) the
        read is LUT-aware.
        """
        from chisurf.plugins.core.formats.staging import open_tttr

        lut_kwargs = lut_kwargs or {}
        tt = None
        if filetype:
            try:
                tt = open_tttr(path, filetype, **lut_kwargs)
            except Exception:  # noqa: BLE001 - fall back to detection
                tt = None
        if tt is None or len(tt) == 0:
            try:
                tt = open_tttr(path, None, **lut_kwargs)
            except Exception:  # noqa: BLE001
                return tt if (tt is not None and len(tt)) else None
        return tt

    def read_for_trace(self, path: str):
        """*path* read as the correlator reads it (setup container type and LUTs), for drawing its regions."""
        tt = self.read_tttr(pathlib.Path(path).as_posix(), self.file_type, self.lut_open_kwargs())
        return tt if tt is None else photons_only(tt)

    @staticmethod
    def stack(pieces):
        """The photons of ``(path, tttr)`` *pieces* concatenated into a new stream; ``None`` without any.

        ``TTTR.append`` extends the stream it is called on, so the first piece is copied: appending to it in place
        made the first file's own stream hold every file (its per-file pieces lasted as long as all files together).
        """
        combined = None
        for _path, tt in pieces:
            if combined is None:
                combined = tt[0 : len(tt)]
            else:
                combined.append(tt)
        return combined

    def load_raw_combined(self, expanded: list[str]):
        """Read and concatenate the raw TTTR files (unfiltered path), each cut to its time regions."""
        return self.stack(self.raw_pieces(expanded))

    def raw_pieces(self, expanded: list[str]) -> list:
        """``(path, tttr)`` of each raw TTTR file, cut to its time regions; :attr:`left_out` names the others."""
        lut_kwargs = self.lut_open_kwargs()
        pieces = []
        self._selected_tick_windows = {}
        self.left_out = {}
        for fn in expanded:
            tt = self._read_or_note(fn, lut_kwargs)
            if tt is None:
                continue
            mask = self._burst_mask(fn, len(tt))
            self._remember_burst_windows(fn, tt)
            if self.regions.get(fn):
                region = self.regions.mask(fn, tt)
                mask = region if mask is None else mask & region
            if mask is not None:
                idx = np.flatnonzero(mask)
                if idx.size == 0:
                    self.left_out[fn] = "no photon in its regions or bursts"
                    continue
                tt = tt[idx]
            pieces.append((fn, photons_only(tt)))
        return pieces

    def _read_or_note(self, path: str, lut_kwargs: dict):
        """The photons of *path*; ``None`` with the reason in :attr:`left_out`."""
        if not pathlib.Path(path).exists():
            self.left_out[path] = "not found"
            return None
        tt = self.read_tttr(pathlib.Path(path).as_posix(), self.file_type, lut_kwargs)
        if tt is None or len(tt) == 0:
            self.left_out[path] = NOT_READ
            return None
        # A scan's markers are no photons, but the photon indices of selected bursts count them.
        return tt if self.burst_ranges else photons_only(tt)

    def left_out_note(self) -> str:
        """One line naming the files whose photons are missing from the result, empty when none is."""
        if not self.left_out:
            return ""
        names = "; ".join(f"{pathlib.Path(p).name}: {why}" for p, why in self.left_out.items())
        return f"Left out {len(self.left_out)} file(s) - {names}."

    # ── hand-over to the steps ────────────────────────────────────────────

    def load_files_into_filter(self, model) -> None:
        """The checked files into the filter model; files already read the same way are not read again."""
        model.set_time_regions(self.regions)
        expanded = self.expanded_files()
        lut_kwargs = self.lut_open_kwargs()
        read_as = (self.file_type, repr(sorted(lut_kwargs.items())))
        if not expanded or (
            model._files == expanded and model._tttr is not None and model._read_as == read_as
        ):
            return
        model._read_as = read_as
        objs: dict = {}
        self.left_out = {}
        for fn in expanded:
            tt = self._read_or_note(fn, lut_kwargs)
            if tt is not None:
                objs[str(pathlib.Path(fn).resolve())] = tt
        model.set_tttr_objects(objs, expanded)

    @classmethod
    def filtered_tttr(cls, filter_model):
        """The photons kept by the filter step, all files concatenated; ``None`` when it has no usable selection."""
        return cls.stack(cls.filtered_pieces(filter_model))

    @staticmethod
    def filtered_pieces(filter_model, burst_ranges=None) -> list:
        """``(path, tttr)`` of the photons the filter step keeps in each file; files it keeps nothing of left out."""
        if filter_model is None or not filter_model._tttr_objects:
            return []
        pieces = []
        for path in filter_model._files:
            tt = filter_model._tttr_objects.get(str(pathlib.Path(path).resolve()))
            if tt is None:
                continue
            try:
                mask = np.asarray(filter_model.compute_selection(tt, path), dtype=bool)
            except Exception:  # noqa: BLE001 - a file the filter cannot judge is skipped
                continue
            if mask.size != len(tt):
                continue
            if burst_ranges:
                key = str(pathlib.Path(path).resolve())
                if key not in burst_ranges:
                    raise ValueError(f"No burst selection for {path}")
                selected = np.zeros(len(tt), dtype=bool)
                for first, last in burst_ranges[key]:
                    if first < 0 or last < first or last >= len(tt):
                        raise ValueError(f"Invalid selected photon range for {path}")
                    selected[first : last + 1] = True
                mask &= selected
            idx = np.where(mask)[0]
            if idx.size == 0:
                continue
            pieces.append((path, photons_only(tt[idx])))
        return pieces

    def apply_to_correlator(self, model, filter_model=None) -> None:
        """The setup's channels and presets, the analysis folder and the photons (filtered or raw) into the correlator."""
        if self.context.channel_defs:
            model._channel_defs = self.context.channel_defs
        settings = self.context.detector_settings
        dets = {
            k: v
            for k, v in (settings.get("detectors", {}) or {}).items()
            if isinstance(k, str) and k.strip()
        }
        model.load_fcs_presets(settings.get("setup_name", ""), dets)
        expanded = self.expanded_files()
        if expanded:
            model._analysis_folder = pathlib.Path(expanded[0]).resolve().parent
        from .provenance import photon_record

        if self.context.use_photon_filter:
            # The photons the filter keeps of the files chosen now, also when its step was not opened (again).
            # Keeping none is an answer: the raw photons in their place would pass for filtered ones.
            # An error leaves the correlator empty, not with the photons of the choice before.
            model._tttr = model._tttr_files = None
            if filter_model is None:
                raise ValueError(
                    "The photon filter is switched on, but there is no filter to apply"
                )
            if error := filter_model.input_error():
                raise ValueError(error)
            self.load_files_into_filter(filter_model)
            pieces = self.filtered_pieces(filter_model, self.burst_ranges)
            if not pieces and self.burst_ranges and getattr(filter_model, "_tttr_objects", None):
                raise ValueError("The photon filter and selected bursts have no photons in common")
            used_filter = filter_model
            kept = {path for path, _ in pieces}
            read = filter_model._tttr_objects or {}
            self.left_out = {
                path: "the photon filter keeps no photon of it" if path in read else NOT_READ
                for path in expanded
                if path not in kept
            }
            if used_filter is not None and self.burst_ranges:
                # The filter hands over a sliced stream. Exposure still belongs
                # to the bursts' original macro-time windows.
                self._selected_tick_windows = {}
                objects = filter_model._tttr_objects
                for path in expanded:
                    full = objects.get(str(pathlib.Path(path).resolve()))
                    if full is None or not self._remember_burst_windows(path, full):
                        self._selected_tick_windows = {}
                        break
        elif expanded:
            pieces, used_filter = self.raw_pieces(expanded), None
        else:
            return
        model._tttr = self.stack(pieces)
        #: With per_file the correlator correlates each file on its own; ``None`` correlates the stacked stream.
        model._tttr_files = pieces if self.context.per_file and len(pieces) > 1 else None
        model._photon_record = photon_record(self, [path for path, _ in pieces], used_filter)
        model._load_note = self.left_out_note()
        if self.burst_ranges and self._selected_tick_windows:
            if len(pieces) == 1 and len(self._selected_tick_windows) == 1:
                model._selected_tick_windows = next(iter(self._selected_tick_windows.values()))
            else:
                model._selected_tick_windows = dict(self._selected_tick_windows)
        else:
            model._selected_tick_windows = None

    @staticmethod
    def merger_input(correlator_model) -> tuple[list, pathlib.Path | None]:
        """What the merger step gets: the correlator's curves and the folder they were (or would be) written to."""
        correlations = list(getattr(correlator_model, "_correlations", None) or [])
        folder = getattr(correlator_model, "_analysis_folder", None)
        sub = getattr(correlator_model, "_output_subdir", None)
        if folder is not None and sub:
            folder = pathlib.Path(folder) / sub
        return correlations, folder

    @staticmethod
    def merger_labels(correlations: list) -> list[str] | None:
        """Names of the pieces in the merger: ``<file>-<n>`` when each file was correlated on its own."""
        if not any("file" in c for c in correlations):
            return None
        seen: dict[str, int] = {}
        labels = []
        for c in correlations:
            stem = pathlib.Path(c.get("file", "stacked")).stem
            labels.append(f"{stem}-{seen.get(stem, 0):02}")
            seen[stem] = seen.get(stem, 0) + 1
        return labels

    @staticmethod
    def merger_provenance(correlator_model) -> dict | None:
        """The settings record of the correlator's curves (photons, regions, filter, correlator settings)."""
        return getattr(correlator_model, "_provenance", None)
