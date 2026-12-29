"""GUI-free view-model behind the FRET-2CDE / ALEX-2CDE tool.

Holds the source folder, the 2CDE settings, and the last computed dataframe,
and produces the plot coordinates for EMTK immediate-mode rendering.
"""

from __future__ import annotations

import logging
import pathlib
from typing import Any, Callable

import numpy as np

from chisurf.core.datastore import numeric_column, row_count
from chisurf.core.runtime import analysis_cache
from chisurf.plugins.burst.burst_2cde.core import computation as core
from chisurf.plugins.core.formats.fluorescence.burst_manifest import source_inputs

_proximity_ratio: Callable[[Any], np.ndarray | None] | None
try:
    from chisurf.plugins.burst.burst_selection.api.features import (
        proximity_ratio as _proximity_ratio,
    )
except Exception:  # pragma: no cover
    _proximity_ratio = None

ALGORITHM_VERSION = 2
logger = logging.getLogger(__name__)


class TwoCdeViewModel:
    """Toolkit-free view model for 2CDE analysis."""

    def __init__(self) -> None:
        self.folder: str = ""
        self.variant: str = "fret"
        self.kernel: str = "laplace"
        self.tau_us: float = 100.0
        self.donor_channels_text: str = "0,8"
        self.acceptor_channels_text: str = "1,9"
        self.file_type: str = "SPC-130"
        self.channel_settings: dict = {}
        self.stale_results: list[str] = []

        self.df: Any | None = None
        #: The settings :attr:`df` was computed with (another measurement is computed the same way).
        self.computed_settings: dict[str, Any] | None = None
        self.last_computed_variant: str = "fret"
        self.status_text: str = ""
        self.is_running: bool = False
        self.is_locked: bool = False
        #: A run was skipped as unchanged: Restart is what recomputes it.
        self.restart_attention: bool = False
        #: While running: what is happening, and the done fraction (None = not known yet).
        self.progress_text: str = ""
        self.progress: float | None = None

        self._observers: list[Callable[[str], None]] = []

    def add_observer(self, callback: Callable[[str], None]) -> None:
        if callback not in self._observers:
            self._observers.append(callback)

    def remove_observer(self, callback: Callable[[str], None]) -> None:
        if callback in self._observers:
            self._observers.remove(callback)

    def on_tau_edited(self, *_args) -> None:
        """A spin field committed τ (view-form ``call`` hook): recompute."""
        self.notify("tau")

    def notify(self, event: str = "change") -> None:
        for obs in list(self._observers):
            try:
                obs(event)
            except Exception:
                logger.warning("TwoCdeViewModel observer failed", exc_info=True)

    @staticmethod
    def parse_channels(text: str) -> list[int]:
        return [int(x) for x in str(text).split(",") if x.strip()]

    @property
    def donor_channels(self) -> list[int]:
        try:
            return self.parse_channels(self.donor_channels_text)
        except Exception:
            return []

    @property
    def acceptor_channels(self) -> list[int]:
        try:
            return self.parse_channels(self.acceptor_channels_text)
        except Exception:
            return []

    def apply_channel_settings(self, settings: dict) -> None:
        """Take a workflow's detector definition: the donor (G|G) and acceptor (R|G) routing channels and the
        file type (the burst workflow hands its setup over this way)."""
        from chisurf.core.fluorescence.burst.table import fret_detectors

        self.channel_settings = dict(settings or {})
        found = fret_detectors(settings)
        if found:  # a setup with one of the two has no other: not the channels of this tool's form
            for role in ("donor", "acceptor"):
                chs = found.get(role, {}).get("chs", [])
                setattr(self, f"{role}_channels_text", ",".join(str(c) for c in chs))
        file_type = ((settings or {}).get("tttr_reading") or {}).get("file_type")
        if file_type:
            self.file_type = file_type
        self.notify("channels")

    def can_run(self) -> str | None:
        """Why Run is unavailable, or ``None``: a burst run, and photons of the donor and the acceptor."""
        if not self.folder:
            return "Pick a burst run in the Input section first."
        if not self.donor_channels or not self.acceptor_channels:
            return (
                "2CDE compares donor and acceptor photons: it needs a donor (G|G) and an "
                "acceptor (R|G) detector in the detector setup."
            )
        return None

    def set_folder(self, folder: str | pathlib.Path) -> None:
        folder = str(folder).strip()
        if folder != self.folder:
            self.df = self.computed_settings = None  # another run's result is not this one's
            self.status_text, self.restart_attention = "", False
        self.folder = folder
        self.notify("folder")

    def settings(self) -> dict[str, Any]:
        from chisurf.plugins.burst.burst_2cde.backend.services import settings_from_setup

        streams = settings_from_setup(self.channel_settings)
        if streams.get("acceptor_excitation_channels"):
            streams["acceptor_excitation_channels"] = [
                c for c in streams["acceptor_excitation_channels"] if c in self.acceptor_channels
            ]
        return {
            **streams,
            "variant": self.variant,
            "kernel": self.kernel,
            "tau_us": float(self.tau_us),
            "donor_channels": self.donor_channels,
            "acceptor_channels": self.acceptor_channels,
            "file_type": self.file_type.strip(),
        }

    def fingerprint_params(self) -> dict[str, Any]:
        params = dict(self.settings())
        params["_read_context"] = analysis_cache.photon_read_context()
        return params

    def input_files(self) -> list[pathlib.Path]:
        folder = self.folder.strip()
        if not folder:
            return []
        tables = [
            f
            for d in sorted(pathlib.Path(folder).glob("bi4_bur"))
            for f in sorted(d.glob("*"))
            if f.is_file()
        ]
        return tables + list(source_inputs(folder))

    def analysis_fingerprint(self) -> str:
        return analysis_cache.fingerprint(
            self.input_files(),
            self.fingerprint_params(),
            extra=analysis_cache.algorithm_tag("2cde", ALGORITHM_VERSION, "tttrlib"),
        )

    def set_result(self, df: Any, variant: str) -> None:
        self.df = df
        self.last_computed_variant = variant
        col = core.column_for_variant(variant)
        vals = numeric_column(df, col)
        finite = np.isfinite(vals)
        self.status_text = f"{col}: {int(finite.sum())} / {row_count(df)} bursts valid"
        self.notify("result")

    def get_plot_data(self) -> dict[str, Any] | None:
        if self.df is None:
            return None
        col = core.column_for_variant(self.last_computed_variant)
        vals = numeric_column(self.df, col)
        finite = np.isfinite(vals)
        e = _proximity_ratio(self.df) if _proximity_ratio is not None else None
        if e is not None:
            e = np.asarray(e, dtype=float)
            m = finite & np.isfinite(e)
            return {
                "kind": "scatter",
                "x": e[m],
                "y": vals[m],
                "xlabel": "FRET efficiency (proximity ratio)",
                "ylabel": col,
                "valid": int(finite.sum()),
                "total": row_count(self.df),
            }
        else:
            if not np.any(finite):
                return None
            y, x = np.histogram(vals[finite], bins=40)
            return {
                "kind": "hist",
                "x": 0.5 * (x[:-1] + x[1:]),
                "y": y,
                "xlabel": col,
                "ylabel": "Counts",
                "valid": int(finite.sum()),
                "total": row_count(self.df),
            }


__all__ = ["TwoCdeViewModel", "ALGORITHM_VERSION"]
