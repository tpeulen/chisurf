"""State and actions of the native Burst Selection app, without a toolkit.

:class:`BurstSelectionModel` holds the files, the photon-filter settings, the search parameters (from tttrlib's
registry) and the display settings as plain attributes, builds :class:`~..api.models.AnalysisSettings` from them and
runs the backend call (``BurstSelectionClient.analyze_files``). What the diagnostic plots draw is computed here too,
as arrays, and the emtk app only draws them.

``burst_detection.time_window`` is the macro-time cut in seconds, the CUSUM / Kalman / BOCPD fields carry their
defaults, and the parameters recorded with a run are this run's (``dT_min``, ``use_gap_fill``). The registry search
reads none of them.

Nothing here imports Qt, emtk or ``chisurf.gui``.
"""

from __future__ import annotations

import copy
import json
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

import numpy as np

from chisurf.core.datastore import (
    column_names,
    concat_stores,
    new_store,
    numeric_column,
    row_count,
    rows_from_table,
    store_from_rows,
)
from chisurf.core.fluorescence.excitation import WindowsPreflightMixin, format_ranges
from chisurf.plugins.core.pto_inspector.core import RunPickerMixin

from ..api.models import (
    AnalysisSettings,
    BurstDetectionSettings,
    BurstFilterMode,
    CountRateFilterSettings,
    DeltaMacroTimeFilterSettings,
    PhotonFilterSettings,
    TttrlibSearchSettings,
)
from . import diagnostics as diag_mod
from .adapter import PROXIMITY_RATIO_COLUMN, UI_COLUMNS, burst_rows_for_display

#: Bump in the same change that alters what this tool computes.
ALGORITHM_VERSION = 1
#: Detector fields no burst search reads: two requests that differ only in them find the same
#: bursts (:meth:`BurstSelectionModel.search_key`).
SEARCH_BLIND = ("g_factor", "g_factor_decay_uuid", "g_factor_calibration_id")

#: Advanced Gaussian-mixture settings.
DEFAULT_GMM_SETTINGS: dict[str, Any] = {
    "covariance_type": "full",
    "random_state": 42,
    "max_iter": 300,
    "n_init": 10,
    "tol": 1e-3,
    "max_components": 10,
    "reg_covar": 1e-6,
}

#: Metadata keys offered first; the PDBx keys follow.
COMMON_METADATA_KEYS = [
    "pH",
    "temperature",
    "ionic_strength",
    "buffer_composition",
    "solvent_phase",
    "labeling_efficiency",
    "donor_only_fraction",
    "acceptor_only_fraction",
    "dye_ratio",
    "quencher_concentration",
    "time_resolution",
    "excitation_wavelength",
    "emission_wavelength",
    "power",
    "temperature_control",
    "data_notes",
]

#: "Do not restrict to one detector / micro-time window" (the wizard's spelling).
ALL = "All"

#: Default burst search (the first entry of tttrlib's registry).
DEFAULT_ALGORITHM = "sliding_window"

#: Plot point budget per curve (curves are thinned to it).
MAX_PLOT_POINTS = 20000
#: A count-rate line is binned already; ~5 points per pixel of the plot keep every extremum (20 000 segments cost ~0.1 s a frame).
TRACE_PLOT_POINTS = 4000

#: Scatter features offered by the 2D plot, beside every numeric column of the burst table.
SCATTER_DEFAULTS = (PROXIMITY_RATIO_COLUMN, "Duration (ms)")

#: Settings file kind written by Save settings.
SETTINGS_KIND = "burst_selection_native"

_FILTER_ATTRS = (
    "detector",
    "selected_detectors",
    "window",
    "dt_min",
    "dt_max",
    "dt_min_active",
    "dt_max_active",
    "use_gap_fill",
    "merge_gap",
    "filter_active",
    "invert",
    "min_photons",
    "photon_window",
)
_DISPLAY_ATTRS = (
    "show_all_photons",
    "show_selected_photons",
    "window_start_s",
    "window_length_s",
    "trace_bin_ms",
    "hist_feature",
    "hist_bins",
    "hist_min",
    "hist_max",
    "hist_log",
    "gmm_components",
    "gmm_auto_components",
    "scatter_x",
    "scatter_y",
)


def search_algorithms() -> dict[str, dict[str, Any]]:
    """tttrlib's burst searches (``{name: registry entry}``); empty when tttrlib publishes none."""
    try:
        from chisurf.core.fluorescence.burst import tttrlib_search

        return tttrlib_search.algorithms()
    except Exception:  # noqa: BLE001 - an old tttrlib has no registry; the app says so
        return {}


def search_defaults(algorithm: str) -> dict[str, Any]:
    """Registry defaults of *algorithm* (``{}`` if unknown)."""
    try:
        from chisurf.core.fluorescence.burst import tttrlib_search

        return dict(tttrlib_search.defaults(algorithm))
    except Exception:  # noqa: BLE001
        return {}


def _groups_text(value: Any) -> str:
    """``[[0, 1], [8, 9]]`` as ``0,1; 8,9``."""
    groups = value or []
    return "; ".join(",".join(str(int(c)) for c in group) for group in groups)


def _groups_value(text: str) -> list[list[int]]:
    """``0,1; 8,9`` as ``[[0, 1], [8, 9]]`` (empty groups dropped)."""
    groups = []
    for part in str(text or "").replace("|", ";").split(";"):
        channels = [int(c) for c in part.replace(" ", ",").split(",") if c.strip()]
        if channels:
            groups.append(channels)
    return groups


def load_setups() -> dict[str, dict[str, Any]]:
    """The detector setups (``{name: setup}``) of the store the shared detector editor reads (MMFDB, else JSON)."""
    from chisurf.core.setup_channel_definition import ChannelDefinition

    definition = ChannelDefinition()
    definition.refresh_setups()
    return definition.setups


def save_setup(name: str, data: dict[str, Any]) -> None:
    """Write one setup to that store (the other setups are left alone)."""
    from chisurf.core.setup_channel_definition import CONFIG, _save_row
    from chisurf.plugins.core.formats import setup_store

    payload = {k: v for k, v in data.items() if k not in ("_owner",)}
    if not setup_store.save_setups({"setups": {name: payload}}, CONFIG, save_row_fn=_save_row):
        raise OSError(f"The setup '{name}' could not be saved.")


def _cell_text(value: Any) -> str:
    """A Bursts-table cell: whole numbers (photon indices, counts) in full, others to 4 significant digits.

    ``.4g`` alone printed the photon index 12503 as ``1.25e+04``, which cannot be found in the stream again.
    """
    if isinstance(value, float):
        if np.isfinite(value) and value == int(value):
            return str(int(value))
        return f"{value:.4g}" if abs(value) < 1e4 else f"{value:.1f}"
    return str(value)


#: The schema a saved settings file carries (a setup of the Datasets workspace).
SETTINGS_SCHEMA = "chisurf.tool/burst_selection/1"


class SearchParameters:
    """The selected search's parameters as attributes, so a spec form can bind them (``attr`` = parameter name).

    *path* names a nested parameter dict (the coincident search's inner ``parameters``). Arrays of channel groups are
    shown as text (``0,1; 8,9``).
    """

    def __init__(self, model: BurstSelectionModel, path: tuple[str, ...] = ()) -> None:
        object.__setattr__(self, "_model", model)
        object.__setattr__(self, "_path", path)

    def _values(self, create: bool = False) -> dict[str, Any]:
        """The parameter dict at *path*; only a write (*create*) adds a missing nested dict.

        A read must not: drawing the inner-search form of a search without one (every search
        but the coincident one) would otherwise put an empty ``parameters`` into the request,
        which tttrlib rejects ("sliding_window does not take ['parameters']").
        """
        values = self._model.parameters
        for key in self._path:
            if create:
                values = values.setdefault(key, {})
            else:
                nested = values.get(key)
                values = nested if isinstance(nested, dict) else {}
        return values

    def _schema(self) -> dict[str, Any]:
        if self._path:
            return self._model.nested_schema()
        return self._model.search_schema()

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        prop = (self._schema().get("properties") or {}).get(name, {})
        value = self._values().get(name, prop.get("default"))
        if prop.get("type") == "array":
            return _groups_text(value)
        return value

    def __setattr__(self, name: str, value: Any) -> None:
        prop = (self._schema().get("properties") or {}).get(name, {})
        kind = prop.get("type")
        if kind == "array":
            value = _groups_value(value)
        elif kind == "integer":
            value = int(value)
        elif kind == "number":
            value = float(value)
        elif kind == "boolean":
            value = bool(value)
        values = self._values(create=True)
        if values.get(name) == value:
            return
        values[name] = value
        if (
            not self._path
            and name == "algorithm"
            and "parameters" in (self._schema().get("properties") or {})
        ):
            # The coincident search's inner search changed: its parameters start from that search's defaults.
            values["parameters"] = search_defaults(str(value))
        self._model.settings_changed()


def schema_sections(schema: dict[str, Any], *, skip: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Spec sections (emtk ``view_form``) for the parameters of a registry JSON Schema."""
    sections = []
    for name, prop in (schema.get("properties") or {}).items():
        if name in skip or prop.get("type") == "object":
            continue
        unit = prop.get("unit")
        description = str(prop.get("description") or prop.get("title") or name)
        if unit:
            description += f" Unit: {unit}."
        section: dict[str, Any] = {
            "attr": name,
            "label": str(prop.get("title") or name),
            "description": description,
        }
        kind = prop.get("type")
        if prop.get("enum") is not None:
            section.update(type="choice", options=list(prop["enum"]))
        elif kind == "boolean":
            section.update(type="toggle")
        elif kind == "integer":
            section.update(type="value", kind="int")
        elif kind == "number":
            section.update(type="value", kind="float")
            if prop.get("scale") == "log" or (
                prop.get("default") not in (None, 0) and abs(float(prop["default"])) < 1e-2
            ):
                section["style"] = "scientific"
                section["decimals"] = 3
            else:
                section["decimals"] = 4
        elif kind == "array":
            section.update(type="value", kind="str", placeholder="0,1; 8,9")
        else:
            section.update(type="value", kind="str")
        for bound in ("minimum", "maximum"):
            if prop.get(bound) is not None and kind in ("integer", "number"):
                section[bound] = prop[bound]
        sections.append(section)
    return sections


class GmmSettings:
    """The advanced Gaussian-mixture settings as attributes (a spec form binds them)."""

    def __init__(self, model: BurstSelectionModel) -> None:
        object.__setattr__(self, "_model", model)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_") or name not in DEFAULT_GMM_SETTINGS:
            raise AttributeError(name)
        return self._model.gmm_settings.get(name, DEFAULT_GMM_SETTINGS[name])

    def __setattr__(self, name: str, value: Any) -> None:
        if name not in DEFAULT_GMM_SETTINGS:
            raise AttributeError(name)
        self._model.gmm_settings[name] = type(DEFAULT_GMM_SETTINGS[name])(value)


class BurstSelectionModel(RunPickerMixin, WindowsPreflightMixin):
    """Files, detector setup, filter and search settings, results and plot data of Burst Selection."""

    #: The run picker lists the runs of the container of the file on show.
    run_picker_attr = "run_container"
    #: Set by the window (:class:`.native.BurstSelectionApp`); absent, everything is shown.
    advanced: bool
    files_from_pipeline: bool

    def __init__(self, client: Any = None) -> None:
        self._observers: list[Callable[[str], None]] = []
        self._client = client
        self._cancel = threading.Event()
        # -- files ----------------------------------------------------------------------------------------- #
        self.files: list[Path] = []
        self.active_index = 0
        # -- detector setup -------------------------------------------------------------------------------- #
        self.setup_name = ""
        self.detectors: dict[str, dict[str, Any]] = {}
        self.channel_settings: dict[str, Any] = {}
        self.windows: dict[str, Any] = {}
        #: The shared window check on the previewed measurement (``None`` before one).
        self.windows_check = None
        #: The channel width the setup's windows are in (its ``tttr_reading``), if it says.
        self.window_resolution_s: float | None = None
        self.file_type: str | None = None
        # -- filter (the wizard's FilterSettings defaults) -------------------------------------------------- #
        self.detector = ALL
        self.selected_detectors = None  # None means every detector
        self.window = ALL
        self.dt_min = 0.001
        self.dt_max = 0.150
        self.dt_min_active = False
        self.dt_max_active = True
        self.use_gap_fill = True
        self.merge_gap = 3
        self.filter_active = True
        self.invert = False
        self.min_photons = 60
        self.photon_window = 5
        # -- search ---------------------------------------------------------------------------------------- #
        self.algorithms = search_algorithms()
        self.algorithm = (
            DEFAULT_ALGORITHM
            if DEFAULT_ALGORITHM in self.algorithms
            else next(iter(self.algorithms), "")
        )
        self.parameters: dict[str, Any] = search_defaults(self.algorithm)
        self.search = SearchParameters(self)
        self.inner_search = SearchParameters(self, ("parameters",))
        # -- output ---------------------------------------------------------------------------------------- #
        self.zip_output = False
        self.remove_folder = False
        self.mmfdb_output = False
        self.sample_id = ""
        self.metadata: dict[str, str] = {}
        # -- display --------------------------------------------------------------------------------------- #
        self.show_all_photons = True
        self.show_selected_photons = True
        self.window_start_s = 0.0
        self.window_length_s = 10.0
        self.trace_bin_ms = diag_mod.DEFAULT_TRACE_BIN_WIDTH_MS
        #: Micro-time channels summed per decay bin: the setup's ``micro_time_binning`` (set_setup).
        self.decay_bins = 1
        self.hist_feature = PROXIMITY_RATIO_COLUMN
        self.hist_bins = diag_mod.DEFAULT_HISTOGRAM_BINS
        self.hist_min = 0.0
        self.hist_max = 1.0
        self.hist_log = False
        self.gmm_components = 0
        self.gmm_auto_components = False
        self.gmm_settings = dict(DEFAULT_GMM_SETTINGS)
        self.gmm = GmmSettings(self)
        self.metadata_key = COMMON_METADATA_KEYS[0]
        self.metadata_value = ""
        self.scatter_x, self.scatter_y = SCATTER_DEFAULTS
        # -- results --------------------------------------------------------------------------------------- #
        #: The button that runs the search, as the texts name it (the pipeline's step sets "Next").
        self.run_word = "Run"
        self.status_text = "Add TTTR files and choose a detector setup, then press Run."
        self.result: dict[str, Any] | None = None
        self.frames_by_file: dict[str, Any] = {}
        self.display_frame = None
        self.preview = False
        self.diagnostic: dict[str, Any] | None = None
        self.gmm_result: dict[str, Any] | None = None
        self._open_tttr: dict[str, Any] = {}
        self._fingerprint: str | None = None
        self._result_fingerprint: str | None = None
        self.unchanged = False
        self.has_processed = False

    # -- observers ------------------------------------------------------------------------------------------- #
    def notify(self, event: str = "updated") -> None:
        for observer in list(self._observers):
            observer(event)

    def settings_changed(self) -> None:
        """A filter or search setting changed: the displayed diagnostics are stale."""
        self.unchanged = False
        self.notify("settings")

    # -- backend --------------------------------------------------------------------------------------------- #
    @property
    def client(self):
        if self._client is None:
            from .client import BurstSelectionClient

            self._client = BurstSelectionClient(
                mmfdb_db_provider=self._mmfdb_db, mmfdb_session_provider=self._mmfdb_session
            )
        return self._client

    # -- files ----------------------------------------------------------------------------------------------- #
    def add_paths(self, paths) -> int:
        """Add TTTR files and the TTTR files of folders (sorted); return how many were added."""
        from chisurf.plugins.burst.workspace_io import photon_file
        from chisurf.plugins.core.formats.staging import TTTR_EXTENSIONS

        added = 0
        for raw in paths:
            path = Path(raw)
            if path.is_dir():
                children = sorted(
                    child.resolve()
                    for child in path.iterdir()
                    if child.is_file() and child.suffix.lower() in TTTR_EXTENSIONS
                )
            else:
                found = photon_file(path)
                children = [] if found is None else [found]
            for child in children:
                if child not in self.files:
                    self.files.append(child)
                    added += 1
        if added:
            self.status_text = (
                f"{len(self.files)} file(s) loaded. Press {self.run_word} to search the bursts."
            )
            self.notify("files")
        return added

    def remove_index(self, index: int) -> None:
        if 0 <= index < len(self.files):
            removed = self.files.pop(index)
            self.frames_by_file.pop(str(removed), None)
            self._open_tttr.pop(str(removed), None)
            self.active_index = min(self.active_index, max(0, len(self.files) - 1))
            self.diagnostic = None
            self.notify("files")

    def remove_file_row(self, row: dict) -> None:
        """``data_table`` delete hook (not in the pipeline: there the files are Data Selection's)."""
        if getattr(self, "files_from_pipeline", False):
            self.status_text = "The files are the workflow's: remove them in its files step."
            return
        path = Path(str(row.get("path", "")))
        if path in self.files:
            self.remove_index(self.files.index(path))

    def clear(self) -> None:
        """Remove every file and every result (the settings stay)."""
        self.files.clear()
        self.active_index = 0
        self.result = None
        self.frames_by_file.clear()
        self.display_frame = None
        self.diagnostic = None
        self.gmm_result = None
        self._open_tttr.clear()
        self._result_fingerprint = None
        self.has_processed = False
        self.unchanged = False
        self.status_text = "Cleared. Add TTTR files to begin."
        self.notify("files")

    def select_file(self, row: dict | int | None) -> None:
        """``data_table`` selection hook: the active file is the one the plots and the table show."""
        if isinstance(row, dict):
            path = Path(str(row.get("path", "")))
            index = self.files.index(path) if path in self.files else self.active_index
        elif row is None:
            return
        else:
            index = int(row)
        if 0 <= index < len(self.files) and index != self.active_index:
            self.active_index = index
            self.diagnostic = None
            self._refresh_display_frame()
            self.notify("files")

    @property
    def active_file(self) -> Path | None:
        return self.files[self.active_index] if 0 <= self.active_index < len(self.files) else None

    def file_rows(self) -> list[dict[str, Any]]:
        rows = []
        for index, path in enumerate(self.files):
            frame = self.frames_by_file.get(str(path))
            rows.append(
                {
                    "index": index,
                    "file": path.name,
                    "folder": str(path.parent),
                    "bursts": str(_burst_count(frame)) if frame is not None else "",
                    "path": str(path),
                }
            )
        return rows

    # -- detector setup -------------------------------------------------------------------------------------- #
    def set_setup(self, settings: dict) -> None:
        """Take the detector definition of the shared editor (every change of it)."""
        self.channel_settings = copy.deepcopy(settings)
        self.detectors = copy.deepcopy(settings.get("detectors") or {})
        self.windows = copy.deepcopy(settings.get("windows") or {})
        reading = settings.get("tttr_reading") or {}
        self.file_type = diag_mod.normalize_filetype(reading.get("file_type"))
        # the decay is binned as the setup reads the micro times (one setting, in the setup)
        self.decay_bins = max(1, int(reading.get("micro_time_binning") or 1))
        from tttrlib import setup_micro_time_resolution

        self.window_resolution_s = setup_micro_time_resolution(settings)
        self.windows_check = None
        name = str(settings.get("setup_name") or settings.get("name") or "")
        if name:
            self.setup_name = name
        if self.detector not in (ALL, *self.detectors):
            self.detector = ALL
        if self.selected_detectors is not None:
            self.selected_detectors = [
                name for name in self.selected_detectors if name in self.detectors
            ] or None
        if self.window not in (ALL, *self.windows):
            self.window = ALL
        defaults = settings.get("burst_selection")
        if isinstance(defaults, dict) and defaults:
            self.apply_setup_defaults(defaults)
        self.diagnostic = None
        self.settings_changed()

    def select_setup(self, name: str) -> bool:
        """Read the named setup from the setups store the shared detector editor uses (``True`` if it exists)."""
        setup = load_setups().get(name)
        if not setup:
            return False
        self.setup_name = name
        self.set_setup({**setup, "setup_name": name})
        return True

    def setup_text(self) -> str:
        return diag_mod.setup_summary(self.setup_name or None, self.file_type)

    def detector_options(self) -> list[str]:
        return [ALL, *self.detectors]

    def window_options(self) -> list[str]:
        return [ALL, *self.windows]

    @property
    def channels(self) -> list[int]:
        """Routing channels the filter keeps (empty = all), as the wizard's channel line."""
        if self.selected_detectors is not None:
            return sorted(
                {
                    int(c)
                    for name in self.selected_detectors
                    for c in (self.detectors.get(name) or {}).get("chs", [])
                }
            )
        if self.detector == ALL or self.detector not in self.detectors:
            return []
        return [int(c) for c in (self.detectors[self.detector] or {}).get("chs", [])]

    @property
    def microtime_ranges(self) -> list[tuple[int, int]]:
        """Micro-time ranges the filter keeps (empty = all), as the wizard's window line."""
        names = self.selected_detectors if self.selected_detectors is not None else [self.detector]
        gates = [
            (int(r[0]), int(r[1]))
            for name in names
            for r in (self.detectors.get(name, {}) or {}).get("micro_time_ranges", [])
            if r is not None and len(r) >= 2 and int(r[1]) > int(r[0])
        ]
        if self.window == ALL or self.window not in self.windows:
            return gates
        return self._intersect_ranges(gates, self._normalise_window(self.windows[self.window]))

    @staticmethod
    def _normalise_window(win):
        if isinstance(win, int):
            return [(win, win + 1)]
        if (
            isinstance(win, (list, tuple))
            and len(win) == 2
            and all(isinstance(x, (int, np.integer)) for x in win)
        ):
            lo, hi = int(win[0]), int(win[1])
            return [(min(lo, hi), max(lo, hi))]
        ranges = []
        for item in win or []:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                lo, hi = int(item[0]), int(item[1])
                ranges.append((min(lo, hi), max(lo, hi)))
            elif isinstance(item, (int, np.integer)):
                ranges.append((int(item), int(item) + 1))
        return ranges

    @staticmethod
    def _intersect_ranges(gates, ranges):
        if not gates:
            return ranges
        if not ranges:
            return gates
        overlap = [
            (max(a, c), min(b, d)) for a, b in gates for c, d in ranges if max(a, c) < min(b, d)
        ]
        return overlap or [(0, 0)]  # a disjoint selection must not mean "all"

    def channel_text(self) -> str:
        chs = self.channels
        return "Routing channels: " + (
            ", ".join(str(c) for c in chs) if chs else "all (unfiltered)"
        )

    def window_text(self) -> str:
        ranges = self.microtime_ranges
        return "Micro-time: " + (
            "; ".join(f"{a}:{b}" for a, b in ranges) if ranges else "full decay (unfiltered)"
        )

    def apply_setup_defaults(self, params: dict[str, Any]) -> None:
        """A setup's saved ``burst_selection`` block."""
        if "dT_min" in params:
            self.dt_min = float(params["dT_min"])
        if "dT_max" in params:
            self.dt_max = float(params["dT_max"])
        if "use_dT_min" in params:
            self.dt_min_active = bool(params["use_dT_min"])
        if "use_dT_max" in params:
            self.dt_max_active = bool(params["use_dT_max"])
        if "photon_threshold" in params:
            self.min_photons = int(params["photon_threshold"])
        if "ph_window" in params:
            self.photon_window = int(params["ph_window"])
        if "invert_filter" in params:
            self.invert = bool(params["invert_filter"])
        if "filter_active" in params:
            self.filter_active = bool(params["filter_active"])
        if "use_gap_fill" in params:
            self.use_gap_fill = bool(params["use_gap_fill"])
        if "max_gap" in params:
            self.merge_gap = int(params["max_gap"])
        if "trace_bin_width" in params:
            self.trace_bin_ms = float(params["trace_bin_width"])
        algorithm = params.get("tttrlib_algorithm")
        if algorithm and algorithm in self.algorithms:
            self.algorithm = str(algorithm)
            self.parameters = {
                **search_defaults(self.algorithm),
                **dict(params.get("tttrlib_parameters") or {}),
            }

    def burst_selection_parameters(self) -> dict[str, Any]:
        """This run's parameters in the setup / ``Info`` file vocabulary."""
        params: dict[str, Any] = {
            "dT_min": float(self.dt_min),
            "dT_max": float(self.dt_max),
            "use_dT_min": bool(self.dt_min_active),
            "use_dT_max": bool(self.dt_max_active),
            "photon_threshold": int(self.min_photons),
            "invert_filter": bool(self.invert),
            "filter_mode": BurstFilterMode.TTTRLIB.value,
            "filter_active": bool(self.filter_active),
            "use_gap_fill": bool(self.use_gap_fill),
            "max_gap": int(self.merge_gap),
            "trace_bin_width": float(self.trace_bin_ms),
            "channels": self.channels,
            "decay_coarse": int(self.decay_bins),
            "ph_window": int(self.photon_window),
            "tttrlib_algorithm": self.algorithm,
            "tttrlib_parameters": copy.deepcopy(self.parameters),
        }
        if self.microtime_ranges:
            params["microtime_ranges"] = [list(r) for r in self.microtime_ranges]
        return params

    def save_defaults_to_setup(self) -> str:
        """Store the current filter and search as the selected setup's defaults."""
        if not self.setup_name:
            raise ValueError(
                "No detector setup selected: choose or save one in the detector setup first."
            )
        setup = load_setups().get(self.setup_name)
        if setup is None:
            raise ValueError(f"The setup '{self.setup_name}' is not in the setups store.")
        setup = copy.deepcopy(setup)
        setup["burst_selection"] = self.burst_selection_parameters()
        save_setup(self.setup_name, setup)
        self.status_text = f"Burst-selection defaults saved to the setup '{self.setup_name}'."
        return self.setup_name

    # -- search ---------------------------------------------------------------------------------------------- #
    def algorithm_options(self) -> list[tuple[str, str]]:
        return [
            (
                name,
                "Dual-color burst search (DCBS)"
                if name == "coincident"
                else str(spec.get("label", name)),
            )
            for name, spec in self.algorithms.items()
        ]

    def set_algorithm(self, name: str) -> None:
        """Select a search; its parameters start from the registry defaults."""
        name = str(name)
        if name == self.algorithm or name not in self.algorithms:
            return
        self.algorithm = name
        if name == "coincident":
            self.detector = ALL
            self.window = ALL
            self.selected_detectors = None
        self.parameters = search_defaults(name)
        if "channel_groups" in self.search_schema().get(
            "properties", {}
        ) and not self.parameters.get("channel_groups"):
            self.parameters["channel_groups"] = [
                list(map(int, d.get("chs", []))) for d in self.detectors.values()
            ]
        self.settings_changed()

    @property
    def algorithm_choice(self) -> str:
        """The selected search, for a choice field (a change resets the parameters to that search's defaults)."""
        return self.algorithm

    @algorithm_choice.setter
    def algorithm_choice(self, name: str) -> None:
        self.set_algorithm(name)

    def bounds(self, name: str):
        """Spec hook: the visible-window start runs over the active file."""
        if name == "window_start_s":
            return (0.0, max(0.0, self.timeline_span() - float(self.window_length_s)))
        return None

    def search_schema(self) -> dict[str, Any]:
        return dict((self.algorithms.get(self.algorithm) or {}).get("params_schema") or {})

    def search_summary(self) -> str:
        if self.algorithm == "coincident":
            selected = self.selected_detectors
            if selected is None:
                return "Requires overlapping G|G and R|G bursts under donor excitation, using their PIE gates."
            if len(selected) < 2:
                return "Select at least two detectors for coincident burst search."
            return (
                "Requires overlapping bursts in "
                + ", ".join(selected)
                + ", using each detector's PIE gate."
            )
        return str((self.algorithms.get(self.algorithm) or {}).get("summary") or "")

    def nested_schema(self) -> dict[str, Any]:
        """Schema of the inner search of a composite search (``{}`` for a flat one)."""
        props = self.search_schema().get("properties") or {}
        nested = props.get("parameters") or {}
        selector = (nested.get("parameters_of") or {}).get("selector")
        if not selector:
            return {}
        inner = self.parameters.get(selector) or (props.get(selector) or {}).get("default")
        return dict((self.algorithms.get(str(inner)) or {}).get("params_schema") or {})

    def search_sections(self) -> list[dict[str, Any]]:
        return schema_sections(self.search_schema())

    def nested_sections(self) -> list[dict[str, Any]]:
        return schema_sections(self.nested_schema())

    # -- settings -------------------------------------------------------------------------------------------- #
    def output_formats(self) -> list[str]:
        return diag_mod.output_formats_for_inputs(self.files)

    #: Which workspace dataset each file is (its analysis container is that dataset's), by path.
    sources: dict | None = None

    def container_dirs(self) -> dict[str, str]:
        """Per file, the folder of its photon dataset's analysis container in the project."""
        from chisurf.core.project.analysis import container_dir, session_dir

        sources = getattr(self, "sources", {}) or {}
        # Asked every frame by the run picker: computed again only when files, datasets or project change.
        key = (tuple(map(str, self.files)), tuple(sorted(sources.items())), str(session_dir()))
        cached = getattr(self, "_container_dirs", None)
        if cached is not None and cached[0] == key:
            return dict(cached[1])
        dirs = {
            str(path): str(container_dir(sources.get(str(Path(path).resolve()), "")))
            for path in self.files
        }
        self._container_dirs = (key, dirs)
        return dict(dirs)

    def output_text(self) -> str:
        return "Results go to: the project (each measurement's runs, beside its photons)"

    def enabled(self, name: str) -> bool:
        """Spec hook: the zip options apply to a companion folder only."""
        if name == "window" and self.algorithm == "coincident":
            return False  # DCBS applies each checked detector's own gate
        if name == "zip_output":
            return "bur" in self.output_formats()
        if name == "remove_folder":
            return bool(self.zip_output) and "bur" in self.output_formats()
        if name == "dt_min":
            return bool(self.dt_min_active)
        if name == "dt_max":
            return bool(self.dt_max_active)
        if name == "merge_gap":
            return bool(self.use_gap_fill)
        if name == "mmfdb_output":
            return self._database_ships()
        if name == "sample_id":
            return self._registers_in_mmfdb()
        return True

    @staticmethod
    def _database_ships() -> bool:
        from chisurf.core.mmfdb_services import database_ships

        return database_ships()

    def _registers_in_mmfdb(self) -> bool:
        """The switch is on and can be: settings from the desktop may carry it to the browser."""
        return bool(self.mmfdb_output) and self._database_ships()

    def mmfdb_tooltip(self) -> str:
        """Spec hook: why the MMFDB switch is greyed, "" where it can be used."""
        from chisurf.emtk.dataset_picker import no_database

        return no_database()

    def analysis_settings(self) -> AnalysisSettings:
        """The :class:`AnalysisSettings` of a run."""
        parameters = copy.deepcopy(self.parameters)
        if self.algorithm == "coincident":
            from chisurf.core.fluorescence.burst.tttrlib_search import SEARCH_DETECTORS
            from chisurf.core.fluorescence.detector_names import ACCEPTOR, DONOR, find

            selected = (
                self.selected_detectors
                if self.selected_detectors is not None
                else [find(self.detectors, role) for role in (DONOR, ACCEPTOR)]
            )
            parameters[SEARCH_DETECTORS] = {
                name: {
                    "chs": [int(c) for c in (self.detectors[name].get("chs") or [])],
                    "micro_time_ranges": [
                        list(r) for r in (self.detectors[name].get("micro_time_ranges") or [])
                    ],
                }
                for name in selected
                if name is not None
            }
            parameters["channel_groups"] = [
                entry["chs"] for entry in parameters[SEARCH_DETECTORS].values()
            ]
            parameters["min_groups"] = max(2, len(parameters[SEARCH_DETECTORS]))
        elif self.selected_detectors is not None or self.detector in self.detectors:
            from chisurf.core.fluorescence.burst.tttrlib_search import SEARCH_DETECTORS

            parameters[SEARCH_DETECTORS] = self.selecting_detectors()
            if self.window != ALL:
                selected_window = self._normalise_window(self.windows.get(self.window, []))
                for entry in parameters[SEARCH_DETECTORS].values():
                    entry["micro_time_ranges"] = self._intersect_ranges(
                        entry.get("micro_time_ranges") or [], selected_window
                    )
        elif self.algorithm == "cusum_sprt" and self.window != ALL and parameters.get("_detectors"):
            # The explicit PIE window further restricts the streams searched.
            selected_window = self.microtime_ranges
            for entry in parameters["_detectors"].values():
                entry["micro_time_ranges"] = self._intersect_ranges(
                    entry.get("micro_time_ranges") or [], selected_window
                )
        dcbs = self.algorithm == "coincident"
        filter_settings = PhotonFilterSettings(
            channels=[] if dcbs else self.channels,
            microtime_ranges=[] if dcbs else self.microtime_ranges,
            filter_active=bool(self.filter_active),
            used_filter=BurstFilterMode.TTTRLIB,
            count_rate_filter=CountRateFilterSettings(
                n_ph_max=int(self.min_photons), time_window=1e-3, invert=bool(self.invert)
            ),
            tttrlib_search=TttrlibSearchSettings(algorithm=self.algorithm, parameters=parameters),
            delta_macro_time_filter=DeltaMacroTimeFilterSettings(
                dT_min=float(self.dt_min),
                dT_max=float(self.dt_max),
                dT_min_active=bool(self.dt_min_active),
                dT_max_active=bool(self.dt_max_active),
            ),
            invert_filter=bool(self.invert),
            max_gap=int(self.merge_gap) if self.use_gap_fill else 0,
            use_gap_fill=bool(self.use_gap_fill),
        )
        formats = self.output_formats()
        return AnalysisSettings(
            photon_filter=filter_settings,
            burst_detection=BurstDetectionSettings(
                min_photons=int(self.min_photons),
                photon_window=int(self.photon_window),
                time_window=float(self.dt_max) / 1000.0,
            ),
            output_formats=formats,
            zip_output=bool(self.zip_output) and "bur" in formats,
            remove_folder=bool(self.remove_folder) and bool(self.zip_output) and "bur" in formats,
        )

    def request(self) -> dict[str, Any]:
        """Keyword arguments of ``BurstSelectionClient.analyze_files`` (without the files and MMFDB context)."""
        return dict(
            settings=asdict(self.analysis_settings()),
            windows=self.windows_record(),
            detectors=copy.deepcopy(self.detectors),
            channel_settings=copy.deepcopy(self.channel_settings),
            filetype=self.file_type,
            # Each run goes into its photon dataset's analysis container, which the project
            # carries embedded; the legacy bi4_bur/ folder is an explicit export, not a by-product.
            container_dirs=self.container_dirs(),
            selected_setup=self.setup_name,
            legacy_parameters=self.burst_selection_parameters(),
        )

    def blocked_reason(self) -> str | None:
        """Why a search must not run (an unconverted µs-ALEX file under micro-time gates), or ``None``."""
        if not self.detectors or not self.files:
            return None
        from chisurf.plugins.core.formats.staging import open_tttr

        try:
            tttr = open_tttr(str(self.files[0]))
        except Exception:  # noqa: BLE001 - an unreadable file fails in the run, with its own message
            return None
        reason = diag_mod.gate_mismatch_warning(tttr, self.detectors)
        if reason is None:
            return None
        return (
            "Burst search not run.\n\n"
            + reason
            + "\n\nNothing was written. Run the Alternation step "
            "(press its convert button); the search then runs on the converted measurement."
        )

    def _fingerprint_of(self, request: dict[str, Any]) -> str:
        from chisurf.core.runtime import analysis_cache

        return analysis_cache.fingerprint(
            self.files,
            {**request, "_read_context": analysis_cache.photon_read_context()},
            extra=analysis_cache.algorithm_tag("burst_selection", ALGORITHM_VERSION, "tttrlib"),
        )

    # -- MMFDB output ---------------------------------------------------------------------------------------- #
    def _mmfdb_db(self):
        from ..api.mmfdb import acquire_mmfdb_connection

        return acquire_mmfdb_connection()

    def _mmfdb_session(self):
        db = self._mmfdb_db()
        if db is None:
            return None
        from chisurf.core.transform.mmfdb import runtime_session_for_database

        return runtime_session_for_database(db)

    def sample_options(self) -> list[tuple[str, str]]:
        """MMFDB samples (``[(id, label)]``), first entry "derive from the files"."""
        # Shown every frame: the database is asked at most every few seconds.
        cached = getattr(self, "_sample_options", None)
        if cached is not None and time.monotonic() - cached[0] < 5.0:
            return list(cached[1])
        options = [("", "From the raw files")]
        try:
            db = self._mmfdb_db()
            if db is not None:
                from mmfdb.samples.sample_manager import list_samples

                for sample in list_samples(db):
                    sid = str(sample.get("sample_id") or sample.get("id") or "")
                    if sid:
                        options.append((sid, str(sample.get("name") or sid)))
        except Exception:  # noqa: BLE001 - no database: only the default entry
            pass
        self._sample_options = (time.monotonic(), list(options))
        return options

    def mmfdb_context(self) -> dict[str, Any] | None:
        """The MMFDB archival context of a run (``None`` when MMFDB output is off).

        Raises
        ------
        RuntimeError
            When no sample can be determined (the Sample field says which).
        """
        if not self._registers_in_mmfdb():
            return None
        from ..api.mmfdb import (
            raw_artifact_id_for_path,
            register_raw_input_for_sample,
            sample_id_for_raw_path,
        )

        db = self._mmfdb_db()
        if db is None:
            return {"enabled": True}
        session = self._mmfdb_session()
        if session is None:
            raise RuntimeError("MMFDB output requires an authenticated session.")
        paths = [p.resolve() for p in self.files if p.is_file()]
        known = {sid for p in paths if (sid := sample_id_for_raw_path(db, p))}
        sample_id = self.sample_id or (next(iter(known)) if len(known) == 1 else "")
        if not sample_id:
            raise RuntimeError(
                "MMFDB output needs a sample: choose one in the Sample field of Output."
            )
        setup_id = self._ensure_setup_in_mmfdb(db, session)
        artifacts = {}
        for path in paths:
            artifact_id = raw_artifact_id_for_path(db, path) or register_raw_input_for_sample(
                db=db,
                path=path,
                sample_id=sample_id,
                filetype=self.file_type,
                selected_setup=self.setup_name,
                setup_id=setup_id,
                session=session,
            )
            if artifact_id:
                artifacts[str(path)] = artifact_id
        return {
            "enabled": True,
            "sample_id": sample_id,
            "source_artifact_ids": artifacts,
            "register_missing_inputs": True,
            "setup_id": setup_id,
        }

    def _ensure_setup_in_mmfdb(self, db, session) -> str:
        if not self.setup_name:
            return ""
        from chisurf.plugins.core.formats.setup_store import setup_id_for_name

        setup_id = setup_id_for_name(self.setup_name, session.user_id, "tttr_detector_setup")
        if db.get_setup(setup_id) is not None:
            return setup_id
        reading: dict[str, Any] = {"file_type": self.file_type}
        if self.window_resolution_s:  # the windows' channel width is part of the setup
            reading["micro_time_resolution"] = self.window_resolution_s * 1e12
        data = {"windows": self.windows, "detectors": self.detectors, "tttr_reading": reading}
        db.save_setup(
            setup_id=setup_id,
            name=self.setup_name,
            description="TTTR detector and PIE-window setup",
            configuration={"setup_type": "tttr_detector_setup", "setup_data": data},
            detectors=self.detectors,
            windows=self.windows,
            timing_resolution=reading,
            created_by_user_id=session.user_id,
            is_public=False,
        )
        return setup_id

    # -- the run --------------------------------------------------------------------------------------------- #
    def prepare_run(self, force: bool = False) -> str | None:
        """Check a run on the GUI thread; return why it does not run (``None`` = start the job).

        An identical request to the displayed result is answered by that result unless *force*.
        """
        if not self.files:
            return "No TTTR files selected."
        blocked = self.blocked_reason()
        if blocked is not None:
            return blocked
        if not self.algorithms:
            return "This tttrlib publishes no burst searches; update tttrlib."
        fingerprint = self._fingerprint_of(self.request())
        if not force and self.has_processed and fingerprint == self._result_fingerprint:
            self.unchanged = True
            self.status_text = (
                "Unchanged - kept the previous burst search (same files, same settings; nothing re-searched). "
                "Press Restart to search them again anyway."
            )
            return self.status_text
        self.unchanged = False
        self._fingerprint = fingerprint
        try:
            self._mmfdb = self.mmfdb_context()
        except RuntimeError as exc:
            return str(exc)
        return None

    #: A finished search of the current request that wrote nothing (run ahead of time, see
    #: :mod:`.speculative`): :meth:`run` stores it instead of searching again.
    _reuse: dict[str, Any] | None = None
    #: The search ahead whose bursts are on show (not stored yet): its result, ``None`` if none.
    ahead: dict[str, Any] | None = None

    # -- the search's background rate (CUSUM/SPRT) ------------------------------------------------ #
    #: The Background tool's estimate ``{detector: cps}`` for :attr:`_background_key`; ``None``
    #: while it is being made (or before one was asked for).
    _background: dict[str, float] | None = None
    _background_key: tuple | None = None
    #: The rate this model prefilled (``None``: the rate on show was typed, or restored).
    _prefilled_cps: float | None = None

    def selecting_detectors(self) -> dict:
        """The detectors the bursts are selected on: the one picked in Channel selection, else all."""
        detectors = {
            str(name): {
                "chs": [int(c) for c in (d or {}).get("chs", [])],
                "micro_time_ranges": [list(r) for r in (d or {}).get("micro_time_ranges") or []],
            }
            for name, d in (self.detectors or {}).items()
            if (d or {}).get("chs")
        }
        picked = getattr(self, "detector", None)
        if self.selected_detectors is not None:
            return {name: detectors[name] for name in self.selected_detectors if name in detectors}
        return {picked: detectors[picked]} if picked in detectors else detectors

    @property
    def background_estimate(self) -> dict[str, float] | None:
        """The Background tool's per-detector estimate the search's rate was prefilled from."""
        return self._background

    def sync_search_background(self) -> bool:
        """CUSUM/SPRT: search the photons of the selecting detectors, its background rate
        prefilled with their Background-tool estimate (summed) -- refilled when the file or the
        detectors change, until the user types a rate of their own. The estimate is made on a
        thread from the active file (the preview's photons when they are read, else the file),
        so it is there before the step was ever drawn.

        Returns whether the search may run with the rate it has (``False`` while the estimate
        that will replace it is still being made).
        """
        from chisurf.core.fluorescence.burst.tttrlib_search import SEARCH_DETECTORS

        if str(self.algorithm) != "cusum_sprt":
            return True
        detectors = self.selecting_detectors()
        if self.parameters.get(SEARCH_DETECTORS) != detectors:
            self.parameters[SEARCH_DETECTORS] = detectors
            self.settings_changed()
        path = self.active_file
        if path is None or not detectors:
            return True
        key = (str(path), json.dumps(detectors, sort_keys=True))
        if self._background_key != key:
            self._background_key, self._background = key, None
            self._estimate_background(path, detectors, key)
        typed = float(self.search.background_cps or 0.0)
        found = self._background
        if found is None:
            # a rate of the user's own (typed, or restored) is not replaced: search with it
            return typed > 0 and self._prefilled_cps is None
        total = sum(found.values())
        prefilled = self._prefilled_cps
        if total > 0 and (typed <= 0 or (prefilled is not None and abs(typed - prefilled) < 1e-6)):
            if abs(typed - total) > 1e-6:
                self.search.background_cps = total
                self.settings_changed()
            self._prefilled_cps = total
        return True

    def _estimate_background(self, path, detectors: dict, key) -> None:
        """The Background tool's per-detector estimate of *path*, on a thread (~1 s on 300 MB)."""
        from chisurf.core.fluorescence.burst.tttrlib_search import detector_backgrounds_cps

        def work() -> None:
            try:
                diag = self.diagnostic or {}
                tttr = diag.get("tttr") if str(diag.get("path")) == str(path) else None
                if tttr is None:
                    tttr = self._open_tttr.get(str(path))
                if tttr is None:  # read as the preview reads it, and kept for it (read once)
                    from ..api.io import load_tttr

                    tttr = self._open_tttr.setdefault(str(path), load_tttr(str(path)))
                found = detector_backgrounds_cps(tttr, detectors)
            except Exception:  # noqa: BLE001 - no prefill rather than a broken step
                found = {}
            if self._background_key == key:
                self._background = found

        threading.Thread(target=work, name="background-estimate", daemon=True).start()

    # -- the bursts of the search ahead on show ---------------------------------------------------- #
    def show_ahead(self, result: dict[str, Any], seconds: float | None = None) -> None:
        """Show the bursts a search ahead found (table, histogram, summary) before they are
        stored; nothing is written and the step is not done until Next stores them."""
        if self.has_processed:
            return
        self.ahead = result
        self.frames_by_file = self._result_frames(result)
        self.preview = False
        self._refresh_display_frame()
        meta = dict(result.get("metadata") or {})
        took = f", searched in {seconds:.1f} s" if seconds is not None else ""
        self.status_text = (
            f"{meta.get('n_bursts', 0)} bursts in {meta.get('n_files', len(self.files))} file(s)"
            f"{took}; {meta.get('n_selected', 0)} of {meta.get('n_photons', 0)} photons selected. "
            f"{self.run_word} keeps them."
        )
        self.notify("updated")

    def drop_ahead(self) -> None:
        """The settings changed: the bursts of the old search ahead leave the display."""
        if self.ahead is None:
            return
        self.ahead = None
        if not self.has_processed:
            self.frames_by_file = {}
            self.display_frame = None
        self.notify("updated")

    def search_ahead_request(self) -> dict[str, Any] | None:
        """The request a search run ahead of time makes -- :meth:`request` writing nothing --
        or ``None`` when a run cannot be split into search and store (MMFDB archival, a
        legacy folder or ``.bur`` tables are written by the search itself)."""
        if not (self.files and self.detectors and self.algorithms) or self._registers_in_mmfdb():
            return None
        request = self.request()
        if list(request["settings"].get("output_formats") or []) != ["pto"]:
            return None
        if request["settings"].get("zip_output"):
            return None
        request = copy.deepcopy(request)
        request["settings"]["output_formats"] = []
        return request

    def search_key(self) -> str:
        """What identifies a search: the files and the request (two equal keys find the same bursts).

        A detector's G factor (and the record of where it came from, :data:`SEARCH_BLIND`) is not
        part of it: no search, filter or burst summary reads it. The pipeline calibrates G from
        the reference dyes while the search ahead runs, and with G in the key that search was
        thrown away and run again (a whole search, 5-10 s on 12 M photons) for the same bursts.
        The run that is stored still records the G of the request it is stored with.
        """
        request = self.request()
        # Full setup is recorded as provenance but is not consumed by the search;
        # detector and window settings that do affect it are already in the request.
        request.pop("channel_settings", None)
        request["detectors"] = {
            name: {k: v for k, v in (info or {}).items() if k not in SEARCH_BLIND}
            if isinstance(info, dict)
            else info
            for name, info in (request.get("detectors") or {}).items()
        }
        return json.dumps(
            {"files": [str(p) for p in self.files], **request}, sort_keys=True, default=str
        )

    def run(self) -> dict[str, Any]:
        """Search every file (worker side of the job): one backend call, per-file progress.

        With :attr:`_reuse` (a search of this request that ran ahead of time) nothing is
        searched: its bursts are written into the containers.
        """
        paths = list(self.files)
        reuse, self._reuse = self._reuse, None
        if reuse is not None:
            self.status_text = f"Writing the bursts of {len(paths)} file(s) ..."
            self.notify("progress")
            result = self.client.store_results(paths, reuse, **self.request())
            self._finish(result)
            return result

        def progress(done: int, total: int, path: str) -> None:
            self.status_text = f"Searched {Path(path).name} ({done}/{total})"
            self.notify("progress")

        self.status_text = f"Searching {len(paths)} file(s) ..."
        self.notify("progress")
        result = self.client.analyze_files(
            paths, mmfdb=getattr(self, "_mmfdb", None), progress_callback=progress, **self.request()
        )
        self._finish(result)
        return result

    def _finish(self, result: dict[str, Any]) -> None:
        self.result = result
        self.ahead = None
        self.frames_by_file = self._result_frames(result)
        meta = dict(result.get("metadata") or {})
        self.has_processed = bool(self.frames_by_file)
        self._result_fingerprint = self._fingerprint if self.has_processed else None
        self.preview = False
        self._refresh_display_frame()
        warnings = result.get("warnings") or []
        self.status_text = (
            f"{meta.get('n_bursts', 0)} bursts in {meta.get('n_files', len(self.files))} file(s); "
            f"{meta.get('n_selected', 0)} of {meta.get('n_photons', 0)} photons selected."
            + (f" Output: {meta['output_folder']}" if meta.get("output_folder") else "")
            + (f" Warnings: {'; '.join(map(str, warnings))}" if warnings else "")
        )

    def _result_frames(self, result: dict[str, Any]) -> dict[str, Any]:
        """``{file: burst table}`` of a search's *result*, an empty table for a file without bursts.

        A search in this process hands its tables over as they are (``result["tables"]``, see
        :data:`..api.contract.RESULT_TABLES`); a remote one sends rows, rebuilt into a table here
        (2 s for 21 808 bursts, plus the 12 s their serialisation took).
        """
        from ..api.contract import RESULT_TABLES

        tables = result.get(RESULT_TABLES) or {}
        dataframes = result.get("dataframes") or {}
        frames: dict[str, Any] = {}
        for path in self.files:
            frame = None
            for key in (str(path), str(Path(path).resolve()), Path(path).name):
                if tables.get(key) is not None:
                    frame = tables[key]
                    break
                rows = dataframes.get(key)
                if rows:
                    frame = store_from_rows(rows)
                    break
            frames[str(path)] = frame if frame is not None else new_store()
        return frames

    @property
    def n_bursts(self) -> int:
        meta = (self.result or {}).get("metadata") or {}
        return int(meta.get("n_bursts", 0))

    def summary_rows(self) -> list[dict[str, str]]:
        """Key figures of the last run (the Summary panel)."""
        meta = dict((self.result or {}).get("metadata") or {})
        frame = self.display_frame
        rows = [
            ("Files", meta.get("n_files", len(self.files))),
            ("Bursts", meta.get("n_bursts", "")),
            ("Photons", meta.get("n_photons", "")),
            ("Selected photons", meta.get("n_selected", "")),
            ("Output folder", meta.get("output_folder", "")),
            ("Detector setup", self.setup_name or "custom"),
            ("Search", f"{self.algorithm} {json.dumps(self.parameters, default=str)}"),
        ]
        if frame is not None and row_count(frame):
            data = self._frame_cached("rows", (), lambda: _display_rows_frame(frame))
            names = column_names(data)
            means = [
                ("Number of Photons", "Mean photons"),
                ("Duration (ms)", "Mean duration (ms)"),
                ("Count Rate (KHz)", "Mean rate (kHz)"),
            ]
            # mean photons per burst in each detector (rows "Mean ph (G|G)", ...)
            for detector in self.detectors:
                column = f"Number of Photons ({detector})"
                if column in names:
                    means.append((column, f"Mean photons ({detector})"))
            for name, label in means:
                if name in names:
                    values = numeric_column(data, name)
                    values = values[np.isfinite(values)]
                    if values.size:
                        rows.append((label, f"{float(np.mean(values)):.4g}"))
        return [{"key": str(k), "value": str(v)} for k, v in rows]

    def result_json(self) -> str:
        meta = dict((self.result or {}).get("metadata") or {})
        return json.dumps(
            meta | {"settings": asdict(self.analysis_settings())}, indent=2, default=str
        )

    # -- the displayed burst table ----------------------------------------------------------------------- #
    def _refresh_display_frame(self) -> None:
        """The burst table, histogram, scatter and summary show the bursts of every searched file
        together: the files are one measurement (ten repeats, say), and its histogram is what is
        fitted. The diagnostic plots stay on the active file."""
        stacked = [
            (index, self.frames_by_file.get(str(path))) for index, path in enumerate(self.files)
        ]
        stacked = [(i, f) for i, f in stacked if f is not None and row_count(f)]
        if stacked:
            self.display_frame = diag_mod.display_frame(
                [f for _i, f in stacked], [i for i, _f in stacked]
            )
            return
        path = self.active_file
        frame = self.frames_by_file.get(str(path)) if path is not None else None
        if frame is None or row_count(frame) == 0:
            if not self.preview:
                self.display_frame = None
            return
        self.display_frame = diag_mod.display_frame([frame], [self.active_index])

    def burst_columns(self) -> list[str]:
        if self.display_frame is None:
            return list(UI_COLUMNS)
        return column_names(self.display_frame)

    def burst_rows(self, limit: int = 5000) -> list[dict[str, Any]]:
        """Rows of the displayed table without the zero separator rows (the first *limit*)."""
        if self.display_frame is None:
            return []

        def build():
            frame = self._frame_cached("rows", (), lambda: _display_rows_frame(self.display_frame))
            names = set(column_names(frame))
            columns = {key: np.asarray(frame[key])[:limit] for key in UI_COLUMNS if key in names}
            rows = (
                rows_from_table(columns)
                if columns
                else [{} for _ in range(len(range(row_count(frame))[:limit]))]
            )
            return [
                {"row": index, **{key: _cell_text(value) for key, value in row.items()}}
                for index, row in enumerate(rows)
            ]

        return self._frame_cached("burst_rows", (limit,), build)

    def feature_options(self) -> list[str]:
        if self.display_frame is None:
            return list(diag_mod.HISTOGRAM_FEATURES)
        names = [n for n in column_names(self.display_frame) if n != "File Idx"]
        return [*names, PROXIMITY_RATIO_COLUMN] if PROXIMITY_RATIO_COLUMN not in names else names

    def _frame_cached(self, name: str, key: tuple, build):
        """Memoise what is derived from the displayed burst table, per table.

        The step draws its histogram every frame, and deriving it -- the table without its
        separator rows, the feature's column, the bursts of the visible window -- copied the
        whole table two or three times a frame (~120 ms on 21 808 bursts). Kept for as long as
        :attr:`display_frame` is the same object: a run, a preview, a search ahead or another
        file all assign a new one, so a stale value cannot outlive its table.
        """
        frame = self.display_frame
        memo: tuple[Any, dict] | None = self.__dict__.get("_frame_memo")
        if memo is None or memo[0] is not frame:
            memo = (frame, {})
            self._frame_memo = memo
        full = (name, key)
        if full not in memo[1]:
            memo[1][full] = build()
        return memo[1][full]

    def feature_data(self, feature: str) -> np.ndarray:
        """The finite values of *feature* over every displayed burst (memoised per table)."""
        if self.display_frame is None:
            return np.array([], dtype=float)
        return self._frame_cached("feature", (feature,), lambda: self._feature_data(feature))

    def _feature_data(self, feature: str) -> np.ndarray:
        """:meth:`feature_data`, computed (empty for a column without numbers)."""
        try:
            return diag_mod.histogram_data_from_frame(self.display_frame, feature)
        except Exception:  # noqa: BLE001 - a non-numeric column has no histogram
            return np.array([], dtype=float)

    def window_feature_data(self, feature: str) -> np.ndarray:
        """The finite values of *feature* over the bursts of the visible window -- the bursts the
        count-rate trace shows (of the active file) -- memoised per table and window."""
        if self.display_frame is None:
            return np.array([], dtype=float)
        active = getattr(self, "active_file", None)
        name = Path(active).name if active is not None else None
        start, length = float(self.window_start_s), float(self.window_length_s)

        def build() -> np.ndarray:
            rows = self._frame_cached("rows", (), lambda: _display_rows_frame(self.display_frame))
            window = diag_mod.rows_in_window(rows, start, length, name)
            return diag_mod.histogram_data_from_frame(window, feature)

        key = (feature, start, length, name)
        memo = self.__dict__.get("_frame_memo")
        if memo is not None and memo[0] is self.display_frame:
            for cached in list(memo[1]):
                if cached[0] == "window" and cached[1] != key:
                    del memo[1][cached]
        return self._frame_cached("window", key, build)

    # -- histogram and GMM ------------------------------------------------------------------------------- #
    def histogram_range(self, data: np.ndarray) -> tuple[float, float]:
        lo, hi = float(self.hist_min), float(self.hist_max)
        if lo >= hi and data.size:
            lo, hi = float(np.min(data)), float(np.max(data))
            if lo == hi:
                lo, hi = lo - 0.5, hi + 0.5
        return lo, hi

    def auto_range(self) -> None:
        data = self.feature_data(self.hist_feature)
        if data.size == 0:
            return
        lo, hi = float(np.min(data)), float(np.max(data))
        if lo == hi:
            lo, hi = lo - 0.5, hi + 0.5
        self.hist_min, self.hist_max = lo, hi
        self.gmm_result = None

    def histogram(self) -> tuple[np.ndarray, np.ndarray, float] | None:
        """``(centres, counts, width)`` of the feature histogram, or ``None``."""
        data = self.feature_data(self.hist_feature)
        if data.size == 0:
            return None
        lo, hi = self.histogram_range(data)
        counts, edges = np.histogram(data, bins=max(1, int(self.hist_bins)), range=(lo, hi))
        return (edges[:-1] + edges[1:]) / 2.0, counts.astype(float), float(edges[1] - edges[0])

    def _gmm(self, n_components: int):
        from chisurf.core.ml import GaussianMixture

        s = self.gmm_settings
        return GaussianMixture(
            n_components=n_components,
            covariance_type=s["covariance_type"],
            random_state=s["random_state"],
            max_iter=s["max_iter"],
            n_init=s["n_init"],
            tol=s["tol"],
            reg_covar=s["reg_covar"],
        )

    def fit_gmm(self) -> dict[str, Any]:
        """Fit the feature histogram with a Gaussian mixture; the result is kept for the plot."""
        data = self.feature_data(self.hist_feature)
        hist = self.histogram()
        n = int(self.gmm_components)
        if self.gmm_auto_components and n == 0 and data.size > 1:
            max_c = min(int(self.gmm_settings["max_components"]), data.size)
            bic = [
                self._gmm(c).fit(data.reshape(-1, 1)).bic(data.reshape(-1, 1))
                for c in range(1, max_c + 1)
            ]
            n = int(np.argmin(bic) + 1)
        if hist is None or n <= 0 or data.size < n:
            self.gmm_result = {
                "error": "GMM fitting skipped: not enough data points or zero components."
            }
            return self.gmm_result
        centres, counts, _w = hist
        lo, hi = self.histogram_range(data)
        x = np.linspace(lo, hi, 200)
        model = self._gmm(n)
        model.fit(data.reshape(-1, 1))
        y = np.exp(model.score_samples(x.reshape(-1, 1)))
        scale = float(np.max(counts)) / float(np.max(y)) if np.max(y) > 0 else 1.0
        components = []
        rows = []
        for i in range(n):
            mean = float(model.means_[i, 0])
            var = float(np.asarray(model.covariances_).reshape(n, -1)[i, 0])
            weight = float(model.weights_[i])
            components.append(
                weight * np.exp(-0.5 * (x - mean) ** 2 / var) / np.sqrt(2 * np.pi * var) * scale
            )
            rows.append(
                {
                    "component": str(i + 1),
                    "weight": f"{weight:.3f}",
                    "mean": f"{mean:.3f}",
                    "std": f"{np.sqrt(var):.3f}",
                }
            )
        self.gmm_result = {
            "x": x,
            "total": y * scale,
            "components": components,
            "rows": rows,
            "n": n,
        }
        return self.gmm_result

    def gmm_rows(self) -> list[dict[str, str]]:
        return list((self.gmm_result or {}).get("rows") or [])

    def scatter(self) -> tuple[np.ndarray, np.ndarray] | None:
        x, y = self.feature_data(self.scatter_x), self.feature_data(self.scatter_y)
        if x.size == 0 or y.size == 0 or self.display_frame is None:
            return None
        frame = _display_rows_frame(self.display_frame)
        xs = _column_or_pr(frame, self.scatter_x)
        ys = _column_or_pr(frame, self.scatter_y)
        if xs is None or ys is None:
            return None
        ok = np.isfinite(xs) & np.isfinite(ys)
        return xs[ok], ys[ok]

    # -- diagnostics (the visible window of the active file) ------------------------------------------------- #
    def load_diagnostics(self) -> dict[str, Any] | None:
        """Filter and search the visible window of the active file (photon arrays + bursts), and preview its bursts."""
        path = self.active_file
        if path is None:
            self.diagnostic = None
            return None
        settings = asdict(self.analysis_settings())
        diag = self.client.load_diagnostics(
            path,
            settings,
            window_s=float(self.window_length_s) or None,
            window_start_s=float(self.window_start_s),
            tttr=self._open_tttr.get(str(path)),
        )
        if not diag or "tttr" not in diag:
            self.diagnostic = None
            self.status_text = f"Diagnostics unavailable for {path.name}."
            return None
        diag["path"] = path
        self._open_tttr[str(path)] = diag["tttr"]
        self.diagnostic = diag
        if not self.has_processed and self.ahead is None:  # the search ahead's bursts stay on show
            self._preview(diag)
        return diag

    def _preview(self, diag: dict[str, Any]) -> None:
        start_stop = diag.get("start_stop")
        if start_stop is None or len(start_stop) == 0:
            return
        from chisurf.core.fluorescence.excitation import setup_in_data

        from ..api.selection import summarize_bursts

        applied = setup_in_data(self.preflight_setup(), diag["tttr"])  # the data's channels
        frame = summarize_bursts(
            start_stop,
            str(diag["path"]),
            diag["tttr"],
            windows=applied.get("windows") or {},
            detectors=applied.get("detectors") or {},
        )
        self.display_frame = diag_mod.display_frame([frame], [self.active_index])
        self.preview = True
        end = float(self.window_start_s) + float(self.window_length_s)
        warning = diag_mod.gate_mismatch_warning(diag["tttr"], self.detectors)
        self._check_windows(diag["tttr"])
        self.status_text = (
            f"Preview of {self.window_start_s:.1f}:{end:.1f} s: {len(start_stop)} burst(s). "
            "These are the bursts of the visible window only; "
            f"press {self.run_word} to search every photon and write the table."
            + (f" Warning: {warning}" if warning else "")
            + (f" {self.windows_check_text()}" if self.windows_check_text() else "")
        )

    # -- the excitation windows against the data (the shared pre-flight) --------------------------------- #
    def preflight_setup(self) -> dict:
        """The setup the search uses, for the shared window pre-flight."""
        reading = (
            {"micro_time_resolution": self.window_resolution_s * 1e12}
            if self.window_resolution_s
            else {}
        )
        return {"windows": self.windows, "detectors": self.detectors, "tttr_reading": reading}

    def windows_record(self) -> dict:
        """The windows and gates with the channel width they are in (``tttrlib.micro_time_windows``):
        what the request carries."""
        from tttrlib import setup_micro_time_windows

        return setup_micro_time_windows(self.preflight_setup())

    def take_preflight_setup(self, setup: dict) -> None:
        """The user took the detected windows (and gates) for the search; the saved setup is
        not changed."""
        self.windows = copy.deepcopy(setup.get("windows") or {})
        self.detectors = copy.deepcopy(setup.get("detectors") or self.detectors)
        res = (setup.get("tttr_reading") or {}).get("micro_time_resolution")
        self.window_resolution_s = float(res) * 1e-12 if res else None
        if self.window not in (ALL, *self.windows):
            self.window = ALL
        self.status_text = "Windows from the data: " + format_ranges(self.windows)
        self.settings_changed()

    def _check_windows(self, tttr) -> None:
        """Hold the PIE windows and detector gates against the previewed measurement."""
        self.run_windows_preflight(tttr)

    def timeline_span(self) -> float:
        """Length of the active file in seconds (0 before its diagnostics are loaded)."""
        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        if tttr is None:
            return 0.0
        if "_span_s" not in diag:  # every frame asks (the window slider's range): read it once
            mt = np.asarray(tttr.macro_times)
            res = float(tttr.header.macro_time_resolution)
            diag["_span_s"] = float(mt[-1] - mt[0]) * res if mt.size else 0.0
        return diag["_span_s"]

    def _macro_times(self) -> np.ndarray:
        diag = self.diagnostic or {}
        if "_macro_times" not in diag:
            diag["_macro_times"] = np.asarray(diag["tttr"].macro_times)
        return diag["_macro_times"]

    def _window_indices(self) -> tuple[int, int]:
        """Photon indices of the visible window, memoised per diagnostic and window.

        The plots key their curves on it every frame; computing it copied every macro time of
        the file out of tttrlib and searched them (~50 ms a frame on a 20 M-photon file), which
        made the whole window sluggish after a search.
        """
        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        n = int(len(diag.get("selected", [])))
        if tttr is None or n == 0:
            return 0, 0
        key = (float(self.window_length_s), float(self.window_start_s))
        cache = diag.setdefault("_window_indices", {})
        if key not in cache:
            from .client import BurstSelectionClient

            client = self.client
            if isinstance(client, BurstSelectionClient):
                window = client._window_indices(
                    tttr, key[0] or None, key[1], macro_times=self._macro_times()
                )
            else:
                window = client._window_indices(tttr, key[0] or None, key[1])
            cache.clear()  # one window at a time: a dragged slider leaves no trail
            cache[key] = window if window is not None else (0, n)
        return cache[key]

    def _curves_cached(self, name: str, key: tuple, build):
        """Memoise a diagnostic plot's curves on the diagnostic they were made from.

        The plots ask for their curves every frame; binning every photon of the window each time cost ~0.3 s a
        frame. The cache lives in the diagnostic dict, which :meth:`load_diagnostics` replaces whenever the
        filter, the search or the window changes, so a stale curve cannot outlive its photons.
        """
        diag = self.diagnostic
        if diag is None:
            return build()
        cache = diag.setdefault("_curves", {})
        full = (name, key)
        if full not in cache:
            for previous in [entry for entry in cache if entry[0] == name]:
                del cache[previous]
            cache[full] = build()
        return cache[full]

    def trace_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Count-rate trace (Hz) of the visible window, memoised per diagnostic (see :meth:`_trace_curves`)."""
        return self._curves_cached(
            "trace_curves",
            (
                self.trace_bin_ms,
                self.show_all_photons,
                self.show_selected_photons,
                self._window_indices(),
                self._burst_frame_key(),
            ),
            self._trace_curves,
        )

    def _trace_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Count-rate trace (Hz) of the visible window: ``{"all": (t, rate), "selected": (t, rate)}``.

        Full resolution, one value per bin: thinning is done for the range on screen by
        :meth:`visible_trace_curves`. Thinning the whole window once (60 s of 1 ms bins to 4000
        points, i.e. the min and max of every 30 ms) and zooming into that made every burst a
        spike from 0 and the background between bursts look elevated -- read as "bursts split"
        on a measured sample (the bursts were whole; see the Burst Selection OKF concept).

        "Selected" is the photons of the bursts the table holds (``start_stop``: gap fill and
        photon minimum applied), not the raw search mask, whose sub-minimum fragments the
        filter drops.
        """
        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        first, last = self._window_indices()
        if tttr is None or last <= first:
            return {}
        width_ms = max(float(self.trace_bin_ms), 1e-3)
        out = {}
        if self.show_all_photons:
            out["all"] = diag_mod.trace_rate_hz(
                tttr[np.arange(first, last)], width_ms / 1000.0, width_ms, 0.0
            )
        if self.show_selected_photons:
            idx = np.flatnonzero(self._burst_photon_mask(first, last)) + first
            if idx.size:
                out["selected"] = diag_mod.trace_rate_hz(
                    tttr[idx], width_ms / 1000.0, width_ms, 0.0
                )
        return out

    def _burst_frame_key(self):
        path = self.active_file
        frame = self.frames_by_file.get(str(path)) if path is not None else None
        return (str(path), id(frame)) if frame is not None else None

    def _burst_intervals(self) -> np.ndarray:
        """Use the completed search across the file; previews only cover their old window."""
        return self._curves_cached(
            "burst_intervals", (self._burst_frame_key(),), self._make_burst_intervals
        )

    def _make_burst_intervals(self) -> np.ndarray:
        path = self.active_file
        frame = self.frames_by_file.get(str(path)) if path is not None else None
        if frame is not None:
            frame = burst_rows_for_display(frame)
            if {"First Photon", "Last Photon"}.issubset(column_names(frame)):
                first = numeric_column(frame, "First Photon")
                last = numeric_column(frame, "Last Photon")
                valid = np.isfinite(first) & np.isfinite(last) & (first >= 0) & (last >= first)
                return np.column_stack((first[valid], last[valid])).astype(np.int64)
        return np.asarray((self.diagnostic or {}).get("start_stop", []), dtype=np.int64).reshape(
            -1, 2
        )

    def _burst_photon_mask(self, first: int = 0, last: int | None = None) -> np.ndarray:
        """Photons of the bursts in ``start_stop`` (inclusive stops); the search mask if there are none."""
        diag = self.diagnostic or {}
        selected = np.asarray(diag.get("selected", []), dtype=bool)
        last = selected.size if last is None else min(int(last), selected.size)
        first = max(0, min(int(first), last))
        start_stop = self._burst_intervals()
        if start_stop.size == 0:
            return (
                np.zeros(last - first, dtype=bool)
                if self._burst_frame_key() is not None
                else selected[first:last]
            )
        start_stop = start_stop[(start_stop[:, 1] >= first) & (start_stop[:, 0] < last)]
        edges = np.zeros(last - first + 1, dtype=np.int32)
        np.add.at(edges, np.clip(start_stop[:, 0] - first, 0, last - first), 1)
        np.add.at(edges, np.clip(start_stop[:, 1] + 1 - first, 0, last - first), -1)
        return np.cumsum(edges[:-1]) > 0

    def burst_spans(self) -> tuple[np.ndarray, np.ndarray]:
        """``(start_s, stop_s)`` of the bursts in the visible window, on the trace's clock.

        Memoised per diagnostic and window (see :meth:`_curves_cached`): every frame shades the
        spans, and each time it copied every macro time of the file out of tttrlib (~70 ms).
        """
        return self._curves_cached(
            "burst_spans", (self._window_indices(), self._burst_frame_key()), self._burst_spans
        )

    def _burst_spans(self) -> tuple[np.ndarray, np.ndarray]:
        """:meth:`burst_spans`, computed."""
        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        start_stop = self._burst_intervals()
        first, last = self._window_indices()
        if tttr is None or start_stop.size == 0 or last <= first:
            return np.zeros(0), np.zeros(0)
        inside = (start_stop[:, 1] >= first) & (start_stop[:, 0] < last)
        start_stop = start_stop[inside]
        macro = self._macro_times()
        resolution = float(tttr.header.macro_time_resolution)
        return (
            macro[start_stop[:, 0]].astype(float) * resolution,
            macro[start_stop[:, 1]].astype(float) * resolution,
        )

    def visible_trace_curves(
        self, lo: float | None = None, hi: float | None = None
    ) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """:meth:`trace_curves` cut to ``[lo, hi]`` seconds (one bin of margin) and thinned there.

        Zoomed in to fewer than :data:`TRACE_PLOT_POINTS` bins the plot draws every bin as it is.
        """
        from chisurf.plugins.core.formats.decimate import thin_for_plot

        out = {}
        for key, (t, r) in self.trace_curves().items():
            t, r = np.asarray(t, dtype=float), np.asarray(r, dtype=float)
            if lo is not None and hi is not None and t.size:
                a = max(0, int(np.searchsorted(t, lo, side="right")) - 1)
                b = min(t.size, int(np.searchsorted(t, hi, side="right")) + 1)
                t, r = t[a:b], r[a:b]
            out[key] = thin_for_plot(t, r, max_points=TRACE_PLOT_POINTS)
        return out

    def dt_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Inter-photon times of the visible window, memoised per diagnostic (see :meth:`_dt_curves`)."""
        return self._curves_cached(
            "dt_curves",
            (
                self.show_all_photons,
                self.show_selected_photons,
                self._window_indices(),
                self._burst_frame_key(),
            ),
            self._dt_curves,
        )

    def _dt_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Inter-photon time (ms) against photon index over the visible window (all / selected)."""
        from chisurf.plugins.core.formats.decimate import thin_for_plot

        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        first, last = self._window_indices()
        if tttr is None or last <= first:
            return {}
        macro = self._macro_times()
        prev = macro[first - 1] if first else macro[first]
        d_t = (
            np.diff(macro[first:last], prepend=prev)
            * float(tttr.header.macro_time_resolution)
            * 1000.0
        )
        index = np.arange(first, last, dtype=float)
        selected = self._burst_photon_mask(first, last)
        out = {}
        if self.show_all_photons:
            out["all"] = thin_for_plot(index, d_t, max_points=MAX_PLOT_POINTS)
        if self.show_selected_photons and selected.any():
            out["selected"] = thin_for_plot(
                index[selected], d_t[selected], max_points=MAX_PLOT_POINTS
            )
        return out

    def selected_dt_line(self) -> tuple[np.ndarray, np.ndarray]:
        """The selected photons of :meth:`dt_curves` as a line that stops at the end of each burst.

        Joined, the line runs from the last photon of a burst to the first one of the next, over
        photons no burst holds.
        """
        index, d_t = self.dt_curves()["selected"]

        def build():
            burst = np.searchsorted(np.sort(self._burst_intervals()[:, 0]), index, side="right")
            ends = np.flatnonzero(np.diff(burst)) + 1
            return np.insert(index, ends, np.nan), np.insert(d_t, ends, np.nan)

        key = (self._window_indices(), self._burst_frame_key())
        return self._curves_cached("selected_dt_line", key, build)

    def decay_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Micro-time histograms of the file and the selected photons, memoised per diagnostic (see :meth:`_decay_curves`)."""
        return self._curves_cached(
            "decay_curves",
            (
                self.decay_bins,
                self.show_all_photons,
                self.show_selected_photons,
                self._window_indices(),
                self._burst_frame_key(),
            ),
            self._decay_curves,
        )

    def _decay_curves(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Micro-time histograms (ns, counts) of the file and of the selected photons, trailing zeros cut."""
        diag = self.diagnostic or {}
        tttr = diag.get("tttr")
        first, last = self._window_indices()
        if tttr is None or last <= first:
            return {}
        coarse = max(1, int(self.decay_bins))
        out = {}

        def trimmed(y, x):
            y, x = np.asarray(y, dtype=float), np.asarray(x, dtype=float)
            positive = np.where(y > 0)[0]
            if positive.size == 0:
                return None
            end = int(positive[-1]) + 1
            return x[:end] * 1e9, y[:end]

        if self.show_all_photons:
            got = trimmed(*tttr[np.arange(first, last)].get_microtime_histogram(coarse))
            if got is not None:
                out["all"] = got
        idx = np.flatnonzero(self._burst_photon_mask(first, last)) + first
        if self.show_selected_photons and idx.size:
            got = trimmed(*tttr[idx].get_microtime_histogram(coarse))
            if got is not None:
                out["selected"] = got
        return out

    def thresholds(self) -> dict[str, float | None]:
        """Lines the dT plot draws: the active macro-time cuts in ms."""
        return {
            "dt_min": float(self.dt_min) if self.dt_min_active else None,
            "dt_max": float(self.dt_max) if self.dt_max_active else None,
        }

    # -- output ---------------------------------------------------------------------------------------------- #
    def combined_frame(self):
        frames = [f for f in self.frames_by_file.values() if f is not None and row_count(f)]
        return concat_stores(frames) if frames else None

    def export_flr_cif(self, path) -> Path:
        """Write burst data and recorded settings with MMFDB dictionary categories."""
        if self.display_frame is None or row_count(self.display_frame) == 0:
            raise ValueError("No burst data to export.")
        import hashlib
        from importlib.metadata import PackageNotFoundError, version
        from uuid import uuid4

        from chisurf.plugins.burst.burst_analysis.calibration_report import file_entry
        from chisurf.plugins.core.formats.fluorescence.burst_bcif import (
            write_burst_bcif,
            write_burst_cif,
        )

        target = Path(path)
        request = self.request()
        sources = [str(p) for p in self.files]
        fingerprint = hashlib.sha256(
            json.dumps(request, sort_keys=True, default=str).encode()
        ).hexdigest()
        try:
            software_version = version("chisurf")
        except PackageNotFoundError:
            software_version = "unknown"
        provenance = {
            "operation_id": str(uuid4()),
            "operation_type": "burst_selection",
            "algorithm": self.algorithm,
            "software_package": "chisurf",
            "software_version": software_version,
            "settings_hash": fingerprint,
            "settings": request,
            "sources": sources,
            "source_files": [file_entry(p) for p in sources],
            "metadata": dict(self.metadata),
        }
        write = write_burst_bcif if target.suffix.lower() == ".bcif" else write_burst_cif
        frame = _display_rows_frame(self.display_frame)
        names = column_names(frame)
        if "First File" not in names and "File Idx" in names:
            indices = np.asarray(frame["File Idx"], dtype=np.int64)
            if np.any(indices < 0) or np.any(indices >= len(self.files)):
                raise ValueError("A burst row has no matching source file")
            frame = frame.copy()
            files = np.asarray([str(self.files[i]) for i in indices], dtype=object)
            frame["First File"] = files
            frame["Last File"] = files
        write(target, frame, provenance=provenance)
        self.status_text = f"Exported to {path}"
        return target

    def metadata_rows(self) -> list[dict[str, str]]:
        return [{"key": k, "value": str(v)} for k, v in self.metadata.items()]

    def set_metadata(self, key: str, value: str) -> None:
        key = str(key).strip()
        if not key:
            raise ValueError("A metadata entry needs a key.")
        self.metadata[key] = str(value)

    def delete_metadata(self, key: str) -> None:
        self.metadata.pop(str(key), None)

    def metadata_keys(self) -> list[str]:
        try:
            from chisurf.plugins.core.formats.mmcif.pdbx_metadata import get_pdbx_metadata_keys

            extra = get_pdbx_metadata_keys()
        except Exception:  # noqa: BLE001
            extra = []
        return COMMON_METADATA_KEYS + [k for k in extra if k not in COMMON_METADATA_KEYS]

    def add_metadata(self, *_args) -> None:
        """Add (or replace) the entry ``metadata_key`` = ``metadata_value``."""
        self.set_metadata(self.metadata_key, self.metadata_value)
        self.status_text = f"Metadata updated. {len(self.metadata)} entries."

    def remove_metadata_row(self, record: dict) -> None:
        """``data_table`` delete hook of the metadata table."""
        self.delete_metadata(str((record or {}).get("key", "")))

    def burst_table_columns(self) -> list[dict[str, str | int]]:
        """Columns of the bursts table (the UI columns the table has)."""
        present = set(self.burst_columns())
        columns: list[dict[str, str | int]] = [
            {
                "key": "row",
                "title": "#",
                "width": 46,
                "tooltip": "Burst number in the displayed table.",
            }
        ]
        columns += [
            {"key": name, "title": name, "width": 110, "tooltip": f"{name} of the burst."}
            for name in UI_COLUMNS
            if name in present
        ]
        return columns

    def run_container(self) -> str:
        """The ``.pto`` holding the runs of the file on show (what the run picker lists).

        A search writes into the photon dataset's analysis container in the project
        (:meth:`container_dirs`), the place the window registers the run from; a file that is
        itself a measurement container (or one written beside it before) is its own.
        """
        from chisurf.plugins.core.formats.fluorescence.burst_container import container_for
        from chisurf.plugins.core.formats.pto import is_measurement

        path = self.active_file
        if path is None:
            return ""
        folder = self.container_dirs().get(str(path))
        candidates = [Path(folder) / f"{Path(path).stem}.pto"] if folder else []
        candidates.append(container_for(path))
        for container in candidates:
            if container.exists() and is_measurement(container):
                return str(container)
        return ""

    def decay_selection(self, run_path: str) -> np.ndarray | None:
        """Which bursts of *run_path* the histogram range selects (``None`` = all of them).

        The selection is the one the histogram on screen shows: the bursts whose
        ``hist_feature`` lies inside ``[hist_min, hist_max]``.
        """
        from chisurf.plugins.core.formats.fluorescence.burst_tree import read_burst_table

        frame = read_burst_table(run_path)
        if frame is None:
            return None
        try:
            data = diag_mod.feature_values(frame, self.hist_feature)
        except Exception:  # noqa: BLE001 - a feature the run's table lacks selects nothing in particular
            return None
        finite = data[np.isfinite(data)]
        if finite.size == 0:
            return None
        lo, hi = self.histogram_range(finite)
        return (data >= lo) & (data <= hi)  # one entry per burst; one without the feature is out

    def write_decay(self) -> str:
        """Write the decay of the selected bursts of the chosen run (the *Decay from selected bursts* button).

        The run is the one picked in the Runs table, else the newest. The bursts
        are those inside the histogram range; the photons are the detector and
        micro-time window the filter keeps.
        """
        from ..api.io import write_decay_container

        run_path = self.run_path
        if not run_path:
            rows = self.run_rows()
            if not rows:
                self.status_text = (
                    "No run to take a decay from: run a burst search into a .pto first."
                )
                self.notify("status")
                return self.status_text
            self.select_run(rows[-1])
            run_path = self.run_path
        try:
            mask = self.decay_selection(run_path)
            if mask is not None and not mask.any():
                raise ValueError(
                    f"no burst has a {self.hist_feature} between {self.hist_min:g} and "
                    f"{self.hist_max:g}; press Auto range or set another range"
                )
            stream = {
                "channels": self.channels or list(range(64)),
                "micro_time_ranges": [list(r) for r in self.microtime_ranges],
            }
            out = write_decay_container(
                run_path,
                mask,
                self.decay_bins,
                stream=stream,
                parameters={"feature": self.hist_feature, "range": [self.hist_min, self.hist_max]},
            )
        except Exception as exc:  # noqa: BLE001 - the verdict is the point; say why there is no decay
            self.status_text = f"Decay from selected bursts failed: {exc}"
        else:
            n = out["bursts"] if out["bursts"] is not None else "all"
            self.status_text = (
                f"Decay of {n} bursts ({out['photons']:.0f} photons) written beside "
                f"{Path(run_path).name}"
                + ("; registered as a dataset" if out["dataset_index"] is not None else "")
            )
        self.notify("status")
        return self.status_text

    def output_path(self) -> str | None:
        """Folder or file of the last run's output (what ndX opens)."""
        result = self.result or {}
        paths = result.get("output_paths") or {}
        for key in ("output_folder", "bur", "zip"):
            if paths.get(key):
                return str(paths[key])
        for roles in (result.get("output_paths_by_file") or {}).values():
            for key in ("output_folder", "bur"):
                if roles.get(key):
                    return str(roles[key])
        meta = result.get("metadata") or {}
        return str(meta["output_folder"]) if meta.get("output_folder") else None

    # -- persistence ----------------------------------------------------------------------------------------- #
    def export_settings(self) -> dict[str, Any]:
        """Everything a user sets (filter, search, output switches, display, GMM, metadata), JSON-ready."""
        data: dict[str, Any] = {
            "kind": SETTINGS_KIND,
            "algorithm": self.algorithm,
            "parameters": copy.deepcopy(self.parameters),
        }
        data.update({a: getattr(self, a) for a in _FILTER_ATTRS + _DISPLAY_ATTRS})
        data.update(
            zip_output=self.zip_output,
            remove_folder=self.remove_folder,
            mmfdb_output=self.mmfdb_output,
            sample_id=self.sample_id,
            gmm_settings=dict(self.gmm_settings),
            metadata=dict(self.metadata),
        )
        return data

    def import_settings(self, data: dict[str, Any]) -> None:
        if data.get("kind") not in (None, SETTINGS_KIND):
            raise ValueError(f"Not a Burst Selection settings file (kind {data.get('kind')!r}).")
        if "selected_detectors" not in data:
            self.selected_detectors = None  # older saved single-detector selection
        for attr in (
            _FILTER_ATTRS
            + _DISPLAY_ATTRS
            + ("zip_output", "remove_folder", "mmfdb_output", "sample_id")
        ):
            if attr in data:
                current = getattr(self, attr)
                value = data[attr]
                setattr(
                    self,
                    attr,
                    type(current)(value)
                    if current is not None and not isinstance(current, str)
                    else value,
                )
        if data.get("algorithm") in self.algorithms:
            self.algorithm = str(data["algorithm"])
            self.parameters = {
                **search_defaults(self.algorithm),
                **dict(data.get("parameters") or {}),
            }
        if isinstance(data.get("gmm_settings"), dict):
            self.gmm_settings = {**DEFAULT_GMM_SETTINGS, **data["gmm_settings"]}
        if isinstance(data.get("metadata"), dict):
            self.metadata = {str(k): str(v) for k, v in data["metadata"].items()}
        self.settings_changed()

    def save_settings(self, path) -> None:
        # The schema makes the file a setup row the workspace hands back to this tool.
        data = {"schema": SETTINGS_SCHEMA, **self.export_settings()}
        Path(path).write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    def load_settings(self, path) -> None:
        self.import_settings(json.loads(Path(path).read_text(encoding="utf-8")))

    @staticmethod
    def remembered_path() -> Path:
        from chisurf.core.settings.path_utils import get_path

        return get_path("settings") / "burst_selection_native.json"

    def remember(self) -> None:
        """Keep the settings for the next start (written after each run and on close)."""
        try:
            self.save_settings(self.remembered_path())
        except OSError:
            pass

    def restore(self) -> bool:
        path = self.remembered_path()
        if not path.is_file():
            return False
        try:
            self.load_settings(path)
        except (OSError, ValueError):
            return False
        return True

    # -- workflow hand-off --------------------------------------------------------------------------------- #
    def output_folder(self) -> Path | None:
        """The burst run the later workflow steps read (``None`` before a run): its address in the
        measurement container (``<container>/<run>``), or a legacy folder."""
        from chisurf.plugins.core.formats.fluorescence.burst_tree import is_container_path

        result = self.result or {}
        candidates = [
            result.get("output_folder"),
            (result.get("metadata") or {}).get("output_folder"),
        ]
        candidates.append((result.get("output_paths") or {}).get("output_folder"))
        for value in candidates:
            if isinstance(value, str) and (Path(value).is_dir() or is_container_path(value)):
                return Path(value)
        return None


def _burst_count(frame) -> int:
    """Bursts in a zero-interleaved burst table (separator rows not counted)."""
    if frame is None:
        return 0
    try:
        return row_count(burst_rows_for_display(frame))
    except Exception:  # noqa: BLE001
        return row_count(frame)


def _display_rows_frame(frame):
    return burst_rows_for_display(frame)


def _column_or_pr(frame, name: str):
    if name == PROXIMITY_RATIO_COLUMN:
        from .adapter import proximity_ratio_from_frame

        values = proximity_ratio_from_frame(frame)
        return None if values is None else np.asarray(values, dtype=float)
    if name not in column_names(frame):
        return None
    return np.asarray(numeric_column(frame, name), dtype=float)


__all__ = [
    "ALL",
    "BurstSelectionModel",
    "DEFAULT_GMM_SETTINGS",
    "SearchParameters",
    "schema_sections",
    "search_algorithms",
    "search_defaults",
]
