"""Agent tools for finding files on disk and loading them into ChiSurf."""

from __future__ import annotations

import logging
import pathlib
from typing import Any

import chisurf as cs
from chisurf.core.agent.context import AgentContext
from chisurf.core.agent.spec import SAFETY_READ, SAFETY_WRITE, ToolError, ToolRegistry
from chisurf.core.agent.tools._dto import dataset_summary

logger = logging.getLogger(__name__)

registry = ToolRegistry()

#: File-extension → ``(experiment name, reader name)`` used to pick a reader
#: when the user does not name one.  Extensions absent here are still
#: loadable, they just need an explicit ``experiment``/``reader``.
EXTENSION_READERS: dict[str, tuple[str, str]] = {
    ".dat": ("TCSPC", "TXT/CSV"),
    ".txt": ("TCSPC", "TXT/CSV"),
    ".csv": ("TCSPC", "TXT/CSV"),
    ".ibh": ("TCSPC", "TXT/CSV"),
    ".pqres": ("TCSPC", "TXT/CSV"),
    ".thd": ("TCSPC", "TXT/CSV"),
    ".sdt": ("TCSPC", "Becker-SDT"),
    ".ptu": ("TCSPC", "TTTR-file"),
    ".ht3": ("TCSPC", "TTTR-file"),
    ".pt3": ("TCSPC", "TTTR-file"),
    ".spc": ("TCSPC", "TTTR-file"),
    ".cor": ("FCS", "Seidel Kristine"),
    ".sin": ("FCS", "Correlator.com SIN"),
    ".asc": ("FCS", "ALV-Correlator"),
    ".fcs": ("FCS", "Zeiss Confocor3"),
    ".dta": ("DEER", "DEER (BES3T/CSV)"),
    ".dsc": ("DEER", "DEER (BES3T/CSV)"),
    ".pdb": ("Modelling", "StructureReader"),
    ".cif": ("Modelling", "StructureReader"),
}

#: Extensions that are never experimental data.
_IGNORED_SUFFIXES = {".png", ".jpg", ".jpeg", ".pdf", ".py", ".json", ".yaml", ".yml", ".md"}


def guess_experiment(path: pathlib.Path) -> tuple[str, str] | None:
    """Return the ``(experiment, reader)`` guessed for a file, or ``None``.

    Parameters
    ----------
    path : pathlib.Path
        File whose suffix is inspected.

    Returns
    -------
    tuple of str or None
    """
    lower_name = path.name.lower()
    if lower_name.endswith(".csv") and (
        "_alex" in lower_name or "_apbs" in lower_name or "burst" in lower_name
    ):
        return None
    return EXTENSION_READERS.get(path.suffix.lower())


@registry.add(
    name="list_files",
    description=(
        "List data files in a directory so you can see what is available "
        "before loading anything.\n"
        "Returns each file with its size and the ChiSurf experiment type "
        "guessed from its extension. Use this whenever the user refers to "
        "'the files in <folder>' — never guess file names."
    ),
    parameters={
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "Directory to list. Relative paths resolve against the working directory.",
            },
            "pattern": {
                "type": "string",
                "description": "Glob pattern for the file names, e.g. '*.dat'. Default '*'.",
            },
            "recursive": {
                "type": "boolean",
                "description": "Also descend into sub-directories. Default false.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of files to return. Default 200.",
            },
        },
        "required": ["directory"],
    },
    safety=SAFETY_READ,
)
def list_files(
    context: AgentContext,
    directory: str,
    pattern: str = "*",
    recursive: bool = False,
    limit: int = 200,
) -> dict[str, Any]:
    """List candidate data files in *directory*."""
    root = context.resolve_path(directory)
    if not root.exists():
        raise ToolError(
            f"directory does not exist: {root}. "
            f"Paths are relative to the working directory — do not repeat it. "
            f"The {context.describe_working_directory()}"
        )
    if not root.is_dir():
        raise ToolError(f"not a directory: {root}")

    matches = root.rglob(pattern) if recursive else root.glob(pattern)
    files: list[dict[str, Any]] = []
    directories: list[str] = []
    for entry in sorted(matches):
        if entry.is_dir():
            directories.append(entry.name)
            continue
        if entry.name.startswith("."):
            continue
        if entry.suffix.lower() in _IGNORED_SUFFIXES:
            continue
        guess = guess_experiment(entry)
        files.append(
            {
                "path": str(entry),
                "name": entry.name,
                "size_kb": round(entry.stat().st_size / 1024.0, 1),
                "experiment": guess[0] if guess else None,
                "reader": guess[1] if guess else None,
            }
        )
        if len(files) >= int(limit):
            break

    result: dict[str, Any] = {
        "ok": True,
        "directory": str(root),
        "n_files": len(files),
        "files": files,
        "subdirectories": directories[:50],
    }
    if not files and directories and not recursive:
        # The common case of "the data is one level down": say so instead of
        # letting the model conclude the folder is empty.
        result["hint"] = (
            f"No file matched {pattern!r} directly in this directory, but it "
            f"has {len(directories)} sub-directories ({', '.join(directories[:10])}). "
            f"Call list_files again with recursive=true, or on one of them."
        )
    elif not files:
        result["hint"] = f"Nothing matched {pattern!r} here. Try pattern='*' to see every file."
    return result


@registry.add(
    name="open_photons",
    description=(
        "Open raw single-photon TTTR files (.sm, .ptu, .ht3, .spc) into the workspace as photon streams (kind='photons').\n"
        "Accepts explicit file paths or a directory (pattern='*.sm' by default).\n"
        "Use this for single-molecule ALEX, smFRET, or pulsed interleaved excitation photon data."
    ),
    parameters={
        "type": "object",
        "properties": {
            "paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Photon stream file paths to load.",
            },
            "directory": {
                "type": "string",
                "description": "Directory to load photon files from.",
            },
            "pattern": {
                "type": "string",
                "description": "Glob pattern (e.g. '*.sm', '*.ptu'). Default '*'.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def open_photons(
    context: AgentContext,
    paths: list[str] | None = None,
    directory: str | None = None,
    pattern: str = "*",
) -> dict[str, Any]:
    """Open photon streams into the workspace as datasets of kind 'photons'."""
    from chisurf.core.plugin.workspace_input import register_result

    candidates: list[pathlib.Path] = []
    for raw in list(paths or []) + ([directory] if directory else []):
        resolved = context.resolve_path(raw)
        if resolved.is_dir():
            candidates.extend(
                sorted(
                    entry
                    for entry in resolved.glob(pattern)
                    if entry.is_file()
                    and not entry.name.startswith(".")
                    and entry.suffix.lower() in (".sm", ".ptu", ".ht3", ".spc", ".spc132", ".pt3")
                )
            )
        elif resolved.exists():
            candidates.append(resolved)
        else:
            raise ToolError(f"path does not exist: {resolved}")

    if not candidates:
        raise ToolError("no photon stream files found (.sm, .ptu, .ht3, .spc)")

    loaded: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for p in candidates:
        try:
            ds = register_result(str(p), kind="photons")
            loaded.append({
                "name": getattr(ds, "name", p.name),
                "kind": "photons",
                "path": str(p),
                "uid": str(getattr(ds, "unique_identifier", "")),
            })
        except Exception as exc:
            failures.append({"file": p.name, "error": str(exc)})

    return {
        "ok": True,
        "n_loaded": len(loaded),
        "photon_streams": loaded,
        "failures": failures,
    }


@registry.add(
    name="list_experiments",
    description=(
        "List the ChiSurf experiment types with their file readers and their "
        "fitting models.\n"
        "Call this before create_fit so you use an exact model name — model "
        "names must match one of the names returned here."
    ),
    parameters={
        "type": "object",
        "properties": {
            "experiment": {
                "type": "string",
                "description": "Restrict the answer to one experiment, e.g. 'TCSPC'.",
            }
        },
    },
    safety=SAFETY_READ,
)
def list_experiments(
    context: AgentContext,
    experiment: str | None = None,
) -> dict[str, Any]:
    """Describe registered experiments, readers and models."""
    registry_description = context.ensure_experiments()
    if experiment:
        wanted = experiment.strip().lower()
        registry_description = {
            name: value for name, value in registry_description.items() if name.lower() == wanted
        }
        if not registry_description:
            raise ToolError(
                f"unknown experiment {experiment!r}; call list_experiments "
                f"without arguments to see the available ones"
            )
    return {"ok": True, "experiments": registry_description}


def _resolve_reader(
    context: AgentContext,
    path: pathlib.Path,
    experiment: str | None,
    reader: str | None,
) -> Any:
    """Return the reader to use for *path*.

    Parameters
    ----------
    context : AgentContext
        Execution context.
    path : pathlib.Path
        File to be loaded.
    experiment : str or None
        Experiment name given by the caller.
    reader : str or None
        Reader name given by the caller.

    Raises
    ------
    ToolError
        When no reader can be determined.
    """
    from chisurf.core.experiments.bootstrap import find_reader

    context.ensure_experiments()
    if experiment or reader:
        found = find_reader(experiment, reader)
        if found is None:
            raise ToolError(
                f"no reader {reader!r} for experiment {experiment!r}; "
                f"call list_experiments to see valid combinations"
            )
        return found

    guess = guess_experiment(path)
    if guess is None:
        lower_name = path.name.lower()
        if "_alex" in lower_name or "_apbs" in lower_name or "burst" in lower_name:
            raise ToolError(
                f"'{path.name}' is a single-molecule burst table (ALEX / smFRET), not an ensemble decay. "
                f"Use open_in_ndxplorer('{path}') to open and visualize burst data in NDXplorer."
            )
        raise ToolError(
            f"cannot tell which reader to use for '{path.name}' "
            f"(unknown extension '{path.suffix}'). Call list_experiments and "
            f"pass an explicit experiment and reader."
        )
    found = find_reader(*guess)
    if found is None:
        # The preferred reader is unavailable (e.g. a Qt-only reader in a
        # headless session); fall back to any reader of that experiment.
        found = find_reader(guess[0], None)
    if found is None:
        raise ToolError(
            f"experiment {guess[0]!r} has no usable reader in this session; "
            f"call list_experiments to see what is available"
        )
    return found


@registry.add(
    name="load_data",
    description=(
        "Load one or more data files into the ChiSurf session.\n"
        "Accepts explicit file paths and/or a directory (every matching file "
        "in it is loaded). The reader is chosen from the file extension "
        "unless you pass experiment/reader explicitly.\n"
        "Returns the index of every dataset that was loaded — those indices "
        "are what create_fit takes."
    ),
    parameters={
        "type": "object",
        "properties": {
            "paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "File paths to load. A directory entry loads its matching files.",
            },
            "directory": {
                "type": "string",
                "description": "Directory to load files from (alternative to 'paths').",
            },
            "pattern": {
                "type": "string",
                "description": "Glob used with 'directory' or a directory in 'paths'. Default '*'.",
            },
            "experiment": {
                "type": "string",
                "description": "Force an experiment type, e.g. 'TCSPC'. Default: guessed from the extension.",
            },
            "reader": {
                "type": "string",
                "description": "Force a reader name, e.g. 'TXT/CSV'. Default: guessed from the extension.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def load_data(
    context: AgentContext,
    paths: list[str] | None = None,
    directory: str | None = None,
    pattern: str = "*",
    experiment: str | None = None,
    reader: str | None = None,
) -> dict[str, Any]:
    """Load data files into the session and return the new dataset indices."""
    candidates: list[pathlib.Path] = []
    for raw in list(paths or []) + ([directory] if directory else []):
        resolved = context.resolve_path(raw)
        if resolved.is_dir():
            from chisurf.plugins.core.formats.classify import is_burst_folder

            if is_burst_folder(resolved) and not experiment:
                raise ToolError(
                    f"'{resolved.name}' is a burst analysis folder containing ALEX/smFRET data, "
                    f"not an ensemble decay dataset. Use open_in_ndxplorer('{resolved}') "
                    f"to open and view the bursts in NDXplorer (ndX)."
                )
            candidates.extend(
                sorted(
                    entry
                    for entry in resolved.glob(pattern)
                    if entry.is_file()
                    and not entry.name.startswith(".")
                    and entry.suffix.lower() not in _IGNORED_SUFFIXES
                )
            )
        elif resolved.exists():
            candidates.append(resolved)
        else:
            raise ToolError(
                f"path does not exist: {resolved}. Paths are relative to the "
                f"working directory — do not repeat it. "
                f"The {context.describe_working_directory()}. "
                f"Use list_files to see what is there."
            )

    if not candidates:
        raise ToolError(
            "no files to load — pass 'paths' or a 'directory' that contains "
            "matching files (check the 'pattern' argument)"
        )

    loaded: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for path in candidates:
        suffix = path.suffix.lower()
        lower_name = path.name.lower()

        # Photon stream files (.sm, .ptu, etc.) are single-photon counting streams, not decay curves
        if suffix in (".sm", ".ptu", ".ht3", ".spc", ".spc132", ".pt3") and not experiment:
            try:
                from chisurf.core.plugin.workspace_input import register_result
                ds = register_result(str(path), kind="photons")
                loaded.append({
                    "index": len(context.datasets),
                    "name": getattr(ds, "name", path.name),
                    "kind": "photons",
                    "path": str(path),
                })
            except Exception as error:
                failures.append({"file": path.name, "error": str(error)})
            continue

        # Burst tables (ALEX / APBS / burstwise) are tables of bursts, not ensemble decay curves
        if suffix in (".csv", ".tsv", ".txt", ".bur") and (
            "_alex" in lower_name or "_apbs" in lower_name or "burst" in lower_name
        ) and not experiment:
            try:
                from chisurf.core.plugin.workspace_input import register_result
                ds = register_result(str(path), kind="bursts")
                loaded.append({
                    "index": len(context.datasets),
                    "name": getattr(ds, "name", path.name),
                    "kind": "bursts",
                    "path": str(path),
                })
            except Exception as error:
                failures.append({"file": path.name, "error": str(error)})
            continue

        before = len(context.datasets)
        try:
            experiment_reader = _resolve_reader(context, path, experiment, reader)
            cs.core.actions.dispatch(
                name="dataset.add",
                payload={
                    "filename": str(path),
                    "experiment_reader": experiment_reader,
                },
            )
        except ToolError as error:
            failures.append({"file": path.name, "error": str(error)})
            continue
        except Exception as error:  # reader-level failure
            logger.debug("load_data failed for %s", path, exc_info=True)
            failures.append({"file": path.name, "error": f"{type(error).__name__}: {error}"})
            continue

        datasets = context.datasets
        if len(datasets) <= before:
            failures.append({"file": path.name, "error": "reader returned no dataset"})
            continue
        for index in range(before, len(datasets)):
            loaded.append(dataset_summary(datasets[index], index))

    if not loaded and failures:
        raise ToolError(
            "none of the files could be loaded: "
            + "; ".join(f"{f['file']}: {f['error']}" for f in failures[:5])
        )

    result: dict[str, Any] = {
        "ok": True,
        "n_loaded": len(loaded),
        "datasets": loaded,
        "dataset_indices": [entry["index"] for entry in loaded],
        "next": (
            "describe_session to see everything loaded, then list_experiments "
            "to get the model names for these datasets' experiment types and "
            "create_fit(model_name=..., datasets=<indices>) to set up a fit "
            "(run_fit optimises it). For a TTTR photon stream meant for "
            "smFRET bursts use detect_smfret instead."
        ),
    }
    if failures:
        result["failures"] = failures
    irf_like = [entry["index"] for entry in loaded if _looks_like_irf_name(entry.get("name", ""))]
    if irf_like:
        # An IRF loaded alongside samples is a reference measurement, not
        # something to fit; saying so here stops the model from fitting it.
        result["likely_irf_datasets"] = irf_like
        result["hint"] = (
            f"Datasets {irf_like} look like instrument-response (IRF) "
            f"measurements, not samples. Do not fit them — attach one to a "
            f"decay fit with set_irf instead."
        )
    return result


@registry.add(
    name="open_photons",
    description=(
        "Open raw single-photon TTTR files (.sm, .ptu, .ht3, .spc) into the workspace as photon streams (kind='photons').\n"
        "Accepts explicit file paths or a directory (pattern='*.sm' by default).\n"
        "Use this for single-molecule ALEX, smFRET, or pulsed interleaved excitation photon data."
    ),
    parameters={
        "type": "object",
        "properties": {
            "paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Photon stream file paths to load.",
            },
            "directory": {
                "type": "string",
                "description": "Directory to load photon files from.",
            },
            "pattern": {
                "type": "string",
                "description": "Glob pattern (e.g. '*.sm', '*.ptu'). Default '*'.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def open_photons(
    context: AgentContext,
    paths: list[str] | None = None,
    directory: str | None = None,
    pattern: str = "*",
) -> dict[str, Any]:
    """Open photon streams into the workspace as datasets of kind 'photons'."""
    from chisurf.core.plugin.workspace_input import register_result

    candidates: list[pathlib.Path] = []
    for raw in list(paths or []) + ([directory] if directory else []):
        resolved = context.resolve_path(raw)
        if resolved.is_dir():
            candidates.extend(
                sorted(
                    entry
                    for entry in resolved.glob(pattern)
                    if entry.is_file()
                    and not entry.name.startswith(".")
                    and entry.suffix.lower() in (".sm", ".ptu", ".ht3", ".spc", ".spc132", ".pt3")
                )
            )
        elif resolved.exists():
            candidates.append(resolved)
        else:
            raise ToolError(f"path does not exist: {resolved}")

    if not candidates:
        raise ToolError("no photon stream files found (.sm, .ptu, .ht3, .spc)")

    loaded: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for p in candidates:
        try:
            ds = register_result(str(p), kind="photons")
            loaded.append({
                "name": getattr(ds, "name", p.name),
                "kind": "photons",
                "path": str(p),
                "uid": str(getattr(ds, "unique_identifier", "")),
            })
        except Exception as exc:
            failures.append({"file": p.name, "error": str(exc)})

    return {
        "ok": True,
        "n_loaded": len(loaded),
        "photon_streams": loaded,
        "failures": failures,
    }


def _looks_like_irf_name(name: str) -> bool:
    """Return whether a dataset name suggests an instrument-response file."""
    from chisurf.core.agent.tools.decay import IRF_NAME_HINTS

    lowered = str(name).lower()
    return any(hint in lowered for hint in IRF_NAME_HINTS)


@registry.add(
    name="list_datasets",
    description="List the datasets currently loaded in the ChiSurf session, with their indices.",
    parameters={"type": "object", "properties": {}},
    safety=SAFETY_READ,
)
def list_datasets(context: AgentContext) -> dict[str, Any]:
    """Return every loaded dataset."""
    datasets = context.datasets
    return {
        "ok": True,
        "n_datasets": len(datasets),
        "datasets": [dataset_summary(d, i, detailed=True) for i, d in enumerate(datasets)],
    }


@registry.add(
    name="get_curve",
    description=(
        "Return the numeric curve of a dataset, down-sampled.\n"
        "Use this only when you need to inspect the data itself (e.g. to "
        "judge a decay's shape or count rate); it is expensive in context."
    ),
    parameters={
        "type": "object",
        "properties": {
            "dataset": {
                "type": ["integer", "string"],
                "description": "Dataset index or name.",
            },
            "max_points": {
                "type": "integer",
                "description": "Maximum number of points to return. Default 64.",
            },
        },
        "required": ["dataset"],
    },
    safety=SAFETY_READ,
)
def get_curve(
    context: AgentContext,
    dataset: Any,
    max_points: int = 64,
) -> dict[str, Any]:
    """Return a down-sampled ``(x, y)`` view of a dataset."""
    import numpy as np

    obj, index = context.resolve_dataset(dataset)
    x = getattr(obj, "x", None)
    y = getattr(obj, "y", None)
    if y is None:
        raise ToolError(f"dataset {index} has no y values")
    y = np.asarray(y, dtype=float).ravel()
    x = np.arange(y.size, dtype=float) if x is None else np.asarray(x, dtype=float).ravel()
    step = max(1, int(y.size // max(1, int(max_points))))
    return {
        "ok": True,
        "dataset": index,
        "name": str(getattr(obj, "name", "")),
        "n_points": int(y.size),
        "step": step,
        "x": [round(float(v), 6) for v in x[::step]],
        "y": [round(float(v), 6) for v in y[::step]],
        "y_max": round(float(np.nanmax(y)), 3) if y.size else None,
        "y_sum": round(float(np.nansum(y)), 3) if y.size else None,
    }


@registry.add(
    name="simulate_tttr_and_correlate",
    description=(
        "Simulate a single-molecule confocal TTTR photon stream of diffusing species, "
        "correlate it into an FCS curve using tttrlib, and register the correlation curve "
        "directly into the ChiSurf session as an FCS dataset ready for fitting.\n"
        "Returns the dataset index, photon count, and correlation points."
    ),
    parameters={
        "type": "object",
        "properties": {
            "diffusion_coefficients": {
                "type": "array",
                "items": {"type": "number"},
                "description": "Translational diffusion coefficients (um^2/ms) for each species. Default is [50.0].",
            },
            "lifetimes": {
                "type": "array",
                "items": {"type": "number"},
                "description": "Fluorescence lifetimes (ns) for each species. Default is [3.5].",
            },
            "n_photons": {
                "type": "integer",
                "description": "Number of simulated photons to generate before stopping. Default is 50,000.",
            },
            "dataset_name": {
                "type": "string",
                "description": "Name for the registered FCS dataset. Default is 'simulated_fcs'.",
            },
            "seed": {
                "type": "integer",
                "description": "Random seed for reproducible simulation. Default is 42.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def simulate_tttr_and_correlate(
    context: AgentContext,
    diffusion_coefficients: list[float] | None = None,
    lifetimes: list[float] | None = None,
    n_photons: int = 50_000,
    dataset_name: str = "simulated_fcs",
    seed: int = 42,
) -> dict[str, Any]:
    """Simulate diffusing TTTR photon stream, correlate into an FCS curve, and add to session."""
    import pathlib
    import numpy as np
    import tttrlib
    from chisurf.core.fluorescence.fcs.simulate import simulate_lifetime_fcs

    context.ensure_experiments()
    d_vals = [float(v) for v in (diffusion_coefficients or [50.0])]
    tau_vals = [float(v) for v in (lifetimes or [3.5])]
    n_phot = max(1000, min(1_000_000, int(n_photons)))

    try:
        sim = simulate_lifetime_fcs(
            lifetimes_ns=tau_vals,
            diffusion_um2_ms=d_vals,
            n_photons=n_phot,
            seed=int(seed),
        )
    except Exception as error:
        raise ToolError(f"TTTR simulation failed: {error}") from error

    try:
        correlator = tttrlib.Correlator(n_bins=8, n_casc=16)
        correlator.set_macrotimes(sim.macro_times, sim.macro_times)
        w = np.ones(len(sim.macro_times), dtype=np.float64)
        correlator.set_weights(w, w)
        x = correlator.x_axis * sim.macro_time_resolution_s
        y = correlator.correlation
        valid = x > 0
        x, y = x[valid], y[valid]
    except Exception as error:
        raise ToolError(f"correlation failed: {error}") from error

    name = str(dataset_name or "simulated_fcs").strip()
    if not name.endswith(".csv"):
        name_clean = f"{name}.csv"
    else:
        name_clean = name

    csv_path = pathlib.Path(context.working_directory) / name_clean
    try:
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write("# Lag_s,Correlation,Error\n")
            for xi, yi in zip(x, y):
                f.write(f"{xi:.8e},{yi:.8e},0.01\n")
    except Exception as error:
        raise ToolError(f"failed to write correlation curve to {csv_path}: {error}") from error

    before = len(context.datasets)
    fcs_exp = cs.experiment.get("FCS")
    reader = None
    if fcs_exp and getattr(fcs_exp, "readers", None):
        reader = next((r for r in fcs_exp.readers if getattr(r, "name", "") == "FCS-CSV"), fcs_exp.readers[0])

    cs.core.actions.dispatch(name="experiment.set", payload={"name": "FCS"})
    cs.core.actions.dispatch(name="setup.select", payload={"name": "FCS-CSV"})
    cs.core.actions.dispatch(
        name="dataset.add",
        payload={"filename": str(csv_path), "experiment_reader": reader},
    )

    datasets = context.datasets
    if len(datasets) <= before:
        raise ToolError("simulated correlation curve was saved but could not be added as a dataset")

    ds_idx = len(datasets) - 1
    ds_summary = dataset_summary(datasets[ds_idx], ds_idx)
    try:
        from chisurf.core.agent.tools.fitting import refresh_gui

        refresh_gui()
    except Exception:
        pass

    return {
        "ok": True,
        "dataset_index": ds_idx,
        "dataset": ds_summary,
        "path": str(csv_path),
        "n_photons": len(sim.macro_times),
        "n_points": int(len(x)),
        "diffusion_coefficients": d_vals,
        "lifetimes": tau_vals,
        "next": f"create_fit(model_name='fcs') on dataset {ds_idx}, then run_fit, then plot_fit to see the fit.",
    }
