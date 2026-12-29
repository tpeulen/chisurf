"""FastAPI router for FRET modeling actions."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core import evaluate, io, pair_selection, results, screening

router = APIRouter(prefix="/fret", tags=["fret"])


class InfoRequest(BaseModel):
    """Request model for retrieving info from an fps.json file."""

    fps_path: str


class InfoResponse(BaseModel):
    """Response model for fps.json summary."""

    positions_count: int
    distances_count: int
    positions: list[dict[str, Any]]
    distances: list[dict[str, Any]]


class ScreenRequest(BaseModel):
    """Request model for screening structure library."""

    fps_path: str
    pdb_dir: str
    output_csv: str
    n_threads: int = 4


class EvaluateRequest(BaseModel):
    """Request model for running structure evaluation."""

    fps_path: str
    input_type: str = Field(
        ..., description="One of 'Single PDB File', 'PDB Directory', 'MDTraj Trajectory'"
    )
    input_path: str
    traj_path: str | None = None
    output_csv: str


class PairSelectRequest(BaseModel):
    """Request model for running informative pair selection."""

    fps_path: str
    pdb_dir: str
    output_report: str
    max_pairs: int = 3
    #: In the measure's units; None: 0.05 for E, 2 A for distances.
    err: float | None = None
    #: IMP.bff's design_probe_network -- "network" (default), "olga" or "sites".
    method: str = "network"
    measure: str = "E"
    options: dict[str, Any] = {}
    output_plan: str = ""


@router.post("/info", response_model=InfoResponse)
def get_info(req: InfoRequest) -> InfoResponse:
    """Parse and return a summary of an fps.json file.

    Parameters
    ----------
    req : InfoRequest

    Returns
    -------
    InfoResponse
    """
    if not os.path.exists(req.fps_path):
        raise HTTPException(status_code=404, detail=f"File not found: {req.fps_path}")
    try:
        positions, distances, score_sets, extra = io.read_fps_json(req.fps_path)
        from chisurf.core.structure.av import av_defaults

        defaults = av_defaults()
        from chisurf.core.support.insertion_code import site_insertion_code

        pos_list = []
        for name, d in sorted(positions.items()):
            entry = {
                "name": name,
                "chain": d.get("chain_identifier", ""),
                "residue": d.get("residue_seq_number", 0),
                "atom": d.get("atom_name", "CA"),
                "linker_length": d.get("linker_length", defaults["linker_length"]),
                "radius": d.get("radius1", defaults["radius1"]),
            }
            # 52A: the code rides along only where a site has one
            if site_insertion_code(d):
                entry["insertion_code"] = site_insertion_code(d)
            pos_list.append(entry)
        dist_list = []
        for name, d in sorted(distances.items()):
            dist_list.append(
                {
                    "name": name,
                    "position1": d.get("position1_name"),
                    "position2": d.get("position2_name"),
                    "distance": d.get("distance", 0.0),
                    "error_neg": d.get("error_neg", 5.0),
                    "error_pos": d.get("error_pos", 5.0),
                    "type": d.get("distance_type", "RDAMean"),
                }
            )
        return InfoResponse(
            positions_count=len(positions),
            distances_count=len(distances),
            positions=pos_list,
            distances=dist_list,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/screen")
def run_screen(req: ScreenRequest) -> dict[str, Any]:
    """Screen a structure library directory.

    Parameters
    ----------
    req : ScreenRequest

    Returns
    -------
    dict
    """
    if not os.path.exists(req.pdb_dir):
        raise HTTPException(status_code=404, detail=f"PDB directory not found: {req.pdb_dir}")
    if not os.path.exists(req.fps_path):
        raise HTTPException(status_code=404, detail=f"labeling.fps.json not found: {req.fps_path}")

    try:
        positions, distances, _score_sets, _extra = io.read_fps_json(req.fps_path)
        scr_results = screening.screen_structure_library(
            req.pdb_dir,
            positions,
            distances,
            n_threads=req.n_threads,
        )

        # Save screening CSV
        results.write_screening_results_csv(scr_results, req.output_csv)

        return {
            "status": "success",
            "structures_screened": len(scr_results),
            "output_csv": req.output_csv,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evaluate")
def run_eval(req: EvaluateRequest) -> dict[str, Any]:
    """Run OLGA-style structure evaluations.

    Parameters
    ----------
    req : EvaluateRequest

    Returns
    -------
    dict
    """
    if not os.path.exists(req.input_path):
        raise HTTPException(status_code=404, detail=f"Input path not found: {req.input_path}")
    if not os.path.exists(req.fps_path):
        raise HTTPException(status_code=404, detail=f"labeling.fps.json not found: {req.fps_path}")

    try:
        positions, distances, _, _ = io.read_fps_json(req.fps_path)
        evaluators = io.read_evaluators_json(req.fps_path)
        if not evaluators:
            # Fallback: construct DistanceEvaluators from distances
            from ..evaluators import DistanceEvaluator

            evaluators = [
                DistanceEvaluator(
                    name,
                    d["position1_name"],
                    d["position2_name"],
                    distance_type=d.get("distance_type", "RDAMean"),
                )
                for name, d in distances.items()
            ]

        if req.input_type == "Single PDB File":
            res = evaluate.evaluate_structure(req.input_path, positions, evaluators)
            storage = evaluate.EvaluationStorage()
            storage.add_frame(os.path.basename(req.input_path), res)
            storage.to_csv(req.output_csv)
            count = 1
        elif req.input_type == "PDB Directory":
            storage = evaluate.evaluate_directory(req.input_path, positions, evaluators)
            storage.to_csv(req.output_csv)
            count = len(storage.filenames)  # (``frames`` does not exist: this raised)
        elif req.input_type == "MDTraj Trajectory":
            if not req.traj_path:
                raise HTTPException(
                    status_code=400,
                    detail="traj_path is required for MDTraj Trajectory evaluation.",
                )
            if not os.path.exists(req.traj_path):
                raise HTTPException(
                    status_code=404, detail=f"Trajectory file not found: {req.traj_path}"
                )
            storage = evaluate.evaluate_trajectory(
                req.input_path, req.traj_path, positions, evaluators
            )
            storage.to_csv(req.output_csv)
            count = len(storage.filenames)
        else:
            raise HTTPException(status_code=400, detail=f"Invalid input_type: {req.input_type}")

        return {"status": "success", "evaluations_run": count, "output_csv": req.output_csv}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/select-pairs")
def run_pair_select(req: PairSelectRequest) -> dict[str, Any]:
    """Run informative pair selection.

    Parameters
    ----------
    req : PairSelectRequest

    Returns
    -------
    dict
    """
    if not os.path.exists(req.pdb_dir):
        raise HTTPException(status_code=404, detail=f"PDB directory not found: {req.pdb_dir}")
    if not os.path.exists(req.fps_path):
        raise HTTPException(status_code=404, detail=f"labeling.fps.json not found: {req.fps_path}")

    try:
        options = {"method": req.method, "measure": req.measure, "max_pairs": req.max_pairs}
        if req.err is not None:
            options["error"] = req.err
        options.update(req.options)
        names, decay, initial, design = pair_selection.design_from_pdb_dir(
            req.fps_path, req.pdb_dir, options
        )
        sites = [design.get_position_names()[s] for s in design.get_selected_sites()]
        pair_selection.write_pair_selection_report(
            sites if req.method == "sites" else names, decay, initial, req.output_report
        )
        if req.output_plan:
            with open(req.output_plan, "w", encoding="utf-8") as fh:
                fh.write(design.get_fps_json())
        return {
            "status": "success",
            "method": req.method,
            "selected_pairs": names,
            "selected_sites": sites,
            "expected_rmsd": [float(v) for v in decay],
            "initial_rmsd": initial,
            "term_names": list(design.get_term_names()),
            "notes": list(design.get_notes()),
            "output_report": req.output_report,
            "output_plan": req.output_plan,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


from fastapi import FastAPI

app = FastAPI(title="FRET Modeling API")
app.include_router(router)
