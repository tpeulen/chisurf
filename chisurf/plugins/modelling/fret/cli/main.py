"""Click CLI for FRET modeling."""

from __future__ import annotations

import json
import os
import sys

import click

from ..core import av, evaluate, io, pair_selection, results, screening
from ..core.olga_greedy import select_informative_pairs


def _parse_pdb_paths(pdb_arg: str) -> list[str]:
    if not pdb_arg:
        return []
    if isinstance(pdb_arg, str):
        if "," in pdb_arg:
            return [p.strip() for p in pdb_arg.split(",")]
        return [pdb_arg]
    return list(pdb_arg)


@click.group()
def main():
    """FRET Modeling CLI: Docking, Screening, and Error Analysis."""
    pass


@main.command("info-backends")
def info_backends():
    """Print information about available and active AV backends."""
    try:
        import LabelLib as _ll

        ll_ver = "unknown"
        if hasattr(_ll, "__version__"):
            ll_ver = _ll.__version__
        elif hasattr(_ll, "version"):
            ll_ver = _ll.version
        ll_avail = f"AVAILABLE  (version: {ll_ver})"
    except ImportError:
        ll_avail = "not available"
    imp_avail = "AVAILABLE"  # IMP is a mandatory dependency

    click.echo("AV backends:")
    click.echo(f"  LabelLib : {ll_avail}")
    click.echo(f"  IMP.bff  : {imp_avail}")
    click.echo(f"\nActive backend: {av._active_backend_name()}")


@main.command("convert-fps")
@click.option("--lps", required=True, help="FPS/C# labelling positions .txt (LPs).")
@click.option("--pdb", required=True, help="PDB file(s), comma-separated (for residue resolution).")
@click.option("--out", "output", required=True, help="Output fps.json path.")
def convert_fps(lps: str, pdb: str, output: str):
    """Convert legacy FPS / C# LPs+Distances .txt files to a standard fps.json."""
    positions, distances, score_sets, extra = io.read_fps_json(lps, pdb_paths=_parse_pdb_paths(pdb))
    io.write_fps_json(output, positions, distances, score_sets or None, extra or None)
    click.echo(f"Wrote {output}: {len(positions)} positions, {len(distances)} distances")


@main.command("info")
@click.option("--fps", required=True, help="Path to labeling.fps.json file.")
def info(fps: str):
    """Print a summary of positions and distances in an fps.json."""
    if not os.path.exists(fps):
        click.echo(f"Error: file not found: {fps}", err=True)
        sys.exit(1)

    positions, distances, score_sets, extra = io.read_fps_json(fps)
    from chisurf.core.structure.av import av_defaults
    from chisurf.core.structure.insertion_code import residue_label, site_residue

    defaults = av_defaults()
    click.echo(f"Positions: {len(positions)}")
    for pname, pdef in sorted(positions.items()):
        click.echo(
            f"  {pname}: chain={pdef.get('chain_identifier', '')} "
            f"res={residue_label(*site_residue(pdef))} "
            f"atom={pdef.get('atom_name', 'CA')} "
            f"L={pdef.get('linker_length', defaults['linker_length'])} "
            f"R={pdef.get('radius1', defaults['radius1'])}"
        )
    click.echo(f"\nDistances: {len(distances)}")
    for dname, ddef in sorted(distances.items()):
        click.echo(
            f"  {dname}: {ddef.get('position1_name')} - {ddef.get('position2_name')}  "
            f"d={ddef.get('distance', 0):.1f} "
            f"err=[{ddef.get('error_neg', 5):.1f},{ddef.get('error_pos', 5):.1f}] "
            f"type={ddef.get('distance_type', 'RDAMean')}"
        )
    if score_sets:
        click.echo(f"\nScore sets: {list(score_sets.keys())}")


@main.command("screen")
@click.option("--fps", required=True, help="Path to labeling.fps.json.")
@click.option("--pdb-dir", required=True, help="Directory containing structures to screen.")
@click.option("--output", required=True, help="Output CSV file path.")
@click.option(
    "--n-threads", default=4, show_default=True, type=int, help="Number of worker threads."
)
@click.option(
    "--av-backend",
    default="auto",
    type=click.Choice(["auto", "labellib", "imp-bff"]),
    help="Accessible Volume backend.",
)
def screen_cmd(fps: str, pdb_dir: str, output: str, n_threads: int, av_backend: str):
    """Screen a structure library against FRET restraints."""
    av.select_backend(av_backend)
    positions, distances, _score_sets, _extra = io.read_fps_json(fps)
    scr_results = screening.screen_structure_library(
        pdb_dir,
        positions,
        distances,
        n_threads=n_threads,
    )
    results.write_screening_results_csv(scr_results, output)
    click.echo(f"Screening complete. Saved results to {output}")


def _resolve_evaluate_mode(pdb, pdb_dir, top, traj, input_type):
    """Resolve ``(mode, structure_path, traj_path)`` from the ``evaluate`` flags.

    Explicit ``--pdb-dir`` and ``--top`` + ``--traj`` take precedence; otherwise
    this falls back to the legacy ``--pdb`` (+ optional ``--input-type``) selection.

    Parameters
    ----------
    pdb : str or None
        Single PDB file (or, with ``input_type='PDB Directory'``, a directory).
    pdb_dir : str or None
        Directory of PDB structures — selects directory mode.
    top : str or None
        Topology file for a trajectory (paired with ``traj``).
    traj : str or None
        Trajectory file — selects trajectory mode (topology is ``top`` or ``pdb``).
    input_type : str or None
        Optional legacy mode override.

    Returns
    -------
    tuple
        ``(mode, structure_path, traj_path)`` where ``mode`` is one of
        ``"Single PDB File" | "PDB Directory" | "MDTraj Trajectory"``.

    Raises
    ------
    ValueError
        If the flag combination does not identify a usable input.
    """
    if pdb_dir:
        return "PDB Directory", pdb_dir, None
    if traj:
        topology = top or pdb
        if not topology:
            raise ValueError("--traj requires a topology (--top or --pdb).")
        return "MDTraj Trajectory", topology, traj
    if input_type == "PDB Directory":
        if not pdb:
            raise ValueError("--input-type 'PDB Directory' requires --pdb (the directory).")
        return "PDB Directory", pdb, None
    if input_type == "MDTraj Trajectory":
        raise ValueError("--input-type 'MDTraj Trajectory' requires --traj.")
    if pdb:
        return "Single PDB File", pdb, None
    raise ValueError("Provide one of --pdb, --pdb-dir, or --top + --traj.")


@main.command("evaluate")
@click.option("--fps", required=True, help="Path to labeling.fps.json.")
@click.option(
    "--pdb", default=None, help="Single PDB file (or directory with --input-type 'PDB Directory')."
)
@click.option(
    "--pdb-dir", default=None, help="Directory of PDB structures (selects directory mode)."
)
@click.option("--top", default=None, help="Topology file for a trajectory (paired with --traj).")
@click.option("--traj", default=None, help="Trajectory file (DCD); topology is --top or --pdb.")
@click.option("--output", required=True, help="Output CSV file path.")
@click.option(
    "--input-type",
    default=None,
    type=click.Choice(["Single PDB File", "PDB Directory", "MDTraj Trajectory"]),
    help="Legacy mode override (prefer --pdb-dir / --top+--traj).",
)
@click.option(
    "--av-backend",
    default="auto",
    type=click.Choice(["auto", "labellib", "imp-bff"]),
    help="Accessible Volume backend.",
)
def evaluate_cmd(fps, pdb, pdb_dir, top, traj, output, input_type, av_backend):
    """Run OLGA-style structure evaluations."""
    av.select_backend(av_backend)
    positions, distances, _, _ = io.read_fps_json(fps)
    evaluators = io.read_evaluators_json(fps)
    if not evaluators:
        # Construct DistanceEvaluators from distances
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

    try:
        mode, structure, traj_path = _resolve_evaluate_mode(pdb, pdb_dir, top, traj, input_type)
    except ValueError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)

    if mode == "Single PDB File":
        res = evaluate.evaluate_structure(structure, positions, evaluators)
        storage = evaluate.EvaluationStorage()
        storage.add_frame(os.path.basename(structure), res)
    elif mode == "PDB Directory":
        storage = evaluate.evaluate_directory(structure, positions, evaluators)
    else:  # MDTraj Trajectory
        storage = evaluate.evaluate_trajectory(structure, traj_path, positions, evaluators)
    storage.to_csv(output)

    click.echo(f"Evaluation complete. Results written to {output}")


@main.command("select-pairs")
@click.option("--fps", required=True, help="Path to labeling.fps.json.")
@click.option("--pdb-dir", required=True, help="Directory of PDB ensemble structures.")
@click.option("--output", required=True, help="Output file to save decay report.")
@click.option(
    "--max-pairs", default=3, show_default=True, type=int, help="Maximum number of pairs to select."
)
@click.option(
    "--err",
    default=None,
    type=float,
    help="Measurement error in the measure's units (default 0.05 for E, 2 A for distances; "
    "--method legacy: 5.0, a distance error).",
)
@click.option(
    "--av-backend",
    default="auto",
    type=click.Choice(["auto", "labellib", "imp-bff"]),
    help="Accessible Volume backend.",
)
@click.option(
    "--method",
    default="network",
    show_default=True,
    type=click.Choice(["network", "olga", "sites", "legacy"]),
    help="IMP.bff's design_probe_network: network (ProbeNetworkSelection's weighted terms), "
    "olga (pair greedy) or sites (site greedy, homo-oligomers); legacy: chisurf's evaluator "
    "pipeline (Olga).",
)
@click.option(
    "--measure",
    default="E",
    type=click.Choice(["E", "Emp", "RDAMean", "RDAMeanE", "Rmp"]),
    help="With --method: what is predicted per frame (err is in its units).",
)
@click.option(
    "--options", "options_json", default="", help="With --method: further options as JSON."
)
@click.option("--plan", default="", help="With --method: write the chosen network as an fps.json.")
def select_pairs_cmd(
    fps: str,
    pdb_dir: str,
    output: str,
    max_pairs: int,
    err: float | None,
    av_backend: str,
    method: str,
    measure: str,
    options_json: str,
    plan: str,
):
    """Run informative pair selection on ensemble."""
    if method != "legacy":
        import json

        options = {"method": method, "measure": measure, "max_pairs": max_pairs}
        if err is not None:
            options["error"] = err
        if options_json:
            options.update(json.loads(options_json))
        names, decay, initial, design = pair_selection.design_from_pdb_dir(fps, pdb_dir, options)
        if method == "sites":
            names = [design.get_position_names()[s] for s in design.get_selected_sites()]
        pair_selection.write_pair_selection_report(names, decay, initial, output)
        if plan:
            with open(plan, "w", encoding="utf-8") as fh:
                fh.write(design.get_fps_json())
        for note in design.get_notes():
            click.echo(note)
        click.echo(f"Pair selection complete ({method}). Saved decay report to {output}")
        return
    err = 5.0 if err is None else err
    av.select_backend(av_backend)
    positions, distances, _, _ = io.read_fps_json(fps)

    rmsds, filenames = pair_selection.compute_rmsd_matrix_from_pdb_dir(pdb_dir)
    effs, pair_names = pair_selection.compute_efficiency_matrix_from_evaluators(
        pdb_dir, positions, distances
    )
    effs_clean, rmsds_clean, valid_indices = pair_selection.preprocess_efficiency_matrix(
        effs, rmsds
    )
    clean_pair_names = [pair_names[i] for i in valid_indices]

    selected_indices, decay = select_informative_pairs(
        effs_clean, rmsds_clean, err=err, max_pairs=max_pairs
    )
    selected_pair_names = [clean_pair_names[i] for i in selected_indices]
    pair_selection.write_pair_selection_report(selected_pair_names, decay, rmsds.mean(), output)
    click.echo(f"Pair selection complete. Saved decay report to {output}")


# ---------------------------------------------------------------------------
# IMP + IMP.bff engine (the maintained backend; thin shim around IMP.pmi)
# ---------------------------------------------------------------------------


@main.group("imp")
def imp_group():
    """FRET docking via the IMP + IMP.bff engine (PMI-based)."""
    pass


def _split_pdbs(pdb):
    return [p.strip() for p in pdb.split(",")] if "," in pdb else [pdb]


@imp_group.command("info")
def imp_info():
    """Report IMP/IMP.bff backend availability."""
    from ..api import operations as ops

    click.echo(json.dumps(ops.backend_info(), indent=2))


@imp_group.command("score")
@click.option("--pdb", required=True, help="PDB file(s), comma-separated for multi-body.")
@click.option("--fps", "fps_json", required=True, help="fps.json labelling/distance file.")
@click.option("--score-set", default="", help="Named score set (default: all).")
@click.option("--out", "output_csv", default=None, help="Write per-pair distances CSV.")
@click.option("--mean-position/--full-av", default=False, help="Fast mean-AV vs full AV recompute.")
def imp_score(pdb, fps_json, score_set, output_csv, mean_position):
    """Score a structure against FRET restraints."""
    from ..api import operations as ops

    res = ops.score(
        {
            "pdb_paths": _split_pdbs(pdb),
            "fps_json": fps_json,
            "score_set": score_set,
            "output_csv": output_csv,
            "mean_position_restraint": mean_position,
        }
    )
    click.echo(json.dumps(res, indent=2))


@imp_group.command("dock")
@click.option("--pdb", required=True, help="One PDB per rigid body, comma-separated.")
@click.option("--fps", "fps_json", required=True)
@click.option("--out", "output_dir", required=True, help="Output directory (RMF/PDB/CSV).")
@click.option("--frames", "n_frames", default=500, type=int)
@click.option("--mc-steps", default=10, type=int)
@click.option("--score-set", default="")
@click.option("--n-best", default=20, type=int)
@click.option("--anneal/--no-anneal", "simulated_annealing", default=False)
@click.option("--fixed-body", default=0, type=int)
@click.option(
    "--sigma-da",
    "sigma_da",
    default=6.0,
    type=float,
    help="Mean-position transfer-function width (Angstrom).",
)
@click.option(
    "--method",
    default="minimize",
    type=click.Choice(["minimize", "mc"]),
    help="minimize = fast IMP conjugate-gradient docking (default); mc = replica-exchange MC.",
)
@click.option(
    "--refine",
    "refine_av_cycles",
    default=0,
    type=int,
    help="FPS-style AV-recompute refinement cycles after docking.",
)
@click.option(
    "--save-distributions",
    is_flag=True,
    default=False,
    help="Export full P(R_DA) distance distributions to distance_distributions.csv.",
)
@click.option(
    "--av-backend",
    default="auto",
    type=click.Choice(["auto", "labellib", "imp-bff"]),
    help="Accessible Volume backend.",
)
def imp_dock(
    pdb,
    fps_json,
    output_dir,
    n_frames,
    mc_steps,
    score_set,
    n_best,
    simulated_annealing,
    fixed_body,
    sigma_da,
    method,
    refine_av_cycles,
    save_distributions,
    av_backend,
):
    """Run FRET-restrained rigid-body docking (minimisation or Monte-Carlo)."""
    from ..api import operations as ops

    res = ops.dock(
        {
            "pdb_paths": _split_pdbs(pdb),
            "fps_json": fps_json,
            "output_dir": output_dir,
            "n_frames": n_frames,
            "mc_steps": mc_steps,
            "score_set": score_set,
            "n_best": n_best,
            "simulated_annealing": simulated_annealing,
            "fixed_body": fixed_body,
            "sigma_da": sigma_da,
            "method": method,
            "refine_av_cycles": refine_av_cycles,
            "save_distributions": save_distributions,
            "av_backend": av_backend,
        }
    )
    click.echo(json.dumps(res, indent=2))


@imp_group.command("distributions")
@click.option("--pdb", required=True, help="Structure (e.g. a docked PDB).")
@click.option("--fps", "fps_json", required=True)
@click.option("--out", "output_csv", required=True, help="Output distance_distributions.csv.")
@click.option("--av-backend", default="auto", type=click.Choice(["auto", "labellib", "imp-bff"]))
def imp_distributions(pdb, fps_json, output_csv, av_backend):
    """Compute full P(R_DA) distance distributions for a structure."""
    from ..core import av as _av
    from ..core import distributions as _distr

    _av.select_backend(av_backend)
    positions, distances, _ss, _extra = io.read_fps_json(fps_json, pdb_paths=_split_pdbs(pdb))
    res = _distr.compute_distance_distributions(pdb, positions, distances, out_csv=output_csv)
    click.echo(f"Wrote {output_csv}: {len(res['pairs'])} distributions")


@imp_group.command("dock-project")
@click.option(
    "--project",
    "project_path",
    required=True,
    help="Docking project .json (bundles PDBs, fps.json and parameters).",
)
@click.option("--out", "output_dir", default=None, help="Override the project's output directory.")
@click.option(
    "--frames",
    "n_frames",
    default=None,
    type=int,
    help="Override the number of MC frames (e.g. a quick smoke run).",
)
@click.option("--mc-steps", default=None, type=int, help="Override MC steps per frame.")
@click.option("--n-best", default=None, type=int, help="Override number of best models kept.")
@click.option(
    "--method",
    default=None,
    type=click.Choice(["minimize", "mc"]),
    help="Override the docking method (minimize / mc).",
)
@click.option(
    "--continue/--fresh",
    "continue_poses",
    default=True,
    help="Continue from the project's saved docked poses (default) or "
    "ignore them and start a fresh run.",
)
def imp_dock_project(project_path, output_dir, n_frames, mc_steps, n_best, method, continue_poses):
    """Run FRET docking from a saved project file.

    If the project stores docked poses (FPS-style transform vectors) the run
    resumes from them; pass ``--fresh`` to start over.
    """
    from ..api import operations as ops

    overrides = {
        "output_dir": output_dir,
        "n_frames": n_frames,
        "mc_steps": mc_steps,
        "n_best": n_best,
        "method": method,
        "continue_from_poses": continue_poses,
    }
    res = ops.dock_project(project_path, overrides)
    click.echo(json.dumps(res, indent=2))


@imp_group.command("refine")
@click.option("--pdb", required=True)
@click.option("--fps", "fps_json", required=True)
@click.option("--out", "output_dir", required=True)
@click.option("--steps", default=500, type=int)
@click.option("--score-set", default="")
def imp_refine(pdb, fps_json, output_dir, steps, score_set):
    """Conjugate-gradient local refinement of a pose."""
    from ..api import operations as ops

    res = ops.refine(
        {
            "pdb_paths": _split_pdbs(pdb),
            "fps_json": fps_json,
            "output_dir": output_dir,
            "steps": steps,
            "score_set": score_set,
        }
    )
    click.echo(json.dumps(res, indent=2))


@imp_group.command("screen")
@click.option("--pdb", required=True, help="PDB files/dirs, comma-separated.")
@click.option("--fps", "fps_json", required=True)
@click.option("--score-set", default="")
@click.option("--out", "output_csv", default=None)
def imp_screen(pdb, fps_json, score_set, output_csv):
    """Score and rank a structure library."""
    from ..api import operations as ops

    res = ops.screen(
        {
            "pdb_inputs": _split_pdbs(pdb),
            "fps_json": fps_json,
            "score_set": score_set,
            "output_csv": output_csv,
        }
    )
    click.echo(json.dumps(res, indent=2))


@imp_group.command("errors")
@click.option("--pdb", required=True)
@click.option("--fps", "fps_json", required=True)
@click.option("--out", "output_dir", required=True)
@click.option("--trials", "n_trials", default=10, type=int)
@click.option("--frames", "n_frames", default=200, type=int)
@click.option("--score-set", default="")
@click.option("--method", default="minimize", type=click.Choice(["minimize", "mc"]))
@click.option(
    "--workers",
    "n_workers",
    default=None,
    type=int,
    help="Parallel worker processes (default: CPU count; 1 = serial).",
)
def imp_errors(pdb, fps_json, output_dir, n_trials, n_frames, score_set, method, n_workers):
    """Repeated-trial docking error estimation (trials run in parallel)."""
    from ..api import operations as ops

    res = ops.estimate_errors(
        {
            "pdb_paths": _split_pdbs(pdb),
            "fps_json": fps_json,
            "output_dir": output_dir,
            "n_trials": n_trials,
            "n_frames": n_frames,
            "score_set": score_set,
            "method": method,
            "n_workers": n_workers,
        }
    )
    click.echo(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
