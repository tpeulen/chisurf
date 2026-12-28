"""Transport-agnostic FRET-docking operations.

This is the single seam the CLI, in-process RPC services, and FastAPI router
call. Each function accepts plain JSON-compatible parameters (or the
dataclasses in :mod:`.models`) and returns a JSON-safe dict, delegating the
IMP work to :mod:`...core.imp_engine`.
"""

from __future__ import annotations

import math

from ..core import imp_engine
from .models import (
    DockRequest,
    ErrorRequest,
    OperationResult,
    RefineRequest,
    ScoreRequest,
    ScreenRequest,
)
from .project import load_docking_project


def backend_info() -> dict:
    """Return availability of the IMP/IMP.bff backend."""
    return OperationResult(
        status="ok",
        operation="backend_info",
        data={"has_imp_bff": True},  # IMP is a mandatory dependency
    ).to_dict()


def _as(req_cls, req: dict | object):
    """Coerce a dict into the given request dataclass (pass dataclasses through)."""
    if isinstance(req, dict):
        return req_cls(**req)
    return req


def dock(req: DockRequest | dict, stop_check=None) -> dict:
    """Run FRET-restrained rigid-body docking (minimisation or Monte-Carlo).

    ``stop_check`` is an optional zero-arg callable polled during minimisation;
    when it returns True the run aborts and the partially-docked pose is returned.
    """
    r = _as(DockRequest, req)
    params = imp_engine.DockingParameters(
        n_frames=r.n_frames,
        mc_steps=r.mc_steps,
        mc_temperature=r.mc_temperature,
        max_translation=r.max_translation,
        max_rotation=r.max_rotation,
        simulated_annealing=r.simulated_annealing,
        n_best=r.n_best,
        ev_weight=r.ev_weight,
        shuffle_max_translation=r.shuffle_max_translation,
        sigma_da=r.sigma_da,
        score_set=r.score_set,
        fixed_body=r.fixed_body,
        refine_av_cycles=r.refine_av_cycles,
        save_distributions=r.save_distributions,
        av_backend=r.av_backend,
        save_trajectory=r.save_trajectory,
    )
    if r.method == "minimize":
        # A single minimisation is a deterministic, local refinement of the input
        # pose — don't shuffle it into a random (often worse) basin. Independent
        # random starts belong to repeated docking (estimate_errors).
        params.shuffle_max_translation = 0.0
        res = imp_engine.dock_minimize(
            r.pdb_paths,
            r.fps_json,
            r.output_dir,
            params,
            stop_check=stop_check,
            initial_poses=r.initial_poses,
        )
    else:
        res = imp_engine.dock(
            r.pdb_paths, r.fps_json, r.output_dir, params, initial_poses=r.initial_poses
        )
    return OperationResult(status="ok", operation="dock", data=res.to_dict()).to_dict()


def dock_project(project_path: str, overrides: dict | None = None) -> dict:
    """Load a docking project file and run its ``dock`` operation.

    Parameters
    ----------
    project_path : str
        Path to a ``*.json`` written by :func:`...api.project.save_docking_project`.
    overrides : dict, optional
        Request keys (e.g. ``output_dir``, ``n_frames``) that take precedence
        over the project's stored values — handy for a quick CLI smoke run.
        Pass ``{"continue_from_poses": False}`` to ignore any saved poses and
        start a fresh run.

    Returns
    -------
    dict
        The same envelope as :func:`dock`.
    """
    proj = load_docking_project(project_path)
    req = proj.to_dock_request()
    if overrides:
        overrides = dict(overrides)
        # A project with saved poses auto-continues; opt out with the flag.
        if overrides.pop("continue_from_poses", True) is False:
            req.pop("initial_poses", None)
        req.update({k: v for k, v in overrides.items() if v is not None})
    return dock(req)


def refine(req: RefineRequest | dict) -> dict:
    """Locally refine a pose with conjugate gradients."""
    r = _as(RefineRequest, req)
    res = imp_engine.refine(
        r.pdb_paths,
        r.fps_json,
        r.output_dir,
        score_set=r.score_set,
        steps=r.steps,
        ev_weight=r.ev_weight,
    )
    return OperationResult(status="ok", operation="refine", data=res.to_dict()).to_dict()


def score(req: ScoreRequest | dict) -> dict:
    """Score a single structure against the FRET restraints."""
    r = _as(ScoreRequest, req)
    res = imp_engine.score(
        r.pdb_paths,
        r.fps_json,
        score_set=r.score_set,
        output_csv=r.output_csv,
        mean_position_restraint=r.mean_position_restraint,
        sigma_da=r.sigma_da,
    )
    return OperationResult(status="ok", operation="score", data=res.to_dict()).to_dict()


def screen(req: ScreenRequest | dict) -> dict:
    """Score and rank a structure library; the structures without a score are named apart."""
    r = _as(ScreenRequest, req)
    rows = imp_engine.screen(
        r.pdb_inputs,
        r.fps_json,
        score_set=r.score_set,
        output_csv=r.output_csv,
    )
    ranked = [{"pdb": row.pop("path"), **row} for row in rows]
    failed = [row["pdb"] for row in ranked if not math.isfinite(row["score"])]
    ranked = [row for row in ranked if math.isfinite(row["score"])]
    message = f"ranked {len(ranked)} structures"
    if failed:
        message += f", {len(failed)} could not be scored (first: {failed[0]})"
    return OperationResult(
        status="ok" if ranked else "error",
        operation="screen",
        data={"ranked": ranked, "failed": failed, "output_csv": r.output_csv},
        message=message,
    ).to_dict()


def estimate_errors(req: ErrorRequest | dict, stop_check=None) -> dict:
    """Repeat docking from random starts and report the score spread."""
    r = _as(ErrorRequest, req)
    params = imp_engine.DockingParameters(
        n_frames=r.n_frames,
        mc_steps=r.mc_steps,
        n_best=r.n_best,
        fixed_body=r.fixed_body,
        sigma_da=r.sigma_da,
        simulated_annealing=r.simulated_annealing,
        score_set=r.score_set,
        refine_av_cycles=r.refine_av_cycles,
        ev_weight=r.ev_weight,
        save_distributions=r.save_distributions,
        av_backend=r.av_backend,
        save_trajectory=r.save_trajectory,
    )
    data = imp_engine.estimate_errors(
        r.pdb_paths,
        r.fps_json,
        r.output_dir,
        n_trials=r.n_trials,
        params=params,
        minimize=(r.method != "mc"),
        n_workers=r.n_workers,
        stop_check=stop_check,
    )
    return OperationResult(status="ok", operation="estimate_errors", data=data).to_dict()


__all__ = [
    "backend_info",
    "dock",
    "dock_project",
    "refine",
    "score",
    "screen",
    "estimate_errors",
]
