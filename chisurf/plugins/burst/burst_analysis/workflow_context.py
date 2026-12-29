"""What one step of the burst workflow hands the next: the detector setup, the raw files, the bursts.

Used by the native hubs (:mod:`.gui.native`, the ALEX Suite's) and the steps they open, so all answer "which
bursts do the later steps read" the same way. Nothing here imports a GUI toolkit.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

from chisurf.plugins.core.formats.address import canonical_address

logger = logging.getLogger(__name__)


@dataclass
class BurstWorkflowContext:
    """Shared state handed from earlier burst workflow steps to later steps."""

    channel_settings: dict[str, Any] = field(default_factory=dict)
    #: Name of the detector setup ``channel_settings`` was read from — panels
    #: that take a setup by name (rather than a detector table) need it.
    setup_name: str = ""
    raw_files: list[Path] = field(default_factory=list)
    burst_folder: Path | None = None
    bur_files: list[Path] = field(default_factory=list)
    mmfdb_artifacts: dict[str, Any] = field(default_factory=dict)
    raw_mmfdb_artifacts: dict[str, Any] = field(default_factory=dict)
    #: VV/VH-stacked {detector: {"irf", "bg"}} patterns from the IRF/background
    #: tool, applied to the MLE panel when it loads.
    irf_background_patterns: dict[str, Any] = field(default_factory=dict)
    #: Which row of Data Selection each file is assigned to, ``{path: row key}``: ``measurement``,
    #: ``buffer``, ``irf:<colour>``, ``reference:<colour>`` (:func:`.samples.row_keys`); only the
    #: measurements are in :attr:`raw_files`.
    samples: dict[str, str] = field(default_factory=dict)
    #: What the buffer and reference-dye files gave (:func:`.samples.calibrate`): ``buffer``
    #: (``Bg_<detector>`` in kHz) and ``colours`` (per colour ``g_factor`` per detector and
    #: ``volume``: ``w0_um``, ``z0_um``, ``veff_fl``, ...), for every later step to read.
    calibration: dict[str, Any] = field(default_factory=dict)
    #: The complete record of the calibration (:func:`.calibration_report.build_report`): files
    #: with hashes, dye and D source, fit parameters with uncertainties, G, buffer, IRF, what was
    #: estimated. Written into each measurement's container with the bursts.
    calibration_report: dict[str, Any] = field(default_factory=dict)

    if TYPE_CHECKING:  # no field: set by the hub when a search or fusion wrote a legacy tree
        legacy_burst_folder: Path | None = field(init=False)

    def rows(self) -> dict[str, str]:
        """``{path: row}`` as the current setup shows them (:func:`.samples.resolve_row`)."""
        from .samples import resolve_row

        return {p: resolve_row(k, self.channel_settings, p) for p, k in self.samples.items()}

    def sample_files(self, row: str) -> list[Path]:
        """The files of Data Selection in *row* (``"buffer"``, ``"irf:G"``, ``"reference:R"``)."""
        return [Path(p) for p, k in self.rows().items() if k == row]

    def references(self) -> dict[str, Any]:
        """The calibration files as Burst MLE takes them: ``{"buffer": [...], "irf": {detector:
        [...]}, "reference": {detector: [...]}}`` -- a colour's IRF and reference dye for each of
        its detectors."""
        from .samples import colour_groups

        out: dict[str, Any] = {
            "buffer": [str(p) for p in self.sample_files("buffer")],
            "irf": {},
            "reference": {},
        }
        for group in colour_groups(self.channel_settings):
            for kind in ("irf", "reference"):
                files = [str(p) for p in self.sample_files(f"{kind}:{group['colour']}")]
                if files:
                    for det in group["detectors"]:
                        out[kind][det] = files
        return out

    def estimated(self) -> dict[str, str]:
        """What is estimated from the measurement rather than measured, because Data Selection
        has no file for it: ``{"background": ..., "irf": ..., "g_factor:<colour>": ...,
        "volume:<colour>": ...}`` in words (empty: everything was measured). Written with the
        workflow's provenance."""
        from .samples import colour_groups

        rows = set(self.rows().values())
        out: dict[str, str] = {}
        if "buffer" not in rows:
            out["background"] = (
                "estimated from the photons outside the bursts (no buffer measurement)"
            )
        for group in colour_groups(self.channel_settings):
            colour = group["colour"]
            if f"irf:{colour}" not in rows:
                out[f"irf:{colour}"] = (
                    "IRF from the non-burst photons, else a blind estimate from the burst decay "
                    "(no IRF measurement of this colour)"
                )
            if f"reference:{colour}" not in rows:
                gs = ", ".join(
                    f"{det} {float((self.channel_settings.get('detectors') or {}).get(det, {}).get('g_factor', 1.0)):.3f}"
                    for det in group["detectors"]
                )
                out[f"g_factor:{colour}"] = f"G from the setup ({gs}); no reference dye"
                out[f"volume:{colour}"] = "no confocal volume (no reference dye)"
        return out

    def confocal_volume(self, colour: str = "G") -> dict[str, Any]:
        """The confocal volume of *colour* the reference dye gave (``w0_um``, ``z0_um``,
        ``veff_fl``, ...; empty: none)."""
        entry = ((self.calibration or {}).get("colours") or {}).get(colour) or {}
        return dict(entry.get("volume") or {})

    def to_payload(self) -> dict[str, Any]:
        """Return a JSON-compatible workflow context payload."""
        return {
            "channel_settings": self.channel_settings,
            "setup_name": self.setup_name,
            "raw_files": [str(path) for path in self.raw_files],
            "burst_folder": canonical_address(self.burst_folder) if self.burst_folder else None,
            "bur_files": [str(path) for path in self.bur_files],
            "mmfdb_artifacts": self.mmfdb_artifacts,
            "raw_mmfdb_artifacts": self.raw_mmfdb_artifacts,
            "samples": dict(self.samples),
            # the numbers, not the correlation curves they were fitted to
            "calibration": _without_curves(self.calibration),
            "estimated": self.estimated(),
            "calibration_report": self.calibration_report,
        }

    def set_burst_folder(self, folder: Path) -> None:
        """Adopt *folder* (a burst-analysis folder or a ``.pto`` container) as the bursts the later steps read."""
        from chisurf.plugins.core.formats.analysis_path import is_container_path

        folder = Path(folder)
        self.burst_folder = folder
        # A container, or a run in one (a fused search), *is* the burst source the steps read: it
        # has no `.bur` files to list, and `glob` on a file returns nothing rather than raising.
        if is_container_path(folder):
            self.bur_files = [folder]
        else:
            self.bur_files = sorted(folder.glob("**/*.bur")) if folder.is_dir() else []


def _without_curves(calibration: Mapping | None) -> dict[str, Any]:
    """*calibration* without the volume fits' curves (``tau_ms``, ``g``, ``sem``, ``model``)."""
    import copy

    out = copy.deepcopy(dict(calibration or {}))
    for entry in (out.get("colours") or {}).values():
        for key in ("tau_ms", "g", "sem", "model"):
            (entry.get("volume") or {}).pop(key, None)
    return out


def folder_from_result(result: object) -> Path | None:
    """The output folder named by a burst-selection result payload (``None`` if it names none that exists)."""
    if not isinstance(result, dict):
        return None
    candidates: list[str] = []
    for key in ("output_folder", "analysis_folder"):
        value = result.get(key)
        if isinstance(value, str):
            candidates.append(value)
    for nested_key in ("metadata", "output_paths"):
        nested = result.get(nested_key) or {}
        if isinstance(nested, dict):
            value = nested.get("output_folder")
            if isinstance(value, str):
                candidates.append(value)
    for candidate in candidates:
        path = Path(candidate)
        if path.exists() and path.is_dir():
            return path
    return None


def materialize_handoff(
    context: BurstWorkflowContext,
    frames_by_file: Mapping[Any, Any],
    run_name: str | None = None,
) -> list[Path] | None:
    """Give the later steps something to read the bursts from when the search wrote no folder.

    The workflow stores bursts in `.pto` containers, end to end, so the hand-off is the containers
    themselves — never a folder of `.bur` tables. For a `.pto` source that is the container itself: it
    already holds the bursts, beside the photons they were found in, and every downstream read goes
    through ``read_burst_analysis``, which opens one. Anything else gets a container written beside
    each measurement (a vendor file has nowhere to keep the bursts); a user who needs the old folder
    layout asks the exporter for it afterwards (the PTO inspector's **Export legacy…**, or
    ``csc csg_pto_inspect export-burst-folder``), the way every other old format is reached.

    Returns the burst sources to adopt (the first is what the status line and the later steps name),
    or ``None`` when there is nothing to hand on. *frames_by_file* maps a raw file (path or its
    string) to its burst table.
    """
    if not frames_by_file:
        return None
    raw_files = [Path(p) for p in context.raw_files] or [Path(p) for p in frames_by_file.keys()]
    if not raw_files:
        return None

    from chisurf.plugins.core.formats.pto import SUFFIX

    containers = [p for p in raw_files if p.suffix.lower() == SUFFIX]
    if containers and len(containers) == len(raw_files):
        # One container is one measurement; the later steps take the first and read the rest the same way.
        return [containers[0]]

    from chisurf.plugins.burst.burst_selection.api.io import write_container

    written: list[Path] = []
    for raw_path in raw_files:
        frame = None
        for key in (raw_path.resolve(), raw_path, str(raw_path.resolve()), str(raw_path)):
            frame = frames_by_file.get(key)
            if frame is not None:
                break
        if frame is None:
            continue
        try:
            written.append(
                Path(
                    write_container(
                        raw_path,
                        frame,
                        parameters=context.to_payload(),
                        run=run_name or "",
                    )
                )
            )
        except Exception as exc:  # noqa: BLE001 - a container that will not write leaves no hand-off
            logger.warning(f"Could not write the container for {raw_path}: {exc}")
    return written or None


def files_without_bursts(files, tables: Mapping[str, Any]) -> list[Path]:
    """The *files* a burst search found nothing in, by its burst *tables* ``{file: table}``."""
    from chisurf.core.datastore import row_count

    return [Path(f) for f in files if not row_count(tables.get(str(f)))]


def searched_runs(result: Any, files) -> list[Path]:
    """The container runs (``m.pto/<run>``) a burst search wrote, in the order of *files*."""
    from chisurf.plugins.core.formats.analysis_path import is_container_path

    by_file = (result or {}).get("output_paths_by_file") or {} if isinstance(result, dict) else {}
    runs = []
    for path in [str(f) for f in files] or list(by_file):
        folder = (by_file.get(path) or by_file.get(str(Path(path).resolve())) or {}).get(
            "output_folder"
        )
        if folder and is_container_path(Path(folder)) and Path(folder).parent.exists():
            runs.append(Path(folder))
    return runs


def _usable_run(container: Path, runs: list[str]) -> list[Path]:
    """The newest *usable* run: a search made before the detector definitions reached the
    step writes a table with no per-detector split at all, so the newest run whose
    columns map wins; only if none of them do, the newest run there is."""
    from chisurf.core.fluorescence.burst.table import maps_fret_channels

    for run in reversed(runs):
        candidate = container / run
        if maps_fret_channels(candidate):
            if run != runs[-1]:
                logger.info(
                    f"burst analysis: using the run '{run}' — the newer '{runs[-1]}' has no per-detector "
                    "columns (it was searched without detector definitions)."
                )
            return [candidate]
    return [container / runs[-1]]


def burst_sources(context: BurstWorkflowContext) -> list[Path]:
    """The burst tables this workflow has produced, however stored.

    A burst search over a `.pto` keeps its bursts **inside the measurement** and writes no ``.bur`` at all, so a
    step that reads only ``bur_files`` sees nothing after a perfectly successful run. Both shapes come back as
    paths: a loose ``.bur``, or a container run addressed like a folder (``m000.pto/sliding_window_All 0.1500#60``),
    which every burst reader in ChiSurf understands.
    """
    from chisurf.plugins.core.formats.fluorescence import burst_tree

    def _runs(container: Path) -> list[Path]:
        """The newest usable run of *container* (the whole container when it has none)."""
        try:
            runs = burst_tree.list_runs(container)
        except Exception as exc:  # noqa: BLE001 - an unreadable container has no runs
            logger.warning(f"burst analysis: could not list the runs of {container} — {exc}")
            return [container]
        return _usable_run(container, runs) if runs else [container]

    if context.bur_files:
        # Loose .bur tables pass through as they are; a container resolves to its
        # newest usable run -- that run path is what a folder-taking step reads.
        out: list[Path] = []
        for path in context.bur_files:
            path = Path(path)
            out.extend(_runs(path) if path.suffix.lower() == burst_tree.SUFFIX else [path])
        return out
    folder = context.burst_folder
    if folder is None:
        return []
    if not burst_tree.is_container_path(folder):
        return []
    if folder.suffix.lower() != burst_tree.SUFFIX:
        return [folder]  # the path already names one run
    try:
        runs = burst_tree.list_runs(folder)
    except Exception as exc:  # noqa: BLE001 - an unreadable container has no sources
        logger.warning(f"burst analysis: could not list the runs of {folder} — {exc}")
        return []
    return _usable_run(folder, runs) if runs else []


def analysis_path(context: BurstWorkflowContext) -> Path | None:
    """The burst analysis a folder-taking tool should read: the folder, or the newest usable run of a container.

    While the folder-reading steps are moved onto containers, a search that also wrote
    a legacy ``.bur`` tree keeps those steps fed: they read ``legacy_burst_folder``.
    """
    legacy = getattr(context, "legacy_burst_folder", None)
    if legacy is not None and Path(legacy).is_dir():
        return Path(legacy)
    folder = context.burst_folder
    if folder is None:
        return None
    from chisurf.plugins.core.formats.fluorescence import burst_tree

    if folder.suffix.lower() != burst_tree.SUFFIX:
        return folder
    sources = burst_sources(context)
    return sources[0] if sources else folder


__all__ = [
    "BurstWorkflowContext",
    "analysis_path",
    "burst_sources",
    "files_without_bursts",
    "folder_from_result",
    "materialize_handoff",
    "searched_runs",
]
