"""PluginClient wrapper for Burst Selection.

Provides typed convenience methods and shields the GUI from direct API imports.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from chisurf.core.plugin.client import InProcessClient

logger = logging.getLogger(__name__)


class BurstSelectionClient:
    """Client for Burst Selection backend services.

    Wraps a PluginClient (typically InProcessClient for local use, or ZmqClient
    for remote/server mode). GUI code should never import ``..api.*`` directly
    when going through this client.
    """

    def __init__(
        self,
        client: Any = None,
        *,
        mmfdb_db_provider: Any = None,
        mmfdb_session_provider: Any = None,
    ):
        """Create a BurstSelection client.

        Parameters
        ----------
        client : PluginClient, optional
            A ``PluginClient`` instance. If ``None``, creates a local
            ``InProcessClient`` with a ServiceDispatcher that has the
            burst_selection services registered.
        """
        if client is not None:
            self._client = client
        else:
            self._client = self._make_local_client(
                mmfdb_db_provider=mmfdb_db_provider,
                mmfdb_session_provider=mmfdb_session_provider,
            )

    # ── public API ─────────────────────────────────────────────────

    def analyze_files(
        self,
        file_paths: list[Path],
        settings: dict[str, Any] | None = None,
        windows: dict[str, list[int]] | None = None,
        detectors: dict[str, dict[str, Any]] | None = None,
        channel_settings: dict[str, Any] | None = None,
        filetype: str | None = None,
        output_dir: str | Path | None = None,
        container_dirs: dict[str, str] | None = None,
        legacy_output: bool = False,
        legacy_output_folder_name: str | None = None,
        selected_setup: str | None = None,
        legacy_parameters: dict[str, Any] | None = None,
        mmfdb: dict[str, Any] | None = None,
        progress_callback: Any = None,
    ) -> dict[str, Any]:
        """Run burst selection analysis over files.

        Parameters
        ----------
        file_paths : list of Path
            TTTR file paths.
        settings : dict, optional
            Analysis settings as JSON-compatible dict.
        windows : dict, optional
            PIE window definitions (e.g. ``{"prompt": [0, 2048]}``).
        detectors : dict, optional
            Detector definitions with channel and microtime config.
        filetype : str, optional
            Explicit TTTR container/file type from the selected detector setup.
        output_dir : str or Path, optional
            Directory for generated output files.
        container_dirs : dict, optional
            Per input file, the folder its measurement container goes into.
        legacy_output : bool
            If ``True``, ask the API to write the legacy burstwise layout.
        legacy_output_folder_name : str, optional
            Legacy output folder name.
        selected_setup : str, optional
            Detector setup name stored in legacy metadata.
        legacy_parameters : dict, optional
            Additional legacy metadata fields.
        mmfdb : dict, optional
            MMFDB archival context.
        progress_callback : callable, optional
            Called as ``progress_callback(done, total, path)`` after each
            file finishes. **In-process convenience only** — it rides along
            as a live Python object in ``params`` rather than a JSON-RPC
            argument, which only ``InProcessClient`` (no real serialization
            boundary) can carry; a genuine remote ``ZmqClient`` would need
            polling-based progress instead, so this is silently dropped by
            passing ``None`` (the default) when talking to one.

        Returns
        -------
        dict
            Analysis result with keys: ``files``, ``dataframes``,
            ``metadata``, ``output_paths``. Through an ``InProcessClient`` also
            ``tables`` (``{file: burst table}``, :data:`..api.contract.RESULT_TABLES`): those
            files' bursts are the tables themselves and their ``dataframes`` rows are not built.

        Raises
        ------
        RuntimeError
            If the RPC call returned an error, with the error message.

        """
        params: dict[str, Any] = {
            "files": [str(p) for p in file_paths],
        }
        if settings is not None:
            params["settings"] = settings
        if windows is not None:
            params["windows"] = windows
        if detectors is not None:
            params["detectors"] = detectors
        if channel_settings is not None:
            params["channel_settings"] = channel_settings
        if filetype is not None:
            params["filetype"] = filetype
        if output_dir is not None:
            params["output_dir"] = str(output_dir)
        if container_dirs:
            params["container_dirs"] = {str(k): str(v) for k, v in container_dirs.items()}
        if legacy_output:
            params["legacy_output"] = True
        if legacy_output_folder_name is not None:
            params["legacy_output_folder_name"] = legacy_output_folder_name
        if selected_setup is not None:
            params["selected_setup"] = selected_setup
        if legacy_parameters is not None:
            params["legacy_parameters"] = legacy_parameters
        if mmfdb is not None:
            params["mmfdb"] = mmfdb
        if progress_callback is not None:
            params["progress_callback"] = progress_callback
        if isinstance(self._client, InProcessClient):
            # the burst tables come back as they are, not as rows (12 s of 21 808 bursts)
            from ..api.contract import IN_PROCESS

            params["in_process"] = IN_PROCESS
        svc_result = self._client.call("burst_selection.jobs.analyze_files", params)
        if not svc_result.get("ok", True):
            err_msg = svc_result.get("error", "unknown error")
            raise RuntimeError(f"burst_selection.jobs.analyze_files failed: {err_msg}")
        return svc_result.get("result", {})

    def store_results(
        self, file_paths: list[Path], result: dict[str, Any], **request: Any
    ) -> dict[str, Any]:
        """Write the bursts of a search that wrote nothing into the measurements' containers.

        Parameters
        ----------
        file_paths : list of Path
            The files the search ran over.
        result : dict
            That search's result (:meth:`analyze_files` with an empty ``output_formats``).
        **request
            The request (``settings``, ``windows``, ``detectors``, ``container_dirs``, ...) of
            :meth:`analyze_files`, its ``output_formats`` now ``["pto"]``.

        Returns
        -------
        dict
            *result* with ``output_paths`` and ``output_paths_by_file`` of the runs written (the
            service returns only those: the bursts are *result*'s own).

        Raises
        ------
        RuntimeError
            If the RPC call returned an error, with the error message.
        """
        params: dict[str, Any] = {"files": [str(p) for p in file_paths], "result": result}
        for key, value in request.items():
            if value is None or key in ("mmfdb", "progress_callback"):
                continue
            if key == "container_dirs":
                value = {str(k): str(v) for k, v in value.items()}
            params[key] = value
        svc_result = self._client.call("burst_selection.jobs.store_results", params)
        if not svc_result.get("ok", True):
            err_msg = svc_result.get("error", "unknown error")
            raise RuntimeError(f"burst_selection.jobs.store_results failed: {err_msg}")
        stored = svc_result.get("result", {}) or {}
        return {
            **result,
            **{
                key: stored[key]
                for key in ("output_paths", "output_paths_by_file", "warnings")
                if key in stored
            },
        }

    def save_bur(self, dataframe, path: Path) -> None:
        """Save a burst DataFrame as a .bur file.

        Parameters
        ----------
        dataframe : pandas.DataFrame or mapping of str to array
            Burst data to save.
        path : Path
            Output path.

        """
        from ..api.io import write_bur

        write_bur(dataframe, path)

    def inspect_bur(self, path: Path) -> dict[str, Any]:
        """Inspect a .bur file.

        Parameters
        ----------
        path : Path
            Path to a .bur file.

        Returns
        -------
        dict
            Inspection result with ``path``, ``n_rows``, ``columns``,
            ``summary`` keys.

        """
        result = self._client.call(
            "burst_selection.results.inspect_bur",
            {"path": str(path)},
        )
        return result.get("result", {})

    def fit_gmm(
        self,
        path: Path,
        settings: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fit a GMM to features extracted from a .bur file.

        Parameters
        ----------
        path : Path
            Path to a .bur file.
        settings : dict, optional
            GMM settings.

        Returns
        -------
        dict
            GMM fit result.

        """
        params: dict[str, Any] = {"path": str(path)}
        if settings is not None:
            params["settings"] = settings
        result = self._client.call("burst_selection.gmm.fit", params)
        return result.get("result", {})

    def describe_contract(self) -> dict[str, Any]:
        """Return the Burst Selection workflow contract."""
        result = self._client.call("burst_selection.contract.describe", {})
        return result.get("result", {})

    def load_diagnostics(
        self,
        path: Path,
        settings: dict[str, Any],
        window_s: float | None = None,
        window_start_s: float = 0.0,
        tttr: Any = None,
    ) -> dict[str, Any]:
        """Load diagnostic plot data for a TTTR file.

        This executes the full analysis pipeline locally (not through RPC)
        because TTTR objects are not JSON-serializable and the plotting code
        needs the real TTTR object.

        Parameters
        ----------
        path : Path
            TTTR file path.
        settings : dict
            Analysis settings as JSON-compatible dict.
        window_s : float, optional
            Filter and search only ``window_s`` seconds of the measurement,
            starting at ``window_start_s``. The plots draw a window of the file, so computing the
            whole of it is work nobody sees: on a 20 M-photon container the
            filter pass alone is 0.55 s of a 0.9 s load. The returned arrays
            keep their **full length** — photons outside the window are simply
            unselected — because every index downstream (the burst start/stop
            pairs, the per-file offsets, the timeline the window slider is drawn
            on) is a global photon index, and shortening the arrays would move
            all of them.

        window_start_s : float, optional
            Where that window starts, in seconds from the first photon. This is
            the position of the visible-window slider, so moving the slider
            re-filters a different slice rather than showing an empty plot.
        tttr : tttrlib.TTTR, optional
            An already-open file for ``path``. Opening a 20 M-photon container
            is 0.33 s of a 0.41 s load, and moving the slider re-reads the same
            file every time — so the caller passes back what it already holds.

        Returns
        -------
        dict
            Diagnostic data with ``tttr`` (the TTTR object), ``selected``
            (bool array), ``start_stop`` (Nx2 int array), ``settings``
            (AnalysisSettings) keys.
            Returns empty dict on failure.

        """
        try:
            from ..api.io import load_tttr
            from ..api.models import AnalysisSettings
            from ..api.selection import (
                apply_photon_filters,
                drop_short_bursts,
                find_bursts,
            )
            from ..api.serialization import settings_from_dict

            analysis_settings = settings_from_dict(settings) if settings else AnalysisSettings()
            if analysis_settings.photon_filter.microtime_ranges is None:
                analysis_settings.photon_filter.microtime_ranges = []
            if tttr is None:
                tttr = load_tttr(str(path))
            window = self._window_indices(tttr, window_s, window_start_s)
            if window is None:
                selected = apply_photon_filters(
                    tttr,
                    analysis_settings.photon_filter,
                    burst_detection=analysis_settings.burst_detection,
                )
            else:
                import numpy as _np

                first, last = window
                sliced = apply_photon_filters(
                    tttr[_np.arange(first, last)],
                    analysis_settings.photon_filter,
                    burst_detection=analysis_settings.burst_detection,
                )
                selected = _np.zeros(len(_np.asarray(tttr.macro_times)), dtype=bool)
                selected[first : first + len(sliced)] = _np.asarray(sliced, dtype=bool)
            # The bounds `analyze_file` applies, applied here too. This function
            # feeds the diagnostic plots *of the run beside it*, so a different
            # gap (this took `find_bursts`'s own default of 4 regardless of the
            # setting) or a missing photon minimum meant the picture and the
            # table disagreed about which bursts exist.
            photon_filter = analysis_settings.photon_filter
            start_stop = find_bursts(
                selected,
                max_gap=photon_filter.max_gap if photon_filter.use_gap_fill else 0,
            )
            start_stop = drop_short_bursts(
                start_stop, max(2, analysis_settings.burst_detection.min_photons)
            )
            return {
                "tttr": tttr,
                "selected": selected,
                "start_stop": start_stop,
                "settings": analysis_settings,
            }
        except Exception:
            logger.exception("Failed to load burst-selection diagnostics for %s", path)
            return {}

    @staticmethod
    def _window_indices(tttr, window_s: float | None, start_s: float = 0.0, *, macro_times=None):
        """Photon indices of ``[start_s, start_s + window_s]``, or ``None``.

        ``None`` whenever the window covers the whole measurement anyway, so the
        common case takes the plain path and nothing about it changes.
        """
        if not window_s or window_s <= 0.0:
            return None
        import numpy as _np

        macro_times = _np.asarray(tttr.macro_times if macro_times is None else macro_times)
        if macro_times.size == 0:
            return None
        try:
            resolution_s = float(tttr.header.macro_time_resolution)
        except Exception:
            return None
        if resolution_s <= 0.0:
            return None
        span_s = float(macro_times[-1] - macro_times[0]) * resolution_s
        if start_s <= 0.0 and span_s <= float(window_s):
            return None
        origin = float(macro_times[0])
        low = origin + max(0.0, float(start_s)) / resolution_s
        high = origin + (max(0.0, float(start_s)) + float(window_s)) / resolution_s
        # integer bounds of the array's own type: a float key made numpy convert every macro
        # time to float before searching (a copy of the whole file per call)
        kind = macro_times.dtype.type
        first = int(_np.searchsorted(macro_times, kind(_np.ceil(low)), side="left"))
        last = int(_np.searchsorted(macro_times, kind(_np.floor(high)), side="right"))
        first = max(0, min(first, macro_times.size - 1))
        last = max(first + 1, min(last, macro_times.size))
        return first, last

    # ── internals ──────────────────────────────────────────────────

    @staticmethod
    def _make_local_client(
        *,
        mmfdb_db_provider: Any = None,
        mmfdb_session_provider: Any = None,
    ) -> InProcessClient:
        """Create a local in-process client with burst_selection services."""
        from chisurf.server.dispatcher import ServiceDispatcher
        from chisurf.server.session import SessionState

        state = SessionState()
        dispatcher = ServiceDispatcher(state)
        dispatcher._build_default_registry()

        from chisurf.plugins.burst.burst_selection.backend.services import (
            register_services,
        )

        register_services(
            dispatcher,
            mmfdb_db_provider=mmfdb_db_provider,
            mmfdb_session_provider=mmfdb_session_provider,
        )
        return InProcessClient(dispatcher)
