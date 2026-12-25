"""Agent tools for the single-molecule burst workflow.

The chain this group composes — *find the bursts, pick the species, take the
species' decay, fit a distance distribution to it* — is the everyday
single-molecule analysis, and every step of it already exists as plugin
machinery: the FRET check detects the experiment and finds bursts with
apparent E/S (``chisurf.plugins.burst.fret_check``), the burst-selection API
persists a burst table as a run of the measurement's container
(``write_container``) and pools a selection's photons into a sub-ensemble
decay (``write_decay_container``), and the BFF-backed TCSPC fits a Gaussian
distance-distribution model (``decay_fit_model.fit_fret_model``).  The tools
here are thin wrappers over exactly those seams — no analysis code lives in
them — so the model drives the same code the GUI buttons drive, and the
results land where the rest of ChiSurf looks for them: the burst table and
the decay inside the measurement's ``.pto``, with lineage back to the
photons; the fit in the session's fit list.

State between the steps rides the context: ``run_burst_analysis`` caches the
burst table it found, ``select_species`` caches the gate it applied, and
``extract_subensemble_decay`` caches the dataset index it registered — each
tool says in its result what the next one will pick up.
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

import numpy as np

from chisurf.core.agent.context import AgentContext
from chisurf.core.agent.spec import SAFETY_READ, SAFETY_WRITE, ToolError, ToolRegistry
from chisurf.core.agent.tools._dto import _round

logger = logging.getLogger(__name__)

registry = ToolRegistry()

#: Context-extras key holding the cached analysis of the current measurement.
_CACHE_KEY = "burst_analysis"

#: Column aliases a model or user plausibly uses for the two species columns.
_E_ALIASES = ("e", "fret", "proximity ratio", "proximity_ratio", "e_app")
_S_ALIASES = ("s", "stoichiometry", "s_app")


# ── cached-state helpers ──────────────────────────────────────────────


def _cached(context: AgentContext, what: str = "the burst analysis") -> dict:
    """Return the cached analysis, or say which tool has to run first."""
    cached = context.extras.get(_CACHE_KEY)
    if not cached:
        raise ToolError(
            f"no burst analysis in this session yet — run run_burst_analysis "
            f"on the measurement before asking for {what}"
        )
    return cached


def _quantiles(values: np.ndarray, probabilities=(5, 25, 50, 75, 95)) -> dict[str, float | None]:
    """Return rounded percentiles of *values*, tolerating empties."""
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return {}
    return {f"p{p}": _round(float(np.percentile(values, p))) for p in probabilities}


def _column_for(context: AgentContext, name: str) -> tuple[np.ndarray, str]:
    """Resolve a column reference against the cached burst table.

    Parameters
    ----------
    context : AgentContext
        Execution context holding the cached analysis.
    name : str
        A column name, or a canonical alias (``E``/``S``, corrected variants).

    Returns
    -------
    tuple of (ndarray, str)
        The column's values and its canonical name.

    Raises
    ------
    ToolError
        When nothing matches; the error lists what does.
    """
    cached = _cached(context, "a species selection")
    columns: dict[str, np.ndarray] = cached["columns"]
    wanted = str(name).strip().lower()
    corrected = wanted.endswith("*") or "_corrected" in wanted or corrected_requested(wanted)
    if corrected and "E_corrected" in columns:
        wanted = wanted.replace("*", "").replace("_corrected", "").strip()
        canonical = "E_corrected" if wanted in _E_ALIASES else "S_corrected"
        return np.asarray(columns[canonical], dtype=float), canonical
    if wanted in _E_ALIASES:
        return np.asarray(columns["Proximity ratio"], dtype=float), "Proximity ratio (E)"
    if wanted in _S_ALIASES:
        key = "Stoichiometry" if "Stoichiometry" in columns else None
        if key is None:
            raise ToolError(
                "this measurement has no stoichiometry — S needs alternating "
                "(PIE / ALEX) excitation. Gate on E (the proximity ratio) instead."
            )
        return np.asarray(columns[key], dtype=float), key
    for candidate in columns:
        if candidate.lower() == wanted:
            return np.asarray(columns[candidate], dtype=float), candidate
    matches = [candidate for candidate in columns if wanted in candidate.lower()]
    if len(matches) == 1:
        return np.asarray(columns[matches[0]], dtype=float), matches[0]
    raise ToolError(f"no burst column matches {name!r}. Available: {sorted(columns)}")


def corrected_requested(name: str) -> bool:
    """Whether *name* asks for the corrected E/S rather than the apparent one."""
    lowered = str(name).strip().lower()
    return "corrected" in lowered or lowered.endswith("*")


def _experiment_summary(experiment: Any) -> dict[str, Any]:
    """The detected experiment, as the model should see it."""
    return {
        "kind": str(getattr(experiment, "kind", "")),
        "excitation": str(getattr(experiment, "excitation", "")),
        "donor_channels": [int(c) for c in getattr(experiment, "donor_channels", [])],
        "acceptor_channels": [int(c) for c in getattr(experiment, "acceptor_channels", [])],
        "n_photons": int(getattr(experiment, "n_photons", 0)),
        "duration_s": _round(float(getattr(experiment, "duration_s", 0.0) or 0.0)),
        "warnings": [str(w) for w in getattr(experiment, "warnings", [])],
    }


def _donor_stream(context: AgentContext) -> dict[str, Any]:
    """The stream definition of the donor decay: donor channels, donor window."""
    experiment = _cached(context)["experiment"]
    channels = [int(c) for c in experiment.donor_channels]
    ranges: list[list[int]] = []
    if str(getattr(experiment, "excitation", "")) == "alternating":
        for window in experiment.windows or []:
            if str(getattr(window, "name", "")) == "donor":
                ranges = [[int(window.start), int(window.stop)]]
                break
    return {"channels": channels, "micro_time_ranges": ranges}


def _table_summary(bursts: Any, corrected: dict | None) -> dict[str, Any]:
    """What ``inspect_bursts`` reports about one burst table."""
    columns = bursts.columns()
    summary: dict[str, Any] = {
        "n_bursts": int(bursts.n),
        "columns": sorted(columns),
    }
    for k in ("Number of Photons", "Total Photons", "Photons", "n_photons", "N"):
        if k in columns and columns[k] is not None:
            summary["photon_count"] = _quantiles(columns[k])
            break
    for k in ("Duration (ms)", "Duration", "duration_ms", "duration"):
        if k in columns and columns[k] is not None:
            summary["duration_ms"] = _quantiles(columns[k])
            break
    for k in ("Proximity ratio", "Epr", "FRET efficiency", "E"):
        if k in columns and columns[k] is not None:
            summary["E"] = _quantiles(columns[k])
            break
    for k in ("Stoichiometry", "Sraw", "S"):
        if k in columns and columns[k] is not None:
            summary["S"] = _quantiles(columns[k])
            break
    if corrected:
        if "E" in corrected and corrected["E"] is not None:
            summary["E_corrected"] = _quantiles(corrected["E"])
        if corrected.get("S") is not None:
            summary["S_corrected"] = _quantiles(corrected["S"])
    return summary


# ── the tools ─────────────────────────────────────────────────────────


@registry.add(
    name="detect_smfret",
    description=(
        "Open a single-molecule TTTR measurement and detect what it is: the "
        "excitation scheme (cw, PIE, µsALEX), which routing channels are the "
        "donor and acceptor detectors, and the micro-time windows. Run this "
        "first on unknown burst data — every later step uses the roles it "
        "reports, and the detection's warnings name what a user should confirm."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The measurement file (.ht3, .ptu, .spc, .pto, ...).",
            },
        },
        "required": ["path"],
    },
    safety=SAFETY_READ,
)
def detect_smfret(context: AgentContext, path: str) -> dict[str, Any]:
    """Detect the experiment recorded in *path*."""
    from chisurf.plugins.burst.fret_check import entry as fret_check
    from chisurf.plugins.burst.fret_check import jobs as fret_jobs

    resolved = context.resolve_path(str(path))
    if not resolved.exists():
        raise ToolError(f"no such file: {resolved}. The {context.describe_working_directory()}")
    detected = fret_check.detect(path=str(resolved))
    experiment = fret_jobs.experiment_from_dict(detected)
    return {
        "ok": True,
        "path": str(resolved),
        "detected": _experiment_summary(experiment),
        "channel_counts": {
            str(ch): int(count) for ch, count in (detected.get("channel_counts") or {}).items()
        },
        "next": (
            "run_burst_analysis(path=...) to find the bursts and compute E/S; "
            "inspect_bursts then shows the distributions select_species gates on."
        ),
    }


@registry.add(
    name="run_burst_analysis",
    description=(
        "Run the burstwise analysis of a single-molecule measurement: burst "
        "search, per-burst counts, apparent FRET efficiency E and "
        "stoichiometry S, and quality checks. The burst table is stored as a "
        "run of the measurement's .pto container (beside the file), so later "
        "steps — species selection, the sub-ensemble decay — work on the same "
        "bursts and stay traceable to the photons. Returns how many bursts "
        "were found and the E/S distributions; inspect_bursts and "
        "select_species operate on this analysis."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The measurement file. One measurement at a time; "
                "a new path replaces the cached analysis.",
            },
            "min_photons_burst": {
                "type": "integer",
                "description": "Minimum photons per burst. Default 30 — lower it only "
                "for dim samples, and say so in your answer.",
            },
            "window_ms": {
                "type": "number",
                "description": "Sliding-window length T of the burst search, in "
                "milliseconds. Default 0.5.",
            },
            "correct": {
                "type": "boolean",
                "description": "Also compute corrected E/S from the given factors.",
            },
            "factors": {
                "type": "object",
                "description": "Correction factors for accurate E/S: gamma, alpha "
                "(leakage), delta (direct excitation), beta. Missing ones default "
                "to the neutral values (gamma=beta=1, alpha=delta=0) — which is "
                "no correction — and the factors actually used are reported.",
            },
            "auto_calibrate": {
                "type": "boolean",
                "description": "Fill the factors from the measurement itself "
                "(ALEX/PIE: all of them; cw: leakage from the donor-only "
                "bursts). The user's explicit factors win.",
            },
        },
        "required": ["path"],
    },
    safety=SAFETY_WRITE,
)
def run_burst_analysis(
    context: AgentContext,
    path: str,
    min_photons_burst: int = 30,
    window_ms: float = 0.5,
    correct: bool = False,
    factors: dict[str, Any] | None = None,
    auto_calibrate: bool = False,
) -> dict[str, Any]:
    """Burst search + E/S + QC over *path*, cached for the following tools."""
    from chisurf.plugins.burst.burst_selection.api.io import write_container
    from chisurf.plugins.burst.fret_check import entry as fret_check
    from chisurf.plugins.burst.fret_check import jobs as fret_jobs
    from chisurf.plugins.burst.fret_check.pipeline import BurstSettings

    resolved = context.resolve_path(str(path))
    if not resolved.exists():
        raise ToolError(f"no such file: {resolved}. The {context.describe_working_directory()}")
    settings: dict[str, Any] = {
        "min_photons": int(min_photons_burst),
        "T": float(window_ms) * 1e-3,
    }
    # The correction machinery needs all four factors; whatever the user did
    # not give defaults to the neutral value (no correction for it), and what
    # was actually used comes back in the result.
    merged_factors: dict[str, float] = {
        "gamma": 1.0,
        "beta": 1.0,
        "alpha": 0.0,
        "delta": 0.0,
        **{k: float(v) for k, v in (factors or {}).items() if v is not None},
    }
    result = fret_check.analyse(
        path=str(resolved),
        key=str(resolved),
        settings=settings,
        correct=bool(correct),
        factors=merged_factors,
        auto_calibrate=bool(auto_calibrate),
    )
    bursts = fret_jobs.bursts_from_dict(result["bursts"])
    experiment = fret_jobs.experiment_from_dict(result["experiment"])
    corrected = result.get("corrected") or None
    if corrected:
        corrected = {
            "E": fret_jobs.unpack(corrected.get("E")),
            "S": fret_jobs.unpack(corrected.get("S")),
        }

    # The burst table as a run of the measurement's container: the product
    # representation every other tool (run picker, ndX, the decay below)
    # reads — not a private cache format.
    n = bursts.n
    table = {**bursts.columns(), "First File": [resolved.name] * n}
    search = BurstSettings(**settings)
    # every setting of the search, those left at their default included
    parameters: dict[str, Any] = asdict(search)
    if correct:
        parameters["factors"] = {k: float(v) for k, v in merged_factors.items()}
    container = write_container(
        resolved, table, parameters=parameters, run="burstwise", algorithm=search.algorithm
    )
    run_path = f"{container}/burstwise"

    qc = result.get("qc") or {}
    flags = fret_jobs.unpack(qc.get("flags")) if qc.get("flags") else None
    cached = {
        "path": str(resolved),
        "experiment": experiment,
        "bursts": bursts,
        "corrected": corrected,
        "columns": table,
        "run_path": run_path,
        "selection": None,
        "settings": settings,
    }
    context.extras[_CACHE_KEY] = cached

    return {
        "ok": True,
        "path": str(resolved),
        "detected": _experiment_summary(experiment),
        "n_bursts": n,
        "E": _quantiles(bursts.E),
        "S": _quantiles(bursts.S) if bursts.S is not None else None,
        "corrected": {
            "E": _quantiles(corrected["E"]),
            "S": _quantiles(corrected["S"]),
        }
        if corrected is not None
        and corrected.get("E") is not None
        and corrected.get("S") is not None
        else None,
        "factors_used": {k: _round(float(v), 4) for k, v in (result.get("factors") or {}).items()},
        "auto_calibrated": bool(auto_calibrate),
        "n_flagged_by_qc": int(np.count_nonzero(flags)) if flags is not None else None,
        "container": str(container),
        "next": (
            "inspect_bursts to see the distributions, then select_species to "
            "gate the population you want (e.g. FRET-active: E above 0.5, or "
            "with PIE an S window that excludes donor-only and acceptor-only)."
        ),
    }


@registry.add(
    name="inspect_bursts",
    description=(
        "Summarise the current burst analysis: how many bursts, which columns "
        "exist, and the distributions of photon count, duration, E (and S when "
        "alternating). Use it to choose a species gate — where one population "
        "ends and the next begins — before selecting."
    ),
    parameters={"type": "object", "properties": {}},
    safety=SAFETY_READ,
)
def inspect_bursts(context: AgentContext) -> dict[str, Any]:
    """Return the summary statistics of the cached burst table."""
    cached = _cached(context, "inspection")
    return {
        "ok": True,
        "path": cached["path"],
        **_table_summary(cached["bursts"], cached.get("corrected")),
        "selection": _selection_report(cached),
    }


def _selection_report(cached: dict) -> dict[str, Any] | None:
    """What the current selection (if any) keeps."""
    mask = cached.get("selection")
    if mask is None:
        return None
    columns = cached["columns"]
    keep = np.asarray(mask, dtype=bool)
    return {
        "n_selected": int(keep.sum()),
        "n_total": int(keep.size),
        "E_of_selection": _quantiles(columns["Proximity ratio"][keep]),
    }


@registry.add(
    name="select_species",
    description=(
        "Gate the bursts of the current analysis to one species, by a range on "
        "one column — 'E' (proximity ratio) and 'S' (stoichiometry) are the "
        "canonical names; any burst-table column works. A FRET-active species "
        "is typically E above 0.5; with PIE/ALEX data an S window (say 0.3-0.8) "
        "additionally excludes donor-only and acceptor-only molecules. The "
        "selection is remembered; extract_subensemble_decay takes it."
    ),
    parameters={
        "type": "object",
        "properties": {
            "column": {
                "type": "string",
                "description": "Column to gate on: 'E', 'S', 'E_corrected', or any "
                "burst-table column name. Default 'E'.",
            },
            "min": {"type": "number", "description": "Inclusive lower bound. Omit for no bound."},
            "max": {"type": "number", "description": "Inclusive upper bound. Omit for no bound."},
        },
    },
    safety=SAFETY_WRITE,
)
def select_species(
    context: AgentContext,
    column: str = "E",
    min: float | None = None,
    max: float | None = None,
) -> dict[str, Any]:
    """Apply a range gate on one burst column; cache it as the selection."""
    if min is None and max is None:
        raise ToolError(
            "an empty gate keeps every burst — give at least one bound "
            "(min or max), or say in your answer that you took all bursts"
        )
    values, canonical = _column_for(context, column)
    cached = _cached(context, "a species selection")
    mask = np.ones(values.size, dtype=bool)
    if min is not None:
        mask &= values >= float(min)
    if max is not None:
        mask &= values <= float(max)
    cached["selection"] = mask
    if not mask.any():
        cached["selection"] = None
        raise ToolError(
            f"the gate {canonical} in [{min}, {max}] selects no burst — look at "
            f"inspect_bursts' distribution and widen it"
        )
    return {
        "ok": True,
        "column": canonical,
        "gate": [min, max],
        "n_selected": int(mask.sum()),
        "n_total": int(values.size),
        "E_of_selection": _quantiles(
            np.asarray(cached["columns"]["Proximity ratio"], dtype=float)[mask]
        ),
        "next": (
            "extract_subensemble_decay to pool the selected bursts' donor "
            "photons into one TCSPC decay."
        ),
    }


@registry.add(
    name="extract_subensemble_decay",
    description=(
        "Pool the selected bursts' donor photons into one TCSPC decay (a "
        "sub-ensemble decay) and register it as a dataset, ready for a fit. "
        "Without a selection, all bursts are used. For PIE/ALEX data the "
        "donor-excitation donor-emission window is used automatically. The "
        "decay is written into the measurement's container beside the burst "
        "run it was selected from."
    ),
    parameters={
        "type": "object",
        "properties": {
            "n_bins": {
                "type": "integer",
                "description": "Histogram bins; 0 keeps the instrument's micro-time "
                "channels. Default 0.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def extract_subensemble_decay(context: AgentContext, n_bins: int = 0) -> dict[str, Any]:
    """Decay of the selected bursts, registered as a dataset."""
    from chisurf.plugins.burst.burst_selection.api.io import write_decay_container

    cached = _cached(context, "the sub-ensemble decay")
    mask = cached.get("selection")
    try:
        outcome = write_decay_container(
            cached["run_path"],
            mask,
            int(n_bins),
            stream=_donor_stream(context),
            parameters={"tool": "extract_subensemble_decay"},
        )
    except Exception as error:  # noqa: BLE001 - the model should see why, not a traceback
        raise ToolError(f"the sub-ensemble decay failed: {error}") from error
    if outcome.get("dataset_index") is None:
        raise ToolError(
            "the decay was written to the container but could not be registered "
            "as a dataset for fitting"
        )
    cached["decay"] = outcome
    selection_note = f"{outcome['bursts']} selected bursts" if mask is not None else "all bursts"
    return {
        "ok": True,
        "photons": outcome["photons"],
        "n_bursts_used": outcome["bursts"],
        "selection": selection_note,
        "n_bins": outcome["bins"],
        "container": outcome["container"],
        "dataset_index": outcome["dataset_index"],
        "next": (
            "fit_distance_distribution on this dataset (index "
            f"{outcome['dataset_index']}) for the Gaussian distance "
            "distribution; a plain lifetime fit uses create_fit + run_fit."
        ),
    }


@registry.add(
    name="fit_distance_distribution",
    description=(
        "Fit a decay with the software's Gaussian distance-distribution FRET "
        "model (each component a Gaussian donor-acceptor distance against a "
        "fixed Förster radius R0 and donor-only lifetime) and report the "
        "fitted mean distances, widths, fractions and per-state efficiencies. "
        "The distribution width is fitted unless asked to hold it. R0, the "
        "donor-only lifetime and the number of components are the user's "
        "choices — when the request does not state them, ask (ask_user) "
        "instead of assuming, and report the values used next to the result."
    ),
    parameters={
        "type": "object",
        "properties": {
            "dataset": {
                "type": ["integer", "string"],
                "description": "The decay dataset to fit (index or name). Default: "
                "the sub-ensemble decay this session extracted last.",
            },
            "n_states": {
                "type": "integer",
                "description": "Number of Gaussian components, as the user specifies. Default 1.",
            },
            "forster_radius": {
                "type": "number",
                "description": "Förster radius R0 in Ångström, as the user specifies. Default 52.",
            },
            "donor_lifetime": {
                "type": "number",
                "description": "Donor-only lifetime τ_D0 in ns, as the user specifies. Default 4.0.",
            },
            "sigma": {
                "type": "number",
                "description": "Starting Gaussian width in Å. Default 5.",
            },
            "fit_sigma": {
                "type": "boolean",
                "description": "Fit the distribution width (default) or hold it at `sigma`. "
                "A held width biases the mean distance; say which mode you used.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def fit_distance_distribution(
    context: AgentContext,
    dataset: Any = None,
    n_states: int = 1,
    forster_radius: float = 52.0,
    donor_lifetime: float = 4.0,
    sigma: float = 5.0,
    fit_sigma: bool = True,
) -> dict[str, Any]:
    """Fit the Gaussian distance-distribution model to a decay dataset."""
    import chisurf as cs
    from chisurf.core.fluorescence.decay_fit_model import fit_fret_model

    if dataset is None:
        cached = context.extras.get(_CACHE_KEY) or {}
        dataset = (cached.get("decay") or {}).get("dataset_index")
        if dataset is None:
            raise ToolError(
                "no decay to fit — run extract_subensemble_decay first, or name "
                "a dataset (index or name)"
            )
    obj, index = context.resolve_dataset(dataset)
    x = np.asarray(getattr(obj, "x", None), dtype=float).ravel()
    y = np.asarray(getattr(obj, "y", None), dtype=float).ravel()
    if y.size < 8:
        raise ToolError(f"dataset {index} has {y.size} bins — too few to fit")
    bin_width = float(x[1] - x[0]) if x.size > 1 else 0.0
    if not bin_width > 0:
        raise ToolError(
            f"dataset {index} has no usable time axis; fit it as a plain decay "
            "with create_fit instead"
        )
    # The amplitude model is not convolved with the instrument response, so it
    # cannot describe the prompt — the fit window starts at the response's
    # peak (the pulse), the standard range for an un-convolved fit.
    start_bin = int(np.argmax(y))
    try:
        result = fit_fret_model(
            y,
            bin_width=bin_width,
            n_states=max(1, int(n_states)),
            donor_lifetime=float(donor_lifetime),
            forster_radius=float(forster_radius),
            sigma=float(sigma),
            fit_sigma=bool(fit_sigma),
            start_bin=start_bin,
        )
    except Exception as error:  # noqa: BLE001 - the model should see why
        raise ToolError(f"the distance-distribution fit failed: {error}") from error

    fit = result["fit"]
    name = f"{getattr(obj, 'name', 'decay')} — distance distribution"
    try:
        fit.name = name
    except Exception:  # noqa: BLE001 - naming is cosmetic
        pass
    cs.fits.append(fit)
    fit_index = len(cs.fits) - 1

    return {
        "ok": True,
        "dataset": index,
        "fit_index": fit_index,
        "chi2_reduced": _round(result["chi2_reduced"]),
        "distances_A": [_round(float(v)) for v in result["distances"]],
        "sigma_A": [_round(float(v)) for v in result["sigmas"]],
        "fractions": [_round(float(v), 4) for v in result["fractions"]],
        "efficiencies": [_round(float(v), 4) for v in result["efficiencies"]],
        "donor_only_fraction": _round(float(result["donor_only_fraction"]), 4),
        "forster_radius_A": _round(float(result["forster_radius"])),
        "donor_lifetime_ns": _round(float(result["donor_lifetime"])),
        "bin_width_ns": _round(bin_width),
        "fit_window_start_ns": _round(start_bin * bin_width),
        "width_mode": "fitted" if fit_sigma else f"held at {sigma:g} A",
        "stated_assumptions": (
            f"R0 = {forster_radius:g} A, donor-only lifetime = "
            f"{donor_lifetime:g} ns, {int(n_states)} Gaussian component(s), "
            f"width {'fitted' if fit_sigma else 'held at %g A' % sigma}"
        ),
        "next": (
            "report these parameters (with chi2_reduced and the assumptions) "
            "and plot the fit with plot_fit."
        ),
    }


@registry.add(
    name="open_in_ndxplorer",
    description=(
        "Open single-molecule burst data, ALEX/smFRET burst tables, a burst analysis "
        "folder, or a .pto container in NDXplorer (ndX). This launches the interactive "
        "multidimensional visualization tool showing E vs S (stoichiometry vs FRET), "
        "burst durations, photon counts, and 2D/1D projections for gating populations.\n"
        "Use whenever the user asks to 'open in ndx', 'open in ndxplorer', 'show bursts in ndx', "
        "or inspect ALEX/smFRET data interactively."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to a burst file (.csv, .bur, .pto) or directory containing burst data.",
            },
        },
        "required": ["path"],
    },
    safety=SAFETY_WRITE,
)
def open_in_ndxplorer(context: AgentContext, path: str) -> dict[str, Any]:
    """Open single-molecule burst data or a burst folder in NDXplorer."""
    resolved = context.resolve_path(str(path))
    if not resolved.exists():
        raise ToolError(
            f"no such file or directory: {resolved}. The {context.describe_working_directory()}"
        )

    from chisurf.core.plugin import handoff
    from chisurf.plugins.ndxplorer.gui.app import open_in_ndx

    opened_gui = False
    if handoff.available("ndxplorer", "open_path"):
        try:
            open_in_ndx(str(resolved))
            opened_gui = True
        except Exception:
            pass

    # Read the data source to verify and report statistics
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[4] / "modules" / "ndxplorer"
    if root.is_dir() and str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from ndxplorer.io.loading import read

    try:
        source = read(str(resolved))
    except Exception as exc:
        raise ToolError(f"failed to load burst data from {resolved.name}: {exc}") from exc

    if source is None or len(source) == 0:
        raise ToolError(f"no burst data found in {resolved.name}")

    if not opened_gui:
        try:
            open_in_ndx(str(resolved))
            opened_gui = True
        except Exception:
            pass

    cols = list(getattr(source, "parameter_names", []))
    n_bursts = len(source)

    return {
        "ok": True,
        "path": str(resolved),
        "tool": "ndxplorer",
        "opened_in_gui": opened_gui,
        "n_bursts": n_bursts,
        "columns": cols,
        "message": f"Opened {resolved.name} ({n_bursts} bursts) in NDXplorer (ndX).",
    }


@registry.add(
    name="process_alex_data",
    description=(
        "Process single-molecule ALEX (Alternating Laser Excitation / µsALEX / PIE) smFRET data.\n"
        "Opens all .sm (and TTTR) photon streams into the workspace as photon streams (kind='photons'), "
        "links existing burst analyses (*_apbs_alex.csv, *_alex.csv, .bur, .pto) under their respective "
        "parent photon streams following ChiSurf's burst-wise analysis provenance (result_of=photon_stream_uid), "
        "and launches NDXplorer (ndX) to interactively inspect and gate the burst populations (E vs S).\n"
        "Use whenever the user asks to 'process ALEX data', 'process alex data and open in ndx', "
        "or load single-molecule smFRET data folders."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to a directory containing ALEX .sm and burst files, or a specific file.",
            },
            "open_ndx": {
                "type": "boolean",
                "description": "Whether to open the burst data in NDXplorer after loading. Default true.",
            },
            "calibrate": {
                "type": "boolean",
                "description": "Whether to immediately perform accurate FRET calibration and display the 2D plot. Default false.",
            },
            "x": {
                "type": "string",
                "description": "Parameter name for x-axis when calibrated or plotted (default 'FRET efficiency').",
            },
            "y": {
                "type": "string",
                "description": "Parameter name for y-axis when calibrated or plotted (default 'Stoichiometry').",
            },
        },
        "required": ["path"],
    },
    safety=SAFETY_WRITE,
)
def process_alex_data(
    context: AgentContext,
    path: str,
    open_ndx: bool = True,
    calibrate: bool = False,
    x: str = "FRET efficiency",
    y: str = "Stoichiometry",
) -> dict[str, Any]:
    """Load ALEX photon streams (.sm) and burst runs with provenance, and open NDXplorer."""
    resolved = context.resolve_path(str(path))
    if not resolved.exists():
        raise ToolError(
            f"no such file or directory: {resolved}. The {context.describe_working_directory()}"
        )

    from chisurf.core.plugin.workspace_input import register_result

    target_dir = resolved if resolved.is_dir() else resolved.parent

    # 1. Discover photon streams (.sm, .ptu, .ht3, .spc, .pt3)
    photon_extensions = (".sm", ".ptu", ".ht3", ".spc", ".spc132", ".pt3")
    if resolved.is_file() and resolved.suffix.lower() in photon_extensions:
        photon_files = [resolved]
    else:
        photon_files = sorted(
            f
            for f in target_dir.iterdir()
            if f.is_file() and f.suffix.lower() in photon_extensions and not f.name.startswith(".")
        )

    # 2. Discover burst files (*_alex.csv, *_apbs*.csv, .bur, .pto)
    burst_extensions = (".csv", ".tsv", ".txt", ".bur", ".pto")
    if resolved.is_file() and (
        resolved.suffix.lower() in burst_extensions or resolved.suffix.lower() in (".csv", ".pto")
    ):
        burst_files = (
            [resolved]
            if (
                "_alex" in resolved.name.lower()
                or "_apbs" in resolved.name.lower()
                or resolved.suffix.lower() in (".bur", ".pto")
            )
            else []
        )
    else:
        burst_files = sorted(
            f
            for f in target_dir.iterdir()
            if f.is_file()
            and not f.name.startswith(".")
            and (
                "_alex" in f.name.lower()
                or "_apbs" in f.name.lower()
                or f.suffix.lower() in (".bur", ".pto")
            )
        )

    # Register photon streams
    # All .sm files in the directory define a SINGLE combined photon dataset
    folder_name = target_dir.name
    registered_photons: list[dict[str, Any]] = []
    parent_photon_uid = ""

    if photon_files:
        from chisurf.core.data import PhotonStreamDataset

        if resolved.is_dir() or len(photon_files) > 1:
            try:
                photon_ds = PhotonStreamDataset.from_address(
                    str(photon_files[0]),
                    name=folder_name,
                )
            except Exception:
                photon_ds = PhotonStreamDataset(
                    str(photon_files[0]),
                    name=folder_name,
                )
            photon_ds.meta_data["files"] = [str(f) for f in photon_files]
            photon_ds.meta_data["all_files"] = [str(f) for f in photon_files]
            ds = register_result(photon_ds, kind="photons")
            parent_photon_uid = str(getattr(ds, "unique_identifier", "") or "")
            registered_photons.append(
                {
                    "name": folder_name,
                    "uid": parent_photon_uid,
                    "path": str(target_dir),
                    "n_files": len(photon_files),
                    "files": [str(f) for f in photon_files],
                }
            )
        else:
            p_file = photon_files[0]
            try:
                ds = register_result(str(p_file), kind="photons")
            except Exception:
                from chisurf.core.data import LinkedDataset

                ds = register_result(
                    LinkedDataset(str(p_file), data_kind="photons"), kind="photons"
                )
            parent_photon_uid = str(getattr(ds, "unique_identifier", "") or "")
            registered_photons.append(
                {
                    "name": getattr(ds, "name", p_file.name),
                    "uid": parent_photon_uid,
                    "path": str(p_file),
                }
            )

    # Register burst tables with provenance (result_of = parent photon stream UID)
    # All burst files define a SINGLE combined burst dataset
    registered_bursts: list[dict[str, Any]] = []
    if burst_files:
        from chisurf.core.data import LinkedDataset

        if resolved.is_dir() or len(burst_files) > 1:
            burst_ds = LinkedDataset(
                str(burst_files[0]),
                data_kind="bursts",
                result_of=parent_photon_uid,
                name=folder_name,
            )
            burst_ds.meta_data["files"] = [str(f) for f in burst_files]
            burst_ds.meta_data["all_files"] = [str(f) for f in burst_files]
            burst_ds.meta_data["excitation_mode"] = "alex"
            burst_ds.meta_data["experiment"] = "ALEX"
            burst_ds.meta_data["provenance"] = {
                "excitation_mode": "alex",
                "experiment": "ALEX",
                "sources": [{"kind": "alex_photon_stream", "name": f.name} for f in photon_files],
            }
            ds = register_result(burst_ds, kind="bursts", result_of=parent_photon_uid)
            registered_bursts.append(
                {
                    "name": folder_name,
                    "uid": str(getattr(ds, "unique_identifier", "") or ""),
                    "result_of": parent_photon_uid,
                    "path": str(target_dir),
                    "n_files": len(burst_files),
                    "files": [str(f) for f in burst_files],
                }
            )
        else:
            b_file = burst_files[0]
            ds = register_result(str(b_file), kind="bursts", result_of=parent_photon_uid)
            registered_bursts.append(
                {
                    "name": getattr(ds, "name", b_file.name),
                    "uid": str(getattr(ds, "unique_identifier", "") or ""),
                    "result_of": parent_photon_uid,
                    "path": str(b_file),
                }
            )

    # Open NDXplorer if requested
    ndx_result = None
    ndx_target = str(
        resolved if resolved.is_dir() else (burst_files[0] if burst_files else resolved)
    )
    if open_ndx:
        try:
            ndx_result = open_in_ndxplorer(context, ndx_target)
        except Exception as exc:
            logger.warning("could not open in NDXplorer: %s", exc)

    # Cache loaded bursts in context.extras for inspect_bursts and select_species
    try:
        import sys
        from pathlib import Path

        root = Path(__file__).resolve().parents[4] / "modules" / "ndxplorer"
        if root.is_dir() and str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from ndxplorer.io.loading import read

        cached_source = read(ndx_target)
        if cached_source is not None and len(cached_source) > 0:
            cached_cols = {
                c_name: np.asarray(
                    cached_source.column_values(c_name)
                    if hasattr(cached_source, "column_values")
                    else cached_source.get_column(c_name),
                    dtype=float,
                )
                for c_name in getattr(cached_source, "parameter_names", [])
            }

            class _BurstTableWrapper:
                def __init__(self, cols_dict):
                    self._cols = cols_dict
                    self.n = len(next(iter(cols_dict.values()))) if cols_dict else 0
                    self.E = cols_dict.get(
                        "Proximity ratio",
                        cols_dict.get("Epr", cols_dict.get("E", cols_dict.get("FRET efficiency"))),
                    )
                    self.S = cols_dict.get(
                        "Stoichiometry", cols_dict.get("Sraw", cols_dict.get("S"))
                    )

                def columns(self):
                    return self._cols

            context.extras[_CACHE_KEY] = {
                "path": str(resolved),
                "experiment": "ALEX",
                "bursts": _BurstTableWrapper(cached_cols),
                "corrected": None,
                "columns": cached_cols,
                "run_path": str(resolved),
                "selection": None,
                "settings": {},
            }
    except Exception as exc:
        logger.debug("could not cache alex burst data for inspect_bursts: %s", exc)

    # Sync GUI host if available
    host = context.extras.get("gui")
    if host is not None and hasattr(host, "sync"):
        try:
            host.sync()
        except Exception:
            pass

    calib_result = None
    if calibrate:
        try:
            calib_result = calibrate_accurate_fret(
                context,
                path=str(resolved),
                x=x,
                y=y,
                open_ndx=False,
            )
        except Exception as exc:
            logger.warning("automatic accurate FRET calibration failed: %s", exc)

    n_bursts = ndx_result.get("n_bursts", 0) if ndx_result else 0
    msg = (
        f"Loaded single combined photon dataset '{folder_name}' ({len(photon_files)} .sm files) and "
        f"single combined burst dataset '{folder_name}' ({len(burst_files)} burst runs) "
        f"with parent-child provenance. "
    )
    if ndx_result:
        msg += f"Opened in NDXplorer ({n_bursts} bursts)."
    if calib_result and calib_result.get("ok"):
        msg += f" Calibrated accurate FRET: gamma={calib_result['factors'].get('gamma', 1.0):.4f}, plot={x} vs {y}."

    res = {
        "ok": True,
        "path": str(resolved),
        "directory": str(target_dir),
        "n_photon_streams": len(registered_photons),
        "n_burst_runs": len(registered_bursts),
        "photons": registered_photons,
        "bursts": registered_bursts,
        "ndxplorer": ndx_result,
        "message": msg,
    }
    if calib_result:
        res["calibration"] = calib_result
    return res


@registry.add(
    name="calibrate_accurate_fret",
    description=(
        "Perform an accurate FRET calibration on single-molecule burst data (ALEX, PIE, smFRET).\n"
        "Automatically determines correction factors with bootstrap uncertainties:\n"
        "  - alpha: donor spectral crosstalk / leakage into acceptor channel\n"
        "  - delta: direct acceptor excitation by donor excitation laser\n"
        "  - gamma: detection efficiency and fluorescence quantum yield ratio (g_A * Phi_A) / (g_D * Phi_D)\n"
        "  - beta: excitation efficiency ratio\n"
        "Pushes calibrated factors into NDXplorer (ndX), updates constants and derived equations, "
        "and sets the 2D histogram plot (e.g. 'FRET efficiency' vs 'Stoichiometry').\n"
        "Use whenever the user asks for 'accurate fret calibration', 'calibrate fret', "
        "or wants to display the calibrated FRET efficiency vs Stoichiometry 2D plot."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to burst data directory or file. If omitted, uses the active NDXplorer window or session data.",
            },
            "donor_lifetime": {
                "type": "number",
                "description": "Unquenched donor lifetime tau_D(0) in ns (default 4.0 ns).",
            },
            "forster_radius": {
                "type": "number",
                "description": "Förster distance R0 in Angstroms (default 52.0 A).",
            },
            "x": {
                "type": "string",
                "description": "Parameter name for the x-axis in NDXplorer (default 'FRET efficiency').",
            },
            "y": {
                "type": "string",
                "description": "Parameter name for the y-axis in NDXplorer (default 'Stoichiometry').",
            },
            "open_ndx": {
                "type": "boolean",
                "description": "Ensure NDXplorer is open and displaying the calibrated plot. Default true.",
            },
        },
    },
    safety=SAFETY_WRITE,
)
def calibrate_accurate_fret(
    context: AgentContext,
    path: str | None = None,
    donor_lifetime: float = 4.0,
    forster_radius: float = 52.0,
    x: str = "FRET efficiency",
    y: str = "Stoichiometry",
    open_ndx: bool = True,
) -> dict[str, Any]:
    """Calibrate accurate FRET factors (gamma, alpha, delta, beta) and update NDXplorer."""
    from chisurf.plugins.ndxplorer.calibration_bridge import (
        find_ndx_windows,
        optimize_calibration_from_ndx,
    )
    from chisurf.plugins.ndxplorer.gui.app import ChiSurfNdxSource, open_in_ndx

    resolved = None
    if path:
        resolved = context.resolve_path(str(path))
    elif _CACHE_KEY in context.extras and context.extras[_CACHE_KEY].get("path"):
        resolved = context.resolve_path(str(context.extras[_CACHE_KEY]["path"]))

    windows = find_ndx_windows()
    bridge = windows[-1] if windows else None

    if resolved is None:
        if bridge is not None:
            model = getattr(getattr(bridge, "app", None), "model", None)
            bridge_path = getattr(model, "path", None) or getattr(model, "working_path", None)
            if bridge_path:
                try:
                    p = context.resolve_path(str(bridge_path))
                    if p.exists():
                        resolved = p
                except Exception:
                    pass
            if resolved is None:
                ds = getattr(bridge, "data_source", None)
                if ds is not None:
                    paths = getattr(ds, "source_paths", ()) or ()
                    for sp in paths:
                        try:
                            p = context.resolve_path(str(sp))
                            if p.exists():
                                resolved = p
                                break
                        except Exception:
                            pass
                    if resolved is None:
                        prov = getattr(ds, "provenance", None) or {}
                        c_path = prov.get("container_path")
                        if c_path:
                            try:
                                p = context.resolve_path(str(c_path))
                                if p.exists():
                                    resolved = p
                            except Exception:
                                pass
        if resolved is None and hasattr(context, "datasets") and context.datasets:
            for d in reversed(context.datasets):
                d_path = (
                    getattr(d, "path", None)
                    or getattr(d, "address", None)
                    or getattr(d, "filename", None)
                )
                if d_path:
                    try:
                        p = context.resolve_path(str(d_path))
                        if p.exists():
                            resolved = p
                            break
                    except Exception:
                        pass

    if bridge is None and resolved is not None and open_ndx:
        try:
            app = open_in_ndx(str(resolved))
            if hasattr(app, "calibration_bridge"):
                bridge = app.calibration_bridge
            elif hasattr(app, "_chisurf_native_source"):
                bridge = app._chisurf_native_source
            else:
                bridge = ChiSurfNdxSource(app)
        except Exception as exc:
            logger.warning("could not open ndX window for calibration: %s", exc)

    if bridge is not None:
        calib_res = optimize_calibration_from_ndx(
            bridge,
            donor_lifetime=donor_lifetime,
            forster_radius=forster_radius,
            recompute=True,
        )
        if not calib_res.get("ok"):
            if resolved is not None:
                logger.info(
                    "ndX in-window calibration failed (%s); falling back to direct file calibration",
                    calib_res.get("error"),
                )
                bridge = None
            else:
                raise ToolError(
                    f"accurate FRET calibration failed: {calib_res.get('error', 'unknown error')}"
                )

        if bridge is not None:
            factors = calib_res.get("factors") or {}
            uncertainties = calib_res.get("uncertainties") or {}
            populations = calib_res.get("populations") or []
            report = calib_res.get("report") or ""

            app = getattr(bridge, "app", None)
            x_set = False
            y_set = False
            if app is not None and hasattr(app, "model"):
                try:
                    app.model.set_parameter("x", x)
                    app.model.set_parameter("y", y)
                    app.model.auto_range("x")
                    app.model.auto_range("y")
                    app.model.invalidate()
                    if hasattr(app, "request_frame"):
                        app.request_frame()
                    x_set = True
                    y_set = True
                except Exception as exc:
                    logger.warning("could not set axes on ndx app: %s", exc)

            data_source = getattr(bridge, "data_source", None)
            if data_source is not None:
                try:
                    cols = {
                        name: np.asarray(
                            data_source.column_values(name)
                            if hasattr(data_source, "column_values")
                            else data_source.get_column(name),
                            dtype=float,
                        )
                        for name in getattr(data_source, "parameter_names", [])
                    }

                    class _CalibratedWrapper:
                        def __init__(self, c):
                            self._c = c
                            self.n = len(next(iter(c.values()))) if c else 0
                            self.E = c.get(
                                x, c.get("FRET efficiency", c.get("Proximity ratio", c.get("Epr")))
                            )
                            self.S = c.get(y, c.get("Stoichiometry", c.get("Sraw")))

                        def columns(self):
                            return self._c

                    context.extras[_CACHE_KEY] = {
                        "path": str(resolved or str(getattr(bridge, "path", "ndx"))),
                        "experiment": "ALEX",
                        "bursts": _CalibratedWrapper(cols),
                        "corrected": {
                            "E": cols.get(x, cols.get("FRET efficiency")),
                            "S": cols.get(y, cols.get("Stoichiometry")),
                        },
                        "columns": cols,
                        "run_path": str(resolved or "ndx"),
                        "selection": None,
                        "settings": {"factors": factors},
                    }
                except Exception as exc:
                    logger.debug("could not update cache after calibration: %s", exc)

            host = context.extras.get("gui")
            if host is not None and hasattr(host, "sync"):
                try:
                    host.sync()
                except Exception:
                    pass

            n_bursts = len(data_source) if data_source is not None else 0
            msg = (
                f"Accurate FRET calibration completed on {n_bursts} bursts.\n"
                f"Factors: gamma = {factors.get('gamma', 1.0):.4f} ± {uncertainties.get('gamma', 0.0):.4f}, "
                f"alpha = {factors.get('alpha', 0.0):.4f} ± {uncertainties.get('alpha', 0.0):.4f}, "
                f"delta = {factors.get('delta', 0.0):.4f} ± {uncertainties.get('delta', 0.0):.4f}, "
                f"beta = {factors.get('beta', 1.0):.4f} ± {uncertainties.get('beta', 0.0):.4f}.\n"
                f"Found {len(populations)} population(s).\n"
                f"NDXplorer 2D histogram plot configured: {x} vs {y}."
            )

            return {
                "ok": True,
                "factors": {k: _round(float(v), 4) for k, v in factors.items()},
                "uncertainties": {
                    k: _round(float(v), 4)
                    for k, v in uncertainties.items()
                    if v is not None and np.isfinite(v)
                },
                "populations": populations,
                "n_bursts": n_bursts,
                "x_axis": x,
                "y_axis": y,
                "axes_updated": x_set and y_set,
                "report": report,
                "message": msg,
            }

    if resolved is None:
        raise ToolError("no open NDXplorer window and no burst path specified for calibration")

    import sys
    from pathlib import Path

    from chisurf.plugins.burst.accurate_fret.core import calibrate as accurate_calibrate
    from chisurf.plugins.burst.accurate_fret.core import guess_columns

    root = Path(__file__).resolve().parents[4] / "modules" / "ndxplorer"
    if root.is_dir() and str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from ndxplorer.io.loading import read

    target_source = read(str(resolved))
    if target_source is None or len(target_source) == 0:
        raise ToolError(f"no burst data found at {resolved}")

    cols = {
        name: np.asarray(
            target_source.column_values(name)
            if hasattr(target_source, "column_values")
            else target_source.get_column(name),
            dtype=float,
        )
        for name in getattr(target_source, "parameter_names", [])
    }
    mapping = guess_columns(list(cols.keys()))
    i_dd = cols.get(mapping.get("i_dd"))
    i_da = cols.get(mapping.get("i_da"))
    i_aa = cols.get(mapping.get("i_aa"))
    tau_f = cols.get(mapping.get("tau_f"))

    if i_dd is None or i_da is None:
        raise ToolError(
            f"could not identify donor and acceptor channels from columns: {list(cols.keys())}"
        )

    cal_result = accurate_calibrate(
        i_dd,
        i_da,
        i_aa=i_aa,
        tau_f=tau_f,
        donor_lifetime=donor_lifetime,
        forster_radius=forster_radius,
    )
    factors = cal_result.factors
    uncertainties = cal_result.calibration.uncertainties
    populations = cal_result.calibration.populations
    report = cal_result.calibration.report()

    # If ndX is open, push calibration and configure axes
    windows = find_ndx_windows()
    if windows:
        w_bridge = windows[-1]
        try:
            from chisurf.plugins.ndxplorer.calibration_bridge import push_calibration_to_ndx

            push_calibration_to_ndx(w_bridge, cal_result.calibration)
            w_app = getattr(w_bridge, "app", None)
            if w_app is not None and hasattr(w_app, "model"):
                w_app.model.set_parameter("x", x)
                w_app.model.set_parameter("y", y)
                w_app.model.auto_range("x")
                w_app.model.auto_range("y")
                w_app.model.invalidate()
                if hasattr(w_app, "request_frame"):
                    w_app.request_frame()
        except Exception as exc:
            logger.debug("could not push direct calibration to ndx: %s", exc)

    return {
        "ok": True,
        "factors": {k: _round(float(v), 4) for k, v in factors.items()},
        "uncertainties": {
            k: _round(float(v), 4)
            for k, v in uncertainties.items()
            if v is not None and np.isfinite(v)
        },
        "populations": populations,
        "n_bursts": len(target_source),
        "report": report,
        "message": (
            f"Accurate FRET calibration completed on {len(target_source)} bursts.\n"
            f"gamma = {factors.get('gamma', 1.0):.4f}, alpha = {factors.get('alpha', 0.0):.4f}, "
            f"delta = {factors.get('delta', 0.0):.4f}, beta = {factors.get('beta', 1.0):.4f}."
        ),
    }


@registry.add(
    name="set_ndxplorer_plot",
    description=(
        "Configure the 2D or 1D histogram plot in the active NDXplorer window.\n"
        "Sets the active parameters plotted on the x and y axes (e.g. 'FRET efficiency' vs 'Stoichiometry', "
        "or 'Epr' vs 'Sraw', or duration vs count rate) and refreshes the display."
    ),
    parameters={
        "type": "object",
        "properties": {
            "x": {
                "type": "string",
                "description": "Parameter name for the x-axis (e.g. 'FRET efficiency', 'Epr', 'Duration (ms)').",
            },
            "y": {
                "type": "string",
                "description": "Parameter name for the y-axis (e.g. 'Stoichiometry', 'Sraw', 'Number of Photons').",
            },
            "z": {
                "type": "string",
                "description": "Optional parameter name for the z-axis / gate.",
            },
        },
        "required": ["x", "y"],
    },
    safety=SAFETY_WRITE,
)
def set_ndxplorer_plot(
    context: AgentContext,
    x: str,
    y: str,
    z: str | None = None,
) -> dict[str, Any]:
    """Set the x, y (and optional z) parameters of the active NDXplorer plot."""
    from chisurf.plugins.ndxplorer.calibration_bridge import find_ndx_windows

    windows = find_ndx_windows()
    if not windows:
        raise ToolError(
            "no active NDXplorer window found. Run process_alex_data or open_in_ndxplorer first."
        )

    bridge = windows[-1]
    app = getattr(bridge, "app", None)
    if app is None or not hasattr(app, "model"):
        raise ToolError("active NDXplorer window has no accessible view model")

    app.model.set_parameter("x", str(x))
    app.model.set_parameter("y", str(y))
    if z:
        app.model.set_parameter("z", str(z))
    app.model.auto_range("x")
    app.model.auto_range("y")
    app.model.invalidate()
    if hasattr(app, "request_frame"):
        app.request_frame()

    return {
        "ok": True,
        "x": str(x),
        "y": str(y),
        "z": str(z) if z else None,
        "message": f"Updated NDXplorer plot axes to {x} (x) vs {y} (y).",
    }
