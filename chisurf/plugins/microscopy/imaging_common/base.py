"""Shared base classes for the per-pixel imaging map tools.

The Qt-free view-model base (:class:`ImagingMapViewModel`) of the per-pixel imaging
map tools. The Intensity / N&B / Micro-time / Phasor view-models are subclasses that
implement ``_compute`` and the image accessors; the window is the native emtk app
(:mod:`chisurf.plugins.microscopy.imaging_emtk`). The per-pixel results use the standard imaging-HDF5 (the same
flat, column-extensible ``results`` table used for smFRET burst analysis and
readable by ndxplorer): a new analysis just adds columns.
"""

from __future__ import annotations

import logging
import pathlib
from collections.abc import Callable

import numpy as np

logger = logging.getLogger(__name__)

#: Worker-result keys that are display-only (movie stacks / raw intensity) and
#: must never become per-pixel HDF5 columns.
_DISPLAY_ONLY_KEYS = frozenset({"intensity", "frames", "g_frames", "s_frames", "mt_frames"})


class ImagingMapViewModel:
    """Qt-free base view-model for per-pixel imaging map tools.

    Subclasses set :attr:`RESULT_KEYS` (map names written to the HDF5) and
    ``_view_json``, implement :meth:`_compute` returning
    ``{"maps": dict, "shape": (ny, nx)}``, and add the image-accessor methods the
    ``image`` view.json sections read.
    """

    RESULT_KEYS: tuple[str, ...] = ()
    #: Label of the HDF5 toolbar action (Intensity overrides to "Create").
    HDF5_ACTION_LABEL: str = "➕ Add to HDF5"

    def __init__(self, view_json: pathlib.Path) -> None:
        self._view_json = pathlib.Path(view_json)
        # ── AutoForm-bound settings shared by all tools ──
        self.filename: str = ""
        self.colormap: str = "magma"
        #: Window shown in the map/plot sections (computation covers all windows).
        self.display_window: str = ""
        # ── detector windows (from the step-0 setup); {name: {chs, micro_time_ranges}} ──
        self.detectors: dict[str, dict] = {}
        # ── runtime state ──
        #: Per-window base maps: {window: {base_key: 2-D array}} (for display).
        self._by_window: dict[str, dict[str, np.ndarray]] = {}
        #: Flat, HDF5-ready columns (MFD-named intensity + '<key> (win)').
        self._columns: dict[str, np.ndarray] = {}
        self.results_text: str = "Pick a TTTR imaging file in the Input section and press Run."
        self._observers: list[Callable[[str], None]] = []
        # ── shared pipeline context (set by the imaging_tools coordinator) ──
        #: Remembered imaging-HDF5 for the current image (enrichment target).
        self.pipeline_hdf5: str = ""
        #: Callback(source, hdf5) to remember a written file pipeline-wide.
        self.pipeline_sink: Callable[..., None] | None = None
        #: Inputs signature of the last successful compute (recompute dedup).
        self._last_signature: tuple | None = None
        #: Memoized per-frame movie stacks: {name: (signature, array)}.
        self._movie_cache: dict[str, tuple] = {}
        # Explicit MMFDB binding. The view-model never discovers or opens a
        # database implicitly; the owning host supplies one for its lifetime.
        self.mmfdb_db = None
        self.mmfdb_source_artifact_id: str = ""
        self.mmfdb_sample_id: str = ""
        self.mmfdb_artifact_id: str = ""
        self.mmfdb_principal = None
        self.mmfdb_session = None
        self._mmfdb_persisted_signature: tuple | None = None

    def bind_mmfdb(
        self,
        db,
        *,
        source_artifact_id: str,
        sample_id: str = "",
        principal,
    ) -> None:
        """Bind an explicit MMFDB client and ACL-checked source artifact."""
        from chisurf.plugins.microscopy.imaging_common.mmfdb import (
            require_imaging_source_access,
        )

        require_imaging_source_access(db, source_artifact_id, principal)
        from mmfdb.security.session import SessionContext

        self.mmfdb_db = db
        self.mmfdb_source_artifact_id = source_artifact_id
        self.mmfdb_sample_id = sample_id
        self.mmfdb_artifact_id = ""
        self.mmfdb_principal = principal
        self.mmfdb_session = SessionContext(
            user_id=principal.user_id,
            db=db,
            is_admin=principal.is_admin,
        )
        self._mmfdb_persisted_signature = None

    def apply_pipeline_context(self, payload: dict) -> None:
        """Adopt the shared pipeline context (current source + imaging HDF5).

        Lets any step (freely navigable) reuse the current image: the source
        TTTR is loaded if none is set here, and the remembered HDF5 becomes the
        default enrichment target for :meth:`add_to_hdf5`.
        """
        try:
            source = (payload or {}).get("source")
            hdf5 = (payload or {}).get("hdf5")
            if hdf5:
                self.pipeline_hdf5 = str(hdf5)
            if source and str(source) != self.filename:
                self.filename = str(source)
                self.notify("changed")
        except Exception:
            logger.debug("apply_pipeline_context failed", exc_info=True)

    def view_spec(self):
        """Resolve AutoForm's view spec from the authored view.json."""
        from chisurf.core.dataspec import load_view_spec

        return load_view_spec(self._view_json)

    # ── observer hook ──
    def add_observer(self, cb: Callable[[str], None]) -> None:
        """Register *cb* to be called with an event name on every change."""
        self._observers.append(cb)

    def notify(self, event: str = "changed") -> None:
        """Notify observers that state changed."""
        for cb in list(self._observers):
            try:
                cb(event)
            except Exception:
                logger.debug("imaging observer failed", exc_info=True)

    def apply_setup_settings(self, payload: dict) -> None:
        """Adopt the step-0 detector windows (channels + micro-time ranges)."""
        try:
            from chisurf.core.fluorescence.imaging import windows_from_payload

            dets = windows_from_payload(payload)
            if dets:
                self.detectors = dets
                if self.display_window not in dets:
                    self.display_window = next(iter(dets))
                self.notify("setup")
        except Exception:
            logger.debug("apply_setup_settings failed", exc_info=True)

    def window_names(self) -> list[str]:
        """Return the detector-window names (fallback: a single channel-0 window)."""
        return list(self.detectors.keys()) or ["ch0"]

    def _windows(self) -> dict[str, dict]:
        """Return the windows to compute (setup detectors, or a ch-0 fallback)."""
        return self.detectors or {"ch0": {"chs": [0], "micro_time_ranges": []}}

    def refresh_display(self, value=None) -> None:
        """Re-render maps/plots for the selected display window.

        Accepts the committed value because the AutoForm ``choice`` section calls
        bound methods as ``fn(value)``; the value itself is already written to
        :attr:`display_window` by the section before this runs.
        """
        self.notify("run")

    def _default_hdf5_path(self) -> str:
        """Return the auto-HDF5 path derived from the source file (``*.imaging.h5``)."""
        if not self.filename:
            return ""
        return str(pathlib.Path(self.filename).with_suffix(".imaging.h5"))

    def flush_to_hdf5(self) -> None:
        """Persist this tool's columns to the imaging HDF5 (called on tool close).

        Writes to the pipeline-remembered file if set, else to a default derived
        from the source file, and remembers it pipeline-wide so later steps append
        to the same file. Deferred to close so the interactive session stays in
        memory (ndxplorer reads the shared DataFrame live).
        """
        if not self._columns:
            return
        path = self.pipeline_hdf5 or self._default_hdf5_path()
        if not path:
            return
        try:
            self._write_hdf5(path)
            self._register_hdf5_snapshot(path)
            self.pipeline_hdf5 = path
            if callable(self.pipeline_sink):
                self.pipeline_sink(source=self.filename or None, hdf5=path)
        except Exception:
            logger.debug("auto-persist to imaging HDF5 failed", exc_info=True)
        try:
            self.write_container()
        except Exception:
            logger.debug("auto-persist to the container failed", exc_info=True)

    # ── AutoForm accessors ──
    def results_html(self) -> str:
        """Return the status/summary text for the info panel."""
        return f"<pre>{self.results_text}</pre>"

    def _disp(self, key: str):
        """Return the *key* map for the currently displayed window (or None)."""
        return (self._by_window.get(self.display_window) or {}).get(key)

    def intensity_map(self):
        """Return the summed-intensity 2-D map of the displayed window (or None)."""
        return self._disp("intensity")

    def frame_stack(self):
        """Return the raw per-frame intensity stack ``(n_frames, y, x)`` of the window.

        Display-only source for the image ``movie`` control. The stack is produced
        by the background compute (stashed under ``"frames"``) so the movie
        never rebuilds a CLSM on the UI thread; when it is missing (standalone use
        with no compute yet) it falls back to a lazily-built, memoized CLSM fill.
        """
        stashed = self._disp("frames")
        if stashed is not None:
            return stashed
        if not self.filename:
            return None
        win = self._windows().get(self.display_window)
        if win is None:
            return None
        chs = list(win.get("chs", [0]) or [0])
        mtr = list(win.get("micro_time_ranges") or [])
        sig = (
            self.filename,
            self.display_window,
            tuple(chs),
            tuple(tuple(r) for r in mtr),
            win.get("micro_time_resolution_ps"),
        )

        def build():
            from chisurf.core.fluorescence.imaging import (
                cached_clsm,
                clsm_intensity_counts,
                compact_counts,
            )

            clsm = cached_clsm(self.filename, chs, mtr, win.get("micro_time_resolution_ps"))
            return compact_counts(clsm_intensity_counts(clsm))

        return self._cached_stack("frame_stack", sig, build)

    # ── compute (subclass) ──
    #: Window analysis kind dispatched to the core worker ("nb"/"phasor").
    WINDOW_KIND: str | None = None

    #: What this tool *did*, as an ``_mmfdb_operation.operation_type`` term.
    #:
    #: Recorded in the measurement's container beside the maps, so a per-pixel
    #: lifetime and a per-pixel phasor are distinguishable as analyses rather
    #: than only as column names. The default is the honest general term; a
    #: subclass with a specific one should say so.
    OPERATION_TYPE: str = "image_analysis"

    #: What one row of this tool's table *is*, as an
    #: ``_mmfdb_artifact.row_grain`` term. Every per-pixel map is a pixel.
    ROW_GRAIN: str = "pixel"

    #: Units for the columns this tool produces, ``{name: unit}``, matched by
    #: **prefix**.
    #:
    #: A prefix and not the whole name, because every imaging column is
    #: suffixed with the channel it came from — ``N (ch0)``, ``B (ch1)``,
    #: ``Mean Micro Time (G|G)``. Listing the products would mean listing one
    #: entry per channel of every file anyone opens, so an exact-match table
    #: silently matches nothing and every column comes back unitless.
    #:
    #: A column matching no prefix gets no unit, which means the unit is
    #: *unknown* — not dimensionless.
    COLUMN_UNITS: dict = {}

    def _column_units(self, names) -> dict:
        """Return ``{column: unit}`` for the columns a prefix rule recognises.

        Parameters
        ----------
        names : iterable of str

        Returns
        -------
        dict
        """
        fixed = {
            "X pixel": "pixels",
            "Y pixel": "pixels",
            "Z pixel": "pixels",
            "Pixel Number": "dimensionless",
            "Frame": "dimensionless",
        }
        out: dict[str, str] = {}
        for name in names:
            text = str(name)
            if text in fixed:
                out[text] = fixed[text]
                continue
            for prefix, unit in self.COLUMN_UNITS.items():
                if text == prefix or text.startswith(f"{prefix} ("):
                    out[text] = unit
                    break
        return out

    def _window_params(self) -> dict:
        """Extra worker params (phasor overrides with frequency/irf/n_ph_min)."""
        return {}

    def _summary(self, ny: int, nx: int) -> str:
        wins = ", ".join(self.window_names())
        return f"{pathlib.Path(self.filename).name}: {nx}x{ny} px.\nWindows: {wins}."

    # ── recompute dedup ──
    def _extra_signature(self) -> tuple:
        """Tool-specific inputs that affect the result (subclasses extend)."""
        return ()

    def apply_calibration(self, calibration: dict) -> None:
        """Merge per-detector IRF/BG calibration into the detector windows.

        *calibration* maps detector name → ``{"irf": path, "bg": kHz}`` (from the
        skippable IRF & BG step). Flows into the compute (phasor IRF reference,
        intensity background subtraction).
        """
        if not calibration:
            return
        try:
            for name, vals in calibration.items():
                if name in self.detectors:
                    det = self.detectors[name]
                    irf = vals.get("irf")
                    det["irf"] = list(irf) if isinstance(irf, list) else ([irf] if irf else [])
                    det["bg_vv"] = float(vals.get("bg_vv") or 0.0)
                    det["bg_vh"] = float(vals.get("bg_vh") or 0.0)
                    # Total background rate for intensity count-rate subtraction.
                    det["bg"] = det["bg_vv"] + det["bg_vh"]
                    det["shift_vv"] = float(vals.get("shift_vv") or 0.0)
                    det["shift_vh"] = float(vals.get("shift_vh") or 0.0)
                    det["conv_start"] = int(vals.get("conv_start") or 0)
                    det["conv_stop"] = int(vals.get("conv_stop") or 0)
                    det["irf_start"] = int(vals.get("irf_start") or 0)
                    det["irf_stop"] = int(vals.get("irf_stop") or 0)
            self.notify("setup")
        except Exception:
            logger.debug("apply_calibration failed", exc_info=True)

    def _signature(self) -> tuple:
        """Hashable signature of all inputs that affect the computed maps."""
        dets = tuple(
            (
                name,
                tuple(d.get("chs", []) or []),
                tuple(d.get("ch_p", []) or []),
                tuple(d.get("ch_s", []) or []),
                tuple(tuple(r) for r in (d.get("micro_time_ranges") or [])),
                d.get("micro_time_resolution_ps"),
                tuple(d.get("irf") or []),
                float(d.get("bg_vv") or 0.0),
                float(d.get("bg_vh") or 0.0),
                float(d.get("shift_vv") or 0.0),
                float(d.get("shift_vh") or 0.0),
                int(d.get("conv_start") or 0),
                int(d.get("conv_stop") or 0),
                int(d.get("irf_start") or 0),
                int(d.get("irf_stop") or 0),
            )
            for name, d in sorted(self.detectors.items())
        )
        return (self.filename, dets, *self._extra_signature())

    def needs_recompute(self) -> bool:
        """Return True when nothing is computed yet, or the inputs changed."""
        return not self._columns or self._signature() != self._last_signature

    # ── actions (toolbar) ──
    def run(self, progress=None) -> None:
        """Compute (if inputs changed) then notify. Recomputes only when needed.

        *progress* is an optional ``callback(fraction, text)``. This runs the
        compute inline; the GUI normally drives :meth:`compute` on a background
        thread and calls :meth:`notify` on the UI thread instead.
        """
        if not self.filename:
            self.results_text = "No file selected."
            self.notify("run")
            return
        if self.needs_recompute():
            self.compute(progress)
        self.notify("run")

    def compute(self, progress=None) -> bool:
        """Compute per-pixel maps for all windows. **Qt-free** (safe off the UI thread).

        Sets the maps/columns/signature but does NOT notify — the caller notifies
        on the UI thread. Returns True on success.
        """
        try:
            from chisurf.core.fluorescence.imaging import compute_windows

            results = compute_windows(
                self.filename,
                self._windows(),
                self.WINDOW_KIND,
                self._window_params(),
                progress=progress,
            )
            by_window: dict[str, dict[str, np.ndarray]] = {}
            columns: dict[str, np.ndarray] = {}
            shape = None
            for win, wm in results.items():
                by_window[win] = wm
                if "intensity" in wm:
                    shape = np.asarray(wm["intensity"]).shape
                for key, arr in wm.items():
                    # Display-only entries: 'intensity' (the Intensity tool owns
                    # the per-window count columns) and the per-frame movie stacks
                    # ('frames'/'g_frames'/'s_frames') — never written to the HDF5.
                    if key in _DISPLAY_ONLY_KEYS:
                        continue
                    columns[f"{key} ({win})"] = arr
        except Exception as exc:
            self.results_text = f"Computation failed: {exc}"
            return False
        self._last_signature = self._signature()
        self._by_window = by_window
        self._columns = columns
        if self.display_window not in by_window and by_window:
            self.display_window = next(iter(by_window))
        if shape is not None:
            self.results_text = self._summary(*shape)
        # Warm the (expensive) per-frame movie stacks HERE, on the background
        # compute thread, so the image docks' refresh() on the UI thread is a
        # cheap cache read instead of a synchronous per-frame recompute (stall).
        self._warm_movie_cache()
        return True

    # ── per-frame movie stacks (cached; built on the bg compute thread) ──
    def _cached_stack(self, name: str, sig: tuple, builder):
        """Return a memoized movie stack, rebuilding only when *sig* changes.

        Keeps refresh() (UI thread) O(1): the heavy build runs once (warmed by
        :meth:`_warm_movie_cache` on the background compute thread) and is reused
        until an input in *sig* changes.
        """
        ent = self._movie_cache.get(name)
        if ent is not None and ent[0] == sig:
            return ent[1]
        # Don't build on a cache miss until the maps exist: a pre-compute refresh
        # would otherwise trigger a synchronous CLSM fill on the UI thread. The
        # background compute warms these caches (it runs after ``_by_window`` is
        # set), so the miss-returns-None only bites the transient pre-Run refresh.
        if not self._by_window:
            return None
        try:
            arr = builder()
        except Exception:
            logger.debug("movie stack %r build failed", name, exc_info=True)
            arr = None
        self._movie_cache[name] = (sig, arr)
        return arr

    def _warm_movie_cache(self) -> None:
        """Pre-build this tool's movie stacks for the displayed window (bg thread).

        Base warms the raw-frame stack; subclasses extend for their own movies.
        Called from :meth:`compute` (off the UI thread) and best-effort.
        """
        try:
            self.frame_stack()
        except Exception:
            logger.debug("warm frame_stack failed", exc_info=True)

    def load_file(self, path: str) -> None:
        """Load *path* (from a file drop or picker) and run."""
        self.filename = str(path)
        self.notify("changed")
        self.run()

    def add_to_hdf5(self) -> None:
        """Add this tool's fields to the imaging HDF5.

        Defaults to the pipeline-remembered file when one exists (so successive
        steps enrich the same file without re-picking); otherwise asks for a path.
        The written path is remembered pipeline-wide via :attr:`pipeline_sink`.
        """
        if not self._columns:
            self.results_text = "Nothing to add — press Run first."
            self.notify("run")
            return
        path = self.pipeline_hdf5
        if not path:
            self.results_text = "Choose an HDF5 file first (Add to HDF5 in the window asks for it)."
            self.notify("run")
            return
        try:
            added = self._write_hdf5(path)
            self._register_hdf5_snapshot(path)
            self.pipeline_hdf5 = path
            if callable(self.pipeline_sink):
                self.pipeline_sink(source=self.filename or None, hdf5=path)
            self.results_text = f"added {len(added)} column(s) → {pathlib.Path(path).name}"
        except Exception as exc:
            self.results_text = f"HDF5 write failed: {exc}"
        self.notify("run")

    def _write_hdf5(self, path: str) -> list[str]:
        """Merge this tool's per-window columns into the imaging HDF5 at *path*."""
        from chisurf.core.fluorescence.imaging import add_maps_to_hdf5

        return add_maps_to_hdf5(path, self._columns)

    def artifact_name(self) -> str:
        """Name this tool's table carries inside the container.

        A label a reader sees, so it says what the result *is*. The fallback
        used to be ``type(self).__name__``, which put ``IntensityViewModel`` --
        a Python class name, and a GUI one at that -- into the measurement's
        own file for every tool without a ``WINDOW_KIND``. Renaming the class
        would then have renamed the artifact in every file written before it.

        Returns
        -------
        str
        """
        if self.WINDOW_KIND:
            return self.WINDOW_KIND
        stem = type(self).__name__
        for suffix in ("ViewModel", "Model", "Tool"):
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
        # ``ImgPixelIntensity`` -> ``img_pixel_intensity``: the naming every
        # other artifact in the file uses.
        out = "".join(f"_{c.lower()}" if c.isupper() else c for c in stem).lstrip("_")
        return out or "pixel_map"

    def write_container(self) -> str:
        """Write this tool's per-pixel maps into the measurement's container.

        The one place every imaging tool crosses, so this migrates all of them
        at once — the maps are the same table `to_table` already builds and
        ndxplorer already reads.

        What it replaces is `<source>.imaging.h5`, a file that can hold exactly
        one thing: a per-pixel table. A curve, a vector field, a track table or
        a stack has nowhere to go in it, which is why each of those grew its own
        output beside it. Here a map is a table at `pixel` grain and everything
        else is a table at *its* grain, so nothing has to leave the file.

        Returns
        -------
        str
            Path of the container written, or ``""`` when there was nothing to
            write or no source file to attach it to.
        """
        table = self.to_table()
        if table is None or not self.filename:
            return ""
        from chisurf.core.datastore import column_names
        from chisurf.plugins.core.formats.fluorescence.burst_container import (
            units_for,
            write_burst_artifact,
        )

        return write_burst_artifact(
            self.filename,
            table,
            name=self.artifact_name(),
            artifact_kind="pixel_map",
            operation_type=self.OPERATION_TYPE,
            row_grain=self.ROW_GRAIN,
            parameters={
                "kind": self.WINDOW_KIND,
                "detectors": self.detectors,
                **self._window_params(),
            },
            derived_from=(),
            units=units_for(table, self._column_units(column_names(table))),
        )

    def _register_hdf5_snapshot(self, path: str) -> None:
        """Register the just-written HDF5 when an MMFDB client is bound."""
        if self.mmfdb_db is None or not self.mmfdb_source_artifact_id or self.mmfdb_session is None:
            return
        state = self._signature()
        if state == self._mmfdb_persisted_signature:
            return
        first_column = next(iter(self._columns.values()), None)
        shape = list(np.asarray(first_column).shape) if first_column is not None else []
        metadata = {
            "analysis_kind": self.WINDOW_KIND or type(self).__name__,
            "source_file": str(pathlib.Path(self.filename).resolve()) if self.filename else None,
            "parameters": self._window_params(),
            "detectors": self.detectors,
            "result_columns": list(self._columns),
            "shape": shape,
        }
        from chisurf.plugins.microscopy.imaging_common.mmfdb import (
            register_imaging_output,
        )

        self.mmfdb_artifact_id = register_imaging_output(
            self.mmfdb_db,
            output_path=path,
            source_artifact_id=self.mmfdb_source_artifact_id,
            parent_artifact_id=self.mmfdb_artifact_id or None,
            sample_id=self.mmfdb_sample_id,
            metadata=metadata,
            session=self.mmfdb_session,
        )
        self._mmfdb_persisted_signature = state

    def to_table(self):
        """Return the per-pixel table as a store (shared with ndxplorer).

        This is the same in-memory table written to the HDF5; the host hands it
        straight to an ndxplorer ``DataSource`` (no file round-trip) so the tool
        and ndxplorer share one dataset and updates transfer dynamically.

        Returns
        -------
        tttrlib.DataStore or None
            ``None`` before anything has been computed.
        """
        if not self._columns:
            return None
        from chisurf.core.fluorescence.imaging import maps_to_table

        return maps_to_table(self._columns)


def build_ndx_data_source(df):
    """Build an ndxplorer ``DataSource`` from an in-memory per-pixel table.

    The store becomes the data source's table as it is: no DataFrame is
    built and nothing is copied, and a per-pixel table is most of the memory in
    the process at the moment it is handed over.

    Parameters
    ----------
    df : tttrlib.DataStore, pandas.DataFrame or mapping of str to array

    Returns
    -------
    ndxplorer.core.data_source.DataSource
    """
    from ndxplorer.core.data_source import DataSource

    from chisurf.core.datastore import as_store

    return DataSource(as_store(df))
